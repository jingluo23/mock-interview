"""API 路由层：统一响应 {code, message, data}（SSE 除外）。"""
from fastapi.responses import JSONResponse


def ok(data=None, message: str = "ok", status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": 0, "message": message, "data": data},
    )


def err(message: str, code: int = 1, status_code: int = 400) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "data": None},
    )
