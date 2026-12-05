from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.user_guide import PLATFORM_BOT_USERNAME
from app.core.db import get_session
from app.domain.services.admin_stats_service import get_admin_dashboard_stats, probe_dgis_search
from app.domain.services.yandex_scraper.cities import BEAUTY_QUERY_PRESETS, CITY_CATALOG
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(tags=["admin-meta"])


@router.get("/cities")
async def admin_cities(_: AdminContext = Depends(require_platform_admin)) -> dict[str, object]:
    return {"cities": CITY_CATALOG, "query_presets": BEAUTY_QUERY_PRESETS}


@router.get("/config")
async def admin_config() -> dict[str, object]:
    return {"bot_username": PLATFORM_BOT_USERNAME}


@router.get("/stats")
async def admin_stats(
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    return await get_admin_dashboard_stats(session)


@router.get("/dgis-probe")
async def admin_dgis_probe(_: AdminContext = Depends(require_platform_admin)) -> dict[str, object]:
    return await probe_dgis_search()