/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

document.addEventListener('DOMContentLoaded', () => {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const userId = document.body.dataset.userId || '';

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

  const renderMessage = (msg, currentUserId) => {
    const isMine = msg.user_id?.toString() === currentUserId || msg.user === document.body.dataset.username;
    const bubble = document.createElement('div');
    bubble.className = `chat-bubble ${isMine ? 'me' : 'them'}`;

    const metaTop = document.createElement('div');
    metaTop.className = 'chat-meta top';
    const userSpan = document.createElement('span');
    userSpan.textContent = msg.user || 'Unknown';
    metaTop.appendChild(userSpan);

    const text = document.createElement('div');
    text.className = 'chat-text';
    text.textContent = msg.content || '';

    bubble.append(metaTop, text);

    if (msg.attachment) {
      const attachWrap = document.createElement('div');
      attachWrap.className = 'chat-attach';
      const link = document.createElement('a');
      link.href = msg.attachment;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = msg.attachment_name || 'Attachment';
      const icon = document.createElement('i');
      icon.className = 'fas fa-paperclip';
      attachWrap.append(icon, link);
      bubble.appendChild(attachWrap);
    }

    if (msg.attachment_name && msg.user_id === 0) {
      const from = document.createElement('div');
      from.className = 'chat-text muted';
      from.textContent = `From: ${msg.attachment_name}`;
      bubble.appendChild(from);
    }

    const metaBottom = document.createElement('div');
    metaBottom.className = 'chat-meta bottom';
    const time = document.createElement('span');
    time.textContent = new Date(msg.timestamp).toLocaleString([], { hour: '2-digit', minute: '2-digit' });
    metaBottom.appendChild(time);
    bubble.appendChild(metaBottom);

    return bubble;
  };

  const bindChat = (chatRoot) => {
    const messagesEl = chatRoot.querySelector('[data-chat-messages]');
    const form = chatRoot.querySelector('[data-chat-form]');
    const fileInput = form?.querySelector('input[type="file"]');
    const clubTitle = chatRoot.querySelector('[data-chat-club-name]');
    const sidebar = chatRoot.querySelector('[data-chat-sidebar]');
    const sidebarToggle = chatRoot.querySelector('[data-chat-toggle]');
    let clubId = chatRoot.dataset.clubId || '';
    let mode = chatRoot.dataset.chatMode || 'club'; // 'club' or 'contacts'
    let loading = false;
    const missedCounts = {};
    let seenIds = new Set();

    const scrollToBottom = () => {
    messagesEl.scrollTop = messagesEl.scrollHeight;
    };

    const markRead = async () => {
      if (!clubId) return;
      try {
        await fetch(`/clubs/${clubId}/messages/read`, {
          method: 'POST',
          headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest' },
        });
        missedCounts[clubId] = 0;
        const pill = sidebar?.querySelector(`[data-chat-club="${clubId}"] [data-missed]`);
        if (pill) {
          pill.textContent = '';
          pill.hidden = true;
        }
      } catch (_) {
        /* noop */
      }
    };

    const loadMessages = async (reset = false) => {
      if (!messagesEl) return;
      if (!clubId || loading) {
        if (!clubId && reset) messagesEl.innerHTML = '<div class="chat-empty muted">Select a chat to start.</div>';
        return;
      }
      loading = true;
      if (reset) {
        messagesEl.innerHTML = '<div class="chat-empty muted">Loading messages...</div>';
        messagesEl.dataset.lastId = '';
      }
      const since = messagesEl.dataset.lastId;
      const baseUrl =
        mode === 'contacts'
          ? '/contact/feed'
          : `/clubs/${clubId}/messages/feed`;
      const url = since && !reset ? `${baseUrl}?since=${since}` : baseUrl;
      try {
        const res = await fetch(url, { headers: { Accept: 'application/json' } });
        if (!res.ok) throw new Error('Failed to load messages');
        const data = await res.json();
        if (reset) messagesEl.innerHTML = '';
        const lastIdNum = Number(messagesEl.dataset.lastId || 0);
        let highestId = lastIdNum;
        (data.messages || []).forEach((m) => {
          if (seenIds.has(m.id)) return;
          if (m.id > lastIdNum) {
            messagesEl.appendChild(renderMessage(m, userId));
            highestId = Math.max(highestId, m.id);
            seenIds.add(m.id);
          }
        });
        messagesEl.dataset.lastId = highestId || '';
        if (reset && (!data.messages || !data.messages.length)) {
          messagesEl.innerHTML = '<div class="chat-empty muted">No messages yet.</div>';
          messagesEl.dataset.lastId = '';
        }
        scrollToBottom();
        if (mode === 'club') await markRead();
      } catch (err) {
        messagesEl.innerHTML = `<div class="chat-empty text-danger small">${err.message}</div>`;
      } finally {
        loading = false;
      }
    };

    const sendMessage = async (payload) => {
      if (!clubId || mode === 'contacts') return;
      try {
        const res = await fetch(`/clubs/${clubId}/messages`, {
          method: 'POST',
          headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrf },
          body: payload,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data?.message || 'Unable to send');
        if (data.payload) {
          if (!seenIds.has(data.payload.id)) {
            messagesEl.appendChild(
              renderMessage(
                {
                  ...data.payload,
                  user_id: userId,
                  user: data.payload.user || document.body.dataset.username,
                },
                userId,
              ),
            );
            messagesEl.dataset.lastId = data.payload.id;
            seenIds.add(data.payload.id);
            scrollToBottom();
          }
          if (fileInput) fileInput.value = '';
          const textInput = form ? form.querySelector('input[type="text"]') : null;
          if (textInput) textInput.value = '';
        }
      } catch (err) {
        toast(err.message || 'Unable to send message', 'danger');
      }
    };

    form?.addEventListener('submit', (e) => {
      e.preventDefault();
      if (mode === 'contacts') {
        toast('Contact inbox is read-only.', 'info');
        return;
      }
      const text = form.querySelector('input[type="text"]')?.value.trim() || '';
      const file = fileInput?.files?.[0];
      if (!text && !file) {
        toast('Type a message or attach a file.', 'warning');
        return;
      }
      const payload = new FormData();
      payload.append('content', text);
      if (file) payload.append('file', file);
      sendMessage(payload);
    });

    if (sidebar) {
      // pick first if none
      if (!clubId) {
        const first = sidebar.querySelector('[data-chat-club], [data-chat-type]');
        if (first) {
          first.classList.add('is-active');
          clubId = first.dataset.chatClub || '';
          mode = first.dataset.chatType || 'club';
          chatRoot.dataset.clubId = clubId;
          chatRoot.dataset.chatMode = mode;
          if (clubTitle) clubTitle.textContent = first.dataset.clubName || 'Chat';
        }
      }
      sidebar.addEventListener('click', (e) => {
        const item = e.target.closest('[data-chat-club], [data-chat-type]');
        if (!item) return;
        const newId = item.dataset.chatClub || '';
        const newMode = item.dataset.chatType || 'club';
        if (newId === clubId && newMode === mode) return;
        sidebar.querySelectorAll('[data-chat-club], [data-chat-type]').forEach((el) => el.classList.remove('is-active'));
        item.classList.add('is-active');
        clubId = newId;
        mode = newMode;
        chatRoot.dataset.clubId = clubId;
        chatRoot.dataset.chatMode = mode;
        if (clubTitle) clubTitle.textContent = item.dataset.clubName || (mode === 'contacts' ? 'Contact inbox' : 'Club chat');
        messagesEl.dataset.lastId = '';
        seenIds = new Set();
        loadMessages(true);
        if (mode === 'club') markRead();
        if (sidebarToggle && sidebar.classList.contains('is-open')) {
          sidebar.classList.remove('is-open');
        }
      });

      if (sidebarToggle) {
        sidebarToggle.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          sidebar.classList.toggle('is-open');
        });
        document.addEventListener('click', (evt) => {
          const insideSidebar = sidebar.contains(evt.target);
          const clickedToggle = sidebarToggle.contains(evt.target);
          if (!insideSidebar && !clickedToggle) {
            sidebar.classList.remove('is-open');
          }
        });
      }
    }

    const hydrateCounts = async () => {
      try {
        const res = await fetch('/clubs/messages/unread_counts', { headers: { Accept: 'application/json' } });
        const data = await res.json();
        (data.counts || []).forEach((c) => {
          const pill = sidebar?.querySelector(`[data-chat-club="${c.club_id}"] [data-missed]`);
          if (pill) {
            pill.textContent = c.missed;
            pill.hidden = c.missed === 0;
          }
          missedCounts[c.club_id] = c.missed;
        });
      } catch (_) {
        /* ignore */
      }
    };

    loadMessages(true);
    hydrateCounts();
    const handleRealtime = (evt) => {
      if (!evt || !evt.type) return;
      if (evt.type === 'hello') {
        loadMessages(false);
        hydrateCounts();
        return;
      }
      if (evt.type === 'club_message') {
        const payload = evt.payload || {};
        if (!payload.club_id) return;
        const targetId = payload.club_id.toString();
        const isCurrent = clubId && clubId.toString() === targetId && mode === 'club';
        if (isCurrent) {
          const lastIdNum = Number(messagesEl.dataset.lastId || 0);
          if (payload.id && payload.id > lastIdNum && !seenIds.has(payload.id)) {
            messagesEl.appendChild(renderMessage(payload, userId));
            messagesEl.dataset.lastId = payload.id;
            seenIds.add(payload.id);
            scrollToBottom();
            markRead();
          }
        } else if (payload.user_id?.toString() !== userId.toString()) {
          missedCounts[targetId] = (missedCounts[targetId] || 0) + 1;
          const pill = sidebar?.querySelector(`[data-chat-club="${targetId}"] [data-missed]`);
          if (pill) {
            pill.textContent = missedCounts[targetId];
            pill.hidden = missedCounts[targetId] === 0;
          }
        }
        return;
      }
      if (evt.type === 'club_read_state') {
        const targetId = evt.payload?.club_id?.toString();
        if (!targetId) return;
        missedCounts[targetId] = 0;
        const pill = sidebar?.querySelector(`[data-chat-club="${targetId}"] [data-missed]`);
        if (pill) {
          pill.textContent = '';
          pill.hidden = true;
        }
      }
    };

    if (window.appRealtime) {
      window.appRealtime.subscribe(handleRealtime);
    } else {
      document.addEventListener('app:realtime', (e) => handleRealtime(e.detail));
    }
  };

  document.querySelectorAll('[data-club-chat]').forEach(bindChat);
});
