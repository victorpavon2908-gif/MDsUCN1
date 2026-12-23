(() => {
  'use strict';
  const KEY = 'mdsucn-settings-preferences';
  const defaults = { theme: 'light', density: 'comfortable', motion: 'normal', seasonMode: 'auto', season: 'christmas' };
  const seasons = ['christmas', 'newyear', 'valentines', 'easter', 'mothers', 'patriotic', 'halloween'];
  function easterDate(year) {
    const a=year%19,b=Math.floor(year/100),d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),h=(19*a+b-d-g+15)%30,i=Math.floor((year%100)/4),k=year%100%4,l=(32+2*e+2*i-h-k)%7,m=Math.floor((a+11*h+22*l)/451),month=Math.floor((h+l-7*m+114)/31),day=(h+l-7*m+114)%31+1;
    return new Date(year,month-1,day);
  }
  function automaticSeason(now = new Date()) {
    const y=now.getFullYear(), m=now.getMonth()+1, d=now.getDate();
    if ((m===12 && d>=27) || (m===1 && d<=3)) return 'newyear';
    if ((m===12 && d>=1) || (m===1 && d<=6)) return 'christmas';
    if (m===2 && d<=14) return 'valentines';
    if (m===5 && d>=1 && d<=30) return 'mothers';
    if (m===9 && d>=1 && d<=15) return 'patriotic';
    if (m===10 && d>=15) return 'halloween';
    const easter=easterDate(y), start=new Date(easter); start.setDate(easter.getDate()-7); const end=new Date(easter); end.setDate(easter.getDate()+1);
    if (now>=start && now<=end) return 'easter';
    return 'none';
  }
  function activeSeason(p=read()) { return p.seasonMode==='off' ? 'none' : p.seasonMode==='manual' ? (seasons.includes(p.season)?p.season:'none') : automaticSeason(); }

  function read() {
    try {
      const value = JSON.parse(localStorage.getItem(KEY) || '{}');
      return {
        theme: value.theme === 'dark' ? 'dark' : defaults.theme,
        density: value.density === 'compact' ? 'compact' : defaults.density,
        motion: value.motion === 'reduced' ? 'reduced' : defaults.motion,
        seasonMode: ['auto','manual','off'].includes(value.seasonMode) ? value.seasonMode : defaults.seasonMode,
        season: seasons.includes(value.season) ? value.season : defaults.season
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
    root.dataset.ucnSeason = activeSeason(preferences);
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
    getActiveSeason: () => activeSeason(),
    apply,
    set(name, value) {
      if (!Object.prototype.hasOwnProperty.call(defaults, name)) return;
      if (name === 'seasonMode' && !['auto','manual','off'].includes(value)) return;
      if (name === 'season' && !seasons.includes(value)) return;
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
  document.addEventListener('DOMContentLoaded', () => {
    apply();
    const layer=document.createElement('div'); layer.className='ucn-seasonal-atmosphere'; layer.setAttribute('aria-hidden','true');
    for(let i=0;i<14;i++){const particle=document.createElement('span');particle.className='ucn-season-particle';particle.style.left=`${(i*7.31)%96}%`; particle.style.animationDelay=`-${i*0.83}s`; particle.style.animationDuration=`${11+(i%6)*1.2}s`; layer.appendChild(particle);}
    document.body.appendChild(layer);
  });
  window.setInterval(() => { const before=document.documentElement.dataset.ucnSeason; apply(); if(before!==document.documentElement.dataset.ucnSeason) window.dispatchEvent(new CustomEvent('ucn-season-change')); }, 60000);
  window.addEventListener('storage', (event) => {
    if (event.key === KEY) apply();
  });
})();