// CoThinker — phone: the draining ring (shared component).
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Pure DOM write, no `document` reference, so node tests it with a hand-built mock element.
// Shared by several phone views: import this,
// never re-implement it. The look (conic-gradient, red/blink) is the stylesheet's job; this
// file only ever sets --ring-frac and the two state attributes CSS keys off.
// There are no digits/seconds in the ring, on any phone -- dropped
// for good, not just hidden, so there is nothing left here to write into a centre label.

export function renderRing(el, { frac, overtime, nearEnd }) {
  el.style.setProperty("--ring-frac", String(Math.min(1, Math.max(0, frac))));
  if (overtime) el.dataset.overtime = "1"; else delete el.dataset.overtime;
  if (nearEnd) el.dataset.pulse = "1"; else delete el.dataset.pulse;
}
