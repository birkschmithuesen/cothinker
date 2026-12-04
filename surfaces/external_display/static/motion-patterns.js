// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { MOTION_MS, EASE_OUT, EASE_INOUT_SINE } from "./motion-values.js";

export function appear(durationMs = MOTION_MS.appear, easing = EASE_OUT) {
  return { durationMs, easing, opacity: [0, 1] };
}

// "Groups dissolve, feedback" (transitions-inventar-2026-11-02.md) -- appear's
// opposite direction; defaults to the same timing so the two always pair, but any
// call site using appear()'s override (e.g. the wall's poster fade) overrides both.
export function dissolve(durationMs = MOTION_MS.appear, easing = EASE_OUT) {
  return { durationMs, easing, opacity: [1, 0] };
}

export function glide(durationMs = MOTION_MS.glide, easing = EASE_INOUT_SINE) {
  return { durationMs, easing, property: "position" };
}

// bar-grow is glide's value-changing sibling (a width/font-size/share interpolating,
// not a position) -- same default timing as glide because that is the one call site
// today (the wall's quote-capacity font scaling, which already reused GLIDE_MS).
export function barGrow(durationMs = MOTION_MS.glide, easing = EASE_INOUT_SINE) {
  return { durationMs, easing, property: "value" };
}

export function textSwap(durationMs = MOTION_MS.appear, easing = EASE_OUT) {
  return { out: dissolve(durationMs, easing), in: appear(durationMs, easing) };
}

export function breathe(durationMs = MOTION_MS.breathe, easing = "ease-in-out") {
  return { durationMs, easing, infinite: true };
}

export function pulse(durationMs = MOTION_MS.pulse, easing = "ease-in-out") {
  return { durationMs, easing, infinite: true };
}

export function roomTransition(durationMs = MOTION_MS.room, easing = "ease") {
  return { durationMs, easing, opacity: [0, 1] };
}

export function contract(durationMs = MOTION_MS.state, easing = EASE_OUT) {
  return { durationMs, easing, property: "position" };
}

// MUST 4's "switch everything to instant": zero the duration, keep every other
// field (a caller that reads `opacity`/`property` for non-timing reasons still can).
export function instantize(descriptor) {
  return { ...descriptor, durationMs: 0 };
}

// MUST 4's two instant triggers combined, as one pure decision: the wall's own
// INSTANT_MODE parameter (read once at wall start, wall-config.js) OR the
// standard prefers-reduced-motion media query (read once by the caller, same
// pattern as prologue-words.js's `reducedMotion` argument) -- either alone is enough.
export function resolveInstant(instantModeFlag, prefersReducedMotion) {
  return Boolean(instantModeFlag) || Boolean(prefersReducedMotion);
}
