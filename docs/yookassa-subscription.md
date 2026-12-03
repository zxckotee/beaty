# ЮKassa: подключение подписки Beaty-Welcome

## Продукты в кассе

| Код в metadata | Сумма | Номенклатура в чеке |
|----------------|-------|---------------------|
| `intro_1rub` | 1,00 ₽ | Подписка Beaty-Welcome, вводный период 14 дней |
| `monthly_329` | 329,00 ₽ | Подписка Beaty-Welcome, 1 месяц |

НДС: по режиму ИП (обычно `vat_code: 1` — без НДС на УСН).

## Сайт для модерации

- Адрес: https://betwelc.ru
- Реквизиты: https://betwelc.ru/legal/requisites
- Оферта с тарифом: https://betwelc.ru/legal/offer

## Переменные окружения

См. `deploy/env.prod`:

- `YOOKASSA_SHOP_ID`
- `YOOKASSA_SECRET_KEY`
- `YOOKASSA_WEBHOOK_SECRET` (опционально, для проверки источника)

## Webhook

URL (production): `https://betwelc.ru/api/billing/yookassa/webhook`

События: `payment.succeeded`, `payment.canceled`, `payment.waiting_for_capture`.

Обработчик: `backend/app/web/routes/billing_webhook.py` (активируется после этапа из `docs/subscription-implementation.md`).

## Тестовый магазин

1. В личном кабинете ЮKassa включить тестовый режим.
2. Подставить тестовые `shopId` и secret в `.env`.
3. Провести оплату картой `5555 5555 5555 4477`, срок и CVC — произвольные из справки ЮKassa.
4. Проверить: metadata `tenant_id`, `kind`, сохранение `payment_method_id` при `save_payment_method: true` на платеже 1 ₽.

## Рекуррент

- Привязка карты: флаг `save_payment_method` на первом платеже 1 ₽.
- Списание 329 ₽: `POST /payments` с `payment_method_id` без участия пользователя (по расписанию worker).