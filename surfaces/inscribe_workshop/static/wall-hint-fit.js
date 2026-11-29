// CoThinker — wall: pure font-shrink math for the one hint line.
// Pure, no DOM -- same split as wall-separators.js, for the same reason: wall.js's
// own top-level code needs a real document (canvas contexts etc.) and crashes under plain
// node, so this stays its own module to run for real in node.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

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
