"""会话业务：CRUD、消息/评估/题库/报告落库、级联删除、camelCase 序列化。

序列化契约（camelCase，对齐前端 store/组件消费结构）：
session detail: {id, company, position, jdText, resumeText, difficulty, stage,
currentRound, createdAt, updatedAt, prepSteps, resumeInsight, jdProfile,
companyIntel, messages, evaluations, roundStats, progress, report}
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, func, select

from ..db import SessionLocal
from ..models import (
    AnswerEvaluation,
    ChatMessage,
    CompanyIntel,
    InterviewReport,
    InterviewSession,
    QuestionBankItem,
    User,
)
from . import cache

logger = logging.getLogger("app.session_service")

ROUND_TYPES = ["hr", "tech", "director"]
ROUND_LABELS = ["HR 初面", "技术面", "总监终面"]
MAX_PROBE = {"easy": 1, "normal": 2, "hard": 3}


def _iso(dt: datetime | None) -> str:
    if dt is None:
        return datetime.now(timezone.utc).isoformat()
    return dt.replace(tzinfo=timezone.utc).isoformat() if dt.tzinfo is None else dt.isoformat()


def _msg_dict(m: ChatMessage) -> dict:
    return {
        "id": str(m.id),
        "round": m.round,
        "role": m.role,
        "agent": m.agent,
        "content": m.content,
        "createdAt": _iso(m.created_at),
    }


def _eval_dict(e: AnswerEvaluation) -> dict:
    return {
        "id": str(e.id),
        "round": e.round,
        "answerMsgId": str(e.answer_msg_id),
        "scores": e.scores or {},
        "comment": e.comment or "",
        "evidence": e.evidence or "",
        "createdAt": _iso(e.created_at),
    }


def _report_dict(r: InterviewReport) -> dict:
    payload = dict(r.payload or {})
    payload.update(
        {
            "id": str(r.id),
            "sessionId": str(r.session_id),
            "overallScore": float(r.overall_score) if r.overall_score is not None else 0,
            "conclusion": r.conclusion or "待定",
            "roundScores": r.round_scores or [],
            "radar": r.radar or {},
            "contentMd": r.content_md or "",
            "createdAt": _iso(r.created_at),
        }
    )
    return payload


def default_progress(difficulty: str) -> dict:
    return {
        "roundIndex": 0,
        "questionSeq": 0,
        "probeDepth": 0,
        "maxProbe": MAX_PROBE.get(difficulty, 2),
        "asked": [],
    }


def round_stats(evaluations: list[dict]) -> list[dict]:
    """按轮聚合均分（对齐前端 roundStats：{round,label,avg,count}）。"""
    stats = []
    for r, label in enumerate(ROUND_LABELS):
        evals = [e for e in evaluations if e.get("round") == r]
        if not evals:
            continue
        avg = sum(
            sum(e["scores"].get(k, 6) for k in ("depth", "expression", "match", "potential")) / 4
            for e in evals
        ) / len(evals)
        stats.append(
            {
                "round": r,
                "label": label,
                "avg": round(avg, 1),
                "count": len(evals),
            }
        )
    return stats


# ---------------- 用户 ----------------

async def get_or_create_demo_user() -> User:
    async with SessionLocal() as session:
        result = await session.execute(select(User).where(User.username == "demo"))
        user = result.scalar_one_or_none()
        if user is not None:
            return user
        from .auth_util import hash_password

        user = User(username="demo", password_hash=hash_password("demo123456"), nickname="求职者")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def get_user_by_name(username: str) -> User | None:
    async with SessionLocal() as session:
        result = await session.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()


async def get_user(user_id: int) -> User | None:
    async with SessionLocal() as session:
        return await session.get(User, user_id)


# ---------------- 会话 ----------------

async def create_session(user_id: int, materials: dict) -> InterviewSession:
    async with SessionLocal() as session:
        row = InterviewSession(
            user_id=user_id,
            company=materials["company"],
            position=materials["position"],
            jd_text=materials["jdText"],
            resume_text=materials["resumeText"],
            difficulty=materials.get("difficulty", "normal"),
            stage="preparing",
            progress=default_progress(materials.get("difficulty", "normal")),
            thread_id=None,  # 创建后补写 session-{id}
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        row.thread_id = f"session-{row.id}"
        await session.commit()
        await session.refresh(row)
        return row


async def get_session_row(session_id: int) -> InterviewSession | None:
    async with SessionLocal() as session:
        return await session.get(InterviewSession, session_id)


async def patch_session(session_id: int, **fields) -> None:
    async with SessionLocal() as session:
        row = await session.get(InterviewSession, session_id)
        if row is None:
            return
        for k, v in fields.items():
            setattr(row, k, v)
        await session.commit()


async def list_sessions(user_id: int, company: str | None = None) -> list[dict]:
    """历史列表：概要 + report（供 UserStatsModal/HistoryView 消费）。"""
    async with SessionLocal() as session:
        stmt = (
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(InterviewSession.created_at.desc())
        )
        if company:
            stmt = stmt.where(InterviewSession.company.like(f"%{company}%"))
        rows = (await session.execute(stmt)).scalars().all()
        if not rows:
            return []
        ids = [r.id for r in rows]

        msg_counts = dict(
            (
                await session.execute(
                    select(ChatMessage.session_id, func.count())
                    .where(ChatMessage.session_id.in_(ids))
                    .group_by(ChatMessage.session_id)
                )
            ).all()
        )
        eval_counts = dict(
            (
                await session.execute(
                    select(AnswerEvaluation.session_id, func.count())
                    .where(AnswerEvaluation.session_id.in_(ids))
                    .group_by(AnswerEvaluation.session_id)
                )
            ).all()
        )
        reports = {
            r.session_id: r
            for r in (
                await session.execute(select(InterviewReport).where(InterviewReport.session_id.in_(ids)))
            ).scalars()
        }

        result = []
        for r in rows:
            report = reports.get(r.id)
            result.append(
                {
                    "id": str(r.id),
                    "company": r.company,
                    "position": r.position,
                    "difficulty": r.difficulty,
                    "stage": r.stage,
                    "currentRound": r.current_round,
                    "createdAt": _iso(r.created_at),
                    "updatedAt": _iso(r.updated_at),
                    "messageCount": msg_counts.get(r.id, 0),
                    "evaluationCount": eval_counts.get(r.id, 0),
                    "report": _report_dict(report) if report else None,
                }
            )
        return result


async def get_session_detail(session_id: int) -> dict | None:
    """会话详情：前端 RoomView/ReportView 所需全量字段。"""
    row = await get_session_row(session_id)
    if row is None:
        return None

    async with SessionLocal() as session:
        messages = (
            (
                await session.execute(
                    select(ChatMessage)
                    .where(ChatMessage.session_id == session_id)
                    .order_by(ChatMessage.id.asc())
                )
            )
            .scalars()
            .all()
        )
        evaluations = (
            (
                await session.execute(
                    select(AnswerEvaluation)
                    .where(AnswerEvaluation.session_id == session_id)
                    .order_by(AnswerEvaluation.id.asc())
                )
            )
            .scalars()
            .all()
        )
        report_row = (
            await session.execute(
                select(InterviewReport).where(InterviewReport.session_id == session_id)
            )
        ).scalar_one_or_none()
        # A3 情报卡存于 company_intel 缓存表（按公司名复用），取该公司最新一张
        intel_row = (
            await session.execute(
                select(CompanyIntel)
                .where(CompanyIntel.company == row.company)
                .order_by(CompanyIntel.fetched_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    msgs = [_msg_dict(m) for m in messages]
    evals = [_eval_dict(e) for e in evaluations]
    progress = row.progress or default_progress(row.difficulty)

    return {
        "id": str(row.id),
        "userId": str(row.user_id),
        "company": row.company,
        "position": row.position,
        "jdText": row.jd_text,
        "resumeText": row.resume_text,
        "difficulty": row.difficulty,
        "stage": row.stage,
        "currentRound": row.current_round,
        "threadId": row.thread_id,
        "createdAt": _iso(row.created_at),
        "updatedAt": _iso(row.updated_at),
        "prepSteps": await cache.get_prep(session_id),
        "resumeInsight": row.resume_insight,
        "jdProfile": row.jd_profile,
        "questionBank": row.question_bank,
        "companyIntel": intel_row.intel_card if intel_row else None,
        "messages": msgs,
        "evaluations": evals,
        "roundStats": round_stats(evals),
        "progress": progress,
        "report": _report_dict(report_row) if report_row else None,
    }


async def delete_session(session_id: int) -> bool:
    """级联删除消息/题库/评估/报告。"""
    row = await get_session_row(session_id)
    if row is None:
        return False
    async with SessionLocal() as session:
        await session.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
        await session.execute(delete(QuestionBankItem).where(QuestionBankItem.session_id == session_id))
        await session.execute(delete(AnswerEvaluation).where(AnswerEvaluation.session_id == session_id))
        await session.execute(delete(InterviewReport).where(InterviewReport.session_id == session_id))
        await session.execute(delete(InterviewSession).where(InterviewSession.id == session_id))
        await session.commit()
    return True


# ---------------- 消息 ----------------

async def add_message(
    session_id: int,
    round_index: int,
    role: str,
    content: str,
    agent: str | None = None,
) -> int:
    async with SessionLocal() as session:
        row = ChatMessage(
            session_id=session_id,
            round=round_index,
            role=role,
            agent=agent,
            content=content,
        )
        session.add(row)
        await session.commit()
        return row.id


async def list_messages(session_id: int) -> list[dict]:
    async with SessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(ChatMessage)
                    .where(ChatMessage.session_id == session_id)
                    .order_by(ChatMessage.id.asc())
                )
            )
            .scalars()
            .all()
        )
    return [_msg_dict(m) for m in rows]


# ---------------- 评估 ----------------

async def add_evaluation(
    session_id: int,
    round_index: int,
    answer_msg_id: int,
    scores: dict,
    comment: str,
    evidence: str,
    question_id: int | None = None,
) -> int:
    async with SessionLocal() as session:
        row = AnswerEvaluation(
            session_id=session_id,
            round=round_index,
            answer_msg_id=answer_msg_id,
            scores=scores,
            comment=comment,
            evidence=evidence,
            question_id=question_id,
        )
        session.add(row)
        await session.commit()
        return row.id


# ---------------- 题库 ----------------

async def save_question_bank(session_id: int, bank: dict) -> None:
    """A4 产物明细落库（probePlan 为 camelCase JSON）。"""
    async with SessionLocal() as session:
        await session.execute(
            delete(QuestionBankItem).where(QuestionBankItem.session_id == session_id)
        )
        for round_index, round_type in enumerate(ROUND_TYPES):
            for seq, q in enumerate((bank.get(round_type) or {}).get("questions", [])):
                session.add(
                    QuestionBankItem(
                        session_id=session_id,
                        round=round_index,
                        seq=seq,
                        category=q.get("category"),
                        question=q.get("question", ""),
                        intent=q.get("intent"),
                        probe_plan=q.get("probePlan") or q.get("probe_plan") or [],
                        status="pending",
                    )
                )
        await session.commit()


async def mark_question_status(session_id: int, round_index: int, seq: int, status: str) -> None:
    async with SessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(QuestionBankItem).where(
                        QuestionBankItem.session_id == session_id,
                        QuestionBankItem.round == round_index,
                        QuestionBankItem.seq == seq,
                    )
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            row.status = status
        await session.commit()


# ---------------- 报告 ----------------

async def save_report(session_id: int, report: dict) -> int:
    async with SessionLocal() as session:
        await session.execute(
            delete(InterviewReport).where(InterviewReport.session_id == session_id)
        )
        row = InterviewReport(
            session_id=session_id,
            overall_score=report.get("overallScore"),
            conclusion=report.get("conclusion"),
            round_scores=report.get("roundScores"),
            radar=report.get("radar"),
            content_md=report.get("contentMd", ""),
            payload=report,
        )
        session.add(row)
        await session.commit()
        return row.id


async def get_report(session_id: int) -> dict | None:
    async with SessionLocal() as session:
        row = (
            await session.execute(
                select(InterviewReport).where(InterviewReport.session_id == session_id)
            )
        ).scalar_one_or_none()
    return _report_dict(row) if row else None
