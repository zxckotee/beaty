"""Периодические задачи подписки (уведомления T-7/T-3/T-1 — docs/subscription-implementation.md)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.db import SessionLocal
from app.domain.models import Tenant
from app.domain.services.subscription_lifecycle import enter_grace, enter_restricted
from app.domain.subscription_policy import ACTIVE, GRACE, INTRO_ACTIVE

logger = logging.getLogger(__name__)


async def run_subscription_daily_pass() -> int:
    """Простейший переход по периоду: grace → restricted по дате."""
    now = datetime.now(UTC)
    touched = 0
    async with SessionLocal() as session:
        tenants = (
            await session.scalars(
                select(Tenant).where(
                    Tenant.subscription_status.in_([INTRO_ACTIVE, ACTIVE, GRACE]),
                    Tenant.current_period_end.is_not(None),
                    Tenant.current_period_end < now,
                )
            )
        ).all()
        for tenant in tenants:
            if tenant.subscription_status == GRACE:
                if tenant.grace_ends_at and tenant.grace_ends_at <= now:
                    enter_restricted(tenant)
                    touched += 1
                continue
            if tenant.autopay_enabled and tenant.yookassa_payment_method_id:
                logger.info("subscription autopay due tenant=%s (handler pending)", tenant.public_id)
                continue
            enter_grace(tenant)
            touched += 1
        await session.commit()
    return touched