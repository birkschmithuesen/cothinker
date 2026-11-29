// CoThinker — phone page: per-phone gain calibration.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Pure; node-testable. Fed by audio-worklet.js's own 100 ms
// (db, floor, dtMs) frames -- the same ones vad.js's EnergyVad already consumes, so no
// new sampling path is needed.
//
// Measured: phones in the same room differ in input gain by up to ~25 dB
// (floor -66/-81/-91 dBFS). A fixed dBFS anchor (the mic-level ring) tuned on one phone
// is wrong on another. This module watches this phone's OWN speech during interview lap
// 1 and freezes a one-time gain_db correction so that anchor means the same mouth-
// distance on every phone.

export const GAIN_CAL_DEFAULTS = {
  speechOverFloorDb: 12,   // CAL_SPEECH_OVER_FLOOR_DB: a frame counts as speech at floor + this
  speechS: 10,             // CAL_SPEECH_S: this much speech time before gain locks in
  targetDbfs: -30,         // CAL_TARGET_DBFS: the level speech is calibrated TO
  minGainDb: -12,          // CAL_GAIN_MIN_DB
  maxGainDb: 30,           // CAL_GAIN_MAX_DB
};

// Nearest-rank percentile, same convention as the server's percentile().
function percentile(values, p) {
  const v = values.slice().sort((a, b) => a - b);
  if (!v.length) return null;
  const idx = Math.max(1, Math.ceil((p / 100) * v.length)) - 1;
  return v[idx];
}

export class GainCalibration {
  constructor(opts = {}) {
    this.o = Object.assign({}, GAIN_CAL_DEFAULTS, opts);
    this.armed = false;
    this.done = false;
    this.gainDb = 0;
    this.p90 = null;
    this.floor = null;
    this._samples = [];
    this._speechMs = 0;
  }

  // Start (or resume) collecting. A no-op once calibration is done -- re-calibration is
  // only ever an explicit reset(), never automatic (no running AGC).
  arm() {
    if (!this.done) this.armed = true;
  }

  disarm() {
    this.armed = false;
  }

  reset() {
    this.armed = false;
    this.done = false;
    this.gainDb = 0;
    this.p90 = null;
    this.floor = null;
    this._samples = [];
    this._speechMs = 0;
  }

  // The gain to apply right now: 0 dB until calibration finishes, then the frozen value.
  get gain() {
    return this.done ? this.gainDb : 0;
  }

  // db/floor: one of audio-worklet.js's 100 ms level frames (raw dBFS and vad.js's current,
  // frozen-while-speaking floor). dtMs: time this frame covers. Returns the calibration
  // result the moment it finishes (else null); also readable afterwards as gainDb/p90/floor.
  push(db, floor, dtMs) {
    if (this.done || !this.armed) return null;
    if (db >= floor + this.o.speechOverFloorDb) {
      this._samples.push(db);
      this._speechMs += dtMs;
    }
    if (this._speechMs < this.o.speechS * 1000) return null;
    const o = this.o;
    const p90 = percentile(this._samples, 90);
    const gainDb = Math.min(o.maxGainDb, Math.max(o.minGainDb, o.targetDbfs - p90));
    this.done = true;
    this.armed = false;
    this.p90 = p90;
    this.floor = floor;
    this.gainDb = gainDb;
    return { gainDb, p90, floor };
  }
}
