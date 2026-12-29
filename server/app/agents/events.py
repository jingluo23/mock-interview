"""SSE 事件通道：contextvars 持有当前请求的 asyncio.Queue。

- 面试主循环（chat/finish 端点）：端点在 create_task 前绑定 queue，
  节点内 emit() 推送事件，SSE generator 并发消费；
- 会前链（后台任务）：无绑定 queue，emit() 静默跳过。
"""
import asyncio
import contextvars
from typing import Any

_queue_var: contextvars.ContextVar[asyncio.Queue | None] = contextvars.ContextVar(
    "sse_queue", default=None
)


def bind_queue(queue: asyncio.Queue) -> contextvars.Token:
    return _queue_var.set(queue)


def unbind_queue(token: contextvars.Token) -> None:
    _queue_var.reset(token)


async def emit(event: str, data: Any) -> None:
    """节点内推送 SSE 事件（event/data 按设计书 8.3 协议）。"""
    queue = _queue_var.get()
    if queue is not None:
        await queue.put({"event": event, "data": data})


def queue_bound() -> bool:
    return _queue_var.get() is not None
