/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

document.addEventListener('DOMContentLoaded', () => {
  const root = document.documentElement;
  const themeToggle = document.getElementById('theme-toggle');
  const themeIcon = document.getElementById('theme-icon');
  const navToggle = document.querySelector('[data-menu-toggle]');
  const navPanel = document.querySelector('[data-menu-panel]');
  const navBackdrop = document.querySelector('[data-menu-backdrop]');
  const navClose = document.querySelector('[data-menu-close]');
  const searchOpenButtons = document.querySelectorAll('[data-search-toggle]');
  const searchCloseButton = document.querySelector('[data-search-close]');
  const searchDropdown = document.querySelector('[data-search-dropdown]');
  const toastCloseButtons = document.querySelectorAll('[data-close-flash], .toast-close');
  const debounce = (fn, wait = 180) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), wait);
    };
  };

  const setTheme = (theme) => {
    root.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
    if (!themeIcon) return;
    themeIcon.classList.remove('fa-moon', 'fa-sun');
    themeIcon.classList.add(theme === 'dark' ? 'fa-sun' : 'fa-moon');
  };

  const storedTheme = localStorage.getItem('theme');
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  setTheme(storedTheme || (prefersDark ? 'dark' : 'light'));

  themeToggle?.addEventListener('click', () => {
    const nextTheme = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    setTheme(nextTheme);
  });

  const openPanel = () => {
    navPanel?.classList.add('is-open');
    navBackdrop?.classList.add('is-open');
    navToggle?.setAttribute('aria-expanded', 'true');
  };

  const closePanel = () => {
    navPanel?.classList.remove('is-open');
    navBackdrop?.classList.remove('is-open');
    navToggle?.setAttribute('aria-expanded', 'false');
  };

  const setSearchExpanded = (expanded) => {
    searchOpenButtons.forEach((btn) =>
      btn.setAttribute('aria-expanded', expanded ? 'true' : 'false'),
    );
  };

  const openSearchDropdown = () => {
    if (!searchDropdown) return;
    searchDropdown.classList.add('is-open');
    searchDropdown.querySelector('input')?.focus({ preventScroll: true });
    setSearchExpanded(true);
  };

  const closeSearchDropdown = () => {
    searchDropdown?.classList.remove('is-open');
    setSearchExpanded(false);
  };

  navToggle?.addEventListener('click', () => {
    closeSearchDropdown();
    const isOpen = navPanel?.classList.contains('is-open');
    if (isOpen) {
      closePanel();
    } else {
      openPanel();
    }
  });

  navClose?.addEventListener('click', closePanel);
  navBackdrop?.addEventListener('click', closePanel);

  navPanel?.addEventListener('click', (e) => {
    if (e.target.tagName === 'A' || e.target.closest('button')) {
      closePanel();
    }
  });

  searchOpenButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const isOpen = searchDropdown?.classList.contains('is-open');
      if (isOpen) {
        closeSearchDropdown();
      } else {
        closePanel();
        openSearchDropdown();
      }
    });
  });

  searchCloseButton?.addEventListener('click', closeSearchDropdown);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closePanel();
      closeSearchDropdown();
    }
  });

  document.addEventListener('click', (e) => {
    if (!searchDropdown || !searchDropdown.classList.contains('is-open')) return;
    const toggleClicked = Array.from(searchOpenButtons).some((btn) => btn.contains(e.target));
    if (toggleClicked || searchDropdown.contains(e.target)) return;
    closeSearchDropdown();
  });

  const dismissToast = (toastEl) => {
    if (!toastEl) return;
    toastEl.classList.remove('is-visible');
    toastEl.classList.add('removing');
    setTimeout(() => toastEl.remove(), 260);
  };

  toastCloseButtons.forEach((button) => {
    button.addEventListener('click', () => {
      const toast = button.closest('.toast-item, .flash');
      dismissToast(toast);
    });
  });

  const initialToasts = document.querySelectorAll('.toast-item, .flash');
  initialToasts.forEach((toast) => {
    setTimeout(() => dismissToast(toast), 6000);
  });

  const setupLiveSearch = () => {
    const searchForm = document.querySelector('[data-search-form]');
    const searchInput = document.querySelector('[data-search-input]');
    const results = document.querySelector('[data-search-results]');
    if (!searchForm || !searchInput || !results) return;

    let controller = null;
    let activeIndex = -1;

    const clearResults = () => {
      results.innerHTML = '';
      results.hidden = true;
      activeIndex = -1;
    };

    const buildGroup = (label, icon, items) => {
      if (!items || !items.length) return '';
      const list = items
        .map(
          (item) => `
          <a class="search-row" href="${item.url}" data-search-result>
            <div class="search-icon">${icon}</div>
            <div class="search-copy">
              <p class="search-title">${item.title || item.name}</p>
              ${
                item.subtitle
                  ? `<p class="search-sub">${item.subtitle}</p>`
                  : ''
              }
            </div>
            <i class="fas fa-arrow-up-right-from-square"></i>
          </a>`
        )
        .join('');
      return `<div class="search-group"><p class="muted search-group-label">${label}</p>${list}</div>`;
    };

    const renderResults = (payload) => {
      const searchTerm = searchInput.value.trim();
      const clubs =
        payload?.clubs?.map((c) => ({
          ...c,
          title: c.name,
          subtitle: c.description || '',
        })) || [];
      const events =
        payload?.events?.map((e) => ({
          ...e,
          subtitle: [e.date, e.club, e.category].filter(Boolean).join(' • '),
        })) || [];
      const posts =
        payload?.posts?.map((p) => ({
          ...p,
          subtitle: [p.author, p.posted_at?.split('T')[0]].filter(Boolean).join(' • '),
        })) || [];

      const markup = [
        buildGroup('Clubs', '<i class="fas fa-people-group"></i>', clubs),
        buildGroup('Events', '<i class="fas fa-calendar-days"></i>', events),
        buildGroup('Posts', '<i class="fas fa-newspaper"></i>', posts),
      ]
        .filter(Boolean)
        .join('');

      const footerLink = searchTerm
        ? `<div class="search-footer">
            <span class="muted">Press Enter to open full search</span>
            <a href="/search?q=${encodeURIComponent(searchTerm)}" class="btn btn-ghost btn-sm">Open results</a>
           </div>`
        : '';

      results.innerHTML = markup || `<div class="search-empty">No quick matches</div>`;
      results.insertAdjacentHTML('beforeend', footerLink);
      results.hidden = false;
      activeIndex = -1;
    };

    const fetchResults = async (term) => {
      if (term.length < 2) {
        clearResults();
        return;
      }

      if (controller) controller.abort();
      controller = new AbortController();
      try {
        const res = await fetch(`/search?format=json&q=${encodeURIComponent(term)}`, {
          headers: { Accept: 'application/json' },
          signal: controller.signal,
        });
        if (!res.ok) throw new Error('Search failed');
        const data = await res.json();
        renderResults(data);
      } catch (err) {
        if (err.name === 'AbortError') return;
        clearResults();
      }
    };

    const focusResult = (index) => {
      const items = results.querySelectorAll('[data-search-result]');
      items.forEach((item) => item.classList.remove('is-active'));
      if (index < 0 || index >= items.length) return;
      items[index].classList.add('is-active');
      items[index].focus();
    };

    const handleKeys = (e) => {
      if (results.hidden) return;
      const items = results.querySelectorAll('[data-search-result]');
      if (!items.length) return;
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        activeIndex = Math.min(items.length - 1, activeIndex + 1);
        focusResult(activeIndex);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        activeIndex = Math.max(0, activeIndex - 1);
        focusResult(activeIndex);
      } else if (e.key === 'Enter' && activeIndex >= 0) {
        e.preventDefault();
        items[activeIndex].click();
      } else if (e.key === 'Escape') {
        clearResults();
      }
    };

    const onInput = debounce((e) => fetchResults(e.target.value.trim()), 200);
    searchInput.addEventListener('input', onInput);
    searchInput.addEventListener('focus', () => {
      if (searchInput.value.trim().length >= 2) fetchResults(searchInput.value.trim());
    });
    searchInput.addEventListener('keydown', handleKeys);
    document.addEventListener('click', (e) => {
      if (searchForm.contains(e.target) || searchDropdown?.contains(e.target)) return;
      clearResults();
    });
  };

  setupLiveSearch();
});
