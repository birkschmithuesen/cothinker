// CoThinker — phone page: the question timer. Pure; node tests it.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// ~1.5 min per question. At zero it only shows the overrun:
// the group decides when to go on, so nothing here advances.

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

export const RING_PULSE_MS = 15000;   // The last 15 s pulse gently

// Phone 1's answer countdown is a draining ring,
// no mm:ss. That drops the ring's own centre digits too --
// no digits/seconds anywhere on the phone, so this returns no seconds field at all.
// The ring itself just stops draining at 0 and turns --overtime once time runs out.
export function ringDisplay(remainingMs, totalMs) {
  const overtime = remainingMs < 0;
  const frac = overtime ? 0 : Math.min(1, Math.max(0, remainingMs / totalMs));
  return { frac, overtime, nearEnd: overtime || remainingMs <= RING_PULSE_MS };
}

// the wall's own master timer for the whole phase (first use: the
// interview step; built as its own reusable module so discussion/feedback, cue-sheet Nr.
// 21/26, can reuse it unchanged once those phases exist). Counts UP mm:ss from the phase's
// own t0, never a countdown ring -- that per-answer/per-round display is exactly what 
// removes from the interview phones. `maxMs <= 0` means no limit configured (the hub's own
// "0 = off" convention for interview_max_s): the timer then only ever counts up, never
// overrun. `elapsedMs` is clamped at 0 so a client whose clock races slightly ahead of the
// wall's own `phase_started_at_ms` never shows a negative/garbled time.
export function phaseTimerDisplay(elapsedMs, maxMs) {
  const clamped = Math.max(0, elapsedMs);
  const shown = maxMs > 0 ? Math.min(clamped, maxMs) : clamped;
  const s = Math.floor(shown / 1000);
  const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return { text, overrun: maxMs > 0 && clamped >= maxMs };
}

// The wall's master timer ring used to be a static CSS border with no
// progress at all: this is the ring's own
// draining-arc fraction, how much of maxMs is still REMAINING -- independent of
// phaseTimerDisplay()'s digits, which keep counting UP unchanged
// (a deliberate decision). 1 at the phase's own t0,
// shrinking to 0 once maxMs is reached, same clamp-at-zero posture as
// phaseTimerDisplay() so clock skew never draws past either end. `null` when no
// plan duration is configured (maxMs <= 0, the hub "0 = off" convention) --
// the caller then draws no arc at all, same as the reference design's own look.
export function phaseTimerFrac(elapsedMs, maxMs) {
  if (!(maxMs > 0)) return null;
  const clamped = Math.max(0, elapsedMs);
  return Math.max(0, Math.min(1, (maxMs - clamped) / maxMs));
}
