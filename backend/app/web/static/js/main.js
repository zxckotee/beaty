import { api, friendly, tenantId } from './api.js';
import { isTelegramWebApp, prepareTelegramChrome, telegramInitData } from './telegram.js';
import { brandMark, clear, h, icon } from './util.js';
import { applyTheme, resolveInitialTheme, themeToggleButton } from './theme.js';
import { isManager, isOwner, isSpecialist, loadInfo, loadMe, store } from './store.js';
import { toast } from './ui.js';
import { loginView } from './views/login.js';
import { dayView } from './views/day.js';
import { dashboardView } from './views/dashboard.js';
import { teamView } from './views/team.js';
import { servicesView } from './views/services.js';
import { bookView } from './views/book.js';
import { mineView } from './views/mine.js';
import { scheduleEditView } from './views/schedule-edit.js';
import { scheduleRulesView } from './views/schedule-rules.js';
import { homeView } from './views/home.js?v=23';
import { messagesView } from './views/messages.js';
import { chatsView } from './views/chats.js';
import { docsView } from './views/docs.js';
import { subscriptionView } from './views/subscription.js';

const app = document.getElementById('app');
let cleanup = null;
let renderToken = 0;

const NAV = {
  manager: [
    { route: 'dashboard', label: 'Дашборд', icon: 'calendar' },
    { route: 'home', label: 'Профиль', icon: 'globe' },
    { route: 'chats', label: 'Чаты', icon: 'chat' },
    { route: 'subscription', label: 'Подписка', icon: 'list', ownerOnly: true },
  ],
  specialist: [
    { route: 'home', label: 'Профиль', icon: 'globe' },
    { route: 'schedule', label: 'Мой день', icon: 'calendar' },
  ],
  client: [
    { route: 'home', label: 'Профиль', icon: 'globe' },
    { route: 'book', label: 'Запись', icon: 'scissors' },
    { route: 'mine', label: 'Мои записи', icon: 'list' },
  ],
};

const ROUTES = {
  dashboard: { roles: ['manager'], view: (sub) => dashboardView(sub) },
  schedule: { roles: ['manager', 'specialist'], view: () => dayView({ manager: isManager() }) },
  team: { roles: ['manager'], view: () => teamView() },
  'team-schedule': { roles: ['manager'], view: (sub) => scheduleEditView(sub) },
  'schedule-rules': { roles: ['manager'], view: () => scheduleRulesView() }, // legacy hash → redirect in render
  services: { roles: ['manager'], view: () => servicesView() },
  home: { roles: ['client', 'manager', 'specialist'], view: () => homeView() },
  chats: { roles: ['manager'], view: (sub) => chatsView(sub) },
  messages: { roles: ['manager'], view: () => messagesView() },
  book: { roles: ['client'], view: (sub) => bookView(sub) },
  mine: { roles: ['client'], needsAuth: true, view: () => mineView() },
  docs: { roles: ['manager', 'specialist', 'client'], view: () => docsView() },
  subscription: { roles: ['manager'], view: () => subscriptionView() },
  login: { roles: ['client', 'manager', 'specialist'], view: () => loginView(() => navigate(defaultRoute())) },
};

const activeRole = () => (store.me.authenticated ? store.me.active_role : 'client');
const defaultRoute = () => (isManager() ? 'dashboard' : 'home');

const isHomeGuest = (route) => route === 'home' && !store.me.authenticated;

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [routePart, sub] = raw.split('/');
  let route = routePart || defaultRoute();
  if (route === 'day') {
    route = 'home';
    history.replaceState(null, '', '#/home');
  }
  return { route, sub: sub || '' };
}

export function navigate(route) {
  if (location.hash === `#/${route}`) render();
  else location.hash = `#/${route}`;
}

export function scrollToDashSection(sectionId) {
  requestAnimationFrame(() => {
    document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
}

export function navigateDashboardSection(sectionId) {
  const onDash = parseHash().route === 'dashboard';
  if (!onDash) navigate('dashboard');
  else render();
  scrollToDashSection(sectionId);
}

function applyBrand() {
  const root = document.documentElement;
  root.style.removeProperty('--brand');
  root.style.removeProperty('--accent');
  document.title = store.info ? `${store.info.name} · запись онлайн` : 'Запись онлайн';
}

function ensureAppGlow() {
  if (document.querySelector('.app-glow--a')) return;
  document.body.prepend(
    h('div', { class: 'app-glow app-glow--a', 'aria-hidden': 'true' }),
    h('div', { class: 'app-glow app-glow--b', 'aria-hidden': 'true' }),
  );
}

function navRouteActive(route, current, sub) {
  if (current === route) return true;
  if (route === 'dashboard' && ['team', 'services', 'messages'].includes(current)) return true;
  if (route === 'dashboard' && current === 'dashboard' && sub === 'rules') return true;
  return false;
}

function header(route, sub = '') {
  if (isHomeGuest(route)) {
    return h(
      'header',
      { class: 'header header--profile-guest' },
      h('a', { class: 'brand', href: '#/home' }, brandMark(store.info)),
      h('div', { class: 'header-spacer' }),
      themeToggleButton(),
      h('a', { class: 'btn sm primary', href: '#/book' }, 'Записаться'),
    );
  }
  let items = NAV[activeRole()] || NAV.client;
  if (activeRole() === 'manager') {
    items = items.filter((i) => !i.ownerOnly || isOwner());
  }
  const me = store.me;
  const nav = h(
    'nav',
    { class: 'nav-top', 'aria-label': 'Разделы' },
    items.map((i) => h('a', { href: `#/${i.route}`, class: navRouteActive(i.route, route, sub) ? 'active' : '' }, i.label)),
  );
  const right = h('div', { class: 'row' });
  if (me.authenticated) {
    if (me.roles.length > 1) {
      const select = h('select', { class: 'select', style: { minHeight: '38px', padding: '4px 10px', width: 'auto', borderRadius: '999px', fontWeight: 650 }, 'aria-label': 'Роль' });
      for (const r of me.roles) select.append(h('option', { value: r.id, selected: r.id === me.active_role }, r.label));
      select.addEventListener('change', async () => {
        try {
          store.me = await api.post('/me/role', { role: select.value });
          navigate(defaultRoute());
        } catch (e) {
          toast(friendly(e), true);
        }
      });
      right.append(select);
    }
    right.append(
      h('button', { class: 'btn ghost icon-btn', type: 'button', title: `Выйти (${me.name})`, 'aria-label': 'Выйти', onclick: logout }, icon('logout')),
    );
  } else {
    right.append(h('a', { class: 'btn sm primary', href: '#/login' }, 'Войти'));
  }
    if (isManager()) {
      right.prepend(h('a', { class: 'btn sm ghost', href: '#/docs', title: 'Документация' }, 'Документация'));
    }
    right.prepend(themeToggleButton());
  const name = store.info ? store.info.name : '';
  return h(
    'header',
    { class: 'header' },
    h('a', { class: 'brand', href: '#/home' }, brandMark(store.info), h('span', { class: 'brand-name' }, name)),
    nav,
    h('div', { class: 'header-spacer' }),
    right,
  );
}

function bottomNav(route, sub = '') {
  if (isHomeGuest(route)) return null;
  let items = NAV[activeRole()] || NAV.client;
  if (activeRole() === 'manager') {
    items = items.filter((i) => !i.ownerOnly || isOwner());
  }
  return h(
    'nav',
    { class: 'nav-bottom', 'aria-label': 'Разделы' },
    items.map((i) => h('a', { href: `#/${i.route}`, class: navRouteActive(i.route, route, sub) ? 'active' : '' }, icon(i.icon), h('span', null, i.label))),
  );
}

async function logout() {
  await api.post('/auth/logout');
  store.me = { authenticated: false };
  navigate('home');
}

async function render() {
  const token = ++renderToken;
  if (cleanup) {
    cleanup();
    cleanup = null;
  }
  let { route, sub } = parseHash();
  if (isManager() && route === 'schedule-rules') {
    location.replace('#/dashboard/rules');
    return;
  }
  if (isManager() && route === 'team') {
    sessionStorage.setItem('beaty.dashScroll', 'dash-team');
    location.replace('#/dashboard');
    return;
  }
  if (isManager() && route === 'services') {
    sessionStorage.setItem('beaty.dashScroll', 'dash-services');
    location.replace('#/dashboard');
    return;
  }
  if (isManager() && route === 'messages') {
    sessionStorage.setItem('beaty.dashScroll', 'dash-messages');
    location.replace('#/dashboard');
    return;
  }
  let def = ROUTES[route];
  if (!def || !def.roles.includes(activeRole())) {
    route = defaultRoute();
    def = ROUTES[route];
    history.replaceState(null, '', `#/${route}`);
  }
  if (def.needsAuth && !store.me.authenticated) {
    route = 'login';
    def = ROUTES.login;
  }
  const shellCls = ['shell'];
  if (route === 'home') shellCls.push('shell--home');
  if (isHomeGuest(route)) shellCls.push('shell--home-guest');
  const main = h('main', { class: route === 'home' ? 'main main--profile' : 'main', id: 'main' });
  const nav = bottomNav(route, sub);
  clear(app).append(h('div', { class: shellCls.join(' ') }, header(route, sub), main, nav));
  if (store.info?.subscription_banner) {
    const b = store.info.subscription_banner;
    main.append(
      h(
        'div',
        { class: `banner banner--${b.level || 'warning'}` },
        b.text,
        b.cta_route ? h('a', { class: 'btn sm', href: `#/${b.cta_route}` }, 'Подписка') : null,
      ),
    );
  } else if (store.info && store.info.read_only) {
    main.append(h('div', { class: 'banner' }, 'Подписка неактивна: сервис работает в режиме просмотра.'));
  }
  try {
    const node = await def.view(sub);
    if (token !== renderToken) {
      if (node && node.cleanup) node.cleanup();
      return;
    }
    if (node) {
      main.append(node);
      cleanup = node.cleanup || null;
      if (typeof node.afterMount === 'function') {
        await node.afterMount();
      }
    }
  } catch (e) {
    if (token !== renderToken) return;
    if (e.status === 401) {
      store.me = { authenticated: false };
      navigate('login');
      return;
    }
    main.append(h('div', { class: 'empty card' }, h('div', { class: 'big' }, '⚠️'), h('h3', null, 'Не удалось загрузить'), h('p', null, friendly(e))));
  }
  window.scrollTo({ top: 0 });
}

async function boot() {
  applyTheme(resolveInitialTheme());
  ensureAppGlow();
  if (!tenantId) {
    app.textContent = 'Откройте ссылку вашего салона.';
    return;
  }
  try {
    await loadInfo();
  } catch {
    app.append(h('div', { class: 'main' }, h('div', { class: 'empty card' }, h('div', { class: 'big' }, '🔍'), h('h3', null, 'Салон не найден'), h('p', null, 'Проверьте адрес ссылки.'))));
    return;
  }
  applyBrand();
  if (isTelegramWebApp()) {
    prepareTelegramChrome();
    const initData = telegramInitData();
    if (initData) {
      try {
        await api.post('/auth/telegram', { init_data: initData });
      } catch (e) {
        toast(friendly(e), true);
      }
    }
  }
  await loadMe();
  window.addEventListener('hashchange', render);
  render();
}

boot();
