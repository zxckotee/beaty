from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.domain.models import DgisScrapeJob
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(prefix="/scrape-jobs", tags=["admin-jobs"])


class CreateJobBody(BaseModel):
    city_slugs: list[str] = Field(min_length=1)
    queries: list[str] = Field(min_length=1)
    max_pages_per_query: int = Field(default=3, ge=1, le=10)
    delay_ms: int = Field(default=1200, ge=300, le=10000)


def _job_dict(job: DgisScrapeJob) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "status": job.status,
        "city_slugs": job.city_slugs or [],
        "queries": job.queries or [],
        "max_pages_per_query": job.max_pages_per_query,
        "delay_ms": job.delay_ms,
        "firms_seen": job.firms_seen,
        "leads_saved": job.leads_saved,
        "skipped_has_site": job.skipped_has_site,
        "errors": job.errors,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


@router.post("")
async def create_scrape_job(
    body: CreateJobBody,
    ctx: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    cities = [c.strip() for c in body.city_slugs if c.strip()]
    queries = [q.strip() for q in body.queries if q.strip()]
    if not cities or not queries:
        raise HTTPException(status_code=400, detail="cities and queries required")
    job = DgisScrapeJob(
        created_by_user_id=ctx.user_id,
        city_slugs=cities,
        queries=queries,
        max_pages_per_query=body.max_pages_per_query,
        delay_ms=body.delay_ms,
        status="queued",
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return _job_dict(job)


@router.get("")
async def list_scrape_jobs(
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    jobs = (
        await session.scalars(select(DgisScrapeJob).order_by(DgisScrapeJob.created_at.desc()).limit(100))
    ).all()
    return {"items": [_job_dict(j) for j in jobs]}


@router.get("/{job_id}")
async def get_scrape_job(
    job_id: uuid.UUID,
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    job = await session.get(DgisScrapeJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="not found")
    return _job_dict(job)


@router.post("/{job_id}/cancel")
async def cancel_scrape_job(
    job_id: uuid.UUID,
    _: AdminContext = Depends(require_platform_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    job = await session.get(DgisScrapeJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="not found")
    if job.status in ("completed", "failed", "cancelled"):
        return _job_dict(job)
    job.status = "cancelled"
    job.finished_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(job)
    return _job_dict(job)