/* Resolve the preference before the stylesheet paints the page. */
(() => {
  const key = 'portfolio-theme';
  const valid = value => ['system', 'dark', 'light'].includes(value);

  function apply(preference) {
    const theme = preference === 'light' ? 'light' : 'dark';
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.themePreference = preference;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = theme === 'dark' ? '#171717' : '#d9e7e8';
  }

  let saved;
  try { saved = localStorage.getItem(key); } catch {}
  apply(valid(saved) ? saved : 'system');

  window.setPortfolioTheme = value => {
    if (!valid(value)) return;
    apply(value);
    try { localStorage.setItem(key, value); } catch {}
  };

  window.addEventListener('storage', event => {
    if (event.key !== key) return;
    const preference = valid(event.newValue) ? event.newValue : 'system';
    apply(preference);
    document.querySelectorAll('[data-theme-select]').forEach(select => {
      select.value = preference;
    });
  });
})();
