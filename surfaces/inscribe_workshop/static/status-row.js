// CoThinker — phone: the status row (shared component).
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Mic icon + "Recording"/"Paused"/..., every recording state, every phone that shows it.
// Never touches `document` and never writes German text itself -- the caller (table.js)
// resolves `label` from strings.js and hands it in, so this file stays language-free like
// every other *.js module. Shared by several phone views: import this,
// never re-implement it. The "Move closer" hint this row
// also carried is removed -- level stays the only live-speech signal here.

export function renderStatus(el, { mode, label, level }) {
  el.dataset.mode = mode;
  const labelEl = el.querySelector("[data-status-label]");
  if (labelEl) labelEl.textContent = label || "";
  const iconEl = el.querySelector("[data-status-icon]");
  if (iconEl && typeof level === "number") iconEl.style.setProperty("--level", String(level));
}
