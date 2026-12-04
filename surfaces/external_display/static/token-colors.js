// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// The one place the canvas/SVG code reads a colour from the design tokens (ADR 0023):
// `tokens.css` (generated) defines `--ct-*` on `[data-theme="display"]`, and a canvas needs
// the resolved value, never a `var(...)` string. Import-safe without a DOM (node harnesses
// get the fallback, "" by default).

export function cssVar(name, fallback = "") {
  if (typeof document === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

/** The resolved value of the design token `--ct-<name>` (ink, surface, warn, ok, ...). */
export function token(name) {
  return cssVar(`--ct-${name}`);
}
