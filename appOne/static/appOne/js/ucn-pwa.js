(() => {
  'use strict';
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/service-worker.js', { scope: '/' })
        .catch(error => console.warn('No se pudo registrar MDsUCN como PWA:', error));
    });
  }
  const installButton=document.getElementById('ucnInstallApp');
  const openGuide=document.getElementById('ucnOpenInstallGuide');
  const guide=document.getElementById('ucnInstallGuide');
  const closeGuide=document.getElementById('ucnCloseInstallGuide');
  const iosHint=document.getElementById('ucnInstallIosHint');
  const isIOS=/iphone|ipad|ipod/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
  const isStandalone=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true;
  let installPrompt=null;
  function showGuide(){if(!guide)return;guide.classList.add('is-open');guide.setAttribute('aria-hidden','false');document.body.style.overflow='hidden';closeGuide?.focus();}
  function hideGuide(){if(!guide)return;guide.classList.remove('is-open');guide.setAttribute('aria-hidden','true');document.body.style.overflow='';openGuide?.focus();}
  openGuide?.addEventListener('click',showGuide);
  closeGuide?.addEventListener('click',hideGuide);
  guide?.querySelectorAll('[data-close-install-guide]').forEach(el=>el.addEventListener('click',hideGuide));
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&guide?.classList.contains('is-open'))hideGuide();});
  if(isStandalone){if(installButton)installButton.hidden=true;const label=openGuide?.querySelector('span');if(label)label.textContent='App instalada';}
  else if(isIOS&&iosHint){iosHint.hidden=false;}
  window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();installPrompt=event;if(installButton)installButton.hidden=false;});
  installButton?.addEventListener('click',async()=>{
    if(installPrompt){installPrompt.prompt();const choice=await installPrompt.userChoice;installPrompt=null;installButton.hidden=true;if(choice?.outcome==='accepted'){const label=installButton.querySelector('span');if(label)label.textContent='Instalación iniciada';}}
    else if(isIOS){if(iosHint)iosHint.hidden=false;}
    else {const hint=document.getElementById('ucnInstallPlatformHint');if(hint)hint.hidden=false;else alert('En Android, abre el menú ⋮ de Chrome y selecciona «Instalar aplicación» o «Añadir a pantalla principal». Asegúrate de usar MDsUCN mediante una conexión HTTPS.');}
  });
  window.addEventListener('appinstalled',()=>{if(installButton)installButton.hidden=true;installPrompt=null;const label=openGuide?.querySelector('span');if(label)label.textContent='App instalada';});
})();