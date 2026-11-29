// CoThinker — floor projection: pure ring-position math.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Deliberately its own, simpler module, not a reuse of the server's
// home_angles(): that function computes a u-fraction for the wall's horizontal
// panorama model, not an x/y pixel pair on a flat floor plane. The two models
// share one formula (evenly spread angles, offset + index * 360/n) but nothing
// else, so this module owns that formula for the floor rather than importing a
// Python file into a browser page.
//
// No DOM, no clock: pure functions of the numbers they are given, like
// wall-repel.js -- runnable directly in node.

/** Evenly spread angles in degrees: offset + index * 360/n, same formula as
 * the server's home_angles(). Empty for n <= 0. */
export function ringAngles(n, offsetDeg) {
  if (n <= 0) return [];
  const out = [];
  for (let i = 0; i < n; i += 1) out.push((offsetDeg + (i * 360) / n) % 360);
  return out;
}

/** `order` lists the table numbers in ring-slot order (ring-slot `i` gets
 * `order[i]`'s angle) -- the floor's equivalent of wall_layout.home_angles()'s
 * `ring_order`. `orientationDeg` (floor-config.js's own ASSUMPTION flag for the
 * floor's unknown orientation relative to the front wall) is added on top of
 * every angle when turning it into an x/y pixel pair -- kept out of `angleDeg`
 * itself so the returned angle stays the same "ring phase" value regardless of
 * which way the room turns out to actually face.
 *
 * `radiusX`/`radiusY` draw an ellipse (the real room,  
 * 15.90 x 8.64 m, far longer than it is deep); `radiusPx` is kept as
 * the circle shorthand (radiusX = radiusY = radiusPx) so every existing
 * circular caller keeps working unchanged. */
export function ringPositions(order, { offsetDeg = 0, orientationDeg = 0, centerX, centerY, radiusPx, radiusX, radiusY }) {
  const rx = radiusX ?? radiusPx;
  const ry = radiusY ?? radiusPx;
  const angles = ringAngles(order.length, offsetDeg);
  return order.map((table, i) => {
    const angleDeg = angles[i];
    const theta = ((angleDeg + orientationDeg) * Math.PI) / 180;
    return {
      table,
      angleDeg,
      x: centerX + rx * Math.cos(theta),
      y: centerY + ry * Math.sin(theta),
    };
  });
}

/** The alternative 4x2 grid preset: `cols` x `rows`
 * slots, row-major (ring-slot order fills the first row left-to-right, then the next row,
 * ...), `spacingX`/`spacingY` apart, starting at `(originX, originY)`. Pure
 * centre-to-centre math, same spirit as ringPositions() but for a grid
 * instead of a ring. Fewer tables than `cols * rows` fills only as many
 * slots as given; extra order entries past `cols * rows` are dropped rather
 * than drawn off-grid. */
export function gridPositions(order, { cols, rows, originX, originY, spacingX, spacingY }) {
  const out = [];
  for (let i = 0; i < order.length && i < cols * rows; i += 1) {
    const col = i % cols;
    const row = Math.floor(i / cols);
    out.push({
      table: order[i],
      x: originX + col * spacingX,
      y: originY + row * spacingY,
    });
  }
  return out;
}

/** Raw centre-to-centre distance, minimised over every pair of `positions`
 * (each `{x, y}`); `Infinity` for fewer than two positions (nothing to
 * compare). `minClearDistancePx()` below is this minus the shared diameter --
 * split out so `maxMinLayout()`  can optimise the
 * raw distance directly, without a diameter baked into the score. */
export function minPairwiseDistancePx(positions) {
  let min = Infinity;
  for (let i = 0; i < positions.length; i += 1) {
    for (let j = i + 1; j < positions.length; j += 1) {
      const dx = positions[i].x - positions[j].x;
      const dy = positions[i].y - positions[j].y;
      min = Math.min(min, Math.sqrt(dx * dx + dy * dy));
    }
  }
  return min;
}

/** The tightest walkway across every pair of `positions` (each `{x, y}`),
 * given they all share `diameterPx` -- centre-to-centre distance minus the
 * diameter, minimised over all pairs. Used to check the venue's >= 0.8 m
 * clearance requirement for a real layout, not a
 * guess. `Infinity` for fewer than two positions (nothing to compare). */
export function minClearDistancePx(positions, diameterPx) {
  const raw = minPairwiseDistancePx(positions);
  return raw === Infinity ? Infinity : raw - diameterPx;
}

// --- the max-min table layout ------------------
//
// Deterministic PRNG (mulberry32) -- the ONLY source of "randomness" in
// maxMinLayout()'s multi-start search. Never Math.random(): the search must
// give the exact same layout on every run, same posture as every other pure
// function in this module.
function mulberry32(seed) {
  let a = seed >>> 0;
  return function rng() {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function clamp(v, lo, hi) {
  return Math.min(hi, Math.max(lo, v));
}

function gridStart(n, bounds, cols, rows) {
  const spacingX = cols > 1 ? (bounds.maxX - bounds.minX) / (cols - 1) : 0;
  const spacingY = rows > 1 ? (bounds.maxY - bounds.minY) / (rows - 1) : 0;
  const out = [];
  for (let i = 0; i < n; i += 1) {
    const col = i % cols;
    const row = Math.floor(i / cols);
    out.push({ x: bounds.minX + col * spacingX, y: bounds.minY + row * spacingY });
  }
  return out;
}

function randomStart(n, bounds, rng) {
  const out = [];
  for (let i = 0; i < n; i += 1) {
    out.push({
      x: bounds.minX + rng() * (bounds.maxX - bounds.minX),
      y: bounds.minY + rng() * (bounds.maxY - bounds.minY),
    });
  }
  return out;
}

// Hill-climbing directly on the max-min objective: repeatedly nudge one
// random point by a shrinking random step, keeping the move only when it is
// FEASIBLE (inside `bounds`) and does not make the smallest pairwise
// distance any worse. Because it only ever accepts a strict improvement, a
// start that already IS the optimum (this change's own closed-form 4x2 grid,
// for the room/margins the offline 300-start check used) comes back
// completely unchanged -- the search can refine a start, never degrade one.
// `rng` is shared across every start's climb -- still deterministic
// overall, since it is seeded once by the caller.
function refine(start, bounds, iterations, rng) {
  let state = start;
  let bestScore = minPairwiseDistancePx(state);
  let stepSize = Math.max(bounds.maxX - bounds.minX, bounds.maxY - bounds.minY) / 3;
  for (let it = 0; it < iterations; it += 1) {
    const idx = Math.floor(rng() * state.length);
    const candidatePoint = {
      x: clamp(state[idx].x + (rng() * 2 - 1) * stepSize, bounds.minX, bounds.maxX),
      y: clamp(state[idx].y + (rng() * 2 - 1) * stepSize, bounds.minY, bounds.maxY),
    };
    const candidate = state.map((p, i) => (i === idx ? candidatePoint : p));
    const score = minPairwiseDistancePx(candidate);
    if (score > bestScore) {
      state = candidate;
      bestScore = score;
    }
    stepSize *= 0.995;
  }
  return { positions: state, score: bestScore };
}

/** The max-min table layout: place `n` tables
 * inside the rectangle `bounds` (`{minX, maxX, minY, maxY}`, a centre's own
 * feasible range -- already shrunk by the wall margin and the chair-ring
 * radius) so the SMALLEST centre-to-centre distance between any two is as
 * LARGE as possible. The only hard constraint is `bounds` itself -- 
 * 3 drops the door free-zone constraint /2 had
 * added, door position turned out to be irrelevant to this layout.
 * Deterministic: every divisor-grid starting layout plus `randomStarts`
 * pseudo-random ones (mulberry32, seeded by `seed`), each refined by
 * `refine()`'s hill-climb; the best-SCORING refined start wins. Returned
 * positions are sorted by (y, then x) -- reading order, so a caller
 * assigning table numbers gets the same row-major assignment
 * `gridPositions()` already uses. No positions are hand-typed:
 * the RESULT is checked against a numeric
 * optimum computed offline (300 random starts), not a fixture. */
export function maxMinLayout(n, bounds, opts = {}) {
  const { seed = 1, randomStarts = 24, iterations = 2000 } = opts;
  if (n <= 0) return { positions: [], minDistancePx: Infinity };

  const rng = mulberry32(seed);
  const starts = [];
  const squareCols = Math.max(1, Math.ceil(Math.sqrt(n)));
  starts.push(gridStart(n, bounds, squareCols, Math.ceil(n / squareCols)));
  for (let cols = 1; cols <= n; cols += 1) {
    if (n % cols === 0) starts.push(gridStart(n, bounds, cols, n / cols));
  }
  for (let i = 0; i < randomStarts; i += 1) starts.push(randomStart(n, bounds, rng));

  let best = null;
  for (const start of starts) {
    const { positions, score } = refine(start, bounds, iterations, rng);
    if (!best || score > best.score) best = { score, positions };
  }
  const sorted = best.positions.slice().sort((a, b) => a.y - b.y || a.x - b.x);
  return { positions: sorted, minDistancePx: best.score };
}

/** `maxMinLayout()`, tagged with `order`'s table numbers in the sorted
 * (reading-order) sequence it returns -- the floor's optimizer-driven
 * default layout, `floor-config.js`'s `floorPositions()` dispatch for
 * `LAYOUT === "optimized"`. */
export function optimizedPositions(order, { minX, maxX, minY, maxY, seed }) {
  const { positions } = maxMinLayout(order.length, { minX, maxX, minY, maxY }, { seed });
  return order.map((table, i) => ({ table, x: positions[i].x, y: positions[i].y }));
}
