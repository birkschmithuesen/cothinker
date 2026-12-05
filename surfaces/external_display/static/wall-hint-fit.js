// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// Scales the font down from `nominalPx` towards `minPx` so a run measured at
// `measuredWidthAtNominal` px (the hint text, measured once at `nominalPx`) fits within
// `maxWidthPx` -- the same linear-scale-then-clamp formula wall.js's own
// enforceQuoteCapacity() already uses for the travelling quote ring, so one scaling idea
// serves both. Never scales UP past `nominalPx` (there is no "too much room" case here,
// same as the quote ring); a non-positive/unknown measured width (e.g. before layout) is
// treated as already fitting, never a crash or a NaN size.
export function fitHintFontPx(measuredWidthAtNominal, nominalPx, minPx, maxWidthPx) {
  if (!(measuredWidthAtNominal > 0) || measuredWidthAtNominal <= maxWidthPx) return nominalPx;
  const scaled = nominalPx * (maxWidthPx / measuredWidthAtNominal);
  return Math.max(minPx, scaled);
}

// True when the hint, at the font `fontPx` it was fitted to, is still wider than `maxWidthPx`
// (the minimum font was reached): then it wraps onto a second line instead of being clipped.
// A harmless guard only: it needs a line wider than the box at the minimum font, which real
// copy never reaches. It is NOT what fixed the clipped headline in the sign-off render -- that
// clip came from the render viewport (see tools/design_gate/viewport.py).
export function hintNeedsWrap(measuredWidthAtNominal, nominalPx, fontPx, maxWidthPx) {
  if (!(measuredWidthAtNominal > 0) || !(nominalPx > 0)) return false;
  return measuredWidthAtNominal * (fontPx / nominalPx) > maxWidthPx;
}

// The box style for the hint at the font it was fitted to: nowrap + hidden normally, normal
// wrapping inside side padding when even the minimum font overflows `maxWidthPx`.
export function hintBoxStyle(measuredWidthAtNominal, nominalPx, fontPx, maxWidthPx, wallWidthPx) {
  const wrap = hintNeedsWrap(measuredWidthAtNominal, nominalPx, fontPx, maxWidthPx);
  return {
    whiteSpace: wrap ? "normal" : "nowrap",
    overflow: wrap ? "visible" : "hidden",
    padding: wrap ? `0 ${(wallWidthPx - maxWidthPx) / 2}px` : "0",
  };
}

// Fits the hint element: sets its font size (fitHintFontPx) and its box style (hintBoxStyle).
// wall.js's refitHint() calls this with the measured width, so a test can drive it with a stub
// element. Returns the fitted font size.
export function fitHintElement(el, { measured, nominal, min, maxWidth, wallWidth }) {
  const fitted = fitHintFontPx(measured, nominal, min, maxWidth);
  el.style.fontSize = fitted + "px";
  Object.assign(el.style, hintBoxStyle(measured, nominal, fitted, maxWidth, wallWidth));
  el.style.boxSizing = "border-box";
  return fitted;
}
