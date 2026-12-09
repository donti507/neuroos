(() => {
  const root = document.documentElement;
  const key = 'neuroos-theme';
  let preference;
  try { preference = localStorage.getItem(key); } catch {}
  if (!['light', 'dark'].includes(preference)) preference = null;

  function apply() {
    const theme = preference ?? 'dark';
    const changed = root.dataset.theme !== theme;
    root.dataset.theme = theme;
    const toggle = document.querySelector('[data-theme-toggle]');
    if (toggle) {
      toggle.setAttribute('aria-pressed', String(theme === 'dark'));
      toggle.querySelector('span').textContent = theme === 'dark' ? 'Dark' : 'Light';
    }
    if (changed) window.dispatchEvent(new Event('neuroos-theme'));
  }

  apply();
  document.addEventListener('DOMContentLoaded', () => {
    apply();
    document.querySelector('[data-theme-toggle]').addEventListener('click', () => {
      preference = root.dataset.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem(key, preference); } catch {}
      apply();
    });
  });
})();
