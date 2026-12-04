// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// --- capacity tables, versions 1-3 only ------------------------------------

// `size` is the module grid's own side length (4*version + 17, same formula
// the spec gives for every version). `dataCw`/`ecCw` are this version/level's
// data and error-correction codeword counts -- taken straight from the
// spec's EC block table; every version<=3 at L/M happens to use exactly one
// block (no splitting), so these two numbers are the whole story.
// `byteCapacity` is how many raw bytes fit (header + terminator already
// accounted for), used to pick the smallest version that fits.
const VERSION_INFO = {
  1: { size: 21, L: { dataCw: 19, ecCw: 7, byteCapacity: 17 }, M: { dataCw: 16, ecCw: 10, byteCapacity: 14 } },
  2: { size: 25, L: { dataCw: 34, ecCw: 10, byteCapacity: 32 }, M: { dataCw: 28, ecCw: 16, byteCapacity: 26 } },
  3: { size: 29, L: { dataCw: 55, ecCw: 15, byteCapacity: 53 }, M: { dataCw: 44, ecCw: 26, byteCapacity: 42 } },
};
// The one alignment-pattern centre each version has beyond the three finder
// corners (none for version 1) -- versions 1-3 never need more than one.
const ALIGNMENT_CENTER = { 1: null, 2: 18, 3: 22 };
// ISO/IEC 18004's own 2-bit format-info code for each EC level -- NOT the
// level's natural ordinal; this exact mapping is part of the spec.
const EC_LEVEL_BITS = { L: 1, M: 0, Q: 3, H: 2 };

/** Picks the smallest version in 1..3 whose byte capacity fits `byteLength`
 * at the given EC level, or null if even version 3 is too small -- callers
 * (floor-markers.js) treat null the same as "no base_url yet": show no QR
 * rather than a wrong one. */
export function chooseVersion(byteLength, ecLevel) {
  for (const v of [1, 2, 3]) {
    if (byteLength <= VERSION_INFO[v][ecLevel].byteCapacity) return v;
  }
  return null;
}

// --- GF(256) arithmetic, ISO/IEC 18004's own primitive polynomial x^8+x^4+x^3+x^2+1 (0x11D) --

function gfMultiply(x, y) {
  let z = 0;
  for (let i = 7; i >= 0; i--) {
    z = (z << 1) ^ ((z >>> 7) * 0x11d);
    z ^= ((y >>> i) & 1) * x;
  }
  return z & 0xff;
}

/** The Reed-Solomon generator polynomial for `degree` EC codewords: the
 * product (x - 2^0)(x - 2^1)...(x - 2^(degree-1)) in GF(256), coefficients
 * highest-degree first, `result[degree]` (the constant term) implicit as
 * the array's own last slot -- `result.length === degree`. */
function rsDivisor(degree) {
  const result = new Array(degree).fill(0);
  result[degree - 1] = 1;
  let root = 1;
  for (let i = 0; i < degree; i++) {
    for (let j = 0; j < degree; j++) {
      result[j] = gfMultiply(result[j], root);
      if (j + 1 < degree) result[j] ^= result[j + 1];
    }
    root = gfMultiply(root, 0x02);
  }
  return result;
}

/** The `degree` Reed-Solomon EC codewords for `data` (a plain byte array),
 * i.e. the remainder of `data(x) * x^degree` divided by `rsDivisor(degree)`
 * in GF(256) -- the standard LFSR-shaped polynomial-division loop. */
function rsRemainder(data, divisor) {
  const degree = divisor.length;
  const result = new Array(degree).fill(0);
  for (const b of data) {
    const factor = b ^ result.shift();
    result.push(0);
    for (let j = 0; j < degree; j++) {
      result[j] ^= gfMultiply(divisor[j], factor);
    }
  }
  return result;
}

// --- byte-mode bitstream ----------------------------------------------------

class BitWriter {
  constructor() { this.bits = []; }
  push(value, length) {
    for (let i = length - 1; i >= 0; i--) this.bits.push((value >>> i) & 1);
  }
  get length() { return this.bits.length; }
}

/** The data codewords for `bytes` (already UTF-8/ASCII encoded) at a chosen
 * `version`/`ecLevel`: mode indicator (byte mode, 0100) + 8-bit character
 * count (versions 1-9 all use 8 bits here) + the bytes themselves +
 * terminator + bit-padding to a byte boundary + 0xEC/0x11 pad codewords up
 * to `dataCw`. Throws if `bytes` does not fit -- callers check
 * chooseVersion() first and never reach this with an oversized payload. */
function dataCodewords(bytes, version, ecLevel) {
  const { dataCw, byteCapacity } = VERSION_INFO[version][ecLevel];
  if (bytes.length > byteCapacity) throw new Error("payload too long for this version/level");
  const bw = new BitWriter();
  bw.push(0b0100, 4);
  bw.push(bytes.length, 8);
  for (const b of bytes) bw.push(b, 8);
  const totalBits = dataCw * 8;
  bw.push(0, Math.min(4, totalBits - bw.length));
  while (bw.length % 8 !== 0) bw.push(0, 1);
  const codewords = [];
  for (let i = 0; i < bw.length; i += 8) {
    let byte = 0;
    for (let j = 0; j < 8; j++) byte = (byte << 1) | bw.bits[i + j];
    codewords.push(byte);
  }
  const pads = [0xec, 0x11];
  let p = 0;
  while (codewords.length < dataCw) { codewords.push(pads[p % 2]); p++; }
  return codewords;
}

// --- module matrix -----------------------------------------------------

/** `true`/`false` per module (dark/light); `null` means "not a function
 * pattern" during construction, resolved to actual data later. `reserved`
 * tracks which cells are function patterns (finder/separator/timing/
 * alignment/format/dark-module) -- those are never touched by data
 * placement or masking. */
function emptyGrid(size) {
  const modules = Array.from({ length: size }, () => new Array(size).fill(false));
  const reserved = Array.from({ length: size }, () => new Array(size).fill(false));
  return { modules, reserved, size };
}

function setFunction(grid, x, y, dark) {
  grid.modules[y][x] = dark;
  grid.reserved[y][x] = true;
}

/** One corner's finder pattern AND its 1-module light separator together --
 * `row`/`col` is the 7x7 finder core's own top-left corner (0,0 / 0,size-7 /
 * size-7,0 for the three corners), the separator falling out for free one
 * cell before/after the core (dr/dc from -1 to 7, clipped at the grid
 * edge). Dark iff on the core's own border ring (dr or dc in {0,6}, the
 * whole 0..6 range for the other axis) or its 3x3 centre (dr,dc in 2..4);
 * everything else in the -1..7 box, separator included, is light. */
function drawFinder(grid, row, col) {
  for (let dr = -1; dr <= 7; dr++) {
    const y = row + dr;
    if (y < 0 || y >= grid.size) continue;
    for (let dc = -1; dc <= 7; dc++) {
      const x = col + dc;
      if (x < 0 || x >= grid.size) continue;
      const dark = (dr >= 0 && dr <= 6 && (dc === 0 || dc === 6))
        || (dc >= 0 && dc <= 6 && (dr === 0 || dr === 6))
        || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4);
      setFunction(grid, x, y, dark);
    }
  }
}

function drawAlignment(grid, cx, cy) {
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const r = Math.max(Math.abs(dx), Math.abs(dy));
      setFunction(grid, cx + dx, cy + dy, r !== 1);
    }
  }
}

function drawTiming(grid) {
  for (let i = 0; i < grid.size; i++) {
    if (!grid.reserved[6][i]) setFunction(grid, i, 6, i % 2 === 0);
    if (!grid.reserved[i][6]) setFunction(grid, 6, i, i % 2 === 0);
  }
}

/** The 15 (x, y, bitIndex) positions BOTH format-info copies occupy --
 * shared verbatim between reserveFormatAreas() and drawFormatBits() so the
 * two can never disagree about which cells belong to the format strip (an
 * earlier version of this file transcribed the two independently and got
 * x/y swapped in several spots, which does not fail loudly -- it just
 * shifts the data zigzag order past that point, corrupting a large,
 * seemingly unrelated region of the grid). bitIndex is LSB-first (i=0 is
 * the format string's own lowest bit), cross-checked cell-for-cell against
 * the `qrcode` PyPI package's own `QRCode.setup_type_info()` source. */
function formatBitPositions(size) {
  const positions = [];
  // column 8 ("vertical" strip in the spec's own figure)
  for (let i = 0; i < 6; i++) positions.push([8, i, i]);
  positions.push([8, 7, 6]);
  positions.push([8, 8, 7]);
  for (let i = 8; i <= 14; i++) positions.push([8, size - 15 + i, i]);
  // row 8 ("horizontal" strip)
  for (let i = 0; i < 8; i++) positions.push([size - 1 - i, 8, i]);
  positions.push([7, 8, 8]);
  for (let i = 9; i <= 14; i++) positions.push([14 - i, 8, i]);
  return positions;
}

function reserveFormatAreas(grid) {
  for (const [x, y] of formatBitPositions(grid.size)) setFunction(grid, x, y, false);
  setFunction(grid, 8, grid.size - 8, true);   // the one always-dark module
}

/** The 15-bit BCH(15,5) format string for (ecLevel, maskPattern), ISO/IEC
 * 18004 Annex C: generator 0x537 over the 5 data bits (2-bit EC level code
 * + 3-bit mask number), XORed with the fixed mask constant 0x5412. */
function formatBits(ecLevel, mask) {
  const data = (EC_LEVEL_BITS[ecLevel] << 3) | mask;
  let rem = data << 10;
  for (let i = 4; i >= 0; i--) {
    if ((rem >>> (i + 10)) & 1) rem ^= 0x537 << i;
  }
  return ((data << 10) | rem) ^ 0x5412;
}

function drawFormatBits(grid, ecLevel, mask) {
  const bits = formatBits(ecLevel, mask);
  const bit = (i) => (bits >>> i) & 1;   // LSB-first, matching formatBitPositions()'s own bitIndex
  for (const [x, y, i] of formatBitPositions(grid.size)) grid.modules[y][x] = !!bit(i);
}

/** The zigzag data-placement order (ISO/IEC 18004 figure 3): column pairs
 * from the right edge, direction alternating per pair, the timing column
 * (index 6) entirely skipped -- returns one `{x, y}` per non-reserved
 * module, in placement order. */
function dataPlacementOrder(grid) {
  const order = [];
  let upward = true;
  for (let right = grid.size - 1; right > 0; right -= 2) {
    // Every pair at or below the timing column (not just the pair that
    // would straddle it) shifts one column left, so the timing column
    // itself (6) is skipped entirely: 8/7, then 5/4, then 3/2, then 1/0 --
    // never a 6/5 pair.
    const c = right <= 6 ? right - 1 : right;
    const cols = [c, c - 1];
    const ys = upward ? range(grid.size - 1, -1, -1) : range(0, grid.size, 1);
    for (const y of ys) {
      for (const x of cols) {
        if (!grid.reserved[y][x]) order.push({ x, y });
      }
    }
    upward = !upward;
  }
  return order;
}

function range(start, stop, step) {
  const out = [];
  for (let i = start; step > 0 ? i < stop : i > stop; i += step) out.push(i);
  return out;
}

function maskFn(pattern) {
  switch (pattern) {
    case 0: return (x, y) => (x + y) % 2 === 0;
    case 1: return (x, y) => y % 2 === 0;
    case 2: return (x, y) => x % 3 === 0;
    case 3: return (x, y) => (x + y) % 3 === 0;
    case 4: return (x, y) => (Math.floor(y / 2) + Math.floor(x / 3)) % 2 === 0;
    case 5: return (x, y) => ((x * y) % 2) + ((x * y) % 3) === 0;
    case 6: return (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2 === 0;
    case 7: return (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2 === 0;
    default: throw new Error("mask pattern must be 0..7");
  }
}

function applyDataBits(grid, codewords) {
  const order = dataPlacementOrder(grid);
  const totalBits = codewords.length * 8;
  for (let i = 0; i < order.length; i++) {
    const { x, y } = order[i];
    const dark = i < totalBits
      ? ((codewords[Math.floor(i / 8)] >>> (7 - (i % 8))) & 1) === 1
      : false;
    grid.modules[y][x] = dark;
  }
}

function withMask(grid, pattern) {
  const fn = maskFn(pattern);
  const out = emptyGrid(grid.size);
  for (let y = 0; y < grid.size; y++) {
    for (let x = 0; x < grid.size; x++) {
      out.reserved[y][x] = grid.reserved[y][x];
      out.modules[y][x] = grid.reserved[y][x] ? grid.modules[y][x] : grid.modules[y][x] !== fn(x, y);
    }
  }
  return out;
}

/** ISO/IEC 18004 Annex A's four mask penalty rules, summed. Lower is
 * better; the encoder tries every mask 0..7 and keeps the lowest. */
function penaltyScore(grid) {
  const size = grid.size;
  const m = grid.modules;
  let score = 0;

  function runPenalty(getCell) {
    let p = 0;
    for (let i = 0; i < size; i++) {
      let runLen = 1;
      let prev = getCell(i, 0);
      for (let j = 1; j < size; j++) {
        const cur = getCell(i, j);
        if (cur === prev) {
          runLen++;
        } else {
          if (runLen >= 5) p += 3 + (runLen - 5);
          runLen = 1;
          prev = cur;
        }
      }
      if (runLen >= 5) p += 3 + (runLen - 5);
    }
    return p;
  }
  score += runPenalty((i, j) => m[i][j]);          // rows
  score += runPenalty((i, j) => m[j][i]);          // columns

  for (let y = 0; y < size - 1; y++) {
    for (let x = 0; x < size - 1; x++) {
      const v = m[y][x];
      if (m[y][x + 1] === v && m[y + 1][x] === v && m[y + 1][x + 1] === v) score += 3;
    }
  }

  function finderLike(bits) {
    // 1:0:1:1:1:0:1 (module-width ratios), flanked by >= 4 light modules
    // on at least one side -- scanned as dark/light sequences of length 11:
    // 0000 1011101 or 1011101 0000.
    let p = 0;
    const pattern1 = [false, false, false, false, true, false, true, true, true, false, true];
    const pattern2 = [true, false, true, true, true, false, true, false, false, false, false];
    for (let i = 0; i + 11 <= bits.length; i++) {
      const window = bits.slice(i, i + 11);
      if (window.every((v, k) => v === pattern1[k]) || window.every((v, k) => v === pattern2[k])) p += 40;
    }
    return p;
  }
  for (let y = 0; y < size; y++) score += finderLike(m[y]);
  for (let x = 0; x < size; x++) score += finderLike(m.map((row) => row[x]));

  let dark = 0;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (m[y][x]) dark++;
  const percent = (dark * 100) / (size * size);
  const prevMultiple = Math.floor(percent / 5) * 5;
  const a = Math.abs(prevMultiple - 50) / 5;
  const b = Math.abs(prevMultiple + 5 - 50) / 5;
  score += Math.min(a, b) * 10;

  return score;
}

/** Encodes `text` (treated as Latin-1/ASCII bytes -- a seat URL never has
 * non-ASCII characters) as a QR matrix at the smallest version in 1..3
 * that fits, at `ecLevel` ('L' or 'M'). Returns `{version, size, modules}`
 * (`modules[y][x]` true = dark) or null if `text` does not fit even at
 * version 3 -- callers show no QR rather than guess. */
export function encodeQr(text, ecLevel = "L") {
  const bytes = Array.from(text, (c) => c.codePointAt(0) & 0xff);
  const version = chooseVersion(bytes.length, ecLevel);
  if (version == null) return null;
  const { size, [ecLevel]: { dataCw, ecCw } } = VERSION_INFO[version];
  const data = dataCodewords(bytes, version, ecLevel);
  const ec = rsRemainder(data, rsDivisor(ecCw));
  const codewords = data.concat(ec);

  const grid = emptyGrid(size);
  drawFinder(grid, 0, 0);
  drawFinder(grid, size - 7, 0);
  drawFinder(grid, 0, size - 7);
  const alignCenter = ALIGNMENT_CENTER[version];
  if (alignCenter != null) drawAlignment(grid, alignCenter, alignCenter);
  drawTiming(grid);
  reserveFormatAreas(grid);
  applyDataBits(grid, codewords);

  // Scored BEFORE the format info is drawn -- the chosen mask decides what
  // the format bits even are, so scoring candidate masks with their own
  // not-yet-known format bits would be circular. The reserved format cells
  // sit at their emptyGrid() default (light) for every candidate here,
  // same convention the `qrcode` PyPI package's own best_mask_pattern()
  // uses (its trial makeImpl() calls pass test=True, which forces every
  // format-info module light during scoring too).
  let bestPattern = 0;
  let bestScore = Infinity;
  for (let pattern = 0; pattern < 8; pattern++) {
    const score = penaltyScore(withMask(grid, pattern));
    if (score < bestScore) { bestScore = score; bestPattern = pattern; }
  }
  const best = withMask(grid, bestPattern);
  drawFormatBits(best, ecLevel, bestPattern);
  return { version, size, modules: best.modules };
}
