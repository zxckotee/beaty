const API = '/api/admin';

const STATUS_RU = {
  new: 'Новый',
  review: 'На проверке',
  contacted: 'Связались',
  rejected: 'Отказ',
  converted: 'Клиент',
  queued: 'В очереди',
  running: 'Выполняется',
  completed: 'Готово',
  failed: 'Ошибка',
  cancelled: 'Отменено',
};

const POPULAR_CITY_SLUGS = new Set(['moscow', 'spb', 'krasnodar', 'ekaterinburg', 'kazan', 'rostov']);

async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(typeof d === 'string' ? d : 'Ошибка запроса');
  }
  return data;
}

function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v != null) node.setAttribute(k, v);
  }
  for (const ch of [].concat(children)) {
    if (ch == null) continue;
    node.append(typeof ch === 'string' ? document.createTextNode(ch) : ch);
  }
  return node;
}

let state = {
  me: null,
  cities: [],
  presets: [],
  stats: null,
  leadsOffset: 0,
  leadsLimit: 24,
  leadsTotal: 0,
  jobFilterId: null,
};

const loginSec = document.getElementById('admin-login');
const tabsNav = document.getElementById('admin-tabs');
const userEl = document.getElementById('admin-user');
const tabParser = document.getElementById('tab-parser');
const tabTenants = document.getElementById('tab-tenants');

function showAuthed() {
  loginSec.hidden = true;
  tabsNav.hidden = false;
  userEl.hidden = false;
  tabParser.hidden = false;
  const name = state.me?.telegram_username || state.me?.display_name || 'Admin';
  userEl.textContent = name.startsWith('@') ? name : `@${name}`;
}

function switchTab(name) {
  document.querySelectorAll('.admin-tab').forEach((b) => {
    b.classList.toggle('active', b.dataset.tab === name);
  });
  tabParser.hidden = name !== 'parser';
  tabTenants.hidden = name !== 'tenants';
  if (name === 'tenants') loadTenants();
}

document.querySelectorAll('.admin-tab').forEach((btn) => {
  btn.addEventListener('click', () => switchTab(btn.dataset.tab));
});

async function refreshDashboard() {
  const [stats] = await Promise.all([
    api('/stats'),
    loadJobs(),
    loadLeads(),
  ]);
  state.stats = stats;
  renderStats(stats);
}

function renderStats(s) {
  const strip = document.getElementById('stats-strip');
  const cards = [
    ['leads_no_site', 'Лиды без сайта'],
    ['leads_new', 'Новые'],
    ['jobs_running', 'Парсер сейчас'],
    ['tenants_total', 'Салонов'],
  ];
  strip.replaceChildren(
    ...cards.map(([key, lbl]) => {
      const card = el('div', { class: 'stat-card' }, [
        el('div', { class: 'val', text: String(s[key] ?? 0) }),
        el('div', { class: 'lbl', text: lbl }),
      ]);
      if (key === 'leads_no_site') {
        card.classList.add('clickable');
        card.title = 'Прокрутить к списку лидов';
        card.addEventListener('click', () => {
          document.querySelector('.admin-leads-card')?.scrollIntoView({ behavior: 'smooth' });
        });
      }
      return card;
    })
  );
}

async function loadProbe() {
  const banner = document.getElementById('probe-banner');
  try {
    const p = await api('/dgis-probe');
    banner.hidden = false;
    if (p.ok) {
      banner.className = 'admin-probe ok';
      banner.textContent = `Связь с Яндекс Картами OK: тестовая поисковая выдача содержит ${p.firm_ids_sample} организаций (это не лиды в базе, только проверка сети).`;
    } else {
      banner.className = 'admin-probe bad';
      banner.textContent = `Яндекс Карты недоступны с сервера: ${p.error || 'пустая выдача'}. Воркер не сможет собрать лиды, пока не откроете egress на yandex.ru/maps.`;
    }
  } catch {
    banner.hidden = true;
  }
}

async function trySession() {
  try {
    state.me = await api('/auth/me');
    showAuthed();
    await loadMeta();
    await refreshDashboard();
    await loadProbe();
  } catch {
    mountLoginWidget();
  }
}

async function mountLoginWidget() {
  const cfg = await fetch(`${API}/config`).then((r) => r.json());
  const bot = cfg.bot_username || 'beaty_welcome_agent';
  const box = document.getElementById('admin-tg-login');
  const script = document.createElement('script');
  script.async = true;
  script.src = 'https://telegram.org/js/telegram-widget.js?22';
  script.setAttribute('data-telegram-login', bot);
  script.setAttribute('data-size', 'large');
  script.setAttribute('data-userpic', 'false');
  script.setAttribute('data-request-access', 'write');
  script.setAttribute('data-onauth', 'onAdminTelegramAuth(user)');
  box.replaceChildren(script);
}

window.addEventListener('admin-tg-auth', async (ev) => {
  const user = ev.detail || window.__adminPendingTg;
  if (!user) return;
  try {
    const res = await api('/auth/telegram-login', { method: 'POST', body: JSON.stringify(user) });
    if (res.redirect) window.location.href = res.redirect;
  } catch (e) {
    alert(e.message);
  }
});

function chipCheckbox(name, value, label, checked) {
  const inp = el('input', { type: 'checkbox', name, value });
  if (checked) inp.checked = true;
  return el('label', { class: 'admin-chip' }, [inp, ` ${label}`]);
}

async function loadMeta() {
  const data = await api('/cities');
  state.cities = data.cities || [];
  state.presets = data.query_presets || [];
  const cityBox = document.getElementById('city-checks');
  cityBox.replaceChildren(
    ...state.cities.map((c) => chipCheckbox('city', c.slug, c.name, POPULAR_CITY_SLUGS.has(c.slug)))
  );
  const qBox = document.getElementById('query-checks');
  qBox.replaceChildren(
    ...state.presets.map((q) => chipCheckbox('query', q, q, true))
  );
  const filterCity = document.getElementById('filter-city');
  filterCity.replaceChildren(
    el('option', { value: '' }, ['Все города']),
    ...state.cities.map((c) => el('option', { value: c.slug }, [c.name]))
  );
}

document.getElementById('city-select-popular')?.addEventListener('click', () => {
  document.querySelectorAll('input[name="city"]').forEach((inp) => {
    inp.checked = POPULAR_CITY_SLUGS.has(inp.value);
  });
});

document.getElementById('job-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const cities = [...document.querySelectorAll('input[name="city"]:checked')].map((i) => i.value);
  const queries = [...document.querySelectorAll('input[name="query"]:checked')].map((i) => i.value);
  const custom = document.getElementById('custom-query').value.trim();
  if (custom) queries.push(custom);
  if (!cities.length || !queries.length) {
    alert('Выберите хотя бы один город и один запрос');
    return;
  }
  try {
    await api('/scrape-jobs', {
      method: 'POST',
      body: JSON.stringify({
        city_slugs: cities,
        queries,
        max_pages_per_query: Number(document.getElementById('max-pages').value) || 2,
        delay_ms: Number(document.getElementById('delay-ms').value) || 1500,
      }),
    });
    await refreshDashboard();
    await loadProbe();
  } catch (err) {
    alert(err.message);
  }
});

function jobMetric(n, l) {
  return el('div', { class: 'job-metric' }, [el('div', { class: 'n', text: String(n) }), el('div', { class: 'l', text: l })]);
}

async function loadJobs() {
  const data = await api('/scrape-jobs');
  const wrap = document.getElementById('jobs-list');
  const items = data.items || [];
  if (!items.length) {
    wrap.replaceChildren(
      el('p', { class: 'muted', text: 'Заданий ещё нет — запустите парсер слева.' })
    );
    return;
  }
  wrap.replaceChildren(
    ...items.map((j) => {
      const statusRu = STATUS_RU[j.status] || j.status;
      const head = el('div', { class: 'job-card-head' }, [
        el('span', { text: (j.city_slugs || []).join(', ') || '—' }),
        el('span', { class: `job-status ${j.status}`, text: statusRu }),
      ]);
      const metrics = el('div', { class: 'job-metrics' }, [
        jobMetric(j.leads_saved, 'в базу'),
        jobMetric(j.firms_seen, 'в Картах'),
        jobMetric(j.skipped_has_site, 'с сайтом'),
        jobMetric(j.errors, 'ошибки'),
      ]);
      const parts = [head, metrics];
      if (j.error_message) {
        parts.push(el('p', { class: 'job-note', text: j.error_message }));
      }
      const actions = el('div', { class: 'job-card-actions' });
      if (j.leads_saved > 0) {
        actions.append(
          el(
            'button',
            {
              class: 'btn ghost sm',
              type: 'button',
              onclick: () => {
                state.jobFilterId = j.id;
                state.leadsOffset = 0;
                updateJobFilterHint();
                loadLeads();
                document.querySelector('.admin-leads-card')?.scrollIntoView({ behavior: 'smooth' });
              },
            },
            [`Показать ${j.leads_saved} лидов`]
          )
        );
      }
      if (j.status === 'queued' || j.status === 'running') {
        actions.append(
          el(
            'button',
            {
              class: 'btn ghost sm',
              type: 'button',
              onclick: async () => {
                await api(`/scrape-jobs/${j.id}/cancel`, { method: 'POST' });
                await refreshDashboard();
              },
            },
            ['Отменить']
          )
        );
      }
      if (actions.childElementCount) parts.push(actions);
      return el('div', { class: 'job-card' }, parts);
    })
  );
}

function leadFiltersQuery() {
  const params = new URLSearchParams();
  params.set('offset', String(state.leadsOffset));
  params.set('limit', String(state.leadsLimit));
  const city = document.getElementById('filter-city').value;
  const status = document.getElementById('filter-status').value;
  const q = document.getElementById('lead-search').value.trim();
  if (city) params.set('city_slug', city);
  if (status) params.set('status', status);
  if (q) params.set('q', q);
  if (state.jobFilterId) params.set('job_id', state.jobFilterId);
  return params;
}

function updateJobFilterHint() {
  const hint = document.getElementById('leads-filter-hint');
  if (!state.jobFilterId) {
    hint.hidden = true;
    hint.replaceChildren();
    return;
  }
  hint.hidden = false;
  hint.replaceChildren(
    'Фильтр: только лиды из выбранного задания. ',
    el(
      'button',
      {
        class: 'btn ghost sm',
        type: 'button',
        onclick: () => {
          state.jobFilterId = null;
          state.leadsOffset = 0;
          updateJobFilterHint();
          loadLeads();
        },
      },
      ['Сбросить']
    )
  );
}

function renderLeadsEmpty(total) {
  const box = document.getElementById('leads-empty');
  const list = document.getElementById('leads-list');
  if (total > 0) {
    box.hidden = true;
    return;
  }
  list.replaceChildren();
  box.hidden = false;
  const lj = state.stats?.last_job;
  let hint =
    'Запустите парсер и выберите 1–2 города и несколько запросов («салон красоты», «маникюр»). Лиды появятся после завершения задания воркером (~1–3 мин).';
  if (lj && lj.status === 'completed' && lj.firms_seen === 0) {
    hint =
      'Последнее задание не получило карточек из Яндекс Карт — с сервера нет доступа к сайту или сработала защита. Смотрите баннер связи с Картами сверху.';
  } else if (lj && lj.status === 'completed' && lj.leads_saved === 0 && lj.firms_seen > 0) {
    hint = `В Картах открыто ${lj.firms_seen} карточек, но в базу не попало ни одной (у всех свой сайт / агрегатор). Это не баг списка — лидов просто нет. Попробуйте барбершоп/маникюр или другой город.`;
  } else if (lj && lj.leads_saved > 0) {
    hint = `В последнем задании сохранено ${lj.leads_saved} лидов — нажмите «Показать N лидов» в карточке задания справа.`;
  }
  box.replaceChildren(
    el('div', { class: 'icon', text: '◎' }),
    el('h3', { text: 'Лидов пока нет' }),
    el('p', { text: hint })
  );
}

async function loadLeads() {
  const params = leadFiltersQuery();
  const data = await api(`/leads?${params}`);
  state.leadsTotal = data.total || 0;
  document.getElementById('leads-header-count').textContent = String(state.leadsTotal);
  renderLeadsEmpty(state.leadsTotal);
  if (!state.leadsTotal) {
    document.getElementById('leads-page-info').textContent = '0 из 0';
    return;
  }
  const list = document.getElementById('leads-list');
  const cityName = (slug) => state.cities.find((c) => c.slug === slug)?.name || slug;
  list.replaceChildren(
    ...(data.items || []).map((lead) => {
      const statusSel = el('select', { class: 'input select sm' });
      for (const s of ['new', 'review', 'contacted', 'rejected', 'converted']) {
        statusSel.append(el('option', { value: s }, [STATUS_RU[s] || s]));
      }
      statusSel.value = lead.pipeline_status;
      statusSel.addEventListener('change', async () => {
        await api(`/leads/${lead.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ pipeline_status: statusSel.value }),
        });
      });
      const notes = el('textarea', { class: 'input', rows: '2', placeholder: 'Заметки по аутричу' });
      notes.value = lead.notes || '';
      notes.addEventListener('blur', async () => {
        await api(`/leads/${lead.id}`, { method: 'PATCH', body: JSON.stringify({ notes: notes.value }) });
      });
      const phoneEl = lead.phone
        ? el('a', { class: 'lead-phone', href: `tel:${lead.phone}`, text: lead.phone })
        : el('div', { class: 'lead-phone missing', text: 'Телефон не указан в Картах' });
      return el('article', { class: 'lead-card' }, [
        el('div', { class: 'lead-top' }, [
          el('span', { class: 'lead-badge', text: 'без сайта' }),
          el('span', { class: 'lead-city', text: cityName(lead.city_slug) }),
        ]),
        el('h3', { text: lead.name }),
        phoneEl,
        el('p', { class: 'lead-address', text: lead.address || 'Адрес не разобран' }),
        el(
          'a',
          { class: 'lead-link', href: lead.dgis_url, target: '_blank', rel: 'noopener' },
          ['Открыть в Яндекс Картах →']
        ),
        statusSel,
        notes,
      ]);
    })
  );
  document.getElementById('leads-page-info').textContent = `${state.leadsOffset + 1}–${Math.min(
    state.leadsOffset + state.leadsLimit,
    state.leadsTotal
  )} из ${state.leadsTotal}`;
}

document.getElementById('leads-prev').addEventListener('click', () => {
  state.leadsOffset = Math.max(0, state.leadsOffset - state.leadsLimit);
  loadLeads();
});
document.getElementById('leads-next').addEventListener('click', () => {
  if (state.leadsOffset + state.leadsLimit < state.leadsTotal) {
    state.leadsOffset += state.leadsLimit;
    loadLeads();
  }
});
['filter-city', 'filter-status'].forEach((id) => {
  document.getElementById(id).addEventListener('change', () => {
    state.leadsOffset = 0;
    loadLeads();
  });
});
document.getElementById('lead-search').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') {
    state.leadsOffset = 0;
    loadLeads();
  }
});
document.getElementById('export-csv').addEventListener('click', (e) => {
  e.preventDefault();
  const params = leadFiltersQuery();
  params.delete('offset');
  params.delete('limit');
  window.location.href = `${API}/leads/export.csv?${params}`;
});

async function loadTenants() {
  const data = await api('/tenants?limit=100');
  const wrap = document.getElementById('tenants-list');
  const table = el('table', { class: 'admin-table' });
  table.append(
    el('thead', {}, [
      el('tr', {}, ['Салон', 'Подписка', 'Бот', ''].map((t) => el('th', { text: t }))),
    ])
  );
  const tb = el('tbody');
  for (const t of data.items || []) {
    tb.append(
      el('tr', {}, [
        el('td', { text: t.name }),
        el('td', { text: t.subscription_status }),
        el('td', { text: t.bot_username ? `@${t.bot_username}` : '—' }),
        el('td', {}, [
          el('a', { class: 'btn ghost sm', href: t.cabinet_url, target: '_blank', rel: 'noopener' }, ['Кабинет']),
        ]),
      ])
    );
  }
  table.append(tb);
  wrap.replaceChildren(table);
}

trySession();
setInterval(() => {
  if (state.me) refreshDashboard().catch(() => {});
}, 45000);