const API = '/api/admin';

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
  leadsOffset: 0,
  leadsLimit: 24,
  leadsTotal: 0,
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
  userEl.textContent = state.me?.display_name || 'Admin';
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

async function trySession() {
  try {
    state.me = await api('/auth/me');
    showAuthed();
    await loadMeta();
    await Promise.all([loadJobs(), loadLeads()]);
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

async function loadMeta() {
  const data = await api('/cities');
  state.cities = data.cities || [];
  state.presets = data.query_presets || [];
  const cityBox = document.getElementById('city-checks');
  cityBox.replaceChildren(
    ...state.cities.map((c) =>
      el('label', {}, [
        el('input', { type: 'checkbox', name: 'city', value: c.slug }),
        ` ${c.name}`,
      ])
    )
  );
  const qBox = document.getElementById('query-checks');
  qBox.replaceChildren(
    ...state.presets.map((q) =>
      el('label', {}, [el('input', { type: 'checkbox', name: 'query', value: q, checked: 'checked' }), ` ${q}`])
    )
  );
  const filterCity = document.getElementById('filter-city');
  filterCity.replaceChildren(
    el('option', { value: '' }, ['Все города']),
    ...state.cities.map((c) => el('option', { value: c.slug }, [c.name]))
  );
}

document.getElementById('job-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const cities = [...document.querySelectorAll('input[name="city"]:checked')].map((i) => i.value);
  const queries = [...document.querySelectorAll('input[name="query"]:checked')].map((i) => i.value);
  const custom = document.getElementById('custom-query').value.trim();
  if (custom) queries.push(custom);
  if (!cities.length || !queries.length) {
    alert('Выберите хотя бы один город и запрос');
    return;
  }
  try {
    await api('/scrape-jobs', {
      method: 'POST',
      body: JSON.stringify({
        city_slugs: cities,
        queries,
        max_pages_per_query: Number(document.getElementById('max-pages').value) || 2,
        delay_ms: Number(document.getElementById('delay-ms').value) || 1200,
      }),
    });
    await loadJobs();
    alert('Задание в очереди. Воркер подхватит его в течение ~2 минут.');
  } catch (err) {
    alert(err.message);
  }
});

async function loadJobs() {
  const data = await api('/scrape-jobs');
  const wrap = document.getElementById('jobs-list');
  const items = data.items || [];
  if (!items.length) {
    wrap.textContent = 'Заданий пока нет';
    return;
  }
  const table = el('table', { class: 'admin-table' });
  table.append(
    el('thead', {}, [
      el('tr', {}, ['Статус', 'Города', 'Лиды', 'Пропуск (сайт)', 'Ошибки', ''].map((t) => el('th', { text: t }))),
    ])
  );
  const tb = el('tbody');
  for (const j of items) {
    const cancel =
      j.status === 'queued' || j.status === 'running'
        ? el(
            'button',
            {
              class: 'btn ghost sm',
              type: 'button',
              onclick: async () => {
                await api(`/scrape-jobs/${j.id}/cancel`, { method: 'POST' });
                loadJobs();
              },
            },
            ['Отмена']
          )
        : '';
    tb.append(
      el('tr', {}, [
        el('td', { text: j.status }),
        el('td', { text: (j.city_slugs || []).join(', ') }),
        el('td', { text: String(j.leads_saved) }),
        el('td', { text: String(j.skipped_has_site) }),
        el('td', { text: String(j.errors) }),
        el('td', {}, [cancel]),
      ])
    );
  }
  table.append(tb);
  wrap.replaceChildren(table);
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
  params.set('has_own_website', 'false');
  return params;
}

async function loadLeads() {
  const params = leadFiltersQuery();
  const data = await api(`/leads?${params}`);
  state.leadsTotal = data.total || 0;
  const list = document.getElementById('leads-list');
  list.replaceChildren(
    ...(data.items || []).map((lead) => {
      const statusSel = el('select', { class: 'input sm' });
      for (const s of ['new', 'review', 'contacted', 'rejected', 'converted']) {
        const opt = el('option', { value: s }, [s]);
        if (s === lead.pipeline_status) opt.selected = true;
        statusSel.append(opt);
      }
      statusSel.addEventListener('change', async () => {
        await api(`/leads/${lead.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ pipeline_status: statusSel.value }),
        });
      });
      const notes = el('textarea', {
        class: 'input',
        rows: '2',
        placeholder: 'Заметки',
      });
      notes.value = lead.notes || '';
      notes.addEventListener('blur', async () => {
        await api(`/leads/${lead.id}`, { method: 'PATCH', body: JSON.stringify({ notes: notes.value }) });
      });
      return el('article', { class: 'lead-card' }, [
        el('span', { class: 'lead-badge', text: 'без сайта' }),
        el('h3', { text: lead.name }),
        el('p', { class: 'meta', text: [lead.city_slug, lead.phone || 'нет телефона'].join(' · ') }),
        el('p', { text: lead.address || '—' }),
        el('p', {}, [el('a', { href: lead.dgis_url, target: '_blank', rel: 'noopener' }, ['2ГИС'])]),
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
document.getElementById('lead-search').addEventListener('search', () => {
  state.leadsOffset = 0;
  loadLeads();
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
  if (state.me) loadJobs();
}, 30000);