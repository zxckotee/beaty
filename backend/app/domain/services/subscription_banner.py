"""Плашки подписки в веб-кабинете (docs/subscription-notifications.md)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.content.subscription_notifications import NOTICES
from app.domain.models import Tenant
from app.domain.subscription_policy import ACTIVE, GRACE, INTRO_ACTIVE

_WARN_WITHOUT_CARD_HOURS = 24


def subscription_web_banner(tenant: Tenant) -> dict[str, str] | None:
    if tenant.subscription_status == GRACE:
        text = NOTICES["grace_started"].web_banner or ""
        return {"level": "warning", "text": text, "cta_route": "subscription"}
    if tenant.subscription_status in {"restricted", "suspended", "expired"}:
        text = NOTICES["restricted_started"].web_banner or ""
        return {"level": "danger", "text": text, "cta_route": "subscription"}
    if tenant.current_period_end is None:
        return None
    if tenant.subscription_status not in {INTRO_ACTIVE, ACTIVE}:
        return None
    if tenant.yookassa_payment_method_id or tenant.autopay_enabled:
        return None
    now = datetime.now(UTC)
    if tenant.current_period_end - now > timedelta(hours=_WARN_WITHOUT_CARD_HOURS):
        return None
    text = NOTICES["intro_ends_1d_no_card"].web_banner or ""
    return {"level": "warning", "text": text, "cta_route": "subscription"}