// CoThinker — phone page: downsampling to 16 kHz s16le and fixed-size framing.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Shared by audio-worklet.js and any node harness. C1 wants PCM s16le, 16 kHz, mono.

export const OUT_RATE = 16000;

// Windowed-sinc (Hann) low-pass, normalised to unity gain at DC.
export function lowpassTaps(inRate, cutoffHz = 7000, n = 63) {
  const fc = cutoffHz / inRate, m = (n - 1) / 2, taps = [];
  let sum = 0;
  for (let i = 0; i < n; i++) {
    const k = i - m;
    const sinc = k === 0 ? 2 * fc : Math.sin(2 * Math.PI * fc * k) / (Math.PI * k);
    const w = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1));
    taps.push(sinc * w);
    sum += sinc * w;
  }
  return taps.map((t) => t / sum);
}

// Streaming: FIR low-pass at the input rate, then linear interpolation at 16 kHz positions.
export class Downsampler {
  constructor(inRate) {
    this.ratio = inRate / OUT_RATE;
    this.taps = inRate === OUT_RATE ? [1] : lowpassTaps(inRate);
    this.hist = new Float32Array(this.taps.length);
    this.h = 0;        // ring index of the next write
    this.n = 0;        // global index of the next filtered input sample
    this.t = 0;        // next output position, in input samples
    this.prevY = 0;
  }

  push(input) {
    const out = [];
    const L = this.hist.length;
    for (let i = 0; i < input.length; i++) {
      this.hist[this.h] = input[i];
      let y = 0, j = this.h;
      for (let k = 0; k < L; k++) {
        y += this.taps[k] * this.hist[j];
        j = j === 0 ? L - 1 : j - 1;
      }
      this.h = (this.h + 1) % L;
      const idx = this.n;
      while (this.t <= idx) {
        const frac = this.t - (idx - 1);          // in (0, 1]
        out.push(this.prevY + (y - this.prevY) * frac);
        this.t += this.ratio;
      }
      this.prevY = y;
      this.n += 1;
    }
    return Float32Array.from(out);
  }
}

export function toS16(x) {
  const out = new Int16Array(x.length);
  for (let i = 0; i < x.length; i++) {
    const v = Math.round(x[i] * 32767);
    out[i] = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
  }
  return out;
}

export class Chunker {
  constructor(size, Type) {
    this.size = size;
    this.Type = Type;
    this.buf = new Type(size);
    this.fill = 0;
  }

  push(arr) {
    const out = [];
    for (let i = 0; i < arr.length;) {
      const take = Math.min(this.size - this.fill, arr.length - i);
      this.buf.set(arr.subarray(i, i + take), this.fill);
      this.fill += take;
      i += take;
      if (this.fill === this.size) {
        out.push(this.buf);
        this.buf = new this.Type(this.size);
        this.fill = 0;
      }
    }
    return out;
  }
}
