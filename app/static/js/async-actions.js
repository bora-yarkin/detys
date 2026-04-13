/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const dismissToast = (el) => {
    if (!el) return;
    el.classList.remove('is-visible');
    el.classList.add('removing');
    setTimeout(() => el.remove(), 260);
  };

  const toast = (message, tone = 'info') => {
    if (!message) return;
    const stack = document.querySelector('[data-toast-stack]');
    if (!stack) return;
    const el = document.createElement('div');
    el.className = `toast-item toast-${tone}`;
    el.innerHTML = `
      <div class="toast-dot"></div>
      <div class="toast-copy">
        <p class="toast-label">${tone.charAt(0).toUpperCase() + tone.slice(1)}</p>
        <p>${message}</p>
      </div>
      <button class="toast-close" aria-label="Dismiss">&times;</button>
    `;
    el.querySelector('.toast-close')?.addEventListener('click', () => dismissToast(el));
    stack.prepend(el);
    requestAnimationFrame(() => el.classList.add('is-visible'));
    setTimeout(() => dismissToast(el), 4200);
  };

  const setHidden = (el, shouldHide) => {
    if (!el) return;
    el.hidden = shouldHide;
  };

  const toggleTargets = (selectors, show) => {
    if (!selectors) return;
    selectors.split(',').forEach((sel) => {
      const target = document.querySelector(sel.trim());
      if (target) setHidden(target, !show);
    });
  };

  const setStatusText = (selector, status) => {
    if (!selector || !status) return;
    const target = document.querySelector(selector);
    if (!target) return;
    const pretty = status === 'confirmed' ? 'Registered' : status === 'waiting' ? 'On waiting list' : status;
    target.textContent = pretty;
    target.classList.add('pill', status === 'waiting' ? 'pill-warning' : 'pill-primary');
    setHidden(target, false);
  };

  const buildFetchOptions = (method, body) => {
    const opts = {
      method: method || 'POST',
      headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    };
    if (opts.method.toUpperCase() !== 'GET') {
      opts.headers['X-CSRFToken'] = csrf;
    }
    if (body) opts.body = body;
    return opts;
  };

  const handleResponse = async (res) => {
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      return res.json();
    }
    return { status: res.ok ? 'success' : 'error', message: res.ok ? 'Done.' : 'Something went wrong.' };
  };

  const applySuccessState = (sourceEl, data = {}) => {
    const btn = sourceEl.querySelector('button, input[type="submit"]') || sourceEl;
    if (sourceEl.dataset.successText && btn) {
      btn.textContent = sourceEl.dataset.successText;
    }
    if (sourceEl.dataset.successClass && btn) {
      btn.classList.add(sourceEl.dataset.successClass);
    }
    if (sourceEl.dataset.disableOnSuccess === 'true' && btn) {
      btn.disabled = true;
    }
    if (sourceEl.dataset.showOnSuccess) toggleTargets(sourceEl.dataset.showOnSuccess, true);
    if (sourceEl.dataset.hideOnSuccess) toggleTargets(sourceEl.dataset.hideOnSuccess, false);
    if (sourceEl.dataset.statusTarget && data.attendance_status) {
      setStatusText(sourceEl.dataset.statusTarget, data.attendance_status);
    }
    if (typeof data.bookmarked === 'boolean' && btn) {
      btn.dataset.bookmarked = data.bookmarked.toString();
    }
    if (sourceEl.dataset.removeTarget) {
      document.querySelectorAll(sourceEl.dataset.removeTarget).forEach((el) => el.remove());
    }
    if (sourceEl.dataset.removeClosest) {
      const wrapper = sourceEl.closest(sourceEl.dataset.removeClosest);
      if (wrapper) {
        wrapper.classList.add('fade-out');
        setTimeout(() => wrapper.remove(), 250);
      }
      const counterSel = sourceEl.dataset.counterTarget;
      if (counterSel) {
        const pill = document.querySelector(counterSel);
        if (pill) {
          const current = parseInt(pill.textContent || '0', 10);
          if (!Number.isNaN(current) && current > 0) {
            const next = Math.max(current - 1, 0);
            pill.textContent = next;
            if (next === 0 && pill.dataset.emptyTarget) {
              const emptyEl = document.querySelector(pill.dataset.emptyTarget);
              if (emptyEl) emptyEl.hidden = false;
            }
          }
        }
      }
    }
    if (sourceEl.dataset.checkinTarget) {
      const pill = document.querySelector(sourceEl.dataset.checkinTarget);
      if (pill) {
        pill.textContent = 'Checked in';
        pill.className = 'pill pill-success small';
      }
    }
  };

  const submitAsyncForm = async (form) => {
    const btn = form.querySelector('button, input[type="submit"]');
    if (btn) btn.disabled = true;
    const method = (form.method || 'POST').toUpperCase();
    const body = method === 'GET' ? null : new FormData(form);
    try {
      const res = await fetch(form.action, buildFetchOptions(method, body));
      const data = await handleResponse(res);
      if (!res.ok) throw new Error(data?.message || 'Request failed');
      applySuccessState(form, data);
      toast(data?.message, data?.status || 'success');
    } catch (err) {
      if (form.dataset.errorText && btn) btn.textContent = form.dataset.errorText;
      toast(err.message || 'Something went wrong', 'danger');
    } finally {
      if (btn && form.dataset.disableOnSuccess !== 'true') btn.disabled = false;
    }
  };

  const bindAsyncForms = () => {
    document.querySelectorAll('[data-async-form]').forEach((form) => {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        submitAsyncForm(form);
      });
    });
  };

  const bindAsyncButtons = () => {
    document.querySelectorAll('[data-async-action]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        if (btn.disabled) return;
        btn.disabled = true;
        const url = btn.dataset.asyncAction;
        const method = (btn.dataset.method || 'POST').toUpperCase();
        try {
          const res = await fetch(url, buildFetchOptions(method));
          const data = await handleResponse(res);
          if (!res.ok) throw new Error(data?.message || 'Request failed');
          applySuccessState(btn, data);
          toast(data?.message, data?.status || 'success');
        } catch (err) {
          toast(err.message || 'Something went wrong', 'danger');
        } finally {
          if (btn.dataset.disableOnSuccess !== 'true') btn.disabled = false;
        }
      });
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    bindAsyncForms();
    bindAsyncButtons();
  });
})();
