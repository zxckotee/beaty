"""Интеграция ЮKassa: вводный платёж 1 ₽ и ежемесячная подписка 329 ₽.

Конфигурация магазина — docs/yookassa-subscription.md.
Реализация вебхуков и автосписаний — docs/subscription-implementation.md.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, cast
from uuid import UUID

import httpx

from app.core.settings import get_settings
from app.domain.subscription_catalog import (
    INTRO_PRICE_CENTS,
    INTRO_RECEIPT_LABEL,
    MONTHLY_PRICE_CENTS,
    MONTHLY_RECEIPT_LABEL,
)

logger = logging.getLogger(__name__)

YOOKASSA_API = "https://api.yookassa.ru/v3"


class YooKassaNotConfiguredError(RuntimeError):
    pass


def _credentials() -> tuple[str, str]:
    settings = get_settings()
    shop_id = (settings.yookassa_shop_id or "").strip()
    secret = (settings.yookassa_secret_key or "").strip()
    if not shop_id or not secret:
        raise YooKassaNotConfiguredError("YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY required")
    return shop_id, secret


async def create_payment(
    *,
    amount_cents: int,
    description: str,
    return_url: str,
    metadata: dict[str, str],
    save_payment_method: bool = False,
    customer_email: str | None = None,
) -> dict[str, Any]:
    """Создать платёж в ЮKassa (redirect confirmation)."""
    shop_id, secret = _credentials()
    body: dict[str, Any] = {
        "amount": {"value": f"{amount_cents / 100:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": description[:128],
        "metadata": metadata,
    }
    if save_payment_method:
        body["save_payment_method"] = True
    settings = get_settings()
    if customer_email and settings.yookassa_classic_receipt_in_api:
        body["receipt"] = {
            "customer": {"email": customer_email},
            "items": [
                {
                    "description": description[:128],
                    "quantity": "1.00",
                    "amount": {"value": f"{amount_cents / 100:.2f}", "currency": "RUB"},
                    "vat_code": 1,
                    "payment_mode": "full_payment",
                    "payment_subject": "service",
                }
            ],
        }
    headers = {"Idempotence-Key": str(uuid.uuid4())}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{YOOKASSA_API}/payments",
            json=body,
            auth=(shop_id, secret),
            headers=headers,
        )
        resp.raise_for_status()
        return cast(dict[str, Any], resp.json())


async def create_intro_payment(
    *,
    tenant_id: UUID,
    return_url: str,
    save_payment_method: bool,
    customer_email: str | None = None,
) -> dict[str, Any]:
    return await create_payment(
        amount_cents=INTRO_PRICE_CENTS,
        description=INTRO_RECEIPT_LABEL,
        return_url=return_url,
        metadata={"tenant_id": str(tenant_id), "kind": "intro_1rub"},
        save_payment_method=save_payment_method,
        customer_email=customer_email,
    )


async def create_monthly_payment(
    *,
    tenant_id: UUID,
    return_url: str,
    payment_method_id: str | None = None,
    customer_email: str | None = None,
) -> dict[str, Any]:
    if payment_method_id:
        shop_id, secret = _credentials()
        body = {
            "amount": {"value": f"{MONTHLY_PRICE_CENTS / 100:.2f}", "currency": "RUB"},
            "capture": True,
            "payment_method_id": payment_method_id,
            "description": MONTHLY_RECEIPT_LABEL[:128],
            "metadata": {"tenant_id": str(tenant_id), "kind": "monthly_329"},
        }
        headers = {"Idempotence-Key": str(uuid.uuid4())}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{YOOKASSA_API}/payments",
                json=body,
                auth=(shop_id, secret),
                headers=headers,
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())
    return await create_payment(
        amount_cents=MONTHLY_PRICE_CENTS,
        description=MONTHLY_RECEIPT_LABEL,
        return_url=return_url,
        metadata={"tenant_id": str(tenant_id), "kind": "monthly_329"},
        save_payment_method=True,
        customer_email=customer_email,
    )