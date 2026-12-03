"""Шаблоны уведомлений о подписке (platform / tenant manager / web banners)."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.subscription_catalog import MONTHLY_PRICE_CENTS


@dataclass(frozen=True)
class SubscriptionNotice:
    id: str
    platform_bot: str
    tenant_manager_bot: str
    web_banner: str | None = None


_MONTHLY_RUB = MONTHLY_PRICE_CENTS // 100


NOTICES: dict[str, SubscriptionNotice] = {
    "intro_ends_7d": SubscriptionNotice(
        id="intro_ends_7d",
        platform_bot=(
            "⏳ Через 7 дней заканчивается вводный период Beaty-Welcome.\n"
            f"Далее — { _MONTHLY_RUB } ₽/мес. Управление подпиской: {{subscription_url}}"
        ),
        tenant_manager_bot=(
            "Напоминание: через 7 дней закончится вводный период платформы. "
            f"Тариф { _MONTHLY_RUB } ₽/мес — {{subscription_url}}"
        ),
    ),
    "intro_ends_3d": SubscriptionNotice(
        id="intro_ends_3d",
        platform_bot=(
            "⏳ Через 3 дня заканчивается вводный период.\n"
            "Проверьте привязку карты или оплатите продление: {{subscription_url}}"
        ),
        tenant_manager_bot="Через 3 дня — окончание вводного периода Beaty-Welcome. {{subscription_url}}",
    ),
    "intro_ends_1d_no_card": SubscriptionNotice(
        id="intro_ends_1d_no_card",
        platform_bot=(
            "⚠️ Завтра заканчивается вводный период. Карта не привязана — "
            f"привяжите карту или оплатите { _MONTHLY_RUB } ₽: {{subscription_url}}"
        ),
        tenant_manager_bot=(
            "Завтра конец вводного периода. Нет привязанной карты — "
            "управляющему нужно оплатить или привязать карту: {{subscription_url}}"
        ),
        web_banner="Завтра закончится вводный период. Привяжите карту или оплатите подписку.",
    ),
    "charge_3d_before": SubscriptionNotice(
        id="charge_3d_before",
        platform_bot=(
            f"💳 Через 3 дня спишем { _MONTHLY_RUB } ₽ за продление подписки. "
            "Отмена автопродления: {{subscription_url}}"
        ),
        tenant_manager_bot=f"Через 3 дня автосписание { _MONTHLY_RUB } ₽ (Beaty-Welcome).",
    ),
    "charge_failed": SubscriptionNotice(
        id="charge_failed",
        platform_bot=(
            f"❌ Не удалось списать { _MONTHLY_RUB } ₽. Обновите карту или оплатите вручную: {{subscription_url}}"
        ),
        tenant_manager_bot="Списание подписки Beaty-Welcome не прошло. {{subscription_url}}",
        web_banner="Оплата подписки не прошла. Обновите способ оплаты.",
    ),
    "grace_started": SubscriptionNotice(
        id="grace_started",
        platform_bot=(
            "Льготный период 7 дней: сервис пока доступен. Оплатите подписку: {{subscription_url}}"
        ),
        tenant_manager_bot="Льготный период подписки Beaty-Welcome. Оплатите 329 ₽.",
        web_banner="Льготный период: оплатите подписку в течение 7 дней.",
    ),
    "restricted_started": SubscriptionNotice(
        id="restricted_started",
        platform_bot=(
            "Доступ ограничен: новые записи клиентов недоступны. Оплатите: {{subscription_url}}"
        ),
        tenant_manager_bot="Подписка Beaty-Welcome не оплачена — новые записи закрыты.",
        web_banner="Подписка неактивна: новые записи недоступны.",
    ),
    "charge_success": SubscriptionNotice(
        id="charge_success",
        platform_bot=f"✅ Подписка продлена. Следующее списание { _MONTHLY_RUB } ₽ — {{next_charge_date}}.",
        tenant_manager_bot="Подписка Beaty-Welcome продлена.",
    ),
}


def format_notice(notice_id: str, **kwargs: str) -> SubscriptionNotice | None:
    n = NOTICES.get(notice_id)
    if n is None:
        return None
    return SubscriptionNotice(
        id=n.id,
        platform_bot=n.platform_bot.format(**kwargs),
        tenant_manager_bot=n.tenant_manager_bot.format(**kwargs),
        web_banner=n.web_banner.format(**kwargs) if n.web_banner else None,
    )