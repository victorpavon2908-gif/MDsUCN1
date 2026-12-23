(() => {
    const content = document.getElementById('contenido-config');
    const navigation = document.querySelector('.settings-nav');
    const status = document.getElementById('configRequestStatus');
    const pageTitle = document.getElementById('tituloPagina');
    const sidebar = document.getElementById('settingsSidebar');
    const overlay = document.getElementById('settingsOverlay');
    const labels = new Map(
        Array.from(document.querySelectorAll('[data-modulo]')).map((link) => [
            link.dataset.modulo,
            link.querySelector('span')?.textContent.trim() || 'Configuración'
        ])
    );
    let currentModule = 'inicio';
    let loadController = null;
    const preferenceKey = 'mdsucn-settings-preferences';
    function readPreferences() { try { return JSON.parse(localStorage.getItem(preferenceKey) || '{}'); } catch (_) { return {}; } }
    function applyPreferences() { const p = readPreferences(); if (window.UCNPreferences) window.UCNPreferences.apply(); else { document.body.classList.toggle('settings-dark', p.theme === 'dark'); document.body.classList.toggle('settings-compact', p.density === 'compact'); } }
    function syncPreferenceButtons(root) {
        const p=readPreferences();
        const globalSeason=window.UCNPreferences?.getGlobalSeasonConfig?.()||{mode:'auto',season:'christmas',ranges:{},can_manage:false};
        root.querySelectorAll('[data-setting-preference]').forEach(button=>{const key=button.dataset.settingPreference;const fallback=key==='theme'?'light':key==='density'?'comfortable':'normal';button.setAttribute('aria-pressed',String((p[key]||fallback)===button.dataset.value));});
        root.querySelectorAll('[data-season-setting]').forEach(select=>{select.value=select.dataset.seasonSetting==='seasonMode'?globalSeason.mode:globalSeason.season;select.disabled=!globalSeason.can_manage;});
        const mode=globalSeason.mode||'auto';
        const choice=root.querySelector('[data-season-setting="season"]');const label=root.querySelector('[data-season-choice-label]');
        if(choice)choice.disabled=!globalSeason.can_manage||mode==='off';if(label)label.hidden=mode==='off';
        const statusText=root.querySelector('[data-season-status]');
        if(statusText)statusText.textContent=mode==='auto'?'Motor automático: calendario y efectos según las fechas configuradas.':mode==='manual'?'Vista previa activa: se muestra la temporada seleccionada.':'Efectos estacionales desactivados.';
        const defaults=window.UCNPreferences?.getDefaultRanges?.()||{};
        root.querySelectorAll('[data-season-date]').forEach(input=>{const season=input.dataset.seasonDate,edge=input.dataset.dateEdge;const range=globalSeason.ranges?.[season]||defaults[season];if(range)input.value=range[edge]||'';input.disabled=!globalSeason.can_manage||mode==='off';});
        root.querySelectorAll('[data-season-range]').forEach(card=>card.classList.toggle('is-disabled',!globalSeason.can_manage||mode==='off'));
        root.querySelectorAll('[data-season-reset-dates]').forEach(button=>button.disabled=!globalSeason.can_manage);
        const permission=root.querySelector('[data-season-permission]');if(permission)permission.textContent=globalSeason.can_manage?'Cambios compartidos para todos los usuarios de MDsUCN.':'Solo el superusuario puede modificar esta configuración global.';
    }
    applyPreferences();


    function setStatus(message, state = 'info') {
        status.textContent = message;
        status.dataset.state = state;
        status.hidden = !message;
    }

    function renderIcons(root) {
        if (window.MDsUI) {
            window.MDsUI.convertIcons(root);
        } else if (window.lucide) {
            window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } });
        }
    }

    function filterAdministrators() {
        const list = content.querySelector('[data-admin-list]');
        if (!list) return;
        const search = (content.querySelector('[data-admin-search]')?.value || '').trim().toLocaleLowerCase('es');
        const state = content.querySelector('[data-admin-status]')?.value || 'todos';
        const cards = Array.from(list.querySelectorAll('[data-admin-card]'));
        let visible = 0;
        cards.forEach((card) => {
            const matchesSearch = card.dataset.adminSearch.includes(search);
            const matchesState = state === 'todos' || card.dataset.adminStatus === state;
            const show = matchesSearch && matchesState;
            card.hidden = !show;
            if (show) visible += 1;
        });
        const resultCount = content.querySelector('[data-admin-results]');
        if (resultCount) resultCount.textContent = `${visible} de ${cards.length} administradores`;
        const emptyState = content.querySelector('[data-admin-no-results]');
        if (emptyState) emptyState.hidden = visible > 0 || cards.length === 0;
    }

    function renderError(message) {
        const box = document.createElement('div');
        box.className = 'settings-error';
        const icon = document.createElement('i');
        icon.className = 'ri-error-warning-line';
        const title = document.createElement('h2');
        title.textContent = 'No se pudo cargar esta sección';
        const detail = document.createElement('p');
        detail.textContent = message;
        const retry = document.createElement('button');
        retry.className = 'settings-button settings-button--primary';
        retry.type = 'button';
        retry.dataset.settingsRetry = '';
        retry.textContent = 'Intentar de nuevo';
        box.append(icon, title, detail, retry);
        content.replaceChildren(box);
        renderIcons(content);
    }

    async function loadModule(module, options = {}) {
        const target = labels.has(module) ? module : 'inicio';
        currentModule = target;
        document.querySelectorAll('[data-modulo]').forEach((link) => {
            const active = link.dataset.modulo === target;
            link.classList.toggle('is-active', active);
            if (active) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        });
        pageTitle.textContent = labels.get(target) || 'Configuración';
        document.title = `${pageTitle.textContent} | Configuración`;

        if (options.updateHistory) {
            const url = new URL(window.location.href);
            url.searchParams.set('tab', target);
            window.history.pushState({ tab: target }, '', url);
        }

        if (loadController) loadController.abort();
        loadController = new AbortController();
        content.setAttribute('aria-busy', 'true');
        content.innerHTML = '<div class="settings-loading"><span class="settings-spinner" aria-hidden="true"></span><p>Cargando sección…</p></div>';

        try {
            const response = await fetch(`/configuracion/${encodeURIComponent(target)}/`, {
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
                signal: loadController.signal
            });
            const type = response.headers.get('content-type') || '';
            if (type.includes('application/json')) {
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || data.message || 'No tienes acceso a esta sección.');
                throw new Error(data.error || data.message || 'La respuesta del servidor no contiene la sección.');
            }
            const html = await response.text();
            if (!response.ok) throw new Error(`El servidor respondió con el código ${response.status}.`);
            if (!html.trim()) throw new Error('El servidor devolvió una sección vacía.');
            content.innerHTML = html;
            renderIcons(content);
            syncPreferenceButtons(content);
            filterAdministrators();
            setStatus('');
        } catch (error) {
            if (error.name !== 'AbortError') {
                renderError(error.message || 'Ocurrió un error inesperado.');
            }
        } finally {
            content.setAttribute('aria-busy', 'false');
        }
        sidebar.classList.remove('is-open');
        overlay.hidden = true;
    }

    function navigateTo(module) {
        setStatus('');
        loadModule(module, { updateHistory: true });
    }

    navigation.addEventListener('click', (event) => {
        const link = event.target.closest('[data-modulo]');
        if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigateTo(link.dataset.modulo);
    });

    content.addEventListener('click', (event) => {
        const preference = event.target.closest('[data-setting-preference]');
        if (preference) { if (window.UCNPreferences) window.UCNPreferences.set(preference.dataset.settingPreference, preference.dataset.value); else { const p = readPreferences(); p[preference.dataset.settingPreference] = preference.dataset.value; localStorage.setItem(preferenceKey, JSON.stringify(p)); applyPreferences(); } syncPreferenceButtons(content); setStatus('Preferencia aplicada en todo el sistema y guardada en este navegador.', 'success'); return; }
        if (event.target.closest('[data-settings-reset]')) { if (window.UCNPreferences) window.UCNPreferences.reset(); else { localStorage.removeItem(preferenceKey); applyPreferences(); } syncPreferenceButtons(content); setStatus('Preferencias restauradas en todo el sistema.', 'success'); return; }

        const retry = event.target.closest('[data-settings-retry]');
        if (retry) {
            loadModule(currentModule);
            return;
        }
        const link = event.target.closest('[data-settings-tab]');
        if (link) {
            event.preventDefault();
            navigateTo(link.dataset.settingsTab);
        }
    });

    content.addEventListener('change',async(event)=>{const target=event.target;if(target.matches('[data-season-setting]')){const ok=await window.UCNPreferences?.set(target.dataset.seasonSetting,target.value);syncPreferenceButtons(content);setStatus(ok?'Ambientación global guardada para todos los usuarios.':'No se pudo guardar. Verifica tus permisos.',ok?'success':'error');return;}if(target.matches('[data-season-date]')){const card=target.closest('[data-season-range]'),startDate=card.querySelector('[data-date-edge="start"]')?.value,endDate=card.querySelector('[data-date-edge="end"]')?.value;if(!startDate||!endDate)return;if(startDate>endDate){target.setCustomValidity('La fecha inicial no puede ser posterior a la fecha final.');target.reportValidity();return;}target.setCustomValidity('');const ok=await window.UCNPreferences?.setSeasonRange(target.dataset.seasonDate,startDate,endDate);setStatus(ok?'Calendario global guardado para todos los usuarios.':'No se pudo guardar el calendario global.',ok?'success':'error');}});
    content.addEventListener('click',async(event)=>{if(!event.target.closest('[data-season-reset-dates]'))return;const ok=await window.UCNPreferences?.resetSeasonRanges();syncPreferenceButtons(content);setStatus(ok?'Calendario global restaurado.':'No se pudo restaurar el calendario global.',ok?'success':'error');});

    content.addEventListener('input', (event) => {
        if (event.target.matches('[data-admin-search]')) filterAdministrators();
    });
    content.addEventListener('change', (event) => {
        if (event.target.matches('[data-admin-status]')) filterAdministrators();
    });

    content.addEventListener('submit', async (event) => {
        const form = event.target.closest('form[data-config-ajax]');
        if (!form) return;
        event.preventDefault();
        setStatus('');
        const submittedModule = currentModule;
        const formData = new FormData(form);
        if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) return;
        if (
            formData.get('mantenimiento_activo') === 'on'
            && form.dataset.mantenimientoActivo === 'false'
            && !window.confirm('Activar el mantenimiento bloqueará el acceso al resto de usuarios. ¿Deseas continuar?')
        ) {
            return;
        }
        const submitButton = form.querySelector('[type="submit"]');
        if (submitButton) submitButton.disabled = true;

        try {
            const response = await fetch(form.action, {
                method: 'POST',
                body: formData,
                headers: { 'X-Requested-With': 'XMLHttpRequest' }
            });
            const type = response.headers.get('content-type') || '';
            if (type.includes('application/json')) {
                const data = await response.json();
                if (!response.ok || !data.success) {
                    throw new Error(data.message || data.error || 'No se pudieron guardar los cambios.');
                }
                setStatus(data.message || 'Cambios guardados correctamente.', 'success');
                if (currentModule === submittedModule) loadModule(submittedModule);
                return;
            }
            const html = await response.text();
            if (!html.trim()) throw new Error('El servidor devolvió una respuesta vacía.');
            if (currentModule === submittedModule) {
                content.innerHTML = html;
                renderIcons(content);
                filterAdministrators();
            }
            if (!response.ok) {
                setStatus('No se guardaron los cambios. Revisa los errores señalados en el formulario.', 'error');
            } else {
                setStatus('Cambios guardados correctamente.', 'success');
            }
        } catch (error) {
            setStatus(error.message || 'No se pudieron guardar los cambios.', 'error');
        } finally {
            if (submitButton) submitButton.disabled = false;
        }
    });

    document.getElementById('settingsRefresh').addEventListener('click', () => loadModule(currentModule));
    document.getElementById('settingsMobileToggle').addEventListener('click', () => {
        sidebar.classList.add('is-open');
        overlay.hidden = false;
    });
    overlay.addEventListener('click', () => {
        sidebar.classList.remove('is-open');
        overlay.hidden = true;
    });
    window.addEventListener('popstate', () => {
        window.addEventListener('ucn-global-season-loaded',()=>syncPreferenceButtons(content));
    window.addEventListener('ucn-global-season-updated',()=>syncPreferenceButtons(content));
    window.addEventListener('ucn-global-season-error',(event)=>setStatus(event.detail||'Error al guardar la ambientación.','error'));
    loadModule(new URLSearchParams(window.location.search).get('tab') || 'inicio');
    });

    loadModule(new URLSearchParams(window.location.search).get('tab') || 'inicio');
})();
