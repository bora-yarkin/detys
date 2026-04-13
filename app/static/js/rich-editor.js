/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  const registerModules = () => {
    if (window.ImageResize && window.Quill) {
      // Prevent double registration
      const existing = window.Quill.imports?.['modules/imageResize'];
      if (!existing) {
        window.Quill.register('modules/imageResize', window.ImageResize);
      }
    }
  };

  const initEditor = (el) => {
    const inputId = el.dataset.inputId;
    const input = document.getElementById(inputId);
    if (!input) return;

    const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
    const uploadUrl = el.dataset.uploadUrl || '';
    const placeholder = el.dataset.placeholder || 'Start writing...';
    const countTarget = el.dataset.countTarget ? document.querySelector(el.dataset.countTarget) : null;
    const statusTarget = el.dataset.statusTarget ? document.querySelector(el.dataset.statusTarget) : null;
    const restoreTarget = el.dataset.restoreTarget ? document.querySelector(el.dataset.restoreTarget) : null;
    const draftKey = el.dataset.draftKey;

    const quill = new Quill(el, {
      theme: 'snow',
      placeholder,
      modules: {
        toolbar: {
          container: [
            [{ header: [1, 2, 3, false] }],
            ['bold', 'italic', 'underline', 'strike'],
            [{ list: 'ordered' }, { list: 'bullet' }],
            [{ align: [] }],
            ['link', 'image', 'blockquote', 'code-block'],
            ['clean'],
          ],
        },
        history: { delay: 500, maxStack: 500 },
        imageResize: window.ImageResize ? {} : undefined,
      },
    });

    const syncContent = () => {
      input.value = quill.root.innerHTML.trim();
    };

    const updateWordCount = () => {
      if (!countTarget) return;
      const text = quill.getText().trim();
      const count = text ? text.split(/\s+/).length : 0;
      countTarget.textContent = `${count} ${count === 1 ? 'word' : 'words'}`;
    };

    const storage = {
      get: (key) => {
        try { return localStorage.getItem(key); } catch (_) { return null; }
      },
      set: (key, value) => {
        try { localStorage.setItem(key, value); } catch (_) { /* ignore */ }
      },
      remove: (key) => {
        try { localStorage.removeItem(key); } catch (_) { /* ignore */ }
      },
    };

    const saveDraft = () => {
      if (!draftKey) return;
      storage.set(draftKey, input.value);
      if (statusTarget) {
        statusTarget.textContent = 'Draft saved';
        statusTarget.classList.add('is-saved');
      }
    };

    let saveTimer = null;
    const queueSave = () => {
      if (!draftKey) return;
      if (statusTarget) {
        statusTarget.textContent = 'Saving...';
        statusTarget.classList.remove('is-saved');
      }
      clearTimeout(saveTimer);
      saveTimer = setTimeout(saveDraft, 500);
    };

    const handleChange = () => {
      syncContent();
      updateWordCount();
      queueSave();
    };

    const maybeRestoreDraft = () => {
      if (!draftKey) return;
      const stored = storage.get(draftKey);
      if (!stored) return;
      const applyDraft = () => {
        quill.root.innerHTML = stored;
        syncContent();
        updateWordCount();
        if (statusTarget) statusTarget.textContent = 'Draft restored';
        if (restoreTarget) restoreTarget.hidden = true;
      };
      if (!input.value) {
        applyDraft();
      } else if (restoreTarget) {
        restoreTarget.hidden = false;
        restoreTarget.addEventListener('click', applyDraft, { once: true });
      }
    };

    const uploadImage = () => {
      if (!uploadUrl) return;
      const picker = document.createElement('input');
      picker.type = 'file';
      picker.accept = 'image/*';
      picker.click();
      picker.onchange = () => {
        const file = picker.files?.[0];
        if (!file) return;
        const fd = new FormData();
        fd.append('file', file);
        if (csrf) fd.append('csrf_token', csrf);
        fetch(uploadUrl, {
          method: 'POST',
          body: fd,
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        })
          .then((res) => res.json())
          .then((data) => {
            if (data?.url) {
              const range = quill.getSelection() || { index: quill.getLength() };
              quill.insertEmbed(range.index, 'image', data.url, Quill.sources.USER);
              quill.setSelection(range.index + 1);
            }
          })
          .catch(() => { /* ignore upload errors */ });
      };
    };

    const toolbar = quill.getModule('toolbar');
    if (toolbar) {
      toolbar.addHandler('image', uploadUrl ? uploadImage : () => {});
    }

    // Seed initial content
    if (input.value) {
      quill.clipboard.dangerouslyPasteHTML(input.value);
    }
    syncContent();
    updateWordCount();
    quill.on('text-change', handleChange);
    maybeRestoreDraft();

    const form = el.closest('form');
    form?.addEventListener('submit', () => {
      if (draftKey) storage.remove(draftKey);
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.Quill) return;
    registerModules();
    document.querySelectorAll('[data-rich-editor]').forEach(initEditor);
  });
})();
