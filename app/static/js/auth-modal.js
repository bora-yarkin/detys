/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const modal = document.querySelector('[data-auth-modal]');
  if (!modal) return;

  const body = modal.querySelector('[data-auth-body]');
  const openers = document.querySelectorAll('[data-auth-open]');
  const closers = modal.querySelectorAll('[data-auth-close]');
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';

  const defaultRedirect = () => window.location.pathname + window.location.search + window.location.hash;
  const escapeAttr = (value = '') => value.replace(/"/g, '&quot;');

  const sanitizeNext = (value) => {
    if (!value) return null;
    try {
      const url = new URL(value, window.location.origin);
      if (url.origin === window.location.origin) {
        return url.pathname + url.search + url.hash;
      }
    } catch (_) {
      if (value.startsWith('/')) return value;
    }
    return null;
  };

  let desiredRedirect = defaultRedirect();
  const setDesiredRedirect = (nextValue) => {
    desiredRedirect = sanitizeNext(nextValue) || defaultRedirect();
  };

  const openModal = () => {
    modal.hidden = false;
    requestAnimationFrame(() => {
      modal.classList.add('is-open');
    });
  };

  const closeModal = () => {
    modal.classList.remove('is-open');
    setTimeout(() => {
      modal.hidden = true;
    }, 150);
  };

  const template = (mode = 'login') => `
    <div class="auth-shell">
      <div class="auth-panel">
        <div class="d-flex justify-content-between align-items-center mb-3">
          <h3 class="mb-0">${mode === 'login' ? 'Sign in' : 'Create account'}</h3>
          <button class="btn btn-ghost btn-sm" data-auth-switch="${mode === 'login' ? 'register' : 'login'}">
            ${mode === 'login' ? 'Need an account?' : 'Have an account?'}
          </button>
        </div>
        <form method="POST" action="/login" data-auth-form>
          <input type="hidden" name="action" value="${mode}">
          <input type="hidden" name="csrf_token" value="${csrf}">
          ${desiredRedirect ? `<input type="hidden" name="next" value="${escapeAttr(desiredRedirect)}">` : ''}
          ${mode === 'register'
            ? `
          <div class="mb-2"><input class="form-control" required name="username" placeholder="Username"></div>
          <div class="mb-2"><input class="form-control" required name="email" placeholder="Email" type="email"></div>
          <div class="mb-2"><input class="form-control" required name="password" placeholder="Password" type="password"></div>
          <div class="mb-3"><input class="form-control" required name="confirm" placeholder="Confirm password" type="password"></div>
          `
            : `
          <div class="mb-2"><input class="form-control" required name="username" placeholder="Username or email"></div>
          <div class="mb-3"><input class="form-control" required name="password" placeholder="Password" type="password"></div>
          `}
          <button type="submit" class="btn btn-primary w-100">${mode === 'login' ? 'Sign in' : 'Create account'}</button>
        </form>
        <div class="auth-feedback muted small mt-2" data-auth-feedback></div>
      </div>
    </div>`;

  const renderInline = (mode = 'login') => {
    body.innerHTML = template(mode);
  };

  const parsePayload = async (res) => {
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try {
        return await res.json();
      } catch (_) {
        return null;
      }
    }
    return null;
  };

  const submitForm = async (form) => {
    const submitBtn = form.querySelector('button[type="submit"]');
    const feedback = body.querySelector('[data-auth-feedback]');
    if (submitBtn) submitBtn.disabled = true;
    if (feedback) feedback.textContent = '';
    try {
      const actionUrl = form.getAttribute('action') || '/login';
      const res = await fetch(actionUrl, {
        method: 'POST',
        body: new FormData(form),
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      });
      const data = await parsePayload(res);
      if (res.status === 401) {
        if (feedback) feedback.textContent = data?.message || 'Please check your credentials.';
        return;
      }
      if (res.redirected) {
        window.location.href = res.url;
        return;
      }
      if (!res.ok) {
        if (feedback) feedback.textContent = data?.message || 'Unable to continue.';
        return;
      }
      const redirectTarget = sanitizeNext(data?.redirect) || desiredRedirect || defaultRedirect();
      if (feedback) feedback.textContent = data?.message || 'Signed in, redirecting...';
      window.location.href = redirectTarget;
    } catch (err) {
      if (feedback) feedback.textContent = err.message || 'Unable to continue.';
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  };

  const bindInline = () => {
    body.querySelectorAll('[data-auth-switch]').forEach((btn) => {
      btn.addEventListener('click', () => {
        renderInline(btn.dataset.authSwitch);
        bindInline();
      });
    });
    const form = body.querySelector('[data-auth-form]');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        submitForm(form);
      });
    }
  };

  const requestAuth = (mode = 'login', nextHint = null) => {
    if (document.body.dataset.isAuthenticated === 'true') return;
    setDesiredRedirect(nextHint);
    renderInline(mode);
    bindInline();
    openModal();
  };

  openers.forEach((btn) => {
    btn.addEventListener('click', () => {
      const nextHint = btn.dataset.authNext || btn.getAttribute('href') || defaultRedirect();
      requestAuth(btn.dataset.authMode || 'login', nextHint);
    });
  });

  closers.forEach((btn) => btn.addEventListener('click', closeModal));
  modal.addEventListener('click', (e) => {
    if (e.target === modal) closeModal();
  });

  document.addEventListener('click', (e) => {
    if (document.body.dataset.isAuthenticated === 'true') return;
    const trigger = e.target.closest('[data-auth-open], [data-requires-auth], a[href*="/login"], a[href*="auth.login"]');
    if (!trigger) return;
    const href = trigger.getAttribute('href') || '';
    const isNav =
      trigger.hasAttribute('data-auth-open') ||
      trigger.hasAttribute('data-requires-auth') ||
      href.includes('/login') ||
      href.includes('auth.login');
    if (!isNav) return;
    e.preventDefault();
    const mode = trigger.dataset.authMode || 'login';
    const nextHint = trigger.dataset.authNext || href || defaultRedirect();
    requestAuth(mode, nextHint);
  });

  const handleAuthResponse = async (res) => {
    const authHeader = res.headers.get('X-Auth-Required');
    const isUnauthorized = res.status === 401 || authHeader === '1';
    const loginRedirect = res.redirected && res.url.includes('auth=login');
    if (!isUnauthorized && !loginRedirect) return;
    let nextHint = defaultRedirect();
    if (res.status === 401) {
      const data = await parsePayload(res);
      const hinted = sanitizeNext(data?.redirect);
      if (hinted) nextHint = hinted;
    }
    requestAuth('login', nextHint);
  };

  const originalFetch = window.fetch;
  window.fetch = async (...args) => {
    const response = await originalFetch(...args);
    handleAuthResponse(response.clone());
    return response;
  };

  window.addEventListener('auth:required', (event) => {
    const nextHint = event?.detail?.next;
    requestAuth('login', nextHint || defaultRedirect());
  });

  const params = new URLSearchParams(window.location.search);
  if (params.get('auth') === 'login') {
    if (document.body.dataset.isAuthenticated !== 'true') {
      const nextHint = params.get('next') || defaultRedirect();
      requestAuth('login', nextHint);
    }
    params.delete('auth');
    params.delete('next');
    const newSearch = params.toString();
    const newUrl = window.location.pathname + (newSearch ? `?${newSearch}` : '') + window.location.hash;
    window.history.replaceState({}, '', newUrl);
  }
})();
