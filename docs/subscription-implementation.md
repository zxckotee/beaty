# Дочерний план: реализация биллинга (техника)

Бизнес-логика: план «Экономика подписки», `docs/subscription-page-spec.md`, `docs/yookassa-subscription.md`.

## 1. База данных (начато)

Миграция `017_subscription`: поля на `tenant`, расширение `platform_invoice`.

Сервис жизненного цикла (создать): `app/domain/services/subscription_lifecycle.py`

- `activate_intro(tenant, payment)` → `intro_active`, period +14d
- `activate_monthly(...)` → `active`, period +30d
- `enter_grace` / `enter_restricted`
- Идемпотентность по `yookassa_payment_id`

## 2. API кабинета

`GET/POST /api/t/{id}/manager/subscription` — статус, URL оплаты, toggle autopay, отвязка карты.

Интеграция `yookassa_billing.create_intro_payment` / `create_monthly_payment`.

## 3. Webhook ЮKassa

Доработать `billing_webhook.py`:

- Верификация IP/секрета
- На `payment.succeeded`: обновить tenant, записать `PlatformInvoice`, вызвать lifecycle
- Сохранить `payment_method_id` и `card_last4` при intro с save_payment_method

## 4. Worker / scheduler

Новые задачи в `workers/scheduler.py` (или отдельный `billing_scheduler.py`):

- Ежедневно: уведомления T-7, T-3, T-1 (`subscription_notifications.py`)
- В день `period_end`: автосписание 329 при `autopay_enabled`
- Retry D+1, D+3
- Переход intro → grace → restricted

## 5. UI

- `views/subscription.js` + роут в `main.js`
- Плашки: расширить `store.info` (`subscription_banner`, `period_end`, `card_linked`)
- Чекбокс автосписания на странице перед редиректом в ЮKassa

## 6. Боты

- Platform: команда `/subscription`, отправка `format_notice(...)`
- Tenant: notify managers only — helper в `bot_token_alerts` или новый `subscription_notify.py`

## 7. Гейты

- `clients_may_book()` в client book flow
- `pending_payment`: только настройка, без публичной записи

## 8. Миграция существующих tenant

SQL/data: `subscription_status='trial'` → `intro_active` с `current_period_end = now() + 14 days` (единоразово) или принудительно `pending_payment`.

## 9. Тесты

- Unit: `subscription_policy`, lifecycle transitions (mock DB)
- Integration: webhook fixture JSON ЮKassa
- E2E: test shop redirect (manual)

## 10. Деплой

- Env на VPS: `YOOKASSA_*`
- Webhook URL в ЛК ЮKassa
- Мониторинг failed charges (log + Sentry)

## Порядок работ (рекомендуемый)

1. Lifecycle + webhook
2. Manager API + страница подписки
3. Scheduler + уведомления
4. Client booking gate для `pending_payment` / `restricted`
5. Миграция trial tenant