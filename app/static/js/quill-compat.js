/* SPDX-FileCopyrightText: 2026 Bora Yarkın */
/* SPDX-License-Identifier: GPL-3.0-only */

(() => {
  // Quill 2 dropped Attributor.Style from the parchment export, but the
  // image-resize plugin expects it. Bridge to the new StyleAttributor so the
  // plugin can register without throwing.
  const { Quill } = window;
  if (!Quill || typeof Quill.import !== 'function') return;

  const parchment = Quill.import('parchment');
  if (!parchment) return;

  if (parchment.StyleAttributor && parchment.Attributor && !parchment.Attributor.Style) {
    parchment.Attributor.Style = parchment.StyleAttributor;
  }

  // Older plugins read from Quill.imports; keep it in sync.
  Quill.imports = Quill.imports || {};
  if (!Quill.imports.parchment) {
    Quill.imports.parchment = parchment;
  }
})();
