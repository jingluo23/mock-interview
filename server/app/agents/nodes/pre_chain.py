"""会前准备链节点：A1 简历深挖 → A2 岗位画像 → A3 情报调研 → A4 出题官 → round_opener。

每个节点完成即：更新 prep 进度（Redis/内存）+ 产物落库；
LLM 失败抛 PreChainError 中断（由 run_preparation 捕获标 error，stage 保持 preparing）。
"""
import logging

from ...services import cache, search, session_service
from ...services.llm import LLMNotConfiguredError, complete_json
from ..prompts import (
    JD_ANALYST_SYSTEM,
    PERSONAS,
    QUESTION_STRATEGIST_SYSTEM,
    RESUME_ANALYST_SYSTEM,
    ROUND_TYPES,
)
from ..state import InterviewState

logger = logging.getLogger("app.agents.pre_chain")


class PreChainError(RuntimeError):
    """会前链失败（LLM 不可用 / 解析失败），携带步骤 key 与原因。"""


def _sid(state: InterviewState) -> int:
    return int(state["session_id"])


def _str_list(value) -> list[str]:
    return [str(x) for x in value if x] if isinstance(value, list) else []


def normalize_insight(insight: dict) -> dict:
    """A1 产物归一：对齐前端 EvalPanel 消费结构（basic/tech_stack/projects/risk_flags），
    LLM 输出缺字段或类型漂移时不致前端渲染崩溃。"""
    basic = insight.get("basic") if isinstance(insight.get("basic"), dict) else {}
    insight["basic"] = {
        "years": basic.get("years", ""),
        "education": basic.get("education", ""),
        "current_role": basic.get("current_role", ""),
    }
    stack = []
    for ts in insight.get("tech_stack") or []:
        if isinstance(ts, dict):
            stack.append(
                {
                    "domain": str(ts.get("domain", "")),
                    "items": _str_list(ts.get("items")),
                    "depth": str(ts.get("depth", "")),
                }
            )
    insight["tech_stack"] = stack
    projects = []
    for p in insight.get("projects") or []:
        if isinstance(p, dict):
            projects.append(
                {
                    "name": str(p.get("name", "")),
                    "highlights": _str_list(p.get("highlights")),
                    "doubts": _str_list(p.get("doubts")),
                    "probe_points": _str_list(p.get("probe_points")),
                }
            )
    insight["projects"] = projects
    insight["risk_flags"] = _str_list(insight.get("risk_flags"))
    return insight


def normalize_profile(profile: dict) -> dict:
    """A2 产物归一：对齐前端消费结构（position/level_hint/hard_skills/hidden_signals/must_ask）。"""
    profile["position"] = str(profile.get("position", ""))
    profile["level_hint"] = str(profile.get("level_hint", ""))
    profile["business_domain"] = str(profile.get("business_domain", ""))
    skills = []
    for sk in profile.get("hard_skills") or []:
        if isinstance(sk, dict):
            try:
                weight = max(1, min(5, int(sk.get("weight", 3))))
            except (TypeError, ValueError):
                weight = 3
            skills.append({"item": str(sk.get("item", "")), "weight": weight})
    profile["hard_skills"] = skills
    profile["hidden_signals"] = _str_list(profile.get("hidden_signals"))
    profile["must_ask"] = _str_list(profile.get("must_ask"))
    return profile


async def resume_analyst_node(state: InterviewState) -> dict:
    sid = _sid(state)
    await cache.set_prep(sid, "resume", "running")
    try:
        insight = await complete_json(
            RESUME_ANALYST_SYSTEM,
            f"目标岗位：{state['position']}\n\n简历全文：\n{state['resume_text']}",
        )
        if not isinstance(insight, dict):
            raise ValueError("A1 输出不是 JSON 对象")
    except (LLMNotConfiguredError, ValueError) as exc:
        await cache.set_prep(sid, "resume", "error", str(exc))
        raise PreChainError(str(exc)) from exc

    await cache.set_prep(sid, "resume", "done")
    insight = normalize_insight(insight)
    await session_service.patch_session(sid, resume_insight=insight)
    return {"resume_insight": insight}


async def jd_analyst_node(state: InterviewState) -> dict:
    sid = _sid(state)
    await cache.set_prep(sid, "jd", "running")
    try:
        profile = await complete_json(
            JD_ANALYST_SYSTEM,
            f"岗位名称：{state['position']}\n\nJD 全文：\n{state['jd_text']}",
        )
        if not isinstance(profile, dict):
            raise ValueError("A2 输出不是 JSON 对象")
    except (LLMNotConfiguredError, ValueError) as exc:
        await cache.set_prep(sid, "jd", "error", str(exc))
        raise PreChainError(str(exc)) from exc

    await cache.set_prep(sid, "jd", "done")
    profile = normalize_profile(profile)
    await session_service.patch_session(sid, jd_profile=profile)
    return {"jd_profile": profile}


async def intel_researcher_node(state: InterviewState) -> dict:
    """A3：联网情报（两级缓存 + 配额 + 失败降级占位卡，不阻塞流程）。"""
    sid = _sid(state)
    await cache.set_prep(sid, "intel", "running")
    card, _from_cache = await search.fetch_company_intel(state["company"])
    await cache.set_prep(sid, "intel", "done")
    return {"company_intel": card}


async def question_strategist_node(state: InterviewState) -> dict:
    sid = _sid(state)
    await cache.set_prep(sid, "question", "running")
    user_content = (
        f"难度参数：{state['difficulty']}\n目标公司：{state['company']}　岗位：{state['position']}\n\n"
        f"【简历洞察】\n{_brief(state.get('resume_insight'))}\n\n"
        f"【岗位画像】\n{_brief(state.get('jd_profile'))}\n\n"
        f"【公司情报卡】\n{_brief(state.get('company_intel'))}\n"
    )
    try:
        bank = await complete_json(QUESTION_STRATEGIST_SYSTEM, user_content)
        if not isinstance(bank, dict) or "hr" not in bank:
            raise ValueError("A4 输出缺少分轮结构")
    except (LLMNotConfiguredError, ValueError) as exc:
        await cache.set_prep(sid, "question", "error", str(exc))
        raise PreChainError(str(exc)) from exc

    # 防御：三轮 key 齐全 + 追问预案字段归一为 probePlan
    for key in ROUND_TYPES:
        round_data = bank.setdefault(key, {"outline": [], "questions": []})
        round_data.setdefault("outline", [])
        questions = round_data.setdefault("questions", [])
        for q in questions:
            q["probePlan"] = q.get("probePlan") or q.get("probe_plan") or []

    await cache.set_prep(sid, "question", "done")
    await session_service.patch_session(sid, question_bank=bank)
    await session_service.save_question_bank(sid, bank)
    return {"question_bank": bank}


async def round_opener_node(state: InterviewState) -> dict:
    """会前链末端：HR 轮开场白 + 首问（固定 greeting + 题库第 1 题，无需 LLM）。"""
    sid = _sid(state)
    persona = PERSONAS["hr"]
    first_question = state["question_bank"]["hr"]["questions"][0]["question"]
    content = f"{persona['greeting']}\n\n{first_question}"

    progress = {
        "roundIndex": 0,
        "questionSeq": 0,
        "probeDepth": 0,
        "maxProbe": {"easy": 1, "normal": 2, "hard": 3}.get(state.get("difficulty", "normal"), 2),
        "asked": [
            {
                "round": 0,
                "qIndex": 0,
                "category": state["question_bank"]["hr"]["questions"][0].get("category", "开场"),
                "question": first_question,
                "answerExcerpt": "",
            }
        ],
    }
    await session_service.add_message(
        sid, 0, "interviewer", content, agent="hr"
    )
    await session_service.mark_question_status(sid, 0, 0, "asked")
    await session_service.patch_session(sid, stage="interviewing", current_round=0, progress=progress)

    return {
        "stage": "interviewing",
        "round_index": 0,
        "progress": progress,
        "messages": [
            {"round": 0, "role": "interviewer", "agent": "hr", "content": content}
        ],
    }


def _brief(data: dict | None, limit: int = 1800) -> str:
    """素材概要（控制 A4 输入长度）。"""
    import json

    if not data:
        return "（无）"
    text = json.dumps(data, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…（截断）"
