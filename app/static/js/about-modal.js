/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const bindModal = (triggerSelector, modalSelector, closeSelector) => {
    const trigger = document.querySelector(triggerSelector);
    const modal = document.querySelector(modalSelector);
    if (!trigger || !modal) return;
    const closes = modal.querySelectorAll(closeSelector);

    const open = () => {
      modal.hidden = false;
      requestAnimationFrame(() => modal.classList.add('is-open'));
    };
    const close = () => {
      modal.classList.remove('is-open');
      setTimeout(() => { modal.hidden = true; }, 150);
    };

    trigger.addEventListener('click', open);
    closes.forEach((el) => el.addEventListener('click', close));
    modal.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    bindModal('[data-about-more]', '[data-about-modal]', '[data-about-close]');
    bindModal('[data-event-about-more]', '[data-event-about-modal]', '[data-event-about-close]');
  });
})();
