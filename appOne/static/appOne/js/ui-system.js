/* ==========================================================================
   MDsUCN UI SYSTEM - Modern SaaS Toasts, Inline Alerts, Confirm & Detail Modals
   ========================================================================== */

(function (global) {
  'use strict';

  const TYPE_META = {
    success: { title: 'Operación exitosa', icon: 'ri-checkbox-circle-fill' },
    error:   { title: 'Se produjo un error', icon: 'ri-error-warning-fill' },
    danger:  { title: 'Atención', icon: 'ri-error-warning-fill' },
    warning: { title: 'Advertencia', icon: 'ri-alert-fill' },
    info:    { title: 'Información', icon: 'ri-information-fill' }
  };

  function normalizeType(rawTag) {
    const tag = String(rawTag || 'info').toLowerCase();
    if (tag.includes('error') || tag.includes('danger')) return 'error';
    if (tag.includes('warning') || tag.includes('warn')) return 'warning';
    if (tag.includes('success')) return 'success';
    return 'info';
  }

  function ensureToastContainer() {
    let container = document.getElementById('uiToastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'uiToastContainer';
      container.className = 'ui-toast-container';
      container.setAttribute('aria-live', 'polite');
      container.setAttribute('aria-atomic', 'false');
      document.body.appendChild(container);
    }
    return container;
  }

  function toast(options) {
    const opts = typeof options === 'string' ? { message: options } : (options || {});
    const type = normalizeType(opts.type);
    const meta = TYPE_META[type] || TYPE_META.info;
    const title = opts.title || meta.title;
    const message = opts.message || '';
    const duration = typeof opts.duration === 'number'
      ? opts.duration
      : (type === 'error' || type === 'warning' ? 7500 : 5000);

    const container = ensureToastContainer();
    const el = document.createElement('div');
    el.className = `ui-toast ui-toast--${type}`;
    el.setAttribute('role', type === 'error' ? 'alert' : 'status');

    const iconWrap = document.createElement('div');
    iconWrap.className = 'ui-toast__icon';
    const iconEl = document.createElement('i');
    iconEl.className = opts.icon || meta.icon;
    iconEl.setAttribute('aria-hidden', 'true');
    iconWrap.appendChild(iconEl);

    const content = document.createElement('div');
    content.className = 'ui-toast__content';
    const titleEl = document.createElement('div');
    titleEl.className = 'ui-toast__title';
    titleEl.textContent = title;
    const msgEl = document.createElement('div');
    msgEl.className = 'ui-toast__message';
    msgEl.textContent = message;
    content.append(titleEl, msgEl);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'ui-toast__close';
    closeBtn.setAttribute('aria-label', 'Cerrar notificación');
    closeBtn.innerHTML = '<i class="ri-close-line" aria-hidden="true"></i>';

    el.append(iconWrap, content, closeBtn);

    let timerId = null;
    let remaining = duration;
    let startedAt = Date.now();

    function removeToast() {
      if (timerId) clearTimeout(timerId);
      el.classList.remove('is-visible');
      el.classList.add('is-leaving');
      setTimeout(() => el.remove(), 260);
    }

    if (duration > 0) {
      const progress = document.createElement('div');
      progress.className = 'ui-toast__progress';
      const bar = document.createElement('div');
      bar.className = 'ui-toast__progress-bar';
      bar.style.animationDuration = `${duration}ms`;
      progress.appendChild(bar);
      el.appendChild(progress);

      timerId = setTimeout(removeToast, duration);
      el.addEventListener('mouseenter', () => {
        if (timerId) {
          clearTimeout(timerId);
          timerId = null;
          remaining = Math.max(400, remaining - (Date.now() - startedAt));
        }
      });
      el.addEventListener('mouseleave', () => {
        startedAt = Date.now();
        timerId = setTimeout(removeToast, remaining);
      });
    }

    closeBtn.addEventListener('click', removeToast);
    container.appendChild(el);
    requestAnimationFrame(() => el.classList.add('is-visible'));
    return el;
  }

  function showInlineAlert(container, message, type = 'error', title = null) {
    if (!container) return;
    const normType = normalizeType(type);
    const meta = TYPE_META[normType] || TYPE_META.info;
    container.replaceChildren();

    const box = document.createElement('div');
    box.className = `ui-alert ui-alert--${normType}`;
    box.setAttribute('role', 'alert');

    const iconWrap = document.createElement('div');
    iconWrap.className = 'ui-alert__icon';
    const icon = document.createElement('i');
    icon.className = meta.icon;
    icon.setAttribute('aria-hidden', 'true');
    iconWrap.appendChild(icon);

    const body = document.createElement('div');
    body.className = 'ui-alert__body';
    if (title || meta.title) {
      const strong = document.createElement('span');
      strong.className = 'ui-alert__title';
      strong.textContent = title || meta.title;
      body.appendChild(strong);
    }
    const text = document.createElement('span');
    text.className = 'ui-alert__text';
    text.textContent = message;
    body.appendChild(text);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'ui-alert__close';
    closeBtn.setAttribute('aria-label', 'Cerrar alerta');
    closeBtn.innerHTML = '<i class="ri-close-line" aria-hidden="true"></i>';
    closeBtn.addEventListener('click', () => {
      box.classList.add('is-closing');
      setTimeout(() => {
        box.remove();
        container.hidden = true;
      }, 220);
    });

    box.append(iconWrap, body, closeBtn);
    container.hidden = false;
    container.appendChild(box);
  }

  /* ================== CONFIRM MODAL ================== */
  let confirmState = null;

  function ensureConfirmModal() {
    let backdrop = document.getElementById('uiConfirmBackdrop');
    if (backdrop) return backdrop;

    backdrop = document.createElement('div');
    backdrop.id = 'uiConfirmBackdrop';
    backdrop.className = 'ui-modal-backdrop';
    backdrop.setAttribute('role', 'dialog');
    backdrop.setAttribute('aria-modal', 'true');
    backdrop.setAttribute('aria-labelledby', 'uiConfirmTitle');

    backdrop.innerHTML = `
      <div class="ui-modal-dialog">
        <div class="ui-confirm-body">
          <div id="uiConfirmIcon" class="ui-confirm-icon ui-confirm-icon--danger">
            <i class="ri-delete-bin-line" aria-hidden="true"></i>
          </div>
          <h3 id="uiConfirmTitle" class="ui-confirm-title">Confirmar acción</h3>
          <p id="uiConfirmMessage" class="ui-confirm-message"></p>
        </div>
        <div class="ui-confirm-actions">
          <button type="button" id="uiConfirmCancel" class="ui-btn ui-btn--ghost">Cancelar</button>
          <button type="button" id="uiConfirmOk" class="ui-btn ui-btn--danger">Confirmar</button>
        </div>
      </div>
    `;

    document.body.appendChild(backdrop);

    function close(accepted) {
      backdrop.classList.remove('is-open');
      if (confirmState) {
        const resolve = confirmState.resolve;
        confirmState = null;
        resolve(accepted);
      }
    }

    document.getElementById('uiConfirmCancel').addEventListener('click', () => close(false));
    document.getElementById('uiConfirmOk').addEventListener('click', () => close(true));
    backdrop.addEventListener('click', (e) => { if (e.target === backdrop) close(false); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && backdrop.classList.contains('is-open')) close(false);
    });

    return backdrop;
  }

  function confirmDialog(options) {
    const opts = typeof options === 'string' ? { message: options } : (options || {});
    const backdrop = ensureConfirmModal();
    const variant = opts.type || 'danger';

    const iconBox = document.getElementById('uiConfirmIcon');
    const titleEl = document.getElementById('uiConfirmTitle');
    const msgEl = document.getElementById('uiConfirmMessage');
    const cancelBtn = document.getElementById('uiConfirmCancel');
    const okBtn = document.getElementById('uiConfirmOk');

    iconBox.className = `ui-confirm-icon ui-confirm-icon--${variant}`;
    const iconMap = { danger: 'ri-delete-bin-line', warning: 'ri-alert-line', primary: 'ri-question-line' };
    iconBox.innerHTML = `<i class="${opts.icon || iconMap[variant] || 'ri-question-line'}" aria-hidden="true"></i>`;

    titleEl.textContent = opts.title || 'Confirmar acción';
    msgEl.textContent = opts.message || '¿Deseas continuar con esta operación?';
    cancelBtn.textContent = opts.cancelText || 'Cancelar';
    okBtn.textContent = opts.okText || 'Confirmar';
    okBtn.className = `ui-btn ui-btn--${variant === 'warning' ? 'warning' : (variant === 'primary' ? 'primary' : 'danger')}`;

    return new Promise((resolve) => {
      confirmState = { resolve };
      backdrop.classList.add('is-open');
      setTimeout(() => okBtn.focus(), 60);
    });
  }

  /* ================== DETAIL MODAL ================== */
  function ensureDetailModal() {
    let backdrop = document.getElementById('uiDetailBackdrop');
    if (backdrop) return backdrop;

    backdrop = document.createElement('div');
    backdrop.id = 'uiDetailBackdrop';
    backdrop.className = 'ui-modal-backdrop';
    backdrop.setAttribute('role', 'dialog');
    backdrop.setAttribute('aria-modal', 'true');
    backdrop.setAttribute('aria-labelledby', 'uiDetailTitle');

    backdrop.innerHTML = `
      <div class="ui-modal-dialog ui-modal-dialog--detail">
        <div class="ui-detail-header">
          <div class="ui-detail-header__left">
            <div class="ui-detail-header__icon">
              <i id="uiDetailIcon" class="ri-calendar-event-line" aria-hidden="true"></i>
            </div>
            <div>
              <span id="uiDetailKicker" class="ui-detail-header__kicker">Detalle</span>
              <h3 id="uiDetailTitle" class="ui-detail-header__title">Información</h3>
            </div>
          </div>
          <button type="button" id="uiDetailCloseTop" class="ui-detail-header__close" aria-label="Cerrar detalle">
            <i class="ri-close-line" aria-hidden="true"></i>
          </button>
        </div>
        <div id="uiDetailBody" class="ui-detail-body"></div>
        <div class="ui-detail-footer">
          <button type="button" id="uiDetailCloseBottom" class="ui-btn ui-btn--primary">Entendido</button>
        </div>
      </div>
    `;

    document.body.appendChild(backdrop);

    function close() { backdrop.classList.remove('is-open'); }
    document.getElementById('uiDetailCloseTop').addEventListener('click', close);
    document.getElementById('uiDetailCloseBottom').addEventListener('click', close);
    backdrop.addEventListener('click', (e) => { if (e.target === backdrop) close(); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && backdrop.classList.contains('is-open')) close();
    });

    return backdrop;
  }

  function detailModal(config) {
    const cfg = config || {};
    const backdrop = ensureDetailModal();

    document.getElementById('uiDetailIcon').className = cfg.icon || 'ri-calendar-event-line';
    document.getElementById('uiDetailKicker').textContent = cfg.kicker || 'Detalle del registro';
    document.getElementById('uiDetailTitle').textContent = cfg.title || 'Información';

    const body = document.getElementById('uiDetailBody');
    body.replaceChildren();

    if (cfg.status) {
      const statusRow = document.createElement('div');
      statusRow.className = 'ui-detail-status-row';
      const statusLabel = document.createElement('span');
      statusLabel.className = 'ui-detail-status-label';
      statusLabel.textContent = cfg.statusLabel || 'Estado';
      const pill = document.createElement('span');
      pill.className = `ui-pill ui-pill--${cfg.statusTone || 'info'}`;
      pill.textContent = cfg.status;
      statusRow.append(statusLabel, pill);
      body.appendChild(statusRow);
    }

    if (Array.isArray(cfg.items) && cfg.items.length) {
      const grid = document.createElement('div');
      grid.className = 'ui-detail-grid';

      cfg.items.forEach((item) => {
        if (!item || item.value === undefined || item.value === null || item.value === '') return;
        const card = document.createElement('div');
        card.className = 'ui-detail-item' + (item.full ? ' ui-detail-item--full' : '');

        const label = document.createElement('span');
        label.className = 'ui-detail-item__label';
        if (item.icon) {
          const i = document.createElement('i');
          i.className = item.icon;
          i.setAttribute('aria-hidden', 'true');
          label.appendChild(i);
        }
        const labelTxt = document.createElement('span');
        labelTxt.textContent = item.label || '';
        label.appendChild(labelTxt);

        const value = document.createElement('div');
        value.className = 'ui-detail-item__value';

        if (Array.isArray(item.chips)) {
          const chipsWrap = document.createElement('div');
          chipsWrap.className = 'ui-detail-chips';
          if (item.chips.length) {
            item.chips.forEach((chipText) => {
              const chip = document.createElement('span');
              chip.className = 'ui-detail-chip';
              chip.textContent = chipText;
              chipsWrap.appendChild(chip);
            });
            value.appendChild(chipsWrap);
          } else {
            value.textContent = item.emptyText || 'Ninguno';
          }
        } else {
          value.textContent = String(item.value);
        }

        card.append(label, value);
        grid.appendChild(card);
      });

      body.appendChild(grid);
    }

    backdrop.classList.add('is-open');
  }

  /* ================== AUTO-BINDING ================== */
  function bindConfirmations() {
    document.addEventListener('submit', async (e) => {
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      const msg = form.dataset.confirm;
      if (!msg || form.dataset.confirmed === 'true') return;

      e.preventDefault();
      const accepted = await confirmDialog({
        title: form.dataset.confirmTitle || 'Confirmar eliminación',
        message: msg,
        type: form.dataset.confirmType || 'danger',
        okText: form.dataset.confirmOk || 'Sí, confirmar',
        cancelText: form.dataset.confirmCancel || 'Cancelar'
      });

      if (accepted) {
        form.dataset.confirmed = 'true';
        form.submit();
      }
    });

    document.addEventListener('click', async (e) => {
      const trigger = e.target.closest('a[data-confirm], button[data-confirm]:not([type="submit"])');
      if (!trigger) return;

      e.preventDefault();
      const accepted = await confirmDialog({
        title: trigger.dataset.confirmTitle || 'Confirmar acción',
        message: trigger.dataset.confirm,
        type: trigger.dataset.confirmType || 'danger',
        okText: trigger.dataset.confirmOk || 'Sí, continuar',
        cancelText: trigger.dataset.confirmCancel || 'Cancelar'
      });

      if (accepted && trigger.tagName === 'A' && trigger.href) {
        window.location.href = trigger.href;
      }
    });
  }

  function bindInlineAlerts() {
    document.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-dismiss-alert]');
      if (!btn) return;
      const alertEl = btn.closest('.ui-alert');
      if (!alertEl) return;
      alertEl.classList.add('is-closing');
      setTimeout(() => alertEl.remove(), 220);
    });
  }

  function hydrateDjangoMessages() {
    const seeds = document.querySelectorAll('.ui-toast-seed');
    seeds.forEach((seed, idx) => {
      const msg = seed.dataset.message;
      const tag = seed.dataset.tags || 'info';
      if (msg) {
        setTimeout(() => toast({ type: tag, message: msg }), idx * 140);
      }
      seed.remove();
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    bindConfirmations();
    bindInlineAlerts();
    hydrateDjangoMessages();
  });

  global.MDsUI = {
    toast,
    showInlineAlert,
    confirm: confirmDialog,
    detailModal,
    normalizeType
  };
})(window);
