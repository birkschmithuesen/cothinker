// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

/** Evenly spread angles in degrees: offset + index * 360/n, same formula as
 * workshop/wall_layout.py's home_angles(). Empty for n <= 0. */
export function ringAngles(n, offsetDeg) {
  if (n <= 0) return [];
  const out = [];
  for (let i = 0; i < n; i += 1) out.push((offsetDeg + (i * 360) / n) % 360);
  return out;
}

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

export function minClearDistancePx(positions, diameterPx) {
  const raw = minPairwiseDistancePx(positions);
  return raw === Infinity ? Infinity : raw - diameterPx;
}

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
export function optimizedPositions(order, { minX, maxX, minY, maxY, seed, ringRadiusPx }) {
  const { positions } = maxMinLayout(order.length, { minX, maxX, minY, maxY }, { seed });
  const placed = order.map((table, i) => ({ table, x: positions[i].x, y: positions[i].y }));
  const clashes = overlappingRings(placed, ringRadiusPx);
  if (clashes.length) {
    console.warn(`floor layout: seat rings overlap for tables ${clashes.map((c) => c.join("/")).join(", ")}; `
      + "give the layout fixed table spots (floor.table_positions_m) or a larger floor");
  }
  return placed;
}

/** The table pairs whose seat rings (radius `ringRadiusPx` each) overlap. */
export function overlappingRings(placed, ringRadiusPx) {
  const out = [];
  if (!(ringRadiusPx > 0)) return out;
  for (let i = 0; i < placed.length; i += 1) {
    for (let j = i + 1; j < placed.length; j += 1) {
      if (Math.hypot(placed[i].x - placed[j].x, placed[i].y - placed[j].y) < 2 * ringRadiusPx) {
        out.push([placed[i].table, placed[j].table]);
      }
    }
  }
  return out;
}
