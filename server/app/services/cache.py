"""Redis 封装：热缓存 / INCR 配额 / prep 进度 —— 所有操作带降级路径。

降级策略（设计书 10-#9）：Redis 不可用时——
- 缓存读写静默失败（回退直查 MySQL）；
- 配额计数回退进程内内存计数；
- prep 进度回退进程内 dict。
"""
import json
import logging
import time
from datetime import date

import redis.asyncio as aioredis

from ..config import settings

logger = logging.getLogger("app.cache")

_client: aioredis.Redis | None = None
_healthy = False

# 进程内降级状态
_mem_quota: dict[str, int] = {}
_mem_prep: dict[str, dict] = {}


async def init_cache() -> bool:
    """lifespan 时建立连接池；失败不阻断启动。"""
    global _client, _healthy
    try:
        _client = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
        )
        await _client.ping()
        _healthy = True
        logger.info("redis connected: %s", settings.redis_url)
    except Exception as exc:  # noqa: BLE001
        _healthy = False
        logger.warning("redis unavailable, degrade to memory/mysql: %s", exc)
    return _healthy


async def close_cache() -> None:
    global _client, _healthy
    if _client is not None:
        try:
            await _client.aclose()
        except Exception:  # noqa: BLE001
            pass
    _client = None
    _healthy = False


def cache_healthy() -> bool:
    return _healthy


# ---------------- 通用 JSON 缓存 ----------------

async def get_json(key: str) -> dict | list | None:
    if not (_healthy and _client is not None):
        return None
    try:
        raw = await _client.get(key)
        return json.loads(raw) if raw else None
    except Exception:  # noqa: BLE001
        return None


async def set_json(key: str, value: dict | list, ttl_seconds: int = 24 * 3600) -> None:
    if not (_healthy and _client is not None):
        return
    try:
        await _client.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)
    except Exception:  # noqa: BLE001
        pass


# ---------------- 配额：Tavily/搜索 每日原子计数 ----------------

async def incr_quota(name: str = "intel") -> int:
    """返回今日已用次数（INCR 语义，多实例安全；Redis 故障回退内存计数）。"""
    key = f"quota:{name}:{date.today().strftime('%Y%m%d')}"
    if _healthy and _client is not None:
        try:
            return int(await _client.incr(key))
        except Exception:  # noqa: BLE001
            pass
    _mem_quota[key] = _mem_quota.get(key, 0) + 1
    return _mem_quota[key]


# ---------------- prep 进度（会前链四阶段）----------------

PREP_STEPS = [
    {"key": "resume", "label": "简历分析", "desc": "A1 简历深挖：提炼亮点、疑点与深挖点"},
    {"key": "jd", "label": "岗位解析", "desc": "A2 岗位画像：硬技能权重与隐性考察信号"},
    {"key": "intel", "label": "联网调研", "desc": "A3 情报调研：业务、技术栈、动态与面试口碑"},
    {"key": "question", "label": "生成题库", "desc": "A4 出题官：融合三份材料生成分轮题库"},
]


def _prep_key(session_id: int) -> str:
    return f"prep:{session_id}"


async def set_prep(session_id: int, step: str, status: str, error: str = "") -> None:
    """step: resume/jd/intel/question；status: pending/running/done/error。"""
    payload = {"status": status, "error": error, "ts": time.time()}
    if _healthy and _client is not None:
        try:
            await _client.hset(_prep_key(session_id), step, json.dumps(payload, ensure_ascii=False))
            await _client.expire(_prep_key(session_id), 24 * 3600)
            return
        except Exception:  # noqa: BLE001
            pass
    _mem_prep.setdefault(_prep_key(session_id), {})[step] = payload


async def get_prep(session_id: int) -> dict:
    """读取四阶段进度 → 组装为前端 prepSteps 结构。"""
    raw: dict[str, dict] = {}
    if _healthy and _client is not None:
        try:
            data = await _client.hgetall(_prep_key(session_id))
            raw = {k: json.loads(v) for k, v in data.items()}
        except Exception:  # noqa: BLE001
            raw = {}
    raw = raw or _mem_prep.get(_prep_key(session_id), {})

    steps = []
    for i, meta in enumerate(PREP_STEPS):
        item = raw.get(meta["key"], {})
        steps.append(
            {
                "key": meta["key"],
                "label": meta["label"],
                "desc": meta["desc"],
                "index": i,
                "status": item.get("status", "pending"),
                "error": item.get("error", ""),
            }
        )
    return steps
