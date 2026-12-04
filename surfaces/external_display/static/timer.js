// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export const TIMER_S = 90;

export function timerText(remainingMs) {
  const over = remainingMs < 0;
  const s = over ? Math.floor(-remainingMs / 1000) : Math.ceil(remainingMs / 1000);
  const t = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return { text: over ? `+${t}` : t, overrun: over };
}

// No round is running yet (no questions, or still the intro step before round 1): the idle
// dash, never a stale number left over from a previous round. Otherwise the live countdown,
// including the first second of overrun ("+0:00" -- the sign and the color (#timer[data-overrun])
// already mark it as over; it only reaches "+0:01" a full second later).
export function timerDisplay(strings, hasQuestions, step, remainingMs) {
  if (!hasQuestions || step === "intro") return { text: strings.timerIdle, overrun: false };
  return timerText(remainingMs);
}

export const RING_PULSE_MS = 15000;   // Design Update 16: the last 15 s pulse gently

export function ringDisplay(remainingMs, totalMs) {
  const overtime = remainingMs < 0;
  const frac = overtime ? 0 : Math.min(1, Math.max(0, remainingMs / totalMs));
  return { frac, overtime, nearEnd: overtime || remainingMs <= RING_PULSE_MS };
}

export function phaseTimerDisplay(elapsedMs, maxMs) {
  const clamped = Math.max(0, elapsedMs);
  const shown = maxMs > 0 ? Math.min(clamped, maxMs) : clamped;
  const s = Math.floor(shown / 1000);
  const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return { text, overrun: maxMs > 0 && clamped >= maxMs };
}

export function phaseTimerFrac(elapsedMs, maxMs) {
  if (!(maxMs > 0)) return null;
  const clamped = Math.max(0, elapsedMs);
  return Math.max(0, Math.min(1, (maxMs - clamped) / maxMs));
}
