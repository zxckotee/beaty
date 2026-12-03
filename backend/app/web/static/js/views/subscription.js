import { api, friendly } from '../api.js';
import { h } from '../util.js';
import { spinner } from '../ui.js';
import { toast } from '../ui.js';

const STATUS_LABELS = {
  pending_payment: 'Ожидает оплаты 1 ₽',
  intro_active: 'Вводный период',
  active: 'Подписка активна',
  grace: 'Льготный период',
  restricted: 'Доступ ограничен',
  cancelled: 'Автопродление выключено',
  trial: 'Пробный период',
};

function rub(cents) {
  return (cents / 100).toFixed(cents % 100 === 0 ? 0 : 2);
}

function fmtDate(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

export async function subscriptionView() {
  const root = h('div', { class: 'subscription-view' });
  root.append(spinner());

  try {
    const data = await api.get('/manager/subscription');
    root.replaceChildren();

    const title = h('h1', null, 'Управление подпиской');
    const status = h('p', { class: 'sub-status' }, STATUS_LABELS[data.status] || data.status);
    const period = h(
      'p',
      { class: 'sub-period' },
      `Период: ${fmtDate(data.current_period_start)} — ${fmtDate(data.current_period_end)}`,
    );

    const cardLine = data.card_linked
      ? h('p', null, `Карта: •••• ${data.card_last4 || '····'}`)
      : h('p', null, 'Карта не привязана');

    const actions = h('div', { class: 'sub-actions row' });

    const introCheck = h('label', { class: 'checkbox-row' });
    introCheck.append(
      h('input', { type: 'checkbox', checked: true }),
      document.createTextNode(
        ' Сохранить карту для автосписания 329 ₽/мес (не ранее чем через 14 дней после 1 ₽)',
      ),
    );

    const payIntro = h(
      'button',
      {
        class: 'btn primary',
        type: 'button',
        onclick: async () => {
          try {
            const save = introCheck.querySelector('input')?.checked ?? true;
            const r = await api.post('/manager/subscription/checkout/intro', { save_payment_method: save });
            if (r.confirmation_url) window.location.href = r.confirmation_url;
          } catch (e) {
            toast(friendly(e), true);
          }
        },
      },
      `Оплатить ${rub(data.intro_price_cents)} ₽ (14 дней)`,
    );

    const payMonthly = h(
      'button',
      {
        class: 'btn',
        type: 'button',
        onclick: async () => {
          try {
            const r = await api.post('/manager/subscription/checkout/monthly', {});
            if (r.confirmation_url) window.location.href = r.confirmation_url;
            else toast('Оплата принята');
          } catch (e) {
            toast(friendly(e), true);
          }
        },
      },
      `Оплатить ${rub(data.monthly_price_cents)} ₽`,
    );

    const detach = h(
      'button',
      {
        class: 'btn ghost',
        type: 'button',
        disabled: !data.card_linked,
        onclick: async () => {
          try {
            await api.del('/manager/subscription/payment-method');
            toast('Карта отвязана');
            subscriptionView().then((el) => root.replaceWith(el));
          } catch (e) {
            toast(friendly(e), true);
          }
        },
      },
      'Отвязать карту',
    );

    if (data.status === 'pending_payment' || !data.current_period_end) {
      actions.append(introCheck, payIntro);
    } else {
      actions.append(payMonthly, detach);
    }

    if (!data.yookassa_configured) {
      root.append(
        h('div', { class: 'banner banner--warning' }, 'Платёжный контур ЮKassa не настроен на сервере. Обратитесь в поддержку.'),
      );
    }

    const legal = h(
      'p',
      { class: 'sub-legal muted' },
      h('a', { href: '/legal/offer', target: '_blank', rel: 'noopener' }, 'Оферта'),
      ' · ',
      h('a', { href: '/legal/requisites', target: '_blank', rel: 'noopener' }, 'Реквизиты'),
    );

    const history =
      data.history?.length > 0
        ? h(
            'section',
            { class: 'sub-history' },
            h('h2', null, 'История'),
            h(
              'ul',
              null,
              ...data.history.map((row) =>
                h('li', null, `${fmtDate(row.created_at)} — ${rub(row.amount_cents)} ₽ (${row.kind}, ${row.status})`),
              ),
            ),
          )
        : null;

    root.append(title, status, period, cardLine, actions, legal, history);
  } catch (e) {
    root.replaceChildren(h('p', null, friendly(e)));
  }

  return root;
}