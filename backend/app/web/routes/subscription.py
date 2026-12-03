"""API «Управление подпиской» для владельца салона."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.settings import get_settings
from app.domain.models import PlatformInvoice, Tenant
from app.domain.services.subscription_lifecycle import (
    detach_payment_method,
    subscription_public_payload,
)
from app.domain.services.yookassa_billing import (
    YooKassaNotConfiguredError,
    create_intro_payment,
    create_monthly_payment,
)
from app.domain.subscription_catalog import INTRO_PRICE_CENTS, MONTHLY_PRICE_CENTS
from app.web.deps import WebContext, require_manager

router = APIRouter(prefix="/api/t/{tenant_public_id}/manager/subscription", tags=["subscription"])


def _require_owner(ctx: WebContext) -> None:
    roles = ctx.staff.roles if ctx.staff else []
    if "owner" not in roles:
        raise HTTPException(status_code=403, detail="only owner may manage billing")


class IntroCheckoutIn(BaseModel):
    save_payment_method: bool = Field(default=True)
    customer_email: str | None = Field(default=None, max_length=254)


class MonthlyCheckoutIn(BaseModel):
    customer_email: str | None = Field(default=None, max_length=254)


class AutopayIn(BaseModel):
    enabled: bool


def _return_url(tenant: Tenant, request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    return f"{base}/t/{tenant.public_id}/#subscription"


@router.get("")
async def get_subscription(
    ctx: WebContext = Depends(require_manager),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    _require_owner(ctx)
    tenant = ctx.tenant
    invoices = (
        await session.scalars(
            select(PlatformInvoice)
            .where(PlatformInvoice.tenant_id == tenant.id)
            .order_by(PlatformInvoice.created_at.desc())
            .limit(20)
        )
    ).all()
    history = [
        {
            "id": str(inv.id),
            "amount_cents": inv.amount_cents,
            "kind": inv.payment_kind,
            "status": inv.status,
            "created_at": inv.created_at.isoformat(),
        }
        for inv in invoices
    ]
    settings = get_settings()
    yookassa_configured = bool(settings.yookassa_shop_id and settings.yookassa_secret_key)
    return {
        **subscription_public_payload(tenant),
        "intro_price_cents": INTRO_PRICE_CENTS,
        "monthly_price_cents": MONTHLY_PRICE_CENTS,
        "yookassa_configured": yookassa_configured,
        "history": history,
        "legal": {
            "offer": "/legal/offer",
            "requisites": "/legal/requisites",
        },
    }


@router.post("/checkout/intro")
async def checkout_intro(
    body: IntroCheckoutIn,
    request: Request,
    ctx: WebContext = Depends(require_manager),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    _require_owner(ctx)
    tenant = ctx.tenant
    try:
        payment = await create_intro_payment(
            tenant_id=tenant.id,
            return_url=_return_url(tenant, request),
            save_payment_method=body.save_payment_method,
            customer_email=body.customer_email,
        )
    except YooKassaNotConfiguredError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    invoice = PlatformInvoice(
        tenant_id=tenant.id,
        amount_cents=INTRO_PRICE_CENTS,
        payment_kind="intro_1rub",
        yookassa_payment_id=payment.get("id"),
        status="pending",
    )
    session.add(invoice)
    await session.commit()
    confirmation = payment.get("confirmation") or {}
    url = confirmation.get("confirmation_url")
    if not url:
        raise HTTPException(status_code=502, detail="no confirmation url from yookassa")
    return {"confirmation_url": url}


@router.post("/checkout/monthly")
async def checkout_monthly(
    body: MonthlyCheckoutIn,
    request: Request,
    ctx: WebContext = Depends(require_manager),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    _require_owner(ctx)
    tenant = ctx.tenant
    try:
        payment = await create_monthly_payment(
            tenant_id=tenant.id,
            return_url=_return_url(tenant, request),
            payment_method_id=tenant.yookassa_payment_method_id if tenant.autopay_enabled else None,
            customer_email=body.customer_email,
        )
    except YooKassaNotConfiguredError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    invoice = PlatformInvoice(
        tenant_id=tenant.id,
        amount_cents=MONTHLY_PRICE_CENTS,
        payment_kind="monthly_329",
        yookassa_payment_id=payment.get("id"),
        status="pending",
    )
    session.add(invoice)
    await session.commit()
    confirmation = payment.get("confirmation") or {}
    url = confirmation.get("confirmation_url")
    if url:
        return {"confirmation_url": url}
    if payment.get("status") == "succeeded":
        return {"status": "succeeded"}
    raise HTTPException(status_code=502, detail="unexpected yookassa response")


@router.patch("/autopay")
async def set_autopay(
    body: AutopayIn,
    ctx: WebContext = Depends(require_manager),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    _require_owner(ctx)
    tenant = ctx.tenant
    if body.enabled and not tenant.yookassa_payment_method_id:
        raise HTTPException(status_code=400, detail="no saved payment method")
    tenant.autopay_enabled = body.enabled
    await session.commit()
    return {"autopay_enabled": tenant.autopay_enabled}


@router.delete("/payment-method")
async def remove_payment_method(
    ctx: WebContext = Depends(require_manager),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    _require_owner(ctx)
    detach_payment_method(ctx.tenant)
    await session.commit()
    return {"card_linked": False}