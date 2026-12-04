// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// §MUST 2: a separator sits at every boundary between two walls, in ring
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

// §MUST 6: one wall's own slice of the ring, as both its native pixel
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
