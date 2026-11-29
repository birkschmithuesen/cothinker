// CoThinker — 360° venue wall-boundary geometry.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Pure math, no DOM, no cytoscape -- run for real in node, like
// wall-repel.js. `wall-config.js` holds the
// venue's own wall table (name/width/height/ring order); this module turns
// that table into pixel geometry: separator x positions, the black bars
// under a shorter-than-reference wall, one wall's own slice of the ring
// (for `?wall=<name>`), and the label-vs-separator avoidance used by
// `wall.js`'s layout pass.

// A separator sits at every boundary between two walls, in ring
// order, plus the seam where the ring closes (x=0, which is the same
// physical line as x=REFERENCE_W -- so the closing boundary is NOT
// repeated here, `wall.js` treats 0 and the canvas width as one line).
export function separatorPositions(walls) {
  const xs = [0];
  let x = 0;
  for (let i = 0; i < walls.length - 1; i += 1) {
    x += walls[i].width;
    xs.push(x);
  }
  return xs;
}

// The black bar under a wall shorter than the reference height
// (1000-px walls inside the 1050 strip). `topAlign` is the one ASSUMPTION
// this change flags as unconfirmed by the venue (wall-config.js's own flag) --
// flip it here and every bar moves from the bottom to the top in one place.
export function blackBars(walls, referenceH, topAlign) {
  const bars = [];
  let x = 0;
  for (const w of walls) {
    if (w.height < referenceH) {
      bars.push(topAlign
        ? { x0: x, x1: x + w.width, y0: w.height, y1: referenceH }
        : { x0: x, x1: x + w.width, y0: 0, y1: referenceH - w.height });
    }
    x += w.width;
  }
  return bars;
}

// One wall's own slice of the ring, as both its native pixel
// width/height and its [u0, u1) fraction of the full strip -- `wall.js`
// feeds u0/u1 into the existing per-output windowing (`toPixels`'s U0/U1),
// the same mechanism the several-outputs case already uses.
export function wallSlice(walls, referenceW, name) {
  let x = 0;
  for (const w of walls) {
    if (w.name === name) {
      return { x0: x, x1: x + w.width, width: w.width, height: w.height,
               u0: x / referenceW, u1: (x + w.width) / referenceW };
    }
    x += w.width;
  }
  return null;
}

// The inverse of `wallSlice` --
// which physical wall segment a plain pixel x (already wrapped into
// [0, referenceW)) falls on, as that segment's own [x0, x1) pixel range. Used
// to clamp a TERM to the usable rectangle of its own wall segment the same way
// `clampFromSeparators` already clamps a GROUP's dot+label away from a
// separator -- a term is never pushed, however hard the overlap relaxation
// has to push it, past the edge of the wall its own group actually sits on.
export function wallSegmentFor(walls, referenceW, x) {
  const wrapped = ((x % referenceW) + referenceW) % referenceW;
  let x0 = 0;
  for (const w of walls) {
    const x1 = x0 + w.width;
    if (wrapped >= x0 && wrapped < x1) return { name: w.name, x0, x1 };
    x0 = x1;
  }
  return null;
}

// The wall layout's binding `timer` block:
// the wall's own master timer's pixel geometry, front/back only -- `timerWallsM` is
// each qualifying wall's own metres width/height (hand-typed from the same source,
// wall-config.js's TIMER_WALLS_M), `timerLayout` its `s`/`t` metres position plus
// ring_radius/digits_height/max_height metres sizes (wall-config.js's TIMER_LAYOUT,
// the `timer` block verbatim). Returns native pixel geometry in the SAME frame as
// separatorPositions/wallSlice above (x out of the full ring, y top-aligned like
// blackBars) -- wall.js scales it to the current output exactly like those do.
// `s`/`t` scale independently (a wall's own metres aspect ratio never matches its
// pixel aspect ratio exactly), so every size (ring radius, digits height, max
// height) scales with the SAME factor as `t` -- they are all vertical measures.
export function phaseTimerBoxes(walls, timerWallsM, timerLayout) {
  const out = [];
  let x = 0;
  for (const w of walls) {
    const m = timerWallsM[w.name];
    const pos = timerLayout.positions[w.name];
    if (m && pos) {
      const sScale = w.width / m.width;
      const tScale = w.height / m.height;
      out.push({
        name: w.name,
        x: x + pos.s * sScale,
        y: pos.t * tScale,
        ringRadiusPx: timerLayout.ring_radius * tScale,
        digitsHeightPx: timerLayout.digits_height * tScale,
        maxHeightPx: timerLayout.max_height * tScale,
      });
    }
    x += w.width;
  }
  return out;
}

// "Wi-Fi QR on the wall": the Wi-Fi QR's own pixel
// geometry, one box per wall present in `wallsM` -- unlike phaseTimerBoxes() above
// (front/back only), the feedback wants this on EVERY wall, so the caller simply
// hands in every wall it wants a box for (wall-config.js's own WIFI_WALLS_M, all
// four physical walls, never "strip": that segment is the SAME physical front
// wall, a second box there would split/duplicate the one QR front already gets).
// `wallsM[name]` is `{ width, height, centerS }` in METRES -- `centerS` the centre
// of that wall's own USABLE s-range (the wall layout's `walls.<name>.usable`,
// already excluding the back wall's door / the left wall's stair offset), so the
// QR is centred within what is actually free, never straddling an exclusion
// zone. The box is square; `sizeM` scales by the SMALLER of the two axis scales
// so it is never stretched away from a square on a wall whose metres aspect
// ratio does not match its pixel aspect ratio.
//
// On the door wall the QR goes ABOVE
// the door, not just somewhere clear of it -- `m.centerT`/`m.sizeM` let a
// single wall override the otherwise-shared vertical centre (default:
// mid-height, `m.height / 2`) and box size (default: the `sizeM` argument),
// so the door wall's box can sit higher and smaller than every other wall's
// without a second function.
export function wifiQrBoxes(walls, wallsM, sizeM) {
  const out = [];
  let x = 0;
  for (const w of walls) {
    const m = wallsM[w.name];
    if (m) {
      const sScale = w.width / m.width;
      const tScale = w.height / m.height;
      const centerT = m.centerT != null ? m.centerT : m.height / 2;
      const boxSizeM = m.sizeM != null ? m.sizeM : sizeM;
      out.push({
        name: w.name,
        x: x + m.centerS * sScale,
        y: centerT * tScale,
        sizePx: boxSizeM * Math.min(sScale, tScale),
      });
    }
    x += w.width;
  }
  return out;
}

// The door's and the stairs'
// own pixel x-ranges, full height -- the two physical fixtures the wall layout
// already carries as exclusion zones (`walls.<name>.door`/`.stairs`, the SAME
// `{s0, s1}` shape the server's `exclusion_zones_m()` reads for
// GROUP placement) but a TERM never had to avoid at all before.
// `wallsM[name]` is `{ width, door?: {s0, s1}, stairs?: {s0, s1} }` in metres
// (wall-config.js's OBSTACLE_WALLS_M, hand-typed like TIMER_WALLS_M/WIFI_WALLS_M
// above -- no filesystem access from the browser). One box per zone present;
// a wall with neither key contributes none.
export function doorStairBoxes(walls, wallsM) {
  const out = [];
  let x = 0;
  for (const w of walls) {
    const m = wallsM[w.name];
    if (m) {
      const sScale = w.width / m.width;
      for (const kind of ["door", "stairs"]) {
        const zone = m[kind];
        if (zone) out.push({ name: w.name, kind, x0: x + zone.s0 * sScale, x1: x + zone.s1 * sScale });
      }
    }
    x += w.width;
  }
  return out;
}

// Push a box clear of every separator it would straddle (group
// points and labels must never sit on a wall boundary). First keeps the
// whole box inside [0, w] -- never straddling the seam at x=0/w, same rule
// already applied there -- then, for every INTERIOR
// separator, moves the box fully to whichever side is nearer. Venue walls
// are never narrower than 284 px (the strip) and a group label is nowhere
// near that wide, so one pass per separator never creates a new conflict
// with the next one.
export function clampFromSeparators(cx, halfW, w, interiorSeparators) {
  let x = cx;
  const clampToCanvas = () => {
    if (halfW * 2 >= w) return;              // wider than the canvas: nothing sane to do
    if (x - halfW < 0) x = halfW;
    else if (x + halfW > w) x = w - halfW;
  };
  clampToCanvas();
  for (const sep of interiorSeparators || []) {
    if (x - halfW < sep && x + halfW > sep) {
      const pushLeft = sep - halfW;
      const pushRight = sep + halfW;
      x = Math.abs(x - pushLeft) <= Math.abs(x - pushRight) ? pushLeft : pushRight;
    }
  }
  clampToCanvas();
  return x;
}
