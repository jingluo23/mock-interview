"""A3 情报调研：搜索 provider 抽象 + 两级缓存 + 每日配额。

provider（SEARCH_PROVIDER）：
- so（默认）：360 搜索 www.so.com，服务端渲染按完整查询词返回，免 key 直连；
- bing：httpx 抓 cn.bing.com 解析 b_algo（对无 cookie 请求只按品牌词返回实体页，
  长尾维度（技术栈/面经）常拿不到结果，故仅作 so 全空时的兜底）；
- tavily：langchain-tavily（填 TAVILY_API_KEY 自动优先）；
- searxng：自建实例 JSON API（SEARXNG_BASE_URL）；
- none：直接占位卡。

两级缓存（设计书 5.3）：Redis intel:{company}(24h) → MySQL company_intel(24h)
→ provider 检索 + LLM 汇总。命中缓存不消耗配额；超限/失败降级占位卡。
"""
import asyncio
import logging
import random
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select

from ..config import settings
from ..db import SessionLocal
from ..models import CompanyIntel
from . import cache
from .llm import LLMNotConfiguredError, complete_json

logger = logging.getLogger("app.search")

# 固定 4 组查询维度（对齐前端 INTEL_DIMENSIONS 与设计书 4.1 A3）
DIMENSIONS = [
    {"key": "business", "label": "业务与产品", "query": "{c} 产品 业务 主营"},
    {"key": "tech", "label": "技术栈与工程文化", "query": "{c} 技术栈 架构"},
    {"key": "news", "label": "近期动态", "query": "{c} 融资 新闻 " + str(datetime.now().year)},
    {"key": "reputation", "label": "面试口碑", "query": "{c} 面试 流程 面经"},
]

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _placeholder_card(company: str, reason: str) -> dict:
    return {
        "company": company,
        "business": f"（本次未联网调研：{reason}）",
        "tech_stack_guess": "（未获取）",
        "recent_news": [],
        "interview_reputation": "（未获取）",
        "sources": [],
        "searched_at": datetime.now(timezone.utc).isoformat(),
        "offline": True,
    }


def normalize_card(card, company: str) -> dict:
    """情报卡归一：LLM 汇总输出或旧缓存缺字段/类型漂移时，
    对齐前端消费结构（business/tech_stack_guess/recent_news/interview_reputation/sources）。"""
    if not isinstance(card, dict):
        card = {}
    card["company"] = str(card.get("company") or company)
    for key in ("business", "tech_stack_guess", "interview_reputation"):
        card[key] = str(card.get(key) or "")
    news = card.get("recent_news")
    card["recent_news"] = [str(x) for x in news if x] if isinstance(news, list) else []
    sources = card.get("sources")
    card["sources"] = [str(x) for x in sources if x][:8] if isinstance(sources, list) else []
    return card


# ---------------- providers ----------------

async def _search_bing(query: str, timeout: float = 8.0) -> list[dict]:
    """抓取 cn.bing.com 结果页，解析 b_algo（标题/链接/摘要）。"""
    url = f"https://cn.bing.com/search?q={quote_plus(query)}&mkt=zh-CN&count=10"
    async with httpx.AsyncClient(
        headers={"User-Agent": _UA, "Accept-Language": "zh-CN,zh;q=0.9"},
        follow_redirects=True,
        timeout=timeout,
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for li in soup.select("li.b_algo")[:5]:
        a = li.select_one("h2 a")
        p = li.select_one(".b_caption p, p")
        if not a:
            continue
        results.append(
            {
                "title": a.get_text(strip=True),
                "url": a.get("href", ""),
                "snippet": p.get_text(" ", strip=True) if p else "",
            }
        )
    return results


def _clean_so_snippet(text: str) -> str:
    """清理 360 摘要噪音：前导日期与「站点名 反馈」尾巴。"""
    text = re.sub(r"^\d{4}年\d{1,2}月\d{1,2}日\s*[-–]\s*", "", text)
    return re.sub(r"\s*[\w.\-]+\s*反馈\s*$", "", text).strip()


async def _search_so(
    query: str,
    client: httpx.AsyncClient | None = None,
    timeout: float = 8.0,
) -> list[dict]:
    """抓取 360 搜索（www.so.com）结果页，解析 li.res-list。

    - URL 优先取 h3 a 的 data-mdurl（真实目标地址，非 so.com 跳转链）；
    - 摘要取 .res-rich / .res-desc；
    - ai.so.com 的 AI 问答卡无正文摘要，直接过滤。
    传入共享 client（同一调研会话内复用 cookie）可降低风控概率。
    """
    owns = client is None
    if owns:
        client = httpx.AsyncClient(
            headers={"User-Agent": _UA, "Accept-Language": "zh-CN,zh;q=0.9"},
            follow_redirects=True,
            timeout=timeout,
        )
    try:
        resp = await client.get(
            f"https://www.so.com/s?q={quote_plus(query)}",
            headers={"Referer": "https://www.so.com/"},
        )
        resp.raise_for_status()
    finally:
        if owns:
            await client.aclose()

    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for li in soup.select("li.res-list"):
        a = li.select_one("h3 a")
        if not a:
            continue
        url = a.get("data-mdurl") or a.get("data-url") or a.get("href", "")
        if "ai.so.com" in url:
            continue
        node = li.select_one(".res-rich") or li.select_one(".res-desc") or li.find("p")
        snippet = _clean_so_snippet(node.get_text(" ", strip=True)) if node else ""
        results.append(
            {
                "title": a.get_text(strip=True),
                "url": url,
                "snippet": snippet[:300],
            }
        )
        if len(results) >= 5:
            break
    return results


async def _search_tavily(query: str) -> list[dict]:
    from langchain_tavily import TavilySearch

    tool = TavilySearch(max_results=5, tavily_api_key=settings.tavily_api_key)
    resp = await tool.ainvoke({"query": query})
    results = []
    for item in resp.get("results", []):
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": item.get("content", ""),
            }
        )
    return results


async def _search_searxng(query: str, timeout: float = 8.0) -> list[dict]:
    base = settings.searxng_base_url.rstrip("/")
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(
            f"{base}/search", params={"q": query, "format": "json", "language": "zh-CN"}
        )
        resp.raise_for_status()
    data = resp.json()
    return [
        {
            "title": it.get("title", ""),
            "url": it.get("url", ""),
            "snippet": it.get("content", ""),
        }
        for it in data.get("results", [])[:5]
    ]


async def _run_query(query: str, client: httpx.AsyncClient | None = None) -> list[dict]:
    """单组查询按 provider 分发；失败返回空（不阻塞其余维度）。"""
    provider = settings.search_provider
    if provider == "tavily" and settings.tavily_api_key:
        return await _search_tavily(query)
    if provider == "searxng" and settings.searxng_base_url:
        return await _search_searxng(query)
    if provider == "none":
        return []
    if provider == "bing":
        return await _search_bing(query)
    return await _search_so(query, client=client)


# ---------------- LLM 汇总 ----------------

_INTEL_SYSTEM = (
    "你是情报调研 Agent。基于给出的联网检索结果（按 4 个维度分组），为公司产出结构化情报卡 JSON。\n"
    "规则：1) 只使用检索结果中的信息，不得编造；2) 每条结论应能在来源中找到对应；"
    "3) 对应维度检索结果为空或不含该维度信息的字段填「（未检索到公开信息）」；4) sources 汇总引用的 URL。\n"
    "归纳要求：business 概括主营业务与核心产品线；tech_stack_guess 从标题与摘要中归纳该公司可能的技术"
    "栈/框架/语言与架构关键词（用顿号列举，可注明是公开资料中的常见提法）；recent_news 提取带时间的事实性"
    "动态（最多 4 条，保留时间）；interview_reputation 归纳面试轮次、流程时长与考察风格（尽量引用面经细节）。\n"
    '输出 JSON：{"company": str, "business": str, "tech_stack_guess": str, '
    '"recent_news": [str], "interview_reputation": str, "sources": [str]}'
)


async def _summarize_with_llm(company: str, grouped: dict[str, list[dict]]) -> dict | None:
    lines = [f"公司：{company}", ""]
    for dim in DIMENSIONS:
        lines.append(f"## {dim['label']}")
        for r in grouped.get(dim["key"], []):
            snippet = (r.get("snippet") or "")[:300]
            lines.append(f"- 标题：{r.get('title', '')}\n  摘要：{snippet}\n  URL：{r.get('url', '')}")
        lines.append("")
    try:
        data = await complete_json(_INTEL_SYSTEM, "\n".join(lines))
        if isinstance(data, dict):
            data.setdefault("company", company)
            data.setdefault("recent_news", [])
            data.setdefault("sources", [])
            return data
    except (LLMNotConfiguredError, ValueError) as exc:
        logger.warning("intel summarize failed: %s", exc)
    return None


def _card_from_results(company: str, grouped: dict[str, list[dict]]) -> dict:
    """无 LLM 时的兜底：直接用检索摘要拼装情报卡。"""
    def first_snippet(key: str) -> str:
        items = grouped.get(key, [])
        return items[0]["snippet"] if items else "（未检索到公开信息）"

    sources: list[str] = []
    for items in grouped.values():
        for r in items:
            if r.get("url"):
                sources.append(r["url"])
    news = [r["title"] for r in grouped.get("news", []) if r.get("title")][:3]
    return {
        "company": company,
        "business": first_snippet("business"),
        "tech_stack_guess": first_snippet("tech"),
        "recent_news": news or ["（未检索到公开动态）"],
        "interview_reputation": first_snippet("reputation"),
        "sources": list(dict.fromkeys(sources))[:8],
        "searched_at": datetime.now(timezone.utc).isoformat(),
    }


# ---------------- 主入口 ----------------

async def _collect_dimensions(
    company: str, force_provider: str | None = None
) -> dict[str, list[dict]]:
    """按固定 4 维串行检索；单组失败不阻塞其余维度。

    so（360）走共享会话：先预热首页拿 cookie，4 次查询间加随机间隔，
    降低连续搜索触发风控的概率。
    """
    provider = force_provider or settings.search_provider
    grouped: dict[str, list[dict]] = {}

    if provider == "so":
        async with httpx.AsyncClient(
            headers={"User-Agent": _UA, "Accept-Language": "zh-CN,zh;q=0.9"},
            follow_redirects=True,
            timeout=8.0,
        ) as client:
            try:  # 预热：拿基础 cookie
                await client.get("https://www.so.com/")
            except Exception as exc:  # noqa: BLE001
                logger.debug("so warmup failed: %s", exc)
            for dim in DIMENSIONS:
                query = dim["query"].replace("{c}", company)
                try:
                    grouped[dim["key"]] = await _search_so(query, client=client)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("search dim %s failed: %s", dim["key"], exc)
                    grouped[dim["key"]] = []
                await asyncio.sleep(random.uniform(1.0, 2.0))
        return grouped

    for dim in DIMENSIONS:
        query = dim["query"].replace("{c}", company)
        try:
            if force_provider == "bing":
                grouped[dim["key"]] = await _search_bing(query)
            else:
                grouped[dim["key"]] = await _run_query(query)
        except Exception as exc:  # noqa: BLE001
            logger.warning("search dim %s failed: %s", dim["key"], exc)
            grouped[dim["key"]] = []
    return grouped


async def fetch_company_intel(company: str) -> tuple[dict, bool]:
    """返回 (情报卡, from_cache)。24h 两级缓存优先，未命中才联网。"""
    company = company.strip()
    redis_key = f"intel:{company}"

    # 1) Redis 热缓存
    hit = await cache.get_json(redis_key)
    if isinstance(hit, dict) and not hit.get("offline"):
        return normalize_card(hit, company), True

    # 2) MySQL 缓存（24h 内）
    try:
        async with SessionLocal() as session:
            result = await session.execute(
                select(CompanyIntel)
                .where(CompanyIntel.company == company)
                .order_by(CompanyIntel.fetched_at.desc())
                .limit(1)
            )
            row = result.scalar_one_or_none()
        if row is not None and datetime.now() - row.fetched_at.replace(
            tzinfo=None
        ) < timedelta(hours=24):
            card = normalize_card(dict(row.intel_card), company)
            if not card.get("offline"):
                await cache.set_json(redis_key, card)
                return card, True
    except Exception as exc:  # noqa: BLE001
        logger.warning("mysql intel cache lookup failed: %s", exc)

    # 3) 配额检查（超限降级，前端明确提示未联网）
    used = await cache.incr_quota("intel")
    if used > settings.search_daily_quota:
        logger.warning("search quota exceeded (%s/%s)", used, settings.search_daily_quota)
        return _placeholder_card(company, f"今日搜索额度已用完（{settings.search_daily_quota} 次/天）"), False

    # 4) 4 组维度检索（so：共享会话 cookie + 维度间随机间隔防风控；全空时 bing 兜底重跑）
    grouped = await _collect_dimensions(company)
    if not any(grouped.values()) and settings.search_provider not in ("bing", "none"):
        logger.warning("primary search returned nothing, fallback to bing")
        grouped = await _collect_dimensions(company, force_provider="bing")

    if not any(grouped.values()):
        return _placeholder_card(company, "联网检索暂不可用"), False

    # 5) LLM 汇总 → 失败兜底直接拼装
    card = normalize_card(
        await _summarize_with_llm(company, grouped) or _card_from_results(company, grouped),
        company,
    )
    card.setdefault("searched_at", datetime.now(timezone.utc).isoformat())

    # 6) 落缓存（MySQL + Redis）
    try:
        async with SessionLocal() as session:
            session.add(CompanyIntel(company=company, intel_card=card))
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("mysql intel persist failed: %s", exc)
    await cache.set_json(redis_key, card)

    return card, False
