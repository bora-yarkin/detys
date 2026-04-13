/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  if (document.body.dataset.isAuthenticated !== 'true') return;

  const listeners = new Set();
  let source = null;
  let reconnectTimer = null;

  const notify = (payload) => {
    listeners.forEach((fn) => {
      try {
        fn(payload);
      } catch (_) {
        /* ignore listener errors */
      }
    });
    document.dispatchEvent(new CustomEvent('app:realtime', { detail: payload }));
  };

  const connect = () => {
    if (source) source.close();
    source = new EventSource('/events/stream');
    source.onmessage = (evt) => {
      if (!evt.data) return;
      try {
        const data = JSON.parse(evt.data);
        notify(data);
      } catch (_) {
        /* ignore malformed payloads */
      }
    };
    source.onerror = () => {
      source.close();
      if (reconnectTimer) clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(() => {
        if (document.visibilityState === 'hidden') {
          reconnectTimer = setTimeout(connect, 2000);
          return;
        }
        connect();
      }, 3000);
    };
  };

  window.addEventListener('beforeunload', () => {
    if (source) source.close();
    if (reconnectTimer) clearTimeout(reconnectTimer);
  });

  window.appRealtime = {
    subscribe: (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
  };

  connect();
})();
