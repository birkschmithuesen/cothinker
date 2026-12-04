// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { MARKER_DIAMETER_PX, PX_PER_M } from "./floor-config.js";
import { ROLE_COLORS } from "./login-line.js";
import { token } from "./token-colors.js";
import { colorWithAlpha } from "./wall-sky.js";
import { symbolColors, symbolSvg, SYMBOL_BOX_RATIO, SYMBOL_RIM_RATIO, SYMBOL_RIM_MIN_PX } from "./person-symbol.js";
export { ROLE_COLORS };

export const SEAT_ICON_IDS = ["object-0", "object-1", "object-2", "object-3", "object-4"];
export const SEATS_PER_GROUP = 5;

export const BADGE_OFFSET_M = 0.18;
export const BADGE_OFFSET_PX = BADGE_OFFSET_M * PX_PER_M;

/** Seat k (1-based) at angle -90 + (k-1)*72 degrees, clockwise from the
 * room's "up" (canvas convention: angle increases clockwise on screen
 * because y grows downward) -- the SAME formula for every group, shifted by
 * the one shared `orientationDeg` knob (floor-config.js's
 * RING_ORIENTATION_DEG, reused rather than inventing a second rotation). */
export function seatAngleDeg(seat, orientationDeg) {
  return orientationDeg + -90 + (seat - 1) * 72;
}

/** The marker's own centre, `radiusM` metres out from the group centre
 * `(groupX, groupY)` along the seat's angle -- all in the SAME unit
 * (typically px, since callers pass PX_PER_M-scaled group positions and
 * MARKER_CENTER_RADIUS_PX together; the function itself is unit-agnostic). */
export function markerPosition(seat, groupX, groupY, orientationDeg, radiusM) {
  const angleDeg = seatAngleDeg(seat, orientationDeg);
  const theta = (angleDeg * Math.PI) / 180;
  return { x: groupX + radiusM * Math.cos(theta), y: groupY + radiusM * Math.sin(theta), angleDeg };
}

export function markerRotationRad(angleDeg) {
  return ((angleDeg - 90) * Math.PI) / 180;
}

export function chairMarkRotationRad(angleDeg) {
  return ((angleDeg + 90) * Math.PI) / 180;
}

/** The check badge: offset from the marker centre along the SAME outward
 * radial (`angleDeg`, the marker's own angle from the group centre) by
 * `offsetM` -- further out than the marker, never centred on it. Unit-
 * agnostic like markerPosition(); callers pass the same scale for both. */
export function badgePosition(markerX, markerY, angleDeg, offsetM = BADGE_OFFSET_M) {
  const theta = (angleDeg * Math.PI) / 180;
  return { x: markerX + offsetM * Math.cos(theta), y: markerY + offsetM * Math.sin(theta) };
}

/** Whether `seat` (1-based) is logged in right now, per a table's own
 * seats.json payload (workshop/table_views.py's connected_seats_payload()
 * shape: `{"connected": [...]}`) -- a missing/malformed payload (table never
 * started, or not read yet) is simply "not connected", never a crash. */
export function isSeatConnected(seatsPayload, seat) {
  if (seatsPayload == null || !Array.isArray(seatsPayload.connected)) return false;
  return seatsPayload.connected.includes(seat);
}

export function isMicConnected(seatsPayload, seat) {
  if (seatsPayload == null || !Array.isArray(seatsPayload.mic)) return false;
  return seatsPayload.mic[seat - 1] === "allowed";
}


export function seatLoginUrl(seatsPayload, tableNN, seat) {
  if (seatsPayload == null) return null;
  const base = seatsPayload.base_url;
  const token = seatsPayload.token;
  if (!base || !token) return null;
  const bare = String(base).replace(/^https?:\/\//, "");
  return `${bare}/table/${tableNN}/?t=${token}&seat=${seat}`;
}

export function seatShortLinkUrl(seatsPayload, tableNN, seat) {
  if (seatsPayload == null) return null;
  const base = seatsPayload.base_url;
  const token8 = seatsPayload.short_token;
  if (!base || !token8) return null;
  const bare = String(base).replace(/^https?:\/\//, "");
  return `${bare}/s/${tableNN}${seat}/${token8}`;
}

export function seatDisplayMode(connectedNow, disconnectedAtMs, nowMs, graceMs) {
  if (connectedNow) return "marker";
  if (disconnectedAtMs == null) return "qr";
  return nowMs - disconnectedAtMs >= graceMs ? "qr" : "marker";
}

/** One stateful tracker per page load, one entry per seat key (callers use
 * `"<table>-<seat>"`): remembers exactly when a seat's OWN transition from
 * connected to disconnected happened (never the time of an unrelated poll),
 * so a seat that was never connected at all shows "qr" from its very first
 * call -- not after waiting out a grace period it never needed.
 * `nowFn` defaults to `Date.now` and is the test's own injection point
 * (no real 5 s sleep in a test). */
export function createSeatGraceTracker(graceMs, nowFn = Date.now) {
  const state = new Map();
  return function displayMode(key, connectedNow) {
    const now = nowFn();
    const prev = state.get(key) || { wasConnected: false, disconnectedAtMs: null };
    let disconnectedAtMs = prev.disconnectedAtMs;
    if (connectedNow) {
      disconnectedAtMs = null;
    } else if (prev.wasConnected) {
      disconnectedAtMs = now;   // the moment THIS transition happened, not "now" on every poll
    }
    state.set(key, { wasConnected: connectedNow, disconnectedAtMs });
    return seatDisplayMode(connectedNow, disconnectedAtMs, now, graceMs);
  };
}

// From the cue at `strictFromIndex` (the layout's "qr_strict" milestone) only a seat that has
// logged in before keeps its QR code; with no such milestone every seat keeps it.
export function seatQrAllowed(seatsPayload, seat, cueIndex, strictFromIndex) {
  if (typeof cueIndex !== "number" || typeof strictFromIndex !== "number"
      || cueIndex < strictFromIndex) return true;
  if (seatsPayload == null || !Array.isArray(seatsPayload.ever_logged_in)) return true;
  return seatsPayload.ever_logged_in[seat - 1] === true;
}

/** Whether every seat of this table's own ring is connected AT ONCE right
 * now (LATEST CHANGE 2 point a's "table complete") -- `ring_size` from the
 * payload itself, so `--small-tables` (a smaller ring) completes on its own
 * seat count, never a hardcoded 5. */
export function isTableComplete(seatsPayload) {
  if (seatsPayload == null || !Array.isArray(seatsPayload.connected)) return false;
  const ringSize = seatsPayload.ring_size || SEATS_PER_GROUP;
  return ringSize > 0 && new Set(seatsPayload.connected).size >= ringSize;
}

/** The light pool's own brighten-amount right now, given when the table
 * went complete (`completedAtMs`, null = not complete = no brighten at
 * all): ramps from 0 to `brightenAmount` over `pulseMs` (the one-shot
 * pulse), then STAYS at `brightenAmount` -- never fades, never repeats
 * (LATEST CHANGE 2 point a's own words). Pure/clock-injectable, like
 * seatDisplayMode() above. */
export function tableCompleteBrighten(completedAtMs, nowMs, pulseMs, brightenAmount) {
  if (completedAtMs == null || nowMs < completedAtMs) return 0;
  const t = Math.min(1, (nowMs - completedAtMs) / pulseMs);
  return brightenAmount * t;
}

/** One stateful tracker per page load, one entry per table key: timestamps
 * the MOMENT a table first becomes complete (never re-stamped on later
 * polls while it stays complete, so the ramp above runs exactly once);
 * clears back to null the moment it stops being complete, so a LATER
 * re-completion (someone reconnects after the table broke apart) gets its
 * own fresh pulse rather than silently staying at the old brightened level
 * forever with no way back to a real pulse. */
export function createTableCompleteTracker(nowFn = Date.now) {
  const completedAt = new Map();
  return function completedAtFor(key, isComplete) {
    if (!isComplete) {
      completedAt.delete(key);
      return null;
    }
    if (!completedAt.has(key)) completedAt.set(key, nowFn());
    return completedAt.get(key);
  };
}

export function recolorIconSvg(svgText, color) {
  return svgText.replace(/stroke="#0+"/g, `stroke="${color}"`)
                .replace(/fill="#0+"/g, `fill="${color}"`);
}

// --- browser-only rendering --------------------------------------------

/** One `getIcon(id, color)` closure per page load: fetches an icon SVG's
 * text once (workshop/object_icons.py's own naming, `icon-<id>.svg` --
 * `id` is either a seat's `SEAT_ICON_IDS[seatIndex]` or, since E-0b-03, the
 * one shared `"mic"` id every seat's mic badge draws from), then recolours
 * it per `color` via a data URL (the icons are drawn either in the seat's
 * own role colour or white, never a third colour) -- `recolorIconSvg()`
 * above. `onReady` fires once a recoloured image has actually loaded, so
 * the caller can redraw instead of leaving a blank icon until the next
 * scheduled redraw. */
export function createIconLoader(onReady) {
  const texts = {};
  const images = {};
  function dataUrl(svgText, id, color) {
    const svg = id === "mic" ? recolorIconSvg(svgText, color) : symbolSvg(svgText, id, color);
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }
  function apply(img, id, color) {
    img.src = dataUrl(texts[id], id, color);
    if (onReady) img.onload = onReady;
  }
  return function getIcon(id, color) {
    const key = `${id}:${color}`;
    if (images[key]) return images[key];
    const img = new Image();
    images[key] = img;
    if (texts[id] != null) {
      apply(img, id, color);
    } else {
      fetch(`/floor/static/icons/icon-${id}.svg`)
        .then((r) => r.text())
        .then((txt) => {
          texts[id] = txt;
          apply(img, id, color);
        });
    }
    return img;
  };
}

export function drawMarkers(ctx, positions, orientationDeg, seatsByTable, getIcon, markerCenterRadiusPx, modeFor) {
  const r = MARKER_DIAMETER_PX / 2;
  for (const p of positions) {
    const key = String(p.table).padStart(2, "0");
    const seatsPayload = seatsByTable ? seatsByTable[key] : null;
    for (let seat = 1; seat <= SEATS_PER_GROUP; seat += 1) {
      // QR-variant (LATEST CHANGE): a seat past its grace period draws its
      // own login QR instead (floor.js's drawSeatQr()) -- modeFor() is
      // optional so existing callers/tests that never cared about the QR
      // state keep drawing every seat as a marker, unchanged.
      if (modeFor && modeFor(key, seat) === "qr") continue;
      const marker = markerPosition(seat, p.x, p.y, orientationDeg, markerCenterRadiusPx);
      const connected = isSeatConnected(seatsPayload, seat);
      const color = ROLE_COLORS[seat - 1];
      const look = symbolColors(connected, color);
      const fg = look.fg;

      ctx.beginPath();
      ctx.arc(marker.x, marker.y, r, 0, Math.PI * 2);
      ctx.fillStyle = look.fill;
      ctx.fill();
      ctx.lineWidth = Math.max(SYMBOL_RIM_MIN_PX, SYMBOL_RIM_RATIO * 2 * r);
      ctx.strokeStyle = look.rim;
      ctx.stroke();

      ctx.save();
      ctx.translate(marker.x, marker.y);
      ctx.rotate(markerRotationRad(marker.angleDeg));
      if (getIcon) {
        const img = getIcon(SEAT_ICON_IDS[seat - 1], fg);
        if (img.complete && img.naturalWidth > 0) {
          const size = SYMBOL_BOX_RATIO * 2 * r;
          ctx.drawImage(img, -size / 2, -size * 0.8, size, size);
        }
      }
      ctx.fillStyle = fg;
      ctx.font = `700 ${Math.round(r * 0.55)}px sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(String(seat), 0, r * 0.5);
      ctx.restore();

      // E-0b-03: the badge is the mic icon, drawn only once this seat's own
      // mic is actually connected -- "logged in without a mic" draws NO
      // badge at all (never the earlier green checkmark, not even an empty
      // circle), so `connected` alone is the wrong gate here.
      if (getIcon && isMicConnected(seatsPayload, seat)) {
        const badge = badgePosition(marker.x, marker.y, marker.angleDeg, BADGE_OFFSET_PX);
        const br = Math.max(6, r * 0.32);
        ctx.beginPath();
        ctx.arc(badge.x, badge.y, br, 0, Math.PI * 2);
        ctx.fillStyle = token("surface");
        ctx.fill();
        const micImg = getIcon("mic", token("ok"));
        if (micImg.complete && micImg.naturalWidth > 0) {
          const size = br * 1.5;
          ctx.save();
          ctx.translate(badge.x, badge.y);
          ctx.rotate(markerRotationRad(marker.angleDeg));   // Session T: the badge reads from outside too
          ctx.drawImage(micImg, -size / 2, -size / 2, size, size);
          ctx.restore();
        }
      }
    }
  }
}

export function drawSeatQr(ctx, qr, x, y, angleDeg, plateSizePx, roleColor, seatNumber) {
  if (!qr) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(markerRotationRad(angleDeg));
  const half = plateSizePx / 2;

  ctx.fillStyle = token("ink");
  ctx.fillRect(-half, -half, plateSizePx, plateSizePx);
  const frame = Math.max(2, plateSizePx * 0.04);
  ctx.lineWidth = frame;
  ctx.strokeStyle = roleColor;
  ctx.strokeRect(-half + frame / 2, -half + frame / 2, plateSizePx - frame, plateSizePx - frame);

  const quiet = plateSizePx * 0.12;
  const inner = plateSizePx - 2 * quiet;
  const moduleSize = inner / qr.size;
  ctx.fillStyle = token("surface");
  for (let row = 0; row < qr.size; row++) {
    for (let col = 0; col < qr.size; col++) {
      if (qr.modules[row][col]) {
        ctx.fillRect(-inner / 2 + col * moduleSize, -inner / 2 + row * moduleSize, moduleSize, moduleSize);
      }
    }
  }

  const tabR = plateSizePx * 0.11;
  ctx.beginPath();
  ctx.arc(0, -half, tabR, 0, Math.PI * 2);
  ctx.fillStyle = roleColor;
  ctx.fill();

  ctx.fillStyle = roleColor;
  ctx.font = `700 ${Math.round(plateSizePx * 0.16)}px sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(String(seatNumber), 0, half + plateSizePx * 0.1);
  ctx.restore();
}

export function drawLightPool(ctx, x, y, radiusPx, brighten, baseIntensity = 0.45) {
  const intensity = Math.min(1, baseIntensity + brighten);
  const g = ctx.createRadialGradient(x, y, 0, x, y, radiusPx);
  const light = token("warn");
  g.addColorStop(0, colorWithAlpha(light, intensity));
  g.addColorStop(1, colorWithAlpha(light, 0));
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, radiusPx, 0, Math.PI * 2);
  ctx.fill();
}

export function drawChairRingLine(ctx, x, y, radiusPx, alpha, widthPx) {
  if (!(alpha > 0)) return;
  ctx.save();
  ctx.strokeStyle = colorWithAlpha(token("ink"), alpha);
  ctx.lineWidth = widthPx;
  ctx.beginPath();
  ctx.arc(x, y, radiusPx, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

// Merge fix (group 9): `ctx.filter = blur()` on the full-size floor canvas is
// re-rasterised for every mark on every redraw (40 marks x SEATS_REDRAW_MS) --
// on a software-rendered canvas that stalled the page's first draw for ~35 s.
// The blurred rectangle is now rendered ONCE per (size, feather, colour,
// brightness) into a small sprite canvas and stamped with drawImage(); same
// pixels, no per-frame filter.
const chairMarkSprites = new Map();
function chairMarkSprite(widthPx, heightPx, featherPx, color, brightness) {
  const key = [widthPx, heightPx, featherPx, color, brightness].join("|");
  let sprite = chairMarkSprites.get(key);
  if (sprite) return sprite;
  const pad = Math.ceil(Math.max(0, featherPx) * 1.5) + 2;
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(widthPx + 2 * pad);
  canvas.height = Math.ceil(heightPx + 2 * pad);
  const c = canvas.getContext("2d");
  c.filter = featherPx > 0 ? `blur(${featherPx / 2}px)` : "none";
  c.fillStyle = colorWithAlpha(color, brightness);
  c.fillRect(canvas.width / 2 - widthPx / 2, canvas.height / 2 - heightPx / 2, widthPx, heightPx);
  sprite = canvas;
  if (chairMarkSprites.size > 32) chairMarkSprites.clear();
  chairMarkSprites.set(key, sprite);
  return sprite;
}

export function drawChairMark(ctx, x, y, angleDeg, widthPx, heightPx, featherPx, color, brightness) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(chairMarkRotationRad(angleDeg));
  if (typeof document === "undefined") {
    // node harnesses (no DOM): the plain, un-feathered rectangle
    ctx.fillStyle = colorWithAlpha(color, brightness);
    ctx.fillRect(-widthPx / 2, -heightPx / 2, widthPx, heightPx);
  } else {
    const sprite = chairMarkSprite(widthPx, heightPx, featherPx, color, brightness);
    ctx.drawImage(sprite, -sprite.width / 2, -sprite.height / 2);
  }
  ctx.restore();
}
