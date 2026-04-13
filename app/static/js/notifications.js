/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const panel = document.querySelector('[data-notify-panel]');
  const isAuthenticated = document.body.dataset.isAuthenticated === 'true';
  if (!panel || !isAuthenticated) return;
  const body = panel.querySelector('[data-notify-body]');
  const toggleBtns = Array.from(document.querySelectorAll('[data-notify-toggle]'));
  const refreshBtn = panel.querySelector('[data-notify-refresh]');
  const markAllBtn = panel.querySelector('[data-notify-mark-all]');
  const closeBtn = panel.querySelector('[data-notify-close]');
  const countPill = document.querySelector('[data-notify-count]');
  const flyoutHost = document.body;
  let lastSeenIds = new Set();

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
        <p class="toast-label">${tone}</p>
        <p>${message}</p>
      </div>
      <button class="toast-close" aria-label="Dismiss">&times;</button>
    `;
    el.querySelector('.toast-close')?.addEventListener('click', () => dismissToast(el));
    stack.prepend(el);
    requestAnimationFrame(() => el.classList.add('is-visible'));
    setTimeout(() => dismissToast(el), 4200);
  };

  const buildItem = (item, isUnread) => {
    const toneIcon = item.type === 'success' ? 'fa-circle-check' : item.type === 'warning' ? 'fa-triangle-exclamation' : 'fa-bell';
    const wrapper = document.createElement('div');
    wrapper.className = `notify-item ${isUnread ? 'unread' : ''}`;
    wrapper.dataset.notifyId = item.id;

    const left = document.createElement('div');
    const meta = document.createElement('div');
    meta.className = 'notify-meta';
    const icon = document.createElement('i');
    icon.className = `fas ${toneIcon}`;
    const time = document.createElement('span');
    time.textContent = new Date(item.created_at).toLocaleString();
    meta.append(icon, time);
    const message = document.createElement('p');
    message.className = 'mb-1';
    message.textContent = item.message || '';
    left.append(meta, message);

    const actions = document.createElement('div');
    actions.className = 'notify-actions';
    if (isUnread) {
      const btn = document.createElement('button');
      btn.className = 'btn btn-secondary btn-sm';
      btn.setAttribute('data-notify-read', item.id);
      const checkIcon = document.createElement('i');
      checkIcon.className = 'fas fa-check';
      btn.appendChild(checkIcon);
      actions.appendChild(btn);
    }

    wrapper.append(left, actions);
    return wrapper;
  };

  const renderFeed = (data) => {
    if (!data) return;
    const unread = data.unread || [];
    const read = data.read || [];
    const clubMissed = data.club_missed || [];
    body.innerHTML = '';

    if (unread.length) {
      const p = document.createElement('p');
      p.className = 'muted small mb-2';
      p.textContent = 'Unread';
      body.appendChild(p);
      unread.forEach((n) => body.appendChild(buildItem(n, true)));
    }

    if (unread.length && (read.length || clubMissed.length)) {
      body.appendChild(document.createElement('hr'));
    }

    if (read.length) {
      const p = document.createElement('p');
      p.className = 'muted small mb-2';
      p.textContent = 'Recent';
      body.appendChild(p);
      read.forEach((n) => body.appendChild(buildItem(n, false)));
    }

    if (clubMissed.length) {
      if (unread.length || read.length) {
        body.appendChild(document.createElement('hr'));
      }
      const p = document.createElement('p');
      p.className = 'muted small mb-2';
      p.textContent = 'Club chats';
      body.appendChild(p);
      clubMissed.forEach((c) => {
        const wrapper = document.createElement('div');
        wrapper.className = 'notify-item';
        const inner = document.createElement('div');
        const title = document.createElement('strong');
        title.textContent = c.club_name;
        const meta = document.createElement('p');
        meta.className = 'muted mb-0';
        meta.textContent = `Missed messages: ${c.missed}`;
        inner.append(title, meta);
        wrapper.appendChild(inner);
        body.appendChild(wrapper);
      });
    }

    if (!unread.length && !read.length) {
      const empty = document.createElement('div');
      empty.className = 'muted small';
      empty.textContent = 'No notifications yet.';
      body.appendChild(empty);
    }

    if (countPill) {
      if (data.unread_count > 0) {
        countPill.textContent = data.unread_count;
        countPill.hidden = false;
      } else {
        countPill.hidden = true;
      }
    }
  };

  const fetchFeed = async () => {
    body.textContent = '';
    const loading = document.createElement('div');
    loading.className = 'muted small';
    loading.textContent = 'Loading...';
    body.appendChild(loading);
    try {
      const res = await fetch('/notifications/feed', { headers: { Accept: 'application/json' } });
      if (!res.ok) throw new Error('Unable to load notifications');
      const data = await res.json();
      renderFeed(data);
    } catch (err) {
      body.textContent = '';
      const errorBox = document.createElement('div');
      errorBox.className = 'text-danger small';
      errorBox.textContent = err.message;
      body.appendChild(errorBox);
    }
  };

  const markNotification = async (id) => {
    const payload = new FormData();
    payload.append('csrf_token', csrf);
    try {
      const res = await fetch(`/notifications/mark_read/${id}`, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrf, Accept: 'application/json' },
        body: payload,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.message || 'Failed to mark notification');
      document.querySelector(`[data-notify-id="${id}"]`)?.remove();
      if (countPill) {
        const next = Math.max(parseInt(countPill.textContent || '1', 10) - 1, 0);
        countPill.textContent = next;
        if (next === 0) countPill.hidden = true;
      }
      toast(data.message, data.status);
    } catch (err) {
      toast(err.message, 'danger');
    }
  };

  const markAll = async () => {
    const payload = new FormData();
    payload.append('csrf_token', csrf);
    try {
      const res = await fetch('/notifications/mark_all_read', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrf, Accept: 'application/json' },
        body: payload,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.message || 'Failed to mark all');
      body.querySelectorAll('.notify-item').forEach((el) => el.classList.remove('unread'));
      if (countPill) countPill.hidden = true;
      toast(data.message, data.status);
    } catch (err) {
      toast(err.message, 'danger');
    }
  };

  const openPanel = () => {
    panel.hidden = false;
    panel.classList.add('is-open');
    fetchFeed();
  };

  const closePanel = () => {
    panel.classList.remove('is-open');
    panel.hidden = true;
  };

  toggleBtns.forEach((btn) =>
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      panel.classList.contains('is-open') ? closePanel() : openPanel();
    }),
  );
  refreshBtn?.addEventListener('click', fetchFeed);
  markAllBtn?.addEventListener('click', markAll);
  closeBtn?.addEventListener('click', closePanel);
  document.addEventListener('click', (e) => {
    if (!panel.classList.contains('is-open')) return;
    const clickedToggle = e.target.closest('[data-notify-toggle]');
    if (clickedToggle) return;
    if (!panel.contains(e.target)) {
      closePanel();
    }
  });

  panel.addEventListener('click', (e) => {
    const target = e.target.closest('[data-notify-read]');
    if (target) {
      markNotification(target.dataset.notifyRead);
    }
  });

  const showFlyout = (item) => {
    const fly = document.createElement('div');
    fly.className = 'notify-flyout';
    const meta = document.createElement('div');
    meta.className = 'notify-meta';
    const icon = document.createElement('i');
    icon.className = 'fas fa-bell';
    const time = document.createElement('span');
    time.textContent = new Date(item.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    meta.append(icon, time);
    const msg = document.createElement('p');
    msg.className = 'mb-1';
    msg.textContent = item.message || '';
    fly.append(meta, msg);
    flyoutHost.appendChild(fly);
    setTimeout(() => fly.classList.add('is-visible'), 10);
    setTimeout(() => {
      fly.classList.remove('is-visible');
      setTimeout(() => fly.remove(), 200);
    }, 5000);
  };

  // prime lastSeenIds
  fetchFeed().then(() => {
    const items = body.querySelectorAll('[data-notify-id]');
    items.forEach((el) => lastSeenIds.add(Number(el.dataset.notifyId)));
  });

  const handleRealtime = (evt) => {
    if (!evt || !evt.type) return;
    if (evt.type === 'hello') {
      const count = evt.payload?.unread_count ?? 0;
      if (countPill) {
        countPill.textContent = count || '';
        countPill.hidden = !(count > 0);
      }
      return;
    }
    if (evt.type === 'notification') {
      const n = evt.payload || {};
      if (countPill) {
        countPill.textContent = n.unread_count || '';
        countPill.hidden = !(n.unread_count > 0);
      }
      lastSeenIds.add(n.id);
      if (panel.classList.contains('is-open')) {
        // Refresh the feed while open to keep UI in sync.
        fetchFeed();
      }
      showFlyout({
        id: n.id,
        message: n.message,
        created_at: n.created_at,
        type: n.type,
      });
      return;
    }
    if (evt.type === 'notification_read_state') {
      const count = evt.payload?.unread_count ?? 0;
      if (countPill) {
        countPill.textContent = count || '';
        countPill.hidden = !(count > 0);
      }
      if (evt.payload?.id && evt.payload.id !== 'all') {
        const item = body.querySelector(`[data-notify-id="${evt.payload.id}"]`);
        if (item) item.classList.remove('unread');
      } else if (evt.payload?.id === 'all') {
        body.querySelectorAll('.notify-item').forEach((el) => el.classList.remove('unread'));
      }
      return;
    }
  };

  if (window.appRealtime) {
    window.appRealtime.subscribe(handleRealtime);
  } else {
    document.addEventListener('app:realtime', (e) => handleRealtime(e.detail));
  }
})();
