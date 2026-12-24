(() => {
  'use strict';
  const root=document.documentElement;
  const themes={
    christmas:{symbols:['❄','❅','✦','✧'],ornaments:['🎄','🔔','⭐','🎁','❄'],accent:'christmas'},
    newyear:{symbols:['✦','✧','✨','★'],ornaments:['🎉','✨','🥂','⭐','🎊'],accent:'newyear'},
    valentines:{symbols:['♥','♡','✿','✧'],ornaments:['💗','🌹','💕','♡','💞'],accent:'valentines'},
    easter:{symbols:['✿','❀','✧','🌸'],ornaments:['🐰','🥚','🌷','🦋','🌼'],accent:'easter'},
    mothers:{symbols:['❀','✿','♡','✧'],ornaments:['🌸','💐','🦋','🌷','💗'],accent:'mothers'},
    patriotic:{symbols:['✦','✧','❖','★'],ornaments:['🇳🇮','⭐','🎊','✦','🇳🇮'],accent:'patriotic'},
    halloween:{symbols:['✧','☾','·','✦'],ornaments:['🎃','🦇','👻','🕸️','🕷️'],accent:'halloween'}
  };
  let current='';
  function node(tag,className,text){const el=document.createElement(tag);el.className=className;if(text)el.textContent=text;return el;}
  function decorate(){
    const season=root.dataset.ucnSeason||'none';
    const reduced=root.dataset.ucnMotion==='reduced'||window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if(season===current&&!reduced)return;
    current=season;
    document.querySelector('.ucn-seasonal-trim')?.remove();
    document.querySelector('.ucn-seasonal-effects')?.remove();
    document.body.classList.remove('ucn-seasonal-active');
    if(season==='none'||reduced||!themes[season])return;
    const theme=themes[season],trim=node('div','ucn-seasonal-trim');
    trim.setAttribute('aria-hidden','true');
    const wire=node('span','ucn-seasonal-wire');trim.appendChild(wire);
    theme.ornaments.forEach((symbol,index)=>{
      const hanger=node('span','ucn-hanging-ornament',symbol);
      hanger.style.setProperty('--ornament-index',index);
      hanger.style.setProperty('--swing-delay',(-index*.42)+'s');
      trim.appendChild(hanger);
    });
    document.body.appendChild(trim);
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
  }
  function init(){
    decorate();
    new MutationObserver(decorate).observe(root,{attributes:true,attributeFilter:['data-ucn-season','data-ucn-motion']});
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)decorate();});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();