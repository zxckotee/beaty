from __future__ import annotations

from fastapi import APIRouter, Depends

from app.content.user_guide import PLATFORM_BOT_USERNAME
from app.domain.services.dgis_scraper.cities import BEAUTY_QUERY_PRESETS, CITY_CATALOG
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(tags=["admin-meta"])


@router.get("/cities")
async def admin_cities(_: AdminContext = Depends(require_platform_admin)) -> dict[str, object]:
    return {"cities": CITY_CATALOG, "query_presets": BEAUTY_QUERY_PRESETS}


@router.get("/config")
async def admin_config() -> dict[str, object]:
    return {"bot_username": PLATFORM_BOT_USERNAME}