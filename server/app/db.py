"""数据库引擎与会话工厂（SQLAlchemy 2.0 async + aiomysql）。"""
import logging
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings

logger = logging.getLogger("app.db")

engine = create_async_engine(
    settings.db_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=8,
    max_overflow=8,
    pool_recycle=3600,
    # aiomysql 不支持 collation 参数，用 init_command 对齐连接与业务表的
    # utf8mb4_unicode_ci，避免字符串比较报 Illegal mix of collations
    connect_args={
        "init_command": "SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci",
    },
)

SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """全局 ORM 基类。"""


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：每请求一个会话。"""
    async with SessionLocal() as session:
        yield session
