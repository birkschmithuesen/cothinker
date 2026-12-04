// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { MOTION_MS, EASE_OUT, EASE_INOUT_SINE } from "./motion-values.js";

function cssVar(name, fallback) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

function msVar(name, fallbackMs) {
  const raw = cssVar(name, `${fallbackMs}ms`);
  const m = /^([\d.]+)(ms|s)$/.exec(raw);
  if (!m) return fallbackMs;
  return Number(m[1]) * (m[2] === "s" ? 1000 : 1);
}

export const MOTION = {
  tap: msVar("--motion-tap", MOTION_MS.tap),
  state: msVar("--motion-state", MOTION_MS.state),
  appear: msVar("--motion-appear", MOTION_MS.appear),
  reveal: msVar("--motion-reveal", MOTION_MS.reveal),
  glide: msVar("--motion-glide", MOTION_MS.glide),
  room: msVar("--motion-room", MOTION_MS.room),
  tapMeter: msVar("--motion-tap-meter", MOTION_MS.tapMeter),
  breathe: msVar("--motion-breathe", MOTION_MS.breathe),
  pulse: msVar("--motion-pulse", MOTION_MS.pulse),
  poster: msVar("--motion-poster", MOTION_MS.poster),
  termAppear: msVar("--motion-term-appear", MOTION_MS.termAppear),
  clusterTransition: msVar("--motion-cluster-transition", MOTION_MS.clusterTransition),
  easeOut: cssVar("--ease-out", EASE_OUT),
  easeInOutSine: cssVar("--ease-inout-sine", EASE_INOUT_SINE),
};

// MUST 4's OS-level trigger -- read once at wall start (matchMedia itself, not its
// result, is the live thing; a page never needs to re-poll this, same as
// prologue-words.js's own `reducedMotion` argument, read once by its caller too).
export function prefersReducedMotion() {
  return typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
}
