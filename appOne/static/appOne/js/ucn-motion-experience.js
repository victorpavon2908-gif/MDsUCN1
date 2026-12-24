/* MDsUCN Motion Experience: animaciones discretas y accesibles en todo el sistema */
(function(){
  'use strict';
  const root=document.documentElement;
  const reduce=()=>root.dataset.ucnMotion==='reduced'||(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  function init(){
    root.classList.add('ucn-motion-ready');
    if(reduce())return;

    // Animar componentes concretos; nunca contenedores estructurales ni capas/modales
    // que puedan ocupar toda la ventana y dejar la interfaz aparentemente negra.
    const selectors=[
      '.settings-card','.settings-section','.act-panel','.login-form','.registro-form',
      '.table-responsive','.header-pagina','.tabs-container',
      '.tab-pane.active .card-pro','.tab-pane.active .empty-state'
    ].join(',');
    const excluded='.modal-backdrop,.modal-container,.tab-pane:not(.active),.sidebar,.topbar,.main-wrapper,.content-body,.dashboard-content,.main-content';
    const nodes=Array.from(document.querySelectorAll(selectors))
      .filter(el=>!el.closest('.ucn-install-guide')&&!el.matches(excluded)&&!el.closest(excluded));

    if('IntersectionObserver'in window){
      const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
        if(entry.isIntersecting){
          entry.target.classList.add('ucn-is-visible');
          observer.unobserve(entry.target);
        }
      }),{threshold:.04,rootMargin:'0px 0px -20px 0px'});
      nodes.forEach(el=>{el.classList.add('ucn-motion-reveal');observer.observe(el);});
    }else nodes.forEach(el=>el.classList.add('ucn-is-visible'));

    document.addEventListener('click',event=>{
      const target=event.target.closest('button,.act-btn,.btn,.button,.ucn-install-app');
      if(!target||target.disabled||target.type==='submit'&&target.closest('form')?.dataset.noRipple==='true')return;
      if(target.closest('.sidebar,.settings-sidebar,.modal-backdrop'))return;
      const rect=target.getBoundingClientRect(),size=Math.max(rect.width,rect.height)*.7;
      const ripple=document.createElement('span');ripple.className='ucn-motion-ripple';
      ripple.style.width=ripple.style.height=size+'px';
      ripple.style.left=(event.clientX-rect.left-size/2)+'px';
      ripple.style.top=(event.clientY-rect.top-size/2)+'px';
      if(getComputedStyle(target).position==='static')target.style.position='relative';
      target.style.overflow='hidden';target.appendChild(ripple);
      window.setTimeout(()=>ripple.remove(),600);
    },{passive:true});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();
