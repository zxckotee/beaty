from __future__ import annotations

import csv
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.domain.models import DgisLead
from app.domain.services.dgis_lead_service import lead_to_dict, list_leads
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(prefix="/leads", tags=["admin-leads"])

PIPELINE_STATUSES = frozenset({"new", "review", "contacted", "rejected", "converted"})


class PatchLeadBody(BaseModel):
    pipeline_status: str | None = None
    notes: str | None = Field(default=None, max_length=8000)


@router.get("")
async def get_leads(
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
    city_slug: str | None = None,
    pipeline_status: str | None = Query(default=None, alias="status"),
    has_own_website: bool | None = Query(default=None),
    only_icp: bool = Query(
        default=False,
        description="If true, only leads without own website (ICP). Default: all rows in dgis_lead.",
    ),
    has_phone: bool | None = None,
    job_id: uuid.UUID | None = None,
    q: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    site_filter = has_own_website
    if only_icp:
        site_filter = False
    rows, total = await list_leads(
        session,
        city_slug=city_slug,
        pipeline_status=pipeline_status,
        has_own_website=site_filter,
        has_phone=has_phone,
        job_id=job_id,
        q=q,
        offset=offset,
        limit=limit,
    )
    return {"items": [lead_to_dict(r) for r in rows], "total": total, "offset": offset, "limit": limit}


@router.patch("/{lead_id}")
async def patch_lead(
    lead_id: uuid.UUID,
    body: PatchLeadBody,
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    lead = await session.get(DgisLead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="not found")
    if body.pipeline_status is not None:
        if body.pipeline_status not in PIPELINE_STATUSES:
            raise HTTPException(status_code=400, detail="invalid status")
        lead.pipeline_status = body.pipeline_status
    if body.notes is not None:
        lead.notes = body.notes
    await session.commit()
    await session.refresh(lead)
    return lead_to_dict(lead)


@router.get("/export.csv")
async def export_leads_csv(
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
    city_slug: str | None = None,
    pipeline_status: str | None = Query(default=None, alias="status"),
    has_own_website: bool | None = Query(default=None),
    only_icp: bool = Query(default=False),
    has_phone: bool | None = None,
    job_id: uuid.UUID | None = None,
    q: str | None = None,
) -> Response:
    site_filter = False if only_icp else has_own_website
    rows, _ = await list_leads(
        session,
        city_slug=city_slug,
        pipeline_status=pipeline_status,
        has_own_website=site_filter,
        has_phone=has_phone,
        job_id=job_id,
        q=q,
        offset=0,
        limit=5000,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["name", "phone", "address", "dgis_url", "city_slug", "status", "website_reason", "notes"]
    )
    for lead in rows:
        writer.writerow(
            [
                lead.name,
                lead.phone or "",
                lead.address or "",
                lead.dgis_url,
                lead.city_slug,
                lead.pipeline_status,
                lead.website_reason or "",
                lead.notes or "",
            ]
        )
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dgis_leads.csv"'},
    )