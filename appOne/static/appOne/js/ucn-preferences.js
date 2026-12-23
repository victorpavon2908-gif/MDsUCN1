(() => {
  'use strict';
  const KEY = 'mdsucn-settings-preferences';
  const defaults = { theme: 'light', density: 'comfortable', motion: 'normal' };

  function read() {
    try {
      const value = JSON.parse(localStorage.getItem(KEY) || '{}');
      return {
        theme: value.theme === 'dark' ? 'dark' : defaults.theme,
        density: value.density === 'compact' ? 'compact' : defaults.density,
        motion: value.motion === 'reduced' ? 'reduced' : defaults.motion
      };
    } catch (_) {
      return { ...defaults };
    }
  }

  function apply() {
    const preferences = read();
    const root = document.documentElement;
    root.dataset.ucnTheme = preferences.theme;
    root.dataset.ucnDensity = preferences.density;
    root.dataset.ucnMotion = preferences.motion;
    root.classList.toggle('ucn-theme-dark', preferences.theme === 'dark');
    root.classList.toggle('ucn-density-compact', preferences.density === 'compact');
    root.classList.toggle('ucn-motion-reduced', preferences.motion === 'reduced');
    document.body?.classList.toggle('settings-dark', preferences.theme === 'dark');
    document.body?.classList.toggle('settings-compact', preferences.density === 'compact');
    document.querySelectorAll('[data-setting-preference]').forEach((button) => {
      const key = button.dataset.settingPreference;
      button.setAttribute('aria-pressed', String(preferences[key] === button.dataset.value));
    });
  }

  window.UCNPreferences = {
    key: KEY,
    get: read,
    apply,
    set(name, value) {
      if (!Object.prototype.hasOwnProperty.call(defaults, name)) return;
      const next = { ...read(), [name]: value };
      localStorage.setItem(KEY, JSON.stringify(next));
      apply();
    },
    reset() {
      localStorage.removeItem(KEY);
      apply();
    }
  };

  apply();
  document.addEventListener('DOMContentLoaded', apply);
  window.addEventListener('storage', (event) => {
    if (event.key === KEY) apply();
  });
})();