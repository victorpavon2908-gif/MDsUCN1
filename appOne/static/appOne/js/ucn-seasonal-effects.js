(() => {
  'use strict';
  const root=document.documentElement;
  const themes={
    christmas:{symbols:['❄','❅','✦','✧'],accent:'christmas'},
    newyear:{symbols:['✦','✧','✨','★'],accent:'newyear'},
    valentines:{symbols:['♥','♡','✿','✧'],accent:'valentines'},
    easter:{symbols:['✿','❀','✧','🌸'],accent:'easter'},
    mothers:{symbols:['❀','✿','♡','✧'],accent:'mothers'},
    patriotic:{symbols:['✦','✧','❖','★'],accent:'patriotic'},
    halloween:{symbols:['✧','☾','·','✦'],accent:'halloween'}
  };
  let current='',stopTimer=null;
  function node(tag,className,text){const el=document.createElement(tag);el.className=className;if(text)el.textContent=text;return el;}
  function decorate(){
    const season=root.dataset.ucnSeason||'none';
    const reduced=root.dataset.ucnMotion==='reduced'||window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if(season===current&&!reduced)return;
    current=season;
    if(stopTimer){window.clearTimeout(stopTimer);stopTimer=null;}
    document.querySelector('.ucn-seasonal-effects')?.remove();
    document.body.classList.remove('ucn-seasonal-active');
    if(season==='none'||reduced||!themes[season])return;
    const theme=themes[season];
    const effects=node('div','ucn-seasonal-effects');
    effects.setAttribute('aria-hidden','true');
    const total=season==='christmas'?34:22;
    for(let i=0;i<total;i++){
      const flake=node('span','ucn-float-particle',theme.symbols[i%theme.symbols.length]);
      flake.style.left=(Math.random()*100)+'%';
      flake.style.setProperty('--fall-duration',(11+Math.random()*16)+'s');
      flake.style.setProperty('--fall-delay',(-Math.random()*24)+'s');
      flake.style.setProperty('--drift',(Math.random()*100-50)+'px');
      flake.style.setProperty('--particle-size',(10+Math.random()*15)+'px');
      effects.appendChild(flake);
    }
    for(let i=0;i<12;i++){
      const glint=node('span','ucn-floating-glint','✧');
      glint.style.left=(4+Math.random()*92)+'%';
      glint.style.top=(8+Math.random()*82)+'%';
      glint.style.setProperty('--glint-delay',(-Math.random()*4)+'s');
      effects.appendChild(glint);
    }
    document.body.appendChild(effects);
    document.body.classList.add('ucn-seasonal-active');
    stopTimer=window.setTimeout(()=>{
      document.querySelector('.ucn-seasonal-effects')?.remove();
      document.body.classList.remove('ucn-seasonal-active');
      stopTimer=null;
    },120000);
  }
  function init(){
    decorate();
    new MutationObserver(decorate).observe(root,{attributes:true,attributeFilter:['data-ucn-season','data-ucn-motion']});
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)decorate();});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();