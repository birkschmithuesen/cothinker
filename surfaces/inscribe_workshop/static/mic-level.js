// CoThinker — phone page: mic-phone level ring.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Pure; no DOM, no worklet -- shared by table.js (browser) and any node harness.
// Reuses the PCM frames table.js already receives from the worklet (vad.js's own `frameDb`
// formula, scaled for signed 16-bit samples) -- no new worklet message type.
//
// The ring is purely visual feedback (how loud is my mic picking me up right now); the
// last "move closer" hint it used to sit next to has been removed. An earlier version of
// this module also carried an
// absolute-dBFS "come closer" hint (MIC_LOW_DB = -40 dBFS); measurements on a phone showed
// that speech at 15 cm is already -44 dBFS, so that absolute threshold would warn at every
// distance -- dropped in favor of an SNR rule,
// which has itself now been removed.

export function pcmDbfs(samples) {
  let sum = 0;
  for (let i = 0; i < samples.length; i++) {
    const x = samples[i] / 32768;
    sum += x * x;
  }
  const rms = Math.sqrt(sum / Math.max(1, samples.length));
  return rms > 0 ? Math.max(-120, 20 * Math.log10(rms)) : -120;
}

// The shared 0..1 fraction both ringScale() and micLevelFraction() below scale from --
// clamped at both ends, same dB window either reads.
function levelFraction(db, minDb, maxDb) {
  return Math.max(0, Math.min(1, (db - minDb) / (maxDb - minDb)));
}

// A calm ring: maps a dBFS level onto a CSS transform scale, clamped at both ends so a
// quiet room never shrinks it below its resting size and a loud peak never runs away.
export function ringScale(db, { minDb = -60, maxDb = -10, minScale = 1, maxScale = 2.2 } = {}) {
  return minScale + levelFraction(db, minDb, maxDb) * (maxScale - minScale);
}

// Mic-level icon: the same dBFS level as ringScale above, as a plain
// 0..1 fraction ("smoothed RMS 0..1") -- the icon's own CSS does `scale(0.6 + 0.4 * level)`,
// not this file's own min/max-scale mapping (the icon needs the raw 0..1 value as a custom
// property, the ring needs an already-computed CSS scale() argument).
export function micLevelFraction(db, { minDb = -60, maxDb = -10 } = {}) {
  return levelFraction(db, minDb, maxDb);
}
