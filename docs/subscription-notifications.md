# Уведомления о подписке

Источник текстов в коде: `backend/app/content/subscription_notifications.py`.

## Получатели

| Канал | Кто |
|-------|-----|
| @beaty_welcome_agent | Владелец салона (owner) |
| Бот салона | Staff с ролями `owner` или `manager` |
| Веб-кабинет | Все менеджеры (плашка в `main.js`) |

Клиентам салона **не** отправлять платёжные уведомления.

## Расписание

| Событие | id | Когда |
|---------|-----|-------|
| Конец intro −7 д | `intro_ends_7d` | cron daily |
| Конец intro −3 д | `intro_ends_3d` | cron daily |
| Конец intro −1 д, **нет карты** | `intro_ends_1d_no_card` | cron daily + **web banner** |
| Автосписание −3 д | `charge_3d_before` | только при `autopay_enabled` |
| Успех списания | `charge_success` | webhook |
| Ошибка списания | `charge_failed` | webhook + retry |
| Начало grace (7 д) | `grace_started` | scheduler |
| Начало restricted | `restricted_started` | scheduler |

## Плашка T−1 без карты

Условие: `subscription_status in (intro_active, active)`, `period_end` через ≤24ч, `yookassa_payment_method_id` пуст и `autopay_enabled` false.

Текст: см. `web_banner` в `intro_ends_1d_no_card`. Стиль: `.banner.banner-warn`, не модальное окно.

## Тихие часы

Платёжные напоминания — не отправлять 22:00–09:00 МСК (перенос на 09:05), кроме `charge_failed` после исчерпания retry.