"""Переходы подписки после оплаты ЮKassa (см. docs/subscription-implementation.md)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import PlatformInvoice, Tenant
from app.domain.subscription_catalog import GRACE_PERIOD_DAYS, INTRO_PERIOD_DAYS
from app.domain.subscription_policy import (
    ACTIVE,
    GRACE,
    INTRO_ACTIVE,
    PENDING_PAYMENT,
    RESTRICTED,
)

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def subscription_public_payload(tenant: Tenant) -> dict[str, object]:
    return {
        "status": tenant.subscription_status,
        "current_period_start": tenant.current_period_start.isoformat() if tenant.current_period_start else None,
        "current_period_end": tenant.current_period_end.isoformat() if tenant.current_period_end else None,
        "grace_ends_at": tenant.grace_ends_at.isoformat() if tenant.grace_ends_at else None,
        "autopay_enabled": bool(tenant.autopay_enabled),
        "card_linked": bool(tenant.yookassa_payment_method_id),
        "card_last4": tenant.card_last4,
    }


async def find_invoice_by_yookassa_id(
    session: AsyncSession, payment_id: str
) -> PlatformInvoice | None:
    return await session.scalar(
        select(PlatformInvoice).where(PlatformInvoice.yookassa_payment_id == payment_id)
    )


async def record_payment_webhook(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    yookassa_payment_id: str,
    kind: str,
    amount_cents: int,
    payment_payload: dict[str, Any],
) -> PlatformInvoice | None:
    existing = await find_invoice_by_yookassa_id(session, yookassa_payment_id)
    if existing is not None:
        return existing

    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        logger.warning("yookassa payment for missing tenant %s", tenant_id)
        return None

    invoice = PlatformInvoice(
        tenant_id=tenant_id,
        amount_cents=amount_cents,
        payment_kind=kind,
        yookassa_payment_id=yookassa_payment_id,
        status="paid",
    )
    session.add(invoice)

    pm = payment_payload.get("payment_method") or {}
    if pm.get("saved") or pm.get("id"):
        tenant.yookassa_payment_method_id = str(pm.get("id") or tenant.yookassa_payment_method_id or "")
        card = pm.get("card") or {}
        last4 = card.get("last4")
        if last4:
            tenant.card_last4 = str(last4)[-4:]
        if kind == "intro_1rub":
            tenant.autopay_enabled = True

    now = _utc_now()
    if kind == "intro_1rub":
        tenant.subscription_status = INTRO_ACTIVE
        tenant.current_period_start = now
        tenant.current_period_end = now + timedelta(days=INTRO_PERIOD_DAYS)
        tenant.grace_ends_at = None
    elif kind == "monthly_329":
        tenant.subscription_status = ACTIVE
        tenant.current_period_start = now
        tenant.current_period_end = now + timedelta(days=30)
        tenant.grace_ends_at = None
    elif tenant.subscription_status == PENDING_PAYMENT:
        tenant.subscription_status = INTRO_ACTIVE
        tenant.current_period_start = now
        tenant.current_period_end = now + timedelta(days=INTRO_PERIOD_DAYS)

    await session.commit()
    return invoice


def detach_payment_method(tenant: Tenant) -> None:
    tenant.yookassa_payment_method_id = None
    tenant.card_last4 = None
    tenant.autopay_enabled = False


def enter_grace(tenant: Tenant) -> None:
    now = _utc_now()
    tenant.subscription_status = GRACE
    tenant.grace_ends_at = now + timedelta(days=GRACE_PERIOD_DAYS)


def enter_restricted(tenant: Tenant) -> None:
    tenant.subscription_status = RESTRICTED
    tenant.grace_ends_at = None