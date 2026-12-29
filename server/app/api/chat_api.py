"""chat SSE 端点 + finish（设计书 8.2 / 8.3，文字对话）。

SSE 事件协议：token*N → round → director → evaluation → report_ready
→ done → error（顺序由节点执行序决定，前端按 event 分发而非依赖顺序）。

实现：asyncio.Queue + contextvars 绑定——图节点内 emit() 推事件，
SSE generator 并发消费；候选人消息先落库拿 message_id 再 invoke（checkpoint 续跑）。
"""
import asyncio
import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from ..agents import events, get_graph, thread_config
from ..models import User
from ..schemas import ChatRequest, FinishRequest
from ..services import session_service
from .auth_api import current_user
from . import err, ok

logger = logging.getLogger("app.api.chat")

router = APIRouter(prefix="/api/sessions", tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # 禁用代理缓冲（设计书 10-#1）
}


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _run_turn(row, queue: asyncio.Queue, payload: dict) -> None:
    """图执行任务：绑定 SSE 队列 → ainvoke → done 事件；异常转 error 事件。"""
    token = events.bind_queue(queue)
    try:
        graph = await get_graph()
        final_state = await graph.ainvoke(payload, thread_config(row))
        await queue.put(
            {
                "event": "done",
                "data": {"sessionId": str(row.id), "stage": final_state.get("stage", "interviewing")},
            }
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat turn failed: %s", exc)
        await queue.put({"event": "error", "data": {"message": f"本轮处理失败：{exc}"[:300]}})
        await queue.put({"event": "done", "data": {"sessionId": str(row.id), "stage": "error"}})
    finally:
        events.unbind_queue(token)
        await queue.put(None)


def _stream(row, payload: dict) -> StreamingResponse:
    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(_run_turn(row, queue, payload))

    async def gen():
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield _sse(item["event"], item["data"])
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass

    return StreamingResponse(gen(), media_type="text/event-stream", headers=SSE_HEADERS)


def _candidate_payload(row, text: str, msg_id: int, force_end: bool) -> dict:
    return {
        "stage": "interviewing",
        "force_end": force_end,
        "messages": [
            {
                "round": row.progress["roundIndex"] if row.progress else 0,
                "role": "candidate",
                "content": text,
                "msgId": str(msg_id),
            }
        ],
    }


@router.post("/{session_id}/chat")
async def chat(
    session_id: int,
    body: ChatRequest,
    user: User = Depends(current_user),
):
    """文字回答 → 面试官流式回复（SSE）。"""
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    if row.stage != "interviewing":
        return err(
            f"当前会话状态为 {row.stage}，仅面试进行中可提交回答", code=40901, status_code=409
        )

    msg_id = await session_service.add_message(
        session_id,
        row.progress["roundIndex"] if row.progress else 0,
        "candidate",
        body.text,
    )
    payload = _candidate_payload(row, body.text, msg_id, body.forceEnd)
    return _stream(row, payload)


@router.post("/{session_id}/finish")
async def finish(
    session_id: int,
    body: FinishRequest | None = None,
    user: User = Depends(current_user),
):
    """提前结束（JSON）：后台触发会后链，报告生成后前端轮询 GET /sessions/{id}。

    兼容两种状态：
    - interviewing：写入候选人确认消息并以 force_end 走完整 END 流程（含收尾话语）；
    - reviewing（报告未生成完的断线恢复）：直接续跑会后链。
    """
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)

    text = (body.text if body else None) or FinishRequest().text

    async def _run():
        try:
            if row.stage == "interviewing":
                msg_id = await session_service.add_message(
                    session_id, row.progress["roundIndex"] if row.progress else 0,
                    "candidate", text,
                )
                payload = _candidate_payload(row, text, msg_id, True)
            elif row.stage == "reviewing":
                payload = {"stage": "reviewing"}
            else:
                return
            graph = await get_graph()
            await graph.ainvoke(payload, thread_config(row))
        except Exception as exc:  # noqa: BLE001
            logger.exception("finish failed: %s", exc)

    asyncio.create_task(_run())
    return ok({"sessionId": str(row.id), "stage": "reviewing"}, message="复盘链已启动，请轮询会话状态")
