/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

document.addEventListener('DOMContentLoaded', () => {
  const debounce = (fn, wait = 140) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), wait);
    };
  };

  const state = new WeakMap();
  const ensureState = (list) => {
    if (!state.has(list)) state.set(list, { search: '', category: null, sort: null });
    return state.get(list);
  };

  const getSortValue = (el, key) => {
    const attr = `sort${key.charAt(0).toUpperCase()}${key.slice(1)}`;
    const raw = el.dataset[attr] || el.dataset[key] || el.dataset.filterText || '';
    if (!raw) return '';
    const normalized = raw.toString().toLowerCase();
    if (key.toLowerCase().includes('date') && !Number.isNaN(Date.parse(raw))) {
      return Date.parse(raw);
    }
    return normalized;
  };

  const applyFilters = (list) => {
    const current = ensureState(list);
    const items = Array.from(list.querySelectorAll('[data-filter-item]'));
    let visible = 0;

    items.forEach((item, idx) => {
      const text = (item.dataset.filterText || item.textContent || '').toLowerCase();
      const matchesSearch = !current.search || text.includes(current.search);
      const matchesCategory =
        !current.category || (item.dataset.filterCategory || '').toLowerCase() === current.category;
      const shouldShow = matchesSearch && matchesCategory;
      item.classList.toggle('is-hidden', !shouldShow);
      if (shouldShow) {
        visible += 1;
        item.style.setProperty('--reveal-order', idx);
      }
    });

    if (current.sort && current.sort.key) {
      const { key, direction } = current.sort;
      const sorted = [...items].sort((a, b) => {
        const aVal = getSortValue(a, key);
        const bVal = getSortValue(b, key);
        if (typeof aVal === 'number' && typeof bVal === 'number') {
          return direction === 'desc' ? bVal - aVal : aVal - bVal;
        }
        return direction === 'desc'
          ? bVal.toString().localeCompare(aVal.toString())
          : aVal.toString().localeCompare(bVal.toString());
      });
      sorted.forEach((item) => list.appendChild(item));
    }

    const emptyTarget = list.dataset.emptyTarget ? document.querySelector(list.dataset.emptyTarget) : null;
    if (emptyTarget) emptyTarget.hidden = visible !== 0;
  };

  const initSearchInputs = () => {
    document.querySelectorAll('[data-filter-search]').forEach((input) => {
      const targetSelector = input.dataset.filterSearch;
      const list = document.querySelector(targetSelector);
      if (!list) return;
      const runFilter = debounce(() => {
        ensureState(list).search = input.value.trim().toLowerCase();
        applyFilters(list);
      }, 120);
      input.addEventListener('input', runFilter);
    });
  };

  const initSortButtons = () => {
    document.querySelectorAll('[data-filter-sort]').forEach((btn) => {
      const targetSelector = btn.dataset.filterSort;
      const list = document.querySelector(targetSelector);
      if (!list) return;
      btn.addEventListener('click', () => {
        const current = ensureState(list);
        const isActive = btn.classList.contains('is-active');
        const key = btn.dataset.sortKey || 'title';
        const direction = btn.dataset.sortDirection || 'asc';

        Array.from(document.querySelectorAll('[data-filter-sort]')).forEach((el) => {
          if (el.dataset.filterSort === targetSelector) el.classList.remove('is-active');
        });

        current.sort = isActive ? null : { key, direction };
        if (!isActive) btn.classList.add('is-active');
        applyFilters(list);
      });
    });
  };

  const initDropdowns = () => {
    document.querySelectorAll('[data-filter-dropdown]').forEach((dropdown) => {
      const targetSelector = dropdown.dataset.filterTarget;
      const list = document.querySelector(targetSelector);
      if (!list) return;
      const trigger = dropdown.querySelector('[data-filter-dropdown-trigger]');
      const menu = dropdown.querySelector('[data-filter-dropdown-menu]');
      const label = dropdown.querySelector('[data-filter-dropdown-label]');
      const defaultLabel = dropdown.dataset.defaultLabel || 'All';

      const closeMenu = () => dropdown.classList.remove('is-open');
      const setLabel = (text) => {
        if (label) label.textContent = text || defaultLabel;
      };

      trigger?.addEventListener('click', () => {
        dropdown.classList.toggle('is-open');
      });

      menu?.querySelectorAll('[data-filter-option]').forEach((option) => {
        option.addEventListener('click', () => {
          const value = (option.dataset.filterValue || '').toLowerCase();
          const current = ensureState(list);
          current.category = value || null;
          menu.querySelectorAll('[data-filter-option]').forEach((btn) => btn.classList.remove('is-active'));
          option.classList.add('is-active');
          setLabel(option.textContent.trim());
          applyFilters(list);
          closeMenu();
        });
      });

      document.addEventListener('click', (e) => {
        if (!dropdown.contains(e.target)) closeMenu();
      });

      if (menu && !menu.querySelector('[data-filter-option].is-active')) {
        const first = menu.querySelector('[data-filter-option]');
        first?.classList.add('is-active');
      }
      setLabel(defaultLabel);
    });
  };

  const setupReveal = () => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );

    document.querySelectorAll('[data-animate]').forEach((el) => observer.observe(el));
  };

  const enableLazyImages = () => {
    document.querySelectorAll('img[data-lazy-img]').forEach((img) => {
      img.setAttribute('loading', 'lazy');
    });
  };

  initSearchInputs();
  initSortButtons();
  initDropdowns();
  document.querySelectorAll('[data-filter-list]').forEach((list) => applyFilters(list));
  setupReveal();
  enableLazyImages();
});
