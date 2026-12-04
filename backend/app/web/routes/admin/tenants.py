from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.domain.services.dgis_lead_service import list_tenants_admin, tenant_detail_admin
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(prefix="/tenants", tags=["admin-tenants"])


@router.get("")
async def get_tenants(
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    items, total = await list_tenants_admin(session, offset=offset, limit=limit)
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@router.get("/{public_id}")
async def get_tenant(
    public_id: str,
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    detail = await tenant_detail_admin(session, public_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="not found")
    return detail