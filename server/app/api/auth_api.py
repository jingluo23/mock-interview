"""认证：登录/注册一步 + 当前用户。演示模式免强制登录（默认 demo 用户）。"""
from fastapi import APIRouter, Depends, Header, Request

from ..models import User
from ..schemas import LoginRequest
from ..services import auth_util, session_service
from . import err, ok

router = APIRouter(prefix="/api/auth", tags=["auth"])


async def current_user(
    request: Request, authorization: str | None = Header(default=None)
) -> User:
    """Bearer token 可选：合法则对应用户，否则回退 demo 用户（演示模式）。"""
    if authorization and authorization.startswith("Bearer "):
        payload = auth_util.decode_token(authorization[7:])
        if payload and payload.get("sub"):
            user = await session_service.get_user(int(payload["sub"]))
            if user is not None:
                return user
    request.state.demo_mode = True
    return await session_service.get_or_create_demo_user()


@router.post("/login")
async def login(body: LoginRequest):
    user = await session_service.get_user_by_name(body.username)
    if user is None:
        # 登录/注册一步（v1 简单用户体系）
        from ..db import SessionLocal

        user = User(
            username=body.username,
            password_hash=auth_util.hash_password(body.password),
            nickname=body.username,
        )
        async with SessionLocal() as session:
            session.add(user)
            await session.commit()
            await session.refresh(user)
    elif not auth_util.verify_password(body.password, user.password_hash):
        return err("用户名或密码错误", code=40101, status_code=401)

    return ok(
        {
            "token": auth_util.create_token(user.id, user.username),
            "user": {"id": str(user.id), "username": user.username, "nickname": user.nickname},
        }
    )


@router.get("/me")
async def me(user: User = Depends(current_user)):
    return ok({"id": str(user.id), "username": user.username, "nickname": user.nickname})
