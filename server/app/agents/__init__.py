"""LangGraph 图装配：会前链 / 面试主循环 / 会后链 合一 StateGraph。

入口路由（route_entry）：
- stage == "preparing"  → 会前准备链（A1→A2→A3→A4→round_opener → END）
- stage == "reviewing"  → 会后链（review_summarizer → coach → END）
- 其余（interviewing）  → 面试主循环（evaluator → director → 路由 → interviewer/会后链）

checkpoint：AsyncMySqlSaver（复用业务库，thread_id = session-{id}），
初始化失败降级 InMemorySaver 并告警（设计书 4.2.5）。
"""
import logging

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from ..config import settings
from ..services import cache, session_service
from .nodes import (
    coach_node,
    director_node,
    evaluator_node,
    intel_researcher_node,
    interviewer_node,
    jd_analyst_node,
    question_strategist_node,
    resume_analyst_node,
    review_summarizer_node,
    route_by_command,
    round_opener_node,
)
from .state import InterviewState

logger = logging.getLogger("app.agents")

_graph = None
_saver_cm = None
_checkpointer_kind = "unknown"

# 进程内会前链运行标记（防重复触发）
_running_prep: set[int] = set()


def route_entry(state: InterviewState) -> str:
    stage = state.get("stage", "interviewing")
    if stage == "preparing":
        return "prepare"
    if stage == "reviewing":
        return "review"
    return "answer"


async def _build_checkpointer():
    """AIOMySQLSaver（aiomysql）优先；失败降级 InMemorySaver。

    checkpoints 系列表已随 mock_interview.sql 一并建好（utf8mb4_bin），
    saver 仅读写、不再建表；库内四表 collation 已统一，列比较取列
    collation，不会出现 Illegal mix of collations。
    """
    global _saver_cm
    try:
        from langgraph.checkpoint.mysql.aio import AIOMySQLSaver

        _saver_cm = AIOMySQLSaver.from_conn_string(settings.db_url_raw)
        saver = await _saver_cm.__aenter__()
        return saver, "mysql"
    except Exception as exc:  # noqa: BLE001
        logger.warning("mysql checkpointer unavailable, fallback to memory: %s", exc)
        _saver_cm = None
        return InMemorySaver(), "memory"


async def get_graph():
    """编译图单例（含 checkpointer）。"""
    global _graph, _checkpointer_kind
    if _graph is None:
        checkpointer, kind = await _build_checkpointer()
        _checkpointer_kind = kind
        builder = StateGraph(InterviewState)

        # 会前链
        builder.add_node("resume_analyst", resume_analyst_node)
        builder.add_node("jd_analyst", jd_analyst_node)
        builder.add_node("intel_researcher", intel_researcher_node)
        builder.add_node("question_strategist", question_strategist_node)
        builder.add_node("round_opener", round_opener_node)
        # 会中链
        builder.add_node("evaluator", evaluator_node)
        builder.add_node("director", director_node)
        builder.add_node("interviewer", interviewer_node)
        # 会后链
        builder.add_node("review_summarizer", review_summarizer_node)
        builder.add_node("coach", coach_node)

        builder.add_conditional_edges(
            START,
            route_entry,
            {"prepare": "resume_analyst", "answer": "evaluator", "review": "review_summarizer"},
        )
        builder.add_edge("resume_analyst", "jd_analyst")
        builder.add_edge("jd_analyst", "intel_researcher")
        builder.add_edge("intel_researcher", "question_strategist")
        builder.add_edge("question_strategist", "round_opener")
        builder.add_edge("round_opener", END)

        builder.add_edge("evaluator", "director")
        builder.add_conditional_edges(
            "director",
            route_by_command,
            {"CONTINUE": "interviewer", "REVIEW": "review_summarizer"},
        )
        builder.add_edge("interviewer", END)

        builder.add_edge("review_summarizer", "coach")
        builder.add_edge("coach", END)

        _graph = builder.compile(checkpointer=checkpointer)
        logger.info("interview graph compiled (checkpointer=%s)", kind)
    return _graph


async def close_graph() -> None:
    global _graph, _saver_cm
    _graph = None
    if _saver_cm is not None:
        try:
            await _saver_cm.__aexit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass
        _saver_cm = None


def checkpointer_kind() -> str:
    return _checkpointer_kind


def thread_config(row) -> dict:
    return {"configurable": {"thread_id": row.thread_id or f"session-{row.id}"}}


# ---------------- 会前链执行（后台任务） ----------------

async def run_preparation(session_id: int) -> None:
    """后台跑会前链；节点内逐段落库与 prep 进度上报。幂等保护：进程内去重。"""
    if session_id in _running_prep:
        return
    _running_prep.add(session_id)
    try:
        row = await session_service.get_session_row(session_id)
        if row is None or row.stage != "preparing":
            return
        graph = await get_graph()
        initial_state: InterviewState = {
            "session_id": str(row.id),
            "company": row.company,
            "position": row.position,
            "jd_text": row.jd_text,
            "resume_text": row.resume_text,
            "difficulty": row.difficulty,
            "stage": "preparing",
        }
        try:
            await graph.ainvoke(initial_state, thread_config(row))
        except Exception as exc:  # noqa: BLE001
            logger.error("pre-chain failed for session %s: %s", session_id, exc)
            steps = await cache.get_prep(session_id)
            for s in steps:
                if s["status"] in ("pending", "running"):
                    await cache.set_prep(session_id, s["key"], "error", str(exc)[:200])
    finally:
        _running_prep.discard(session_id)
