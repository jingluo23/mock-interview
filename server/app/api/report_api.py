"""复盘报告 + 公司情报查询（设计书 8.2）。"""
from fastapi import APIRouter, Depends, Query

from ..models import User
from ..services import search, session_service
from .auth_api import current_user
from . import err, ok

router = APIRouter(prefix="/api", tags=["report"])


@router.get("/sessions/{session_id}/report")
async def get_report(session_id: int, user: User = Depends(current_user)):
    row = await session_service.get_session_row(session_id)
    if row is None:
        return err("会话不存在", code=40401, status_code=404)
    if row.user_id != user.id:
        return err("无权访问该会话", code=40301, status_code=403)
    report = await session_service.get_report(session_id)
    if report is None:
        return err("复盘报告尚未生成", code=40402, status_code=404)
    return ok(report)


@router.get("/intel")
async def get_intel(
    company: str = Query(..., min_length=1, max_length=128),
    user: User = Depends(current_user),
):
    """公司情报卡：两级缓存（Redis 24h → MySQL 24h）→ 联网检索。"""
    card, from_cache = await search.fetch_company_intel(company)
    return ok(
        {
            "card": card,
            "fromCache": from_cache,
            "provider": _provider_label(),
        }
    )


def _provider_label() -> str:
    from ..config import settings

    if settings.search_provider == "tavily" and settings.tavily_api_key:
        return "tavily"
    if settings.search_provider == "searxng" and settings.searxng_base_url:
        return "searxng"
    if settings.search_provider == "bing":
        return "bing"
    if settings.search_provider == "none":
        return "none"
    return "360搜索"
