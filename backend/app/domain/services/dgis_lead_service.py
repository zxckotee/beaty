"""CRUD and upsert for 2GIS scrape leads."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import Booking, DgisLead, StaffMember, Tenant


@dataclass
class LeadUpsertPayload:
    firm_id: str
    name: str
    phone: str | None
    address: str | None
    dgis_url: str
    city_slug: str
    rubrics: list[str]
    rating: float | None
    reviews_count: int | None
    has_own_website: bool
    website_url: str | None
    website_reason: str | None


async def upsert_lead(
    session: AsyncSession,
    payload: LeadUpsertPayload,
    *,
    job_id: uuid.UUID | None,
    only_without_site: bool = True,
) -> tuple[DgisLead | None, bool]:
    """Insert or update lead. Returns (lead, created). None if skipped (has site filter)."""
    if only_without_site and payload.has_own_website:
        return None, False

    existing = await session.scalar(select(DgisLead).where(DgisLead.firm_id == payload.firm_id))
    now = datetime.now(UTC)
    if existing is None:
        lead = DgisLead(
            firm_id=payload.firm_id,
            name=payload.name,
            phone=payload.phone,
            address=payload.address,
            dgis_url=payload.dgis_url,
            city_slug=payload.city_slug,
            rubrics=payload.rubrics,
            rating=payload.rating,
            reviews_count=payload.reviews_count,
            has_own_website=payload.has_own_website,
            website_url=payload.website_url,
            website_reason=payload.website_reason,
            last_job_id=job_id,
            parsed_at=now,
            updated_at=now,
        )
        session.add(lead)
        await session.flush()
        return lead, True

    existing.name = payload.name
    existing.phone = payload.phone or existing.phone
    existing.address = payload.address or existing.address
    existing.dgis_url = payload.dgis_url
    existing.city_slug = payload.city_slug
    if payload.rubrics:
        existing.rubrics = payload.rubrics
    if payload.rating is not None:
        existing.rating = payload.rating
    if payload.reviews_count is not None:
        existing.reviews_count = payload.reviews_count
    existing.has_own_website = payload.has_own_website
    existing.website_url = payload.website_url
    existing.website_reason = payload.website_reason
    existing.last_job_id = job_id
    existing.updated_at = now
    await session.flush()
    return existing, False


async def list_leads(
    session: AsyncSession,
    *,
    city_slug: str | None = None,
    pipeline_status: str | None = None,
    has_own_website: bool | None = None,
    has_phone: bool | None = None,
    job_id: uuid.UUID | None = None,
    q: str | None = None,
    offset: int = 0,
    limit: int = 50,
) -> tuple[list[DgisLead], int]:
    stmt = select(DgisLead)
    count_stmt = select(func.count()).select_from(DgisLead)

    if city_slug:
        stmt = stmt.where(DgisLead.city_slug == city_slug)
        count_stmt = count_stmt.where(DgisLead.city_slug == city_slug)
    if pipeline_status:
        stmt = stmt.where(DgisLead.pipeline_status == pipeline_status)
        count_stmt = count_stmt.where(DgisLead.pipeline_status == pipeline_status)
    if has_own_website is not None:
        stmt = stmt.where(DgisLead.has_own_website.is_(has_own_website))
        count_stmt = count_stmt.where(DgisLead.has_own_website.is_(has_own_website))
    if has_phone is True:
        stmt = stmt.where(DgisLead.phone.isnot(None), DgisLead.phone != "")
        count_stmt = count_stmt.where(DgisLead.phone.isnot(None), DgisLead.phone != "")
    elif has_phone is False:
        stmt = stmt.where(or_(DgisLead.phone.is_(None), DgisLead.phone == ""))
        count_stmt = count_stmt.where(or_(DgisLead.phone.is_(None), DgisLead.phone == ""))
    if job_id:
        stmt = stmt.where(DgisLead.last_job_id == job_id)
        count_stmt = count_stmt.where(DgisLead.last_job_id == job_id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        cond = or_(DgisLead.name.ilike(pattern), DgisLead.address.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int(await session.scalar(count_stmt) or 0)
    rows = (
        await session.scalars(
            stmt.order_by(DgisLead.updated_at.desc()).offset(offset).limit(min(limit, 200))
        )
    ).all()
    return list(rows), total


def lead_to_dict(lead: DgisLead) -> dict[str, Any]:
    return {
        "id": str(lead.id),
        "firm_id": lead.firm_id,
        "name": lead.name,
        "phone": lead.phone,
        "address": lead.address,
        "dgis_url": lead.dgis_url,
        "city_slug": lead.city_slug,
        "rubrics": lead.rubrics or [],
        "rating": lead.rating,
        "reviews_count": lead.reviews_count,
        "has_own_website": lead.has_own_website,
        "website_url": lead.website_url,
        "website_reason": lead.website_reason,
        "pipeline_status": lead.pipeline_status,
        "notes": lead.notes,
        "last_job_id": str(lead.last_job_id) if lead.last_job_id else None,
        "matched_tenant_id": str(lead.matched_tenant_id) if lead.matched_tenant_id else None,
        "parsed_at": lead.parsed_at.isoformat() if lead.parsed_at else None,
        "updated_at": lead.updated_at.isoformat() if lead.updated_at else None,
    }


async def list_tenants_admin(
    session: AsyncSession,
    *,
    offset: int = 0,
    limit: int = 50,
) -> tuple[list[dict[str, Any]], int]:
    total = int(await session.scalar(select(func.count()).select_from(Tenant)) or 0)
    tenants = (
        await session.scalars(
            select(Tenant).order_by(Tenant.created_at.desc()).offset(offset).limit(min(limit, 200))
        )
    ).all()
    items: list[dict[str, Any]] = []
    for t in tenants:
        items.append(
            {
                "public_id": t.public_id,
                "name": t.name,
                "subscription_status": t.subscription_status,
                "current_period_end": t.current_period_end.isoformat() if t.current_period_end else None,
                "bot_username": t.bot_username,
                "created_at": t.created_at.isoformat() if t.created_at else None,
                "cabinet_url": f"/t/{t.public_id}/#/dashboard",
            }
        )
    return items, total


async def tenant_detail_admin(session: AsyncSession, public_id: str) -> dict[str, Any] | None:
    tenant = await session.scalar(select(Tenant).where(Tenant.public_id == public_id))
    if tenant is None:
        return None
    staff_count = int(
        await session.scalar(
            select(func.count()).select_from(StaffMember).where(StaffMember.tenant_id == tenant.id)
        )
        or 0
    )
    booking_count = int(
        await session.scalar(
            select(func.count()).select_from(Booking).where(Booking.tenant_id == tenant.id)
        )
        or 0
    )
    return {
        "public_id": tenant.public_id,
        "name": tenant.name,
        "subscription_status": tenant.subscription_status,
        "current_period_start": tenant.current_period_start.isoformat()
        if tenant.current_period_start
        else None,
        "current_period_end": tenant.current_period_end.isoformat() if tenant.current_period_end else None,
        "bot_username": tenant.bot_username,
        "created_at": tenant.created_at.isoformat() if tenant.created_at else None,
        "staff_count": staff_count,
        "booking_count": booking_count,
        "cabinet_url": f"/t/{tenant.public_id}/#/dashboard",
    }