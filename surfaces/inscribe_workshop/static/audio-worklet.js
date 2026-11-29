// CoThinker — phone page: capture worklet (audio thread).
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Downsamples to 16 kHz, posts 40 ms s16le frames for the hub (C1) and runs the
// energy VAD on 10 ms frames, so the main thread can never delay stage 0.
import { EnergyVad, frameDb } from "./vad.js";
import { GainCalibration } from "./gain-calibration.js";
import { Downsampler, Chunker, toS16 } from "./pcm.js";

const PCM_FRAME = 640;   // 40 ms at 16 kHz -- C1 allows 20-100 ms
const VAD_FRAME = 160;   // 10 ms
const LEVEL_MS = 100;     // gain-calibration.js samples (db, floor, dtMs) frames this often
const LEVEL_FRAMES = LEVEL_MS / (VAD_FRAME / 16);   // VAD_FRAME samples at 16 kHz = 10 ms

class TableCapture extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const po = (options && options.processorOptions) || {};
    this.down = new Downsampler(sampleRate);       // AudioWorkletGlobalScope's own rate
    this.pcm = new Chunker(PCM_FRAME, Int16Array);
    this.vadIn = new Chunker(VAD_FRAME, Float32Array);
    this.vad = new EnergyVad(po.vad || {});
    // Gain calibration: watches this phone's own speech during interview
    // lap 1 and freezes a one-time dB correction, only EVER armed by the main thread (at
    // the start of lap 1) -- never on its own, never again once done.
    this.cal = new GainCalibration(po.cal || {});
    this.levelCount = 0;
    this.port.onmessage = (e) => {
      if (e.data && e.data.type === "arm_cal") this.cal.arm();
    };
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    const x = this.down.push(ch);
    for (const f of this.vadIn.push(x)) {
      const db = frameDb(f);
      // vad.js's own speaking/floor state is always driven by the RAW level -- its on/off
      // thresholds are already floor-relative and must keep working from
      // frame 1, before calibration (gain 0 dB) has had a chance to finish.
      const ev = this.vad.push(db);
      if (ev) this.port.postMessage({ kind: "vad", speaking: ev.speaking, onsetAgeMs: ev.onsetAgeMs });
      this.levelCount += 1;
      if (this.levelCount >= LEVEL_FRAMES) {
        this.levelCount = 0;
        const calResult = this.cal.push(db, this.vad.floor, LEVEL_MS);
        if (calResult) this.port.postMessage({ kind: "cal", ...calResult });
      }
    }
    for (const f of this.pcm.push(toS16(x))) this.port.postMessage({ kind: "pcm", buf: f.buffer }, [f.buffer]);
    return true;
  }
}

registerProcessor("table-capture", TableCapture);
