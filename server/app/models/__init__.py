"""SQLAlchemy ORM：7 张业务表（对齐设计书 7.2 DDL）。"""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base


def _json_column(nullable: bool = True) -> Mapped[dict | list | None]:
    return mapped_column(JSON, nullable=nullable)


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    nickname: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class InterviewSession(Base):
    __tablename__ = "interview_session"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(128), nullable=False)
    position: Mapped[str] = mapped_column(String(128), nullable=False)
    jd_text: Mapped[str] = mapped_column(Text, nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(16), default="normal")
    stage: Mapped[str] = mapped_column(String(24), default="preparing", index=True)
    current_round: Mapped[int] = mapped_column(SmallInteger, default=0)
    resume_insight: Mapped[dict | None] = _json_column()
    jd_profile: Mapped[dict | None] = _json_column()
    question_bank: Mapped[dict | None] = _json_column()
    progress: Mapped[dict | None] = _json_column()
    thread_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ChatMessage(Base):
    __tablename__ = "chat_message"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, nullable=False, index=True
    )
    round: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    agent: Mapped[str | None] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class QuestionBankItem(Base):
    __tablename__ = "question_bank"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    round: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str | None] = mapped_column(String(32))
    question: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str | None] = mapped_column(String(255))
    probe_plan: Mapped[list | None] = _json_column()
    status: Mapped[str] = mapped_column(String(16), default="pending")


class AnswerEvaluation(Base):
    __tablename__ = "answer_evaluation"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    round: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    question_id: Mapped[int | None] = mapped_column(BigInteger)
    answer_msg_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    scores: Mapped[dict] = _json_column(nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CompanyIntel(Base):
    __tablename__ = "company_intel"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company: Mapped[str] = mapped_column(String(128), nullable=False)
    intel_card: Mapped[dict] = _json_column(nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class InterviewReport(Base):
    __tablename__ = "interview_report"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    overall_score: Mapped[float | None] = mapped_column(Numeric(4, 1))
    conclusion: Mapped[str | None] = mapped_column(String(32))
    round_scores: Mapped[dict | list | None] = _json_column()
    radar: Mapped[dict | None] = _json_column()
    content_md: Mapped[str | None] = mapped_column(Text().with_variant(Text, "mysql"))
    payload: Mapped[dict | None] = _json_column()
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
