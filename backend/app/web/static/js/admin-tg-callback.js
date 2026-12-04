/* Global callback for Telegram Login Widget on /admin/ (no inline script — CSP). */
window.onAdminTelegramAuth = function (user) {
  window.__adminPendingTg = user;
  window.dispatchEvent(new CustomEvent('admin-tg-auth', { detail: user }));
};