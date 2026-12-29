"""会话 CRUD + 会前链触发 + 消息回放（设计书 8.2）。"""
from fastapi import APIRouter, BackgroundTasks, Depends

from ..agents import run_preparation
from ..models import User
from ..schemas import CreateSessionRequest
from ..services import session_service
from .auth_api import current_user
from . import err, ok

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("")
async def create_session(
    body: CreateSessionRequest,
    background: BackgroundTasks,
    user: User = Depends(current_user),
):
    """创建面试会话：材料入库（stage=preparing）→ 202 + session_id，后台执行会前链。"""
    row = await session_service.create_session(user.id, body.model_dump())
    background.add_task(run_preparation, row.id)
    return ok({"id": str(row.id), "stage": row.stage}, status_code=202)


@router.post("/{session_id}/prepare")
async def prepare(session_id: int, background: BackgroundTasks, user: User = Depends(current_user)):
    """幂等重启会前链（服务重启后 preparing 会话的续跑入口）。"""
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    if row.stage != "preparing":
        return ok({"id": str(row.id), "stage": row.stage}, message="会话已离开准备阶段")
    background.add_task(run_preparation, row.id)
    return ok({"id": str(row.id), "stage": row.stage}, message="会前准备链已启动")


@router.get("")
async def list_sessions(company: str | None = None, user: User = Depends(current_user)):
    data = await session_service.list_sessions(user.id, company=company)
    return ok(data)


@router.get("/{session_id}")
async def get_session(session_id: int, user: User = Depends(current_user)):
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    detail = await session_service.get_session_detail(session_id)
    return ok(detail)


@router.delete("/{session_id}")
async def delete_session(session_id: int, user: User = Depends(current_user)):
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    await session_service.delete_session(session_id)
    return ok(message="已删除")


@router.get("/{session_id}/messages")
async def get_messages(session_id: int, user: User = Depends(current_user)):
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    return ok(await session_service.list_messages(session_id))
