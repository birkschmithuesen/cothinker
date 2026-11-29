// CoThinker — phone page: energy-based voice activity detector (stage 0).
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Shared by audio-worklet.js (audio thread); pure, so it also runs under node.
// No model, no download: a level against an adaptive noise floor, with hysteresis.

export const VAD_DEFAULTS = {
  frameMs: 10,        // analysis frame: 160 samples at 16 kHz
  onDb: 12,           // speech starts at floor + onDb ...
  offDb: 6,           // ... and continues while above floor + offDb (hysteresis)
  // floorMinDb replaces the old absolute minDb. minDb capped "on"/"off"
  // at an absolute -50 dBFS, "whatever the floor says" -- meant as a safety net against a
  // collapsed floor, but phones differ in input gain by up to ~25 dB (measured:
  // three phones, same room, floor -66/-81/-91 dBFS), so on quiet phones floor+onDb (e.g.
  // -91+12=-79) never reached -50 and their own speech was never detected at all. The guard
  // is now on the FLOOR itself, not on the speech threshold: true digital silence (no mic
  // signal) must not let a trivial blip 12 dB over an unbounded-low floor read as speech.
  floorMinDb: -100,
  attack: 3,          // consecutive loud frames before "speaking" (30 ms)
  hangMs: 300,        // quiet time before "not speaking"
  floorRiseMs: 2000,  // the floor rises slowly towards the level; it drops at once
  floorInitDb: -70,
};

export function frameDb(samples) {
  let sum = 0;
  for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
  const rms = Math.sqrt(sum / Math.max(1, samples.length));
  return rms > 0 ? Math.max(-120, 20 * Math.log10(rms)) : -120;
}

export class EnergyVad {
  constructor(opts = {}) {
    this.o = Object.assign({}, VAD_DEFAULTS, opts);
    this.floor = this.o.floorInitDb;
    this.speaking = false;
    this.loudRun = 0;   // consecutive frames at or above the on threshold
    this.quietMs = 0;
  }

  // One frame's level in dBFS. Returns null, or {speaking, onsetAgeMs}; onsetAgeMs is the
  // audio time from the start of the first loud frame to the end of this one.
  push(db) {
    const o = this.o;
    // The floor is derived from non-speech frames only: while
    // speaking it is frozen, not updated at all. An earlier version updated it
    // unconditionally, so during continuous speech the floor converged toward the
    // speech level within a few seconds, collapsing SNR to ~0 -- and, worse, could
    // make "off" exceed a steady speech level, ending speech only because the
    // floor caught up, not because the speaker stopped.
    if (!this.speaking) {
      if (db < this.floor) this.floor = db;
      else this.floor += (db - this.floor) * (o.frameMs / o.floorRiseMs);
      this.floor = Math.max(this.floor, o.floorMinDb);
    }
    const on = this.floor + o.onDb;
    const off = this.floor + o.offDb;

    if (!this.speaking) {
      if (db < on) { this.loudRun = 0; return null; }
      this.loudRun += 1;
      if (this.loudRun < o.attack) return null;
      this.speaking = true;
      this.quietMs = 0;
      return { speaking: true, onsetAgeMs: this.loudRun * o.frameMs };
    }
    if (db >= off) { this.quietMs = 0; return null; }
    this.quietMs += o.frameMs;
    if (this.quietMs < o.hangMs) return null;
    this.speaking = false;
    this.loudRun = 0;
    return { speaking: false, onsetAgeMs: null };
  }
}
