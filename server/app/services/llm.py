"""ChatDeepSeek 封装：流式 / JSON mode / 视觉识图（langchain-deepseek）。

模型 deepseek-v4-flash-vision-exp 为 OpenAI 兼容多模态模型：
- 文本任务：10 个 Agent 共用（纯文本能力与 V4-Flash 持平）；
- 图片识别：简历/JD 截图直接走 vision（user 消息 content blocks 内联 base64）。
"""
import json
import logging
import re
from typing import Any, AsyncIterator

from ..config import settings

logger = logging.getLogger("app.llm")

_llm = None


class LLMNotConfiguredError(RuntimeError):
    """API Key 未配置时抛出；调用方须降级处理，不阻断服务。"""


def get_llm():
    """惰性单例。"""
    global _llm
    if _llm is None:
        if not settings.llm_ready:
            raise LLMNotConfiguredError(
                "DEEPSEEK_API_KEY 未配置：请在 server/.env 填入后重启"
                "（https://platform.deepseek.com 申请）"
            )
        from langchain_deepseek import ChatDeepSeek

        _llm = ChatDeepSeek(
            model=settings.deepseek_model,
            api_key=settings.deepseek_api_key,
            api_base=settings.deepseek_base_url,
            timeout=120,
            max_retries=1,
            temperature=0.7,
        )
    return _llm


def _extract_json_block(text: str) -> str | None:
    """宽松解析：截取首个平衡的 {...} 或 [...] 块（设计书 10-#8）。"""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        if start < 0:
            continue
        depth = 0
        in_str = False
        escape = False
        for i, ch in enumerate(text[start:], start):
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if in_str:
                continue
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    return None


def parse_json_loose(text: str) -> Any | None:
    """json.loads 失败时用平衡块抽取重试。"""
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        block = _extract_json_block(text)
        if block:
            try:
                return json.loads(block)
            except Exception:  # noqa: BLE001
                return None
        return None


async def stream_text(
    system_prompt: str,
    history: list[dict],
    user_content: str,
    temperature: float = 0.7,
) -> AsyncIterator[str]:
    """流式生成纯文本（面试官话语），逐 chunk 产出 str。"""
    from langchain_core.messages import HumanMessage, SystemMessage

    llm = get_llm().bind(temperature=temperature)
    msgs: list = [SystemMessage(content=system_prompt)]
    for m in history:
        role, content = m.get("role"), m.get("content", "")
        if role == "user":
            msgs.append(HumanMessage(content=content))
        elif role == "assistant":
            from langchain_core.messages import AIMessage

            msgs.append(AIMessage(content=content))
    msgs.append(HumanMessage(content=user_content))

    async for chunk in llm.astream(msgs):
        piece = getattr(chunk, "content", "")
        if isinstance(piece, str) and piece:
            yield piece
        elif isinstance(piece, list):  # 多模态 content blocks 防御
            for blk in piece:
                if isinstance(blk, dict) and isinstance(blk.get("text"), str):
                    yield blk["text"]


async def complete_json(
    system_prompt: str,
    user_content: str,
    temperature: float = 0.2,
) -> dict | list:
    """JSON mode 结构化输出 + 宽松解析 + 单次重试。

    Raises:
        LLMNotConfiguredError: key 未配置。
        ValueError: 重试后仍无法解析。
    """
    from langchain_core.messages import HumanMessage, SystemMessage

    llm = get_llm().bind(
        temperature=temperature,
        response_format={"type": "json_object"},
    )
    msgs = [SystemMessage(content=system_prompt), HumanMessage(content=user_content)]

    last_err = ""
    for attempt in range(2):
        try:
            resp = await llm.ainvoke(msgs)
            text = resp.content if isinstance(resp.content, str) else "".join(
                blk.get("text", "") for blk in resp.content if isinstance(blk, dict)
            )
            data = parse_json_loose(text)
            if data is not None:
                return data
            last_err = f"unparseable json output: {text[:200]}"
        except LLMNotConfiguredError:
            raise
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
        logger.warning("complete_json attempt %s failed: %s", attempt + 1, last_err)
    raise ValueError(f"LLM JSON 输出解析失败：{last_err}")


async def recognize_image(
    image_base64: str,
    mime_type: str,
    purpose: str = "resume",
) -> str:
    """图片简历/JD 识别：直接走大模型 vision 能力（非传统 OCR）。

    OpenAI 兼容多模态格式：图片仅可置于 user 消息 content blocks。
    """
    from langchain_core.messages import HumanMessage

    llm = get_llm()
    purpose_label = "个人简历" if purpose == "resume" else "职位描述（JD）"
    prompt = (
        f"请识别图片中的{purpose_label}内容，原样提取为纯文本：\n"
        "1. 按原文的阅读顺序逐段输出，保留段落与条目结构（用换行组织）；\n"
        "2. 只输出识别到的文本本身，不要添加任何解释、注释或 Markdown 代码块；\n"
        "3. 如有表格，按「字段：值」逐行输出；识别不清的字段跳过。"
    )
    message = HumanMessage(
        content=[
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{image_base64}"},
            },
        ]
    )
    resp = await llm.ainvoke([message])
    text = resp.content if isinstance(resp.content, str) else "".join(
        blk.get("text", "") for blk in resp.content if isinstance(blk, dict)
    )
    return text.strip()
