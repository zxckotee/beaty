"""Статусы подписки салона и правила доступа (см. docs/business.md)."""

from __future__ import annotations

# Новый салон до первой оплаты 1 ₽
PENDING_PAYMENT = "pending_payment"
INTRO_ACTIVE = "intro_active"
ACTIVE = "active"
GRACE = "grace"
RESTRICTED = "restricted"
CANCELLED = "cancelled"  # автопродление выключено, период ещё оплачен
SUSPENDED = "suspended"

# Legacy: существующие tenant до миграции
LEGACY_TRIAL = "trial"

READ_ONLY_STATUSES = frozenset({RESTRICTED, SUSPENDED, "expired"})
PENDING_OR_DEAD = frozenset({PENDING_PAYMENT, RESTRICTED, SUSPENDED, "expired", "cancelled"})


def subscription_is_read_only(status: str) -> bool:
    return status in READ_ONLY_STATUSES


def clients_may_book(status: str) -> bool:
    """Клиенты могут создавать новые записи."""
    return status in {INTRO_ACTIVE, ACTIVE, GRACE, LEGACY_TRIAL}