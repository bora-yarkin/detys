/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const shell = document.querySelector('[data-confirm-modal]');
  if (!shell) return;
  const messageEl = shell.querySelector('[data-confirm-message]');
  const acceptBtn = shell.querySelector('[data-confirm-accept]');
  const dismissEls = shell.querySelectorAll('[data-confirm-dismiss]');

  let resolver = null;

  const closeModal = (result = false) => {
    shell.classList.remove('is-open');
    setTimeout(() => {
      shell.hidden = true;
      if (resolver) resolver(result);
      resolver = null;
    }, 120);
  };

  const openModal = (message) => {
    return new Promise((resolve) => {
      resolver = resolve;
      if (messageEl) messageEl.textContent = message || 'Are you sure?';
      shell.hidden = false;
      requestAnimationFrame(() => shell.classList.add('is-open'));
    });
  };

  acceptBtn?.addEventListener('click', () => closeModal(true));
  dismissEls.forEach((el) => el.addEventListener('click', () => closeModal(false)));

  document.addEventListener('keydown', (e) => {
    if (shell.hidden) return;
    if (e.key === 'Escape') {
      closeModal(false);
    }
  });

  document.addEventListener(
    'submit',
    async (e) => {
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      const message = form.dataset.confirm;
      if (!message) return;
      if (form.dataset.confirmSkip === 'true') {
        delete form.dataset.confirmSkip;
        return;
      }
      e.preventDefault();
      e.stopImmediatePropagation();
      const ok = await openModal(message);
      if (ok) {
        form.dataset.confirmSkip = 'true';
        if (typeof form.requestSubmit === 'function') {
          form.requestSubmit();
        } else {
          form.submit();
        }
        setTimeout(() => {
          delete form.dataset.confirmSkip;
        }, 0);
      }
    },
    true
  );

  document.addEventListener(
    'click',
    async (e) => {
      const target = e.target instanceof HTMLElement ? e.target.closest('[data-confirm-click]') : null;
      if (!target) return;
      const message = target.dataset.confirmClick || target.dataset.confirm;
      if (!message) return;
      if (target.dataset.confirmSkip === 'true') {
        delete target.dataset.confirmSkip;
        return;
      }
      e.preventDefault();
      const ok = await openModal(message);
      if (ok) {
        target.dataset.confirmSkip = 'true';
        target.click();
        setTimeout(() => delete target.dataset.confirmSkip, 0);
      }
    },
    true
  );
})();
