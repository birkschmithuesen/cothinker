// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export function boxesOverlap(a, b) {
  return a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1;
}

// The minimum-translation vector that clears box `a` of box `b`, along
// whichever axis needs the smaller push; null when they don't overlap.
// Ties resolve toward positive x/y, deterministically (KG projection.js:524-532).
export function overlapVector(a, b) {
  const ox = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1);
  const oy = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1);
  if (ox <= 0 || oy <= 0) return null;
  const ac = { x: (a.x1 + a.x2) / 2, y: (a.y1 + a.y2) / 2 };
  const bc = { x: (b.x1 + b.x2) / 2, y: (b.y1 + b.y2) / 2 };
  if (ox < oy) return { x: ac.x >= bc.x ? ox : -ox, y: 0 };
  return { x: 0, y: ac.y >= bc.y ? oy : -oy };
}

// `overlapVector`, but `b` is also tried shifted by -w and +w first: the same
// pair as it would collide through a seam ghost (spec §7.2). Boxes are always
// far narrower than the canvas width, so at most one of the three shifts can
// ever overlap.
export function wrapOverlapVector(a, b, w) {
  for (const dx of [0, -w, w]) {
    const shifted = dx === 0 ? b : { x1: b.x1 + dx, x2: b.x2 + dx, y1: b.y1, y2: b.y2 };
    const v = overlapVector(a, shifted);
    if (v) return v;
  }
  return null;
}

function boxAt(cx, cy, halfW, halfH) {
  return { x1: cx - halfW, x2: cx + halfW, y1: cy - halfH, y2: cy + halfH };
}

export function circleOverlapVector(box, circle) {
  const nx = Math.min(Math.max(circle.cx, box.x1), box.x2);
  const ny = Math.min(Math.max(circle.cy, box.y1), box.y2);
  const dx = nx - circle.cx;
  const dy = ny - circle.cy;
  const dist = Math.hypot(dx, dy);
  if (dist >= circle.r) return null;
  if (dist > 1e-6) {
    const push = circle.r - dist;
    return { x: (dx / dist) * push, y: (dy / dist) * push };
  }
  // The circle's own centre sits INSIDE the box -- the nearest-point distance
  // is 0 for every box containing it, so `circle.r - dist` alone (correct
  // above, where the nearest point is on the box's own edge) would under-push
  // a box that still has to carry its own half-extent along for the ride.
  // Push along the box's own offset from the circle's centre (straight up
  // when even THAT is zero, box and circle exactly concentric -- never
  // expected in practice but still a real direction, not a crash), by the
  // circle's radius PLUS the box's own half-diagonal, so even its far corner
  // clears the circle.
  const halfDiag = Math.hypot((box.x2 - box.x1) / 2, (box.y2 - box.y1) / 2);
  const bx = (box.x1 + box.x2) / 2 - circle.cx;
  const by = (box.y1 + box.y2) / 2 - circle.cy;
  const bd = Math.hypot(bx, by);
  const push = circle.r + halfDiag;
  return bd > 1e-6 ? { x: (bx / bd) * push, y: (by / bd) * push } : { x: 0, y: -push };
}

// `circleOverlapVector`, but `circle` is also tried shifted by -w/+w first --
// the same periodic-seam treatment `wrapOverlapVector` gives a box pair.
export function wrapCircleOverlapVector(box, circle, w) {
  for (const dx of [0, -w, w]) {
    const shifted = dx === 0 ? circle : { cx: circle.cx + dx, cy: circle.cy, r: circle.r };
    const v = circleOverlapVector(box, shifted);
    if (v) return v;
  }
  return null;
}

export function posterFitSize(content, boxW, boxH, shrink = 1) {
  const scale = Math.min(boxW / content.w, boxH / content.h) * shrink;
  return { w: content.w * scale, h: content.h * scale };
}

export function posterFixedBox(pos, size) {
  return { cx: pos.x, cy: pos.y, halfW: size.w / 2, halfH: size.h / 2 };
}

export function clampBoxShift(box, rect) {
  const axis = (c, half, lo, hi) => {
    if (hi - lo <= 2 * half) return (lo + hi) / 2 - c;
    if (c - half < lo) return lo + half - c;
    if (c + half > hi) return hi - half - c;
    return 0;
  };
  return { dx: axis(box.cx, box.halfW, rect.x0, rect.x1), dy: axis(box.cy, box.halfH, rect.y0, rect.y1) };
}

export function horizontalPush(a, b) {
  const ox = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1);
  const oy = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1);
  if (ox <= 0 || oy <= 0) return null;
  const ac = (a.x1 + a.x2) / 2, bc = (b.x1 + b.x2) / 2;
  return ac >= bc ? ox : -ox;
}

// `horizontalPush`, but `b` is also tried shifted by -w/+w first, same periodic
// seam treatment as `wrapOverlapVector`.
export function wrapHorizontalPush(a, b, w) {
  for (const dx of [0, -w, w]) {
    const shifted = dx === 0 ? b : { x1: b.x1 + dx, x2: b.x2 + dx, y1: b.y1, y2: b.y2 };
    const v = horizontalPush(a, shifted);
    if (v != null) return v;
  }
  return null;
}

export function horizontalSweep(movable, fixed, w, opts = {}) {
  const iterations = opts.iterations ?? 40;
  const step = opts.step ?? 0.5;
  const halfPad = (opts.padding ?? 0) / 2;
  const state = movable.slice().sort(byId).map((m) => ({ ...m, dx: 0 }));
  const fixedBoxes = fixed.filter((f) => f.r == null).map((f) => boxAt(f.cx, f.cy, f.halfW, f.halfH));

  let best = null;
  const remember = (score) => {
    if (best && score >= best.score) return;
    best = { score, offsets: state.map((m) => m.dx) };
  };

  for (let it = 0; it < iterations; it += 1) {
    const boxes = state.map((m) => boxAt(m.cx + m.dx, m.cy, m.halfW, m.halfH));
    const push = state.map(() => 0);
    let any = false;
    let score = 0;

    const padded = halfPad > 0
      ? boxes.map((b) => ({ x1: b.x1 - halfPad, x2: b.x2 + halfPad, y1: b.y1, y2: b.y2 }))
      : boxes;
    for (let i = 0; i < boxes.length; i += 1) {
      for (let j = i + 1; j < boxes.length; j += 1) {
        const v = wrapHorizontalPush(padded[i], padded[j], w);
        if (v == null) continue;
        any = true;
        // Continuous overlap depth, not a pair COUNT (unlike resolveOverlaps' own
        // score): a crowded scene where clearing one pair's large overlap briefly
        // grazes a neighbour's box must still register as progress, not get
        // discarded as a tie against an iteration that touched nothing at all.
        score += Math.abs(v);
        push[i] += v * step;
        push[j] -= v * step;
      }
      for (const fb of fixedBoxes) {
        const v = wrapHorizontalPush(boxes[i], fb, w);
        if (v == null) continue;
        any = true;
        score += Math.abs(v);
        push[i] += v;
      }
    }
    remember(score);
    if (!any) break;

    state.forEach((m, idx) => {
      m.dx += push[idx];
      if (m.maxDisplace != null) m.dx = Math.max(-m.maxDisplace, Math.min(m.maxDisplace, m.dx));
    });
  }

  if (best) {
    state.forEach((m, idx) => { m.dx = best.offsets[idx]; });
  }

  return state.map((m) => ({ id: m.id, dx: m.dx }));
}

function byId(a, b) {
  if (a.id < b.id) return -1;
  if (a.id > b.id) return 1;
  return 0;
}

export function resolveOverlaps(movable, fixed, w, opts = {}) {
  const iterations = opts.iterations ?? 60;
  const step = opts.step ?? 0.5;
  const halfPad = (opts.padding ?? 0) / 2;
  const state = movable.slice().sort(byId).map((m) => ({ ...m, dx: 0, dy: 0 }));
  const fixedCircles = fixed.filter((f) => f.r != null);
  const fixedBoxes = fixed.filter((f) => f.r == null).map((f) => boxAt(f.cx, f.cy, f.halfW, f.halfH));

  // This is a relaxation with a cap, not a solver (KG's own projection.js:589
  // acknowledges the same of separateOverlappingNodes/declutterLabels at the
  // same iteration counts): on a sufficiently crowded scene it is not
  // monotone, and a late iteration can be WORSE than an earlier one. So every
  // iteration's overlap count is scored and the best-scoring one is what is
  // returned -- including iteration 0, the untouched input, which makes this
  // function incapable of handing back something worse than it was given.
  let best = null;
  const remember = (score) => {
    if (best && score >= best.score) return;
    best = { score, offsets: state.map((m) => ({ dx: m.dx, dy: m.dy })) };
  };

  for (let it = 0; it < iterations; it += 1) {
    const boxes = state.map((m) => boxAt(m.cx + m.dx, m.cy + m.dy, m.halfW, m.halfH));
    const push = state.map(() => ({ x: 0, y: 0 }));
    let any = false;
    let score = 0;

    const padded = halfPad > 0
      ? boxes.map((b) => ({ x1: b.x1 - halfPad, x2: b.x2 + halfPad, y1: b.y1 - halfPad, y2: b.y2 + halfPad }))
      : boxes;
    for (let i = 0; i < boxes.length; i += 1) {
      for (let j = i + 1; j < boxes.length; j += 1) {
        const v = wrapOverlapVector(padded[i], padded[j], w);
        if (!v) continue;
        any = true;
        score += 1;
        push[i].x += v.x * step;
        push[i].y += v.y * step;
        push[j].x -= v.x * step;
        push[j].y -= v.y * step;
      }
      for (const fb of fixedBoxes) {
        const v = wrapOverlapVector(boxes[i], fb, w);
        if (!v) continue;
        any = true;
        score += 1;
        push[i].x += v.x;
        push[i].y += v.y;
      }
      for (const fc of fixedCircles) {
        const v = wrapCircleOverlapVector(boxes[i], fc, w);
        if (!v) continue;
        any = true;
        score += 1;
        push[i].x += v.x;
        push[i].y += v.y;
      }
    }
    remember(score);
    if (!any) break;

    state.forEach((m, idx) => {
      m.dx += push[idx].x;
      m.dy += push[idx].y;
      if (m.maxDisplace != null) {
        const dist = Math.hypot(m.dx, m.dy);
        if (dist > m.maxDisplace && dist > 0) {
          const scale = m.maxDisplace / dist;
          m.dx *= scale;
          m.dy *= scale;
        }
      }
    });
  }

  if (best) {
    state.forEach((m, idx) => {
      m.dx = best.offsets[idx].dx;
      m.dy = best.offsets[idx].dy;
    });
  }

  return state.map((m) => ({ id: m.id, dx: m.dx, dy: m.dy }));
}
