// CoThinker — named motion patterns.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Pure functions, no DOM: each returns a plain {durationMs, easing, ...}
// descriptor a caller plugs into whichever animation API it has (cytoscape's
// node.animate(), the Web Animations API's el.animate(), or a CSS
// transition/keyframe reference) -- the same descriptor shape works for the
// wall (JS-driven) and, read as data, documents what the phone skin's CSS
// (token-driven but hand-written, the stylesheet) must match. Node-testable
// in isolation, same reason table-state.js/
// vad.js stay DOM-free.
import { MOTION_MS, EASE_OUT, EASE_INOUT_SINE } from "./motion-values.js";

export function appear(durationMs = MOTION_MS.appear, easing = EASE_OUT) {
  return { durationMs, easing, opacity: [0, 1] };
}

// Dissolve is appear's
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

// The standard text-swap pattern: dissolve the old text out,
// then the new text appears -- appear()/dissolve()'s own default timing on both
// halves, so a caller never has to pick two numbers that happen to match. Pure
// descriptor, no DOM: the caller (e.g. the phone's lead-text switch, table.js)
// still owns setting textContent between the two halves.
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

// Terms contract towards the prologue -- no existing call site yet;
// defaults to the state token rather
// than inventing a new number for a pattern nothing uses yet.
export function contract(durationMs = MOTION_MS.state, easing = EASE_OUT) {
  return { durationMs, easing, property: "position" };
}

// "Switch everything to instant": zero the duration, keep every other
// field (a caller that reads `opacity`/`property` for non-timing reasons still can).
export function instantize(descriptor) {
  return { ...descriptor, durationMs: 0 };
}

// The two instant triggers combined, as one pure decision: the wall's own
// INSTANT_MODE parameter (read once at wall start, wall-config.js) OR the
// standard prefers-reduced-motion media query (read once by the caller, same
// pattern as prologue-words.js's `reducedMotion` argument) -- either alone is enough.
export function resolveInstant(instantModeFlag, prefersReducedMotion) {
  return Boolean(instantModeFlag) || Boolean(prefersReducedMotion);
}
