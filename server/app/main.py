"""FastAPI 入口：CORS、lifespan（Redis）、统一异常处理。"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .agents import checkpointer_kind
from .api import auth_api, chat_api, ocr_api, report_api, session_api, voice_api
from .config import settings
from .db import engine
from .services import cache
from .services.llm import LLMNotConfiguredError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- 启动 ----
    await cache.init_cache()       # Redis（失败降级，不阻断）
    if not settings.llm_ready:
        logger.warning(
            "DEEPSEEK_API_KEY 未配置：会前链 / 面试生成 / 评估 / 报告等 LLM 功能不可用"
            "（服务仍可启动，非 LLM 接口正常）"
        )
    if not settings.voice_ready:
        logger.warning(
            "DASHSCOPE_API_KEY 未配置：语音输入 / 面试官朗读不可用（文字面试不受影响）"
        )
    logger.info("startup done (port=%s, search=%s)", settings.port, settings.search_provider)
    yield
    # ---- 关闭 ----
    from .agents import close_graph

    await close_graph()
    await cache.close_cache()
    await engine.dispose()


app = FastAPI(title="AI 模拟面试后端", version="1.0.0", lifespan=lifespan)

# CORS 默认放行所有来源；浏览器规范禁止 Access-Control-Allow-Origin: * 与
# credentials 共用，故通配时改用正则匹配并回显具体 Origin，任意域名/IP 均可跨域
if settings.cors_origins.strip() == "*":
    cors_kwargs = {"allow_origin_regex": ".*"}
else:
    cors_kwargs = {
        "allow_origins": [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    }
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    **cors_kwargs,
)

app.include_router(auth_api.router)
app.include_router(session_api.router)
app.include_router(chat_api.router)
app.include_router(report_api.router)
app.include_router(ocr_api.router)
app.include_router(voice_api.router)


@app.get("/api/health")
async def health():
    """依赖状态总览：MySQL / Redis / LLM key / 搜索 provider / checkpoint。"""
    db_ok = True
    try:
        from sqlalchemy import text

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        db_ok = False
        logger.error("health db check failed: %s", exc)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "mysql": "up" if db_ok else "down",
            "redis": "up" if cache.cache_healthy() else "degraded",
            "llm": "ready" if settings.llm_ready else "missing-key",
            "llmModel": settings.deepseek_model,
            "voice": "ready" if settings.voice_ready else "missing-key",
            "ttsModel": settings.voice_tts_model,
            "search": settings.search_provider,
            "checkpointer": checkpointer_kind(),
        },
    }


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
    msg = first.get("msg", "参数校验失败")
    return JSONResponse(
        status_code=422,
        content={"code": 42201, "message": f"{loc}: {msg}" if loc else msg, "data": None},
    )


@app.exception_handler(LLMNotConfiguredError)
async def llm_not_configured_handler(request: Request, exc: LLMNotConfiguredError):
    return JSONResponse(
        status_code=503,
        content={"code": 50002, "message": str(exc), "data": None},
    )


@app.exception_handler(Exception)
async def global_handler(request: Request, exc: Exception):
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"code": 50000, "message": f"服务内部错误：{exc}"[:300], "data": None},
    )
