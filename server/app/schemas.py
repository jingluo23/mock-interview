"""Pydantic 请求模型（响应统一由 session_service 手写 camelCase 序列化）。"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=64)


class CreateSessionRequest(BaseModel):
    """创建面试会话（设计书 5.2：公司/岗位非空；JD 与简历各 >= 200 字）。"""

    company: str = Field(min_length=1, max_length=128)
    position: str = Field(min_length=1, max_length=128)
    difficulty: Literal["easy", "normal", "hard"] = "normal"
    jdText: str
    resumeText: str

    @field_validator("company", "position")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("不能为空")
        return v.strip()

    @field_validator("jdText")
    @classmethod
    def jd_len(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 200:
            raise ValueError(f"JD 至少 200 字（当前 {len(v)} 字），过短会导致题库质量下降")
        return v

    @field_validator("resumeText")
    @classmethod
    def resume_len(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 200:
            raise ValueError(f"简历至少 200 字（当前 {len(v)} 字）")
        return v


class ChatRequest(BaseModel):
    """提交一次回答（SSE 端点）。"""

    text: str = Field(min_length=1, max_length=8000)
    forceEnd: bool = False


class FinishRequest(BaseModel):
    text: str = "（我选择提前结束本场面试，请生成复盘报告）"


class TTSRequest(BaseModel):
    """面试官话语 → 语音（自动朗读与气泡重播共用）。"""

    text: str = Field(min_length=1, max_length=2000)
    persona: Literal["hr", "tech", "director"] = "hr"
