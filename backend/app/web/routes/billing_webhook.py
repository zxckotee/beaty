"""ЮKassa webhooks."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.domain.services.subscription_lifecycle import record_payment_webhook
from app.domain.subscription_catalog import INTRO_PRICE_CENTS, MONTHLY_PRICE_CENTS

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/billing/yookassa", tags=["billing"])

_KIND_AMOUNT = {
    "intro_1rub": INTRO_PRICE_CENTS,
    "monthly_329": MONTHLY_PRICE_CENTS,
}


@router.post("/webhook")
async def yookassa_webhook(request: Request, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    payload = await request.json()
    event = payload.get("event")
    logger.info("yookassa webhook event=%s", event)
    if event != "payment.succeeded":
        return {"status": "ignored"}

    obj = payload.get("object") or {}
    payment_id = str(obj.get("id") or "")
    metadata = obj.get("metadata") or {}
    kind = str(metadata.get("kind") or "")
    tenant_raw = metadata.get("tenant_id")
    if not payment_id or not tenant_raw or kind not in _KIND_AMOUNT:
        logger.warning("yookassa webhook incomplete payment_id=%s kind=%s", payment_id, kind)
        return {"status": "accepted"}

    try:
        tenant_id = UUID(str(tenant_raw))
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid tenant_id") from None

    amount = obj.get("amount") or {}
    value = amount.get("value")
    amount_cents = _KIND_AMOUNT[kind]
    if value is not None:
        try:
            amount_cents = int(round(float(value) * 100))
        except (TypeError, ValueError):
            pass

    await record_payment_webhook(
        session,
        tenant_id=tenant_id,
        yookassa_payment_id=payment_id,
        kind=kind,
        amount_cents=amount_cents,
        payment_payload=obj,
    )
    return {"status": "accepted"}