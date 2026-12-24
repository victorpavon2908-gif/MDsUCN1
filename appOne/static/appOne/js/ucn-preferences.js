(() => {
  'use strict';
  const KEY='mdsucn-settings-preferences';
  const seasons=['christmas','newyear','valentines','easter','mothers','patriotic','halloween'];
  const defaults={theme:'light',density:'comfortable',motion:'normal',seasonMode:'auto',season:'christmas',seasonRanges:{}};
  let globalSeasonConfig={mode:'auto',season:'christmas',ranges:{},can_manage:false};
  const GLOBAL_URL='/api/ambientacion-global/';
  const names={christmas:'Navidad',newyear:'Año Nuevo',valentines:'San Valentín',easter:'Semana Santa',mothers:'Día de las Madres',patriotic:'Fiestas Patrias',halloween:'Halloween'};
  const pad=n=>String(n).padStart(2,'0');
  const iso=d=>`${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
  function easterDate(year){const a=year%19,b=Math.floor(year/100),d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),h=(19*a+b-d-g+15)%30,i=Math.floor((year%100)/4),k=year%100%4,l=(32+2*e+2*i-h-k)%7,m=Math.floor((a+11*h+22*l)/451),month=Math.floor((h+l-7*m+114)/31),day=(h+l-7*m+114)%31+1;return new Date(year,month-1,day);}
  function defaultsRanges(year=new Date().getFullYear()){
    const easter=easterDate(year), start=new Date(easter), end=new Date(easter);start.setDate(start.getDate()-7);end.setDate(end.getDate()+1);
    return {christmas:{start:`${year}-12-01`,end:`${year}-12-26`},newyear:{start:`${year}-12-27`,end:`${year+1}-01-03`},valentines:{start:`${year}-02-01`,end:`${year}-02-14`},easter:{start:iso(start),end:iso(end)},mothers:{start:`${year}-05-01`,end:`${year}-05-30`},patriotic:{start:`${year}-09-01`,end:`${year}-09-15`},halloween:{start:`${year}-10-15`,end:`${year}-10-31`}};
  }
  function read(){try{const v=JSON.parse(localStorage.getItem(KEY)||'{}');return {...defaults,...v,seasonRanges:v.seasonRanges&&typeof v.seasonRanges==='object'?v.seasonRanges:{}};}catch(_){return {...defaults};}}
  function validRange(range){return range&&/^\d{4}-\d{2}-\d{2}$/.test(range.start||'')&&/^\d{4}-\d{2}-\d{2}$/.test(range.end||'')&&range.start<=range.end;}
  function activeSeason(p=read(),now=new Date()){
    const mode=globalSeasonConfig.mode||'auto', selected=globalSeasonConfig.season||'christmas';
    if(mode==='off')return 'none';
    if(mode==='manual')return seasons.includes(selected)?selected:'none';
    const year=now.getFullYear(), today=iso(now), current=defaultsRanges(year), previous=defaultsRanges(year-1);
    for(const key of ['newyear',...seasons.filter(item=>item!=='newyear')]){const range=globalSeasonConfig.ranges?.[key]||current[key]||previous[key];const candidates=globalSeasonConfig.ranges?.[key]?[range]:[current[key],previous[key]];if(candidates.some(item=>validRange(item)&&today>=item.start&&today<=item.end))return key;}
    return 'none';
  }
  function apply(){
    const p=read(),root=document.documentElement,active=activeSeason(p);
    root.dataset.ucnTheme=p.theme==='dark'?'dark':'light';root.dataset.ucnDensity=p.density==='compact'?'compact':'comfortable';root.dataset.ucnMotion=p.motion==='reduced'?'reduced':'normal';root.dataset.ucnSeason=active;
    root.classList.toggle('ucn-theme-dark',p.theme==='dark');root.classList.toggle('ucn-density-compact',p.density==='compact');root.classList.toggle('ucn-motion-reduced',p.motion==='reduced');
    document.body?.classList.toggle('settings-dark',p.theme==='dark');document.body?.classList.toggle('settings-compact',p.density==='compact');
    document.querySelectorAll('[data-setting-preference]').forEach(b=>b.setAttribute('aria-pressed',String(p[b.dataset.settingPreference]===b.dataset.value)));
    updateAtmosphere(active,p.motion);
  }
  let particleLayer=null,loadedParticleSeason=null;
  const seasonalSymbols={
    christmas:['❄','✦','❅','🎄','🎁','⭐'],newyear:['✦','✧','★','🎉','✨','🥂'],valentines:['♥','♡','✿','💗','💞','🌹'],
    easter:['✿','❀','✧','🐰','🥚','🌷'],mothers:['❀','✿','♡','🌸','💐','🦋'],patriotic:['✦','✧','❖','🇳🇮','⭐','🎊'],
    halloween:['✧','✦','☾','🎃','🦇','👻']
  };
  function updateAtmosphere(active,motion){
    if(!document.body)return;
    if(!particleLayer){
      particleLayer=document.createElement('div');
      particleLayer.id='ucn-seasonal-atmosphere';
      particleLayer.setAttribute('aria-hidden','true');
      document.body.appendChild(particleLayer);
    }
    if(motion==='reduced'||active==='none'||window.matchMedia('(prefers-reduced-motion: reduce)').matches){
      particleLayer.hidden=true;particleLayer.replaceChildren();loadedParticleSeason=null;return;
    }
    particleLayer.hidden=false;
    if(loadedParticleSeason===active&&particleLayer.childElementCount)return;
    particleLayer.replaceChildren();
    const symbols=seasonalSymbols[active]||seasonalSymbols.christmas;
    const count=active==='christmas'?58:42;
    for(let i=0;i<count;i++){
      const item=document.createElement('span');
      item.className='ucn-season-particle';
      item.textContent=symbols[i%symbols.length];
      item.style.left=(2+Math.random()*96)+'%';
      item.style.animationDelay=(-Math.random()*18)+'s';
      item.style.animationDuration=(13+Math.random()*13)+'s';
      item.style.fontSize=(active==='christmas'?15:16+Math.random()*10)+'px';
      item.style.opacity=(.48+Math.random()*.42).toFixed(2);
      particleLayer.appendChild(item);
    }
    const sparkleCount=active==='christmas'?18:12;
    for(let i=0;i<sparkleCount;i++){
      const sparkle=document.createElement('i');sparkle.className='ucn-season-sparkle';
      sparkle.textContent='✧';sparkle.style.left=(3+Math.random()*94)+'%';
      sparkle.style.top=(5+Math.random()*88)+'%';sparkle.style.animationDelay=(-Math.random()*4)+'s';
      sparkle.style.fontSize=(10+Math.random()*13)+'px';particleLayer.appendChild(sparkle);
    }
    loadedParticleSeason=active;
  }

  async function saveGlobalConfig(patch){
    if(!globalSeasonConfig.can_manage)return false;
    const payload={mode:globalSeasonConfig.mode,season:globalSeasonConfig.season,ranges:globalSeasonConfig.ranges,...patch};
    try{
      const response=await fetch(GLOBAL_URL,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest','X-CSRFToken':getCookie('csrftoken')},body:JSON.stringify(payload)});
      const data=await response.json();if(!response.ok||!data.success)throw new Error(data.message||'No se pudo guardar la ambientación global.');
      globalSeasonConfig={mode:data.mode,season:data.season,ranges:data.ranges||{},can_manage:true};apply();window.dispatchEvent(new CustomEvent('ucn-global-season-updated'));return true;
    }catch(error){window.dispatchEvent(new CustomEvent('ucn-global-season-error',{detail:error.message}));return false;}
  }
  function getCookie(name){const row=document.cookie.split('; ').find(item=>item.startsWith(name+'='));return row?decodeURIComponent(row.slice(name.length+1)):'';}
  async function loadGlobalConfig(){
    try{const response=await fetch(GLOBAL_URL,{credentials:'same-origin',headers:{'X-Requested-With':'XMLHttpRequest'}});if(!response.ok)return;const data=await response.json();if(data.success){globalSeasonConfig={mode:data.mode,season:data.season,ranges:data.ranges||{},can_manage:!!data.can_manage};apply();window.dispatchEvent(new CustomEvent('ucn-global-season-loaded'));}}catch(_){/* Mantener configuración local predeterminada si la API no está disponible. */}
  }

  window.UCNPreferences={
    key:KEY,get:read,getActiveSeason:()=>activeSeason(),getSeasonNames:()=>({...names}),getDefaultRanges:defaultsRanges,apply,
    getGlobalSeasonConfig:()=>({...globalSeasonConfig,ranges:{...globalSeasonConfig.ranges}}),
    set(name,value){
      if(['theme','density','motion'].includes(name)){const next={...read(),[name]:value};localStorage.setItem(KEY,JSON.stringify(next));apply();return Promise.resolve(true);}
      if(name==='seasonMode'&&!['auto','manual','off'].includes(value))return Promise.resolve(false);
      if(name==='season'&&!seasons.includes(value))return Promise.resolve(false);
      return saveGlobalConfig({[name==='seasonMode'?'mode':'season']:value});
    },
    setSeasonRange(name,start,end){if(!seasons.includes(name)||!validRange({start,end}))return Promise.resolve(false);return saveGlobalConfig({ranges:{...globalSeasonConfig.ranges,[name]:{start,end}}});},
    resetSeasonRanges(){return saveGlobalConfig({ranges:{}});},
    reset(){localStorage.removeItem(KEY);apply();}
  };
  apply();
  loadGlobalConfig();
  document.addEventListener('DOMContentLoaded',apply);
  window.setInterval(()=>{const before=document.documentElement.dataset.ucnSeason;apply();if(before!==document.documentElement.dataset.ucnSeason)window.dispatchEvent(new CustomEvent('ucn-season-change'));},60000);
  window.addEventListener('storage',e=>{if(e.key===KEY)apply();});
})();