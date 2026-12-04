// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { floorConfig, floorPositions, readLook, spotParams, PX_PER_M, TABLE_WALL_S_M,
        wallAnchorToFloorPoint } from "./floor-config.js";
import { gridPitchPx, paintMetreGrid } from "./room-grid.js";
import {
  SEATS_PER_GROUP, ROLE_COLORS, drawMarkers, createIconLoader, seatShortLinkUrl,
  createSeatGraceTracker, seatQrAllowed, isTableComplete, tableCompleteBrighten, createTableCompleteTracker,
  drawSeatQr, drawLightPool, markerPosition, isMicConnected,
  drawChairRingLine, drawChairMark,
} from "./floor-markers.js";
import { encodeQr } from "./floor-qrcode.js";
import { milestoneReached } from "./wall-hint-timer.js";
import { mergeRoomLook, floorDerivedPx } from "./room-look-apply.js";
import { loginLineProgress, nearestWallEdgePoint, lerpPoint,
        loginLineVisibleTables, wallAnchorByKey,
        loginLineStrokeWidthPx, loginLineRetract } from "./login-line.js";
import { MOTION, prefersReducedMotion } from "./motion-tokens.js";

const REDUCED_MOTION = prefersReducedMotion();

const params = new URLSearchParams(location.search);
const token = params.get("t") || "";   // the same WALL_TOKEN /floor itself was loaded with
const CFG = floorConfig(params);
const LOOK = readLook(params);
const POSITIONS = floorPositions(CFG);
const SPOT = spotParams(params, CFG);

function floorGridAlpha(p) {
  if (!p.has("floor_grid_alpha")) return 1.0;   // absent must stay the default, never read as 0
  const v = Number(p.get("floor_grid_alpha"));
  return Number.isFinite(v) && v >= 0 && v <= 1 ? v : 1.0;
}
const FLOOR_GRID_ALPHA = floorGridAlpha(params);
const gridCanvas = document.getElementById("floor-grid");
gridCanvas.width = CFG.CANVAS_W;
gridCanvas.height = CFG.CANVAS_H;
gridCanvas.style.opacity = String(FLOOR_GRID_ALPHA);
paintMetreGrid(gridCanvas.getContext("2d"), CFG.CANVAS_W, CFG.CANVAS_H,
  gridPitchPx(params), CFG.FLOOR_GRID_COLOR, CFG.FLOOR_GRID_WIDTH_PX);

function gridFadeSeconds(p) {
  const v = Number(p.get("grid_fade_s"));
  return Number.isFinite(v) && v > 0 ? v : MOTION.room / 1000;
}
const GRID_FADE_S = gridFadeSeconds(params);
let gridFaded = false;
function fadeGridOnTimeTravel(mode) {
  if (gridFaded || !mode || mode.mode !== "transition" || mode.label_key !== "room.timeTravel") return;
  gridFaded = true;
  gridCanvas.style.transition = `opacity ${GRID_FADE_S}s ease`;
  gridCanvas.style.opacity = "0";
}

function cssVar(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

const RING_COLOR = cssVar("--ring-color", "#C9A227");
const LABEL_COLOR = cssVar("--label-color", "#FFFFFF");
const LABEL_FONT = cssVar("--label-font", "Georgia, \"Times New Roman\", serif");
const BAUHAUS_YELLOW = cssVar("--bauhaus-yellow", "#F4C300");
const BAUHAUS_BLUE = cssVar("--bauhaus-blue", "#1D4E9C");
const BG_COLOR = cssVar("--bg", "#000000");

const STATUS_COLOR = { connected: LABEL_COLOR, interviewing: BAUHAUS_YELLOW, done: BAUHAUS_BLUE };
let status = {};

const canvas = document.getElementById("floor");
canvas.width = CFG.CANVAS_W;
canvas.height = CFG.CANVAS_H;
const ctx = canvas.getContext("2d");

function drawRing() {
  ctx.clearRect(0, 0, CFG.CANVAS_W, CFG.CANVAS_H);
  const tableR = CFG.TABLE_DIAMETER_PX / 2;
  const chairR = CFG.CHAIR_RING_DIAMETER_PX / 2;
  for (const p of POSITIONS) {
    const color = STATUS_COLOR[status[p.table]] || RING_COLOR;

    ctx.globalAlpha = CFG.CHAIR_RING_ALPHA;
    ctx.beginPath();
    ctx.arc(p.x, p.y, chairR, 0, Math.PI * 2);
    ctx.lineWidth = 4;
    ctx.strokeStyle = color;
    ctx.stroke();
    ctx.globalAlpha = 1;

    ctx.beginPath();
    ctx.arc(p.x, p.y, tableR, 0, Math.PI * 2);
    ctx.lineWidth = 6;
    ctx.strokeStyle = color;
    ctx.stroke();
    ctx.fillStyle = LABEL_COLOR;
    ctx.font = `${Math.round(tableR * 0.6)}px ${LABEL_FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(p.table), p.x, p.y);
  }
}

function drawSpot() {
  ctx.clearRect(0, 0, CFG.CANVAS_W, CFG.CANVAS_H);
  for (const p of POSITIONS) {
    const g = ctx.createRadialGradient(p.x, p.y, SPOT.r0, p.x, p.y, SPOT.r1);
    g.addColorStop(0, `rgba(255, 255, 255, ${SPOT.intensity})`);
    g.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(p.x, p.y, SPOT.r1, 0, Math.PI * 2);
    ctx.fill();
  }
}


let {
  MARKER_CENTER_RADIUS_PX, CHAIR_RADIUS_PX, QR_PLATE_PX, LIGHT_RADIUS_PX,
  CHAIR_MARK_WIDTH_PX, CHAIR_MARK_HEIGHT_PX, CHAIR_MARK_FEATHER_PX,
  BIG_RING_A_PX, BIG_RING_B_PX, BIG_RING_BAND_WIDTH_PX, BIG_RING_FEATHER_PX,
} = floorDerivedPx(CFG, PX_PER_M);

let seatsByTable = {};
let lastModeByKey = {};
let lastLoginLineByKey = {};
let loginLineVisibleByTable = {};
const retractingFloorLines = {};
const lastDrawnFloorLine = {};
let wallAnchorsByKey = {};
let seatQrGateOpen = false;
let roomCueIndex = null;
const graceTracker = createSeatGraceTracker(CFG.RECONNECT_GRACE_S * 1000);
const completeTracker = createTableCompleteTracker();
const iconLoader = createIconLoader(() => { if (LOOK === "markers") drawMarkersLook(); });
const qrCache = new Map();   // seatKey ("01-3") -> {url, qr} -- re-encoded only when the url changes

function qrFor(key, url) {
  if (!url) { qrCache.delete(key); return null; }
  const cached = qrCache.get(key);
  if (cached && cached.url === url) return cached.qr;
  const qr = encodeQr(url, "L");
  qrCache.set(key, { url, qr });
  return qr;
}


// state.cue_milestones: where the layout's milestones sit in the phase bar (name -> index).
let roomMilestones = {};

let feedbackCircleMode = false;
let cueAwareRing = false;
let bigRingOnAtMs = null;
let bigRingSeenState = false;
function setFeedbackCircleMode(on) {
  if (feedbackCircleMode === on) { bigRingSeenState = true; return; }
  bigRingOnAtMs = on && bigRingSeenState ? Date.now() : null;
  bigRingSeenState = true;
  feedbackCircleMode = on;
  if (LOOK === "markers") drawMarkersLook();
}
function enterFeedbackCircleMode() {
  if (cueAwareRing) return;   // room_cue_index already owns this room's ring state
  setFeedbackCircleMode(true);
}

// `u` is the band's own normalised radial coordinate: 0 at the centreline,
// -1 at the inner band edge, +1 at the outer band edge, continuing linearly
// past +-1 into the feather zone (BIG_RING_FEATHER_PX, in the SAME +-0.5*
// BAND_WIDTH_PX-per-unit metres the band itself uses) so the ellipse keeps
// growing/shrinking at the same rate the band/edge boundary already set,
// rather than a second, independent feather rate.
function ringAxisAt(u, centerPx, halfBandPx) {
  return centerPx + u * halfBandPx;
}

function ringAlphaAt(u, featherFrac) {
  const au = Math.abs(u);
  if (au <= 1) return 1;
  if (featherFrac <= 0 || au >= 1 + featherFrac) return 0;
  return 1 - (au - 1) / featherFrac;
}

function hexToRgb(hex) {
  const digits = (typeof hex === "string" ? hex : "").replace("#", "");
  const six = digits.length === 3 ? digits.split("").map((c) => c + c).join("") : digits.padEnd(6, "0").slice(0, 6);
  const n = parseInt(six, 16) || 0;
  return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
}

function lerpColorAt(u, edgeRgb, coreRgb) {
  const t = 1 - Math.min(Math.abs(u), 1);   // 1 at the centreline (core), 0 at/past either band edge (edge)
  return {
    r: Math.round(edgeRgb.r + (coreRgb.r - edgeRgb.r) * t),
    g: Math.round(edgeRgb.g + (coreRgb.g - edgeRgb.g) * t),
    b: Math.round(edgeRgb.b + (coreRgb.b - edgeRgb.b) * t),
  };
}

let ringCanvas = null;
let ringCtx = null;
const BAND_GRADIENT_STEPS = 48;   // visual smoothness of the core<->edge gradient only
                                  // (alpha is locked opaque by the priming fill below)
const FEATHER_STEPS = 24;        // per side; not pixel-exact, a visual fade only

function drawBigRing() {
  const { RING_CENTER_X: cx, RING_CENTER_Y: cy } = CFG;
  const fadeMs = REDUCED_MOTION ? 0 : (Number(CFG.BIG_RING_FADE_IN_S) || 0) * 1000;
  const fadeT = bigRingOnAtMs == null || fadeMs <= 0 ? 1 : Math.min(1, (Date.now() - bigRingOnAtMs) / fadeMs);
  const brightness = CFG.BIG_RING_BRIGHTNESS * fadeT * fadeT * (3 - 2 * fadeT);
  if (brightness <= 0) return;
  const innerFill = feedbackLookOn ? CFG.BIG_RING_INNER_FILL_FACTOR_Q8 : CFG.BIG_RING_INNER_FILL_FACTOR;
  const halfBandA = BIG_RING_BAND_WIDTH_PX / 2;
  const halfBandB = halfBandA;
  const featherFracA = halfBandA > 0 ? BIG_RING_FEATHER_PX / halfBandA : 0;
  const coreRgb = hexToRgb(CFG.BIG_RING_CORE_COLOR);
  const edgeRgb = hexToRgb(CFG.BIG_RING_EDGE_COLOR);

  const aOut = ringAxisAt(1, BIG_RING_A_PX, halfBandA);
  const bOut = ringAxisAt(1, BIG_RING_B_PX, halfBandB);
  const aIn = Math.max(0, ringAxisAt(-1, BIG_RING_A_PX, halfBandA));
  const bIn = Math.max(0, ringAxisAt(-1, BIG_RING_B_PX, halfBandB));

  const boundHalfA = aOut + BIG_RING_FEATHER_PX + 2;
  const boundHalfB = bOut + BIG_RING_FEATHER_PX + 2;
  const w = Math.max(1, Math.ceil(2 * boundHalfA));
  const h = Math.max(1, Math.ceil(2 * boundHalfB));
  if (!ringCanvas) { ringCanvas = document.createElement("canvas"); ringCtx = ringCanvas.getContext("2d"); }
  if (ringCanvas.width !== w || ringCanvas.height !== h) {
    ringCanvas.width = w;
    ringCanvas.height = h;
  } else {
    ringCtx.clearRect(0, 0, w, h);
  }
  const rcx = w / 2;
  const rcy = h / 2;

  if (innerFill > 0 && aIn > 0 && bIn > 0) {
    ringCtx.beginPath();
    ringCtx.ellipse(rcx, rcy, aIn, bIn, 0, 0, Math.PI * 2);
    ringCtx.fillStyle = `rgba(${coreRgb.r}, ${coreRgb.g}, ${coreRgb.b}, ${innerFill})`;
    ringCtx.fill();
  }

  // The band: one priming fill locks the [aIn, aOut] annulus's alpha at 1
  // (see this function's own header comment), then BAND_GRADIENT_STEPS more
  // opaque annuli -- outer edge shrinking from aOut/bOut down to aIn/bIn,
  // inner edge always pinned at aIn/bIn -- layer the core<->edge gradient on
  // top without ever touching alpha again.
  if (aOut > 0 && bOut > 0) {
    ringCtx.beginPath();
    ringCtx.ellipse(rcx, rcy, aOut, bOut, 0, 0, Math.PI * 2);
    if (aIn > 0 && bIn > 0) ringCtx.ellipse(rcx, rcy, aIn, bIn, 0, 0, Math.PI * 2, true);
    ringCtx.fillStyle = `rgb(${edgeRgb.r}, ${edgeRgb.g}, ${edgeRgb.b})`;
    ringCtx.fill("evenodd");

    // Largest (u=+1, annulus [aIn, aOut], edge colour) FIRST, shrinking down to
    // the smallest (u=-1, zero-width) LAST -- each subsequent, smaller annulus
    // [aIn, a(u)] overwrites only its own inner portion, leaving the previous,
    // larger layer's colour showing through the outer sliver it doesn't reach.
    // That nesting is what turns "many solid annuli sharing one inner edge"
    // into a radial gradient at all; the reverse order (tried first, see this
    // function's own test) paints the full-size edge-coloured annulus LAST,
    // covering every inner layer's core colour completely.
    for (let i = 0; i < BAND_GRADIENT_STEPS; i += 1) {
      const u = 1 - (2 * i) / (BAND_GRADIENT_STEPS - 1);   // +1 down to -1
      const a = ringAxisAt(u, BIG_RING_A_PX, halfBandA);
      const b = ringAxisAt(u, BIG_RING_B_PX, halfBandB);
      if (a <= aIn || b <= bIn) continue;
      const color = lerpColorAt(u, edgeRgb, coreRgb);
      ringCtx.beginPath();
      ringCtx.ellipse(rcx, rcy, a, b, 0, 0, Math.PI * 2);
      ringCtx.ellipse(rcx, rcy, aIn, bIn, 0, 0, Math.PI * 2, true);
      ringCtx.fillStyle = `rgb(${color.r}, ${color.g}, ${color.b})`;
      ringCtx.fill("evenodd");
    }
  }

  if (featherFracA > 0) {
    for (let i = 0; i < FEATHER_STEPS; i += 1) {
      const t0 = i / FEATHER_STEPS;
      const t1 = (i + 1) / FEATHER_STEPS;
      for (const sign of [1, -1]) {
        const u0 = sign * (1 + featherFracA * t0);
        const u1 = sign * (1 + featherFracA * t1);
        const umid = (u0 + u1) / 2;
        const alpha = ringAlphaAt(umid, featherFracA);
        if (alpha <= 0) continue;
        const color = lerpColorAt(umid, edgeRgb, coreRgb);
        const uOuter = sign > 0 ? u1 : u0;   // the larger-radius end of this step, either sign
        const uInner = sign > 0 ? u0 : u1;
        const aOuter = Math.max(0, ringAxisAt(uOuter, BIG_RING_A_PX, halfBandA));
        const bOuter = Math.max(0, ringAxisAt(uOuter, BIG_RING_B_PX, halfBandB));
        const aInner = Math.max(0, ringAxisAt(uInner, BIG_RING_A_PX, halfBandA));
        const bInner = Math.max(0, ringAxisAt(uInner, BIG_RING_B_PX, halfBandB));
        ringCtx.beginPath();
        ringCtx.ellipse(rcx, rcy, aOuter, bOuter, 0, 0, Math.PI * 2);
        if (aInner > 0 && bInner > 0) ringCtx.ellipse(rcx, rcy, aInner, bInner, 0, 0, Math.PI * 2, true);
        ringCtx.fillStyle = `rgba(${color.r}, ${color.g}, ${color.b}, ${alpha})`;
        ringCtx.fill("evenodd");
      }
    }
  }

  ctx.globalAlpha = brightness;
  ctx.drawImage(ringCanvas, cx - rcx, cy - rcy);
  ctx.globalAlpha = 1;
}

function drawMarkersLook() {
  ctx.clearRect(0, 0, CFG.CANVAS_W, CFG.CANVAS_H);
  if (feedbackCircleMode) {
    lastModeByKey = {};
    drawBigRing();
    return;
  }
  const now = Date.now();
  const modeByKey = {};
  lastModeByKey = modeByKey;
  const loginLineByKey = {};
  lastLoginLineByKey = loginLineByKey;
  for (const p of POSITIONS) {
    const tableKey = String(p.table).padStart(2, "0");
    const seatsPayload = seatsByTable[tableKey] || null;
    const complete = isTableComplete(seatsPayload);
    const completedAt = completeTracker(tableKey, complete);
    const brighten = tableCompleteBrighten(completedAt, now, CFG.TABLE_COMPLETE_PULSE_MS, CFG.TABLE_COMPLETE_BRIGHTEN);
    drawLightPool(ctx, p.x, p.y, LIGHT_RADIUS_PX, brighten, CFG.LIGHT_BRIGHTNESS);
    drawChairRingLine(ctx, p.x, p.y, CHAIR_RADIUS_PX, CFG.RING_ALPHA, CFG.RING_WIDTH_PX);
    for (let seat = 1; seat <= SEATS_PER_GROUP; seat += 1) {
      const chairPos = markerPosition(seat, p.x, p.y, CFG.RING_ORIENTATION_DEG, CHAIR_RADIUS_PX);
      drawChairMark(ctx, chairPos.x, chairPos.y, chairPos.angleDeg,
        CHAIR_MARK_WIDTH_PX, CHAIR_MARK_HEIGHT_PX, CHAIR_MARK_FEATHER_PX,
        CFG.CHAIR_MARK_COLOR, CFG.CHAIR_MARK_BRIGHTNESS);
    }

    for (let seat = 1; seat <= SEATS_PER_GROUP; seat += 1) {
      const key = `${tableKey}-${seat}`;
      const connected = !!(seatsPayload && Array.isArray(seatsPayload.connected) && seatsPayload.connected.includes(seat));
      const graceMode = seatQrGateOpen ? graceTracker(key, connected) : "marker";
      modeByKey[key] = graceMode === "qr" && !seatQrAllowed(seatsPayload, seat, roomCueIndex, roomMilestones.qr_strict) ? "marker" : graceMode;

      const rawLoginAt = seatsPayload && Array.isArray(seatsPayload.login_at)
        ? seatsPayload.login_at[seat - 1] : null;
      const loginAtMs = typeof rawLoginAt === "number" ? rawLoginAt : null;
      if (!connected || loginLineVisibleByTable[tableKey] === false) {
        const prev = lastDrawnFloorLine[key];
        if (prev && !retractingFloorLines[key]) {
          retractingFloorLines[key] = { startMs: now, from: REDUCED_MOTION ? 0 : prev.fraction,
            marker: prev.marker, edge: prev.edge };
        }
        delete lastDrawnFloorLine[key];
        const rt = retractingFloorLines[key];
        if (rt) {
          const f = loginLineRetract(now - rt.startMs, rt.from);
          if (f <= 0) { delete retractingFloorLines[key]; continue; }
          const endR = lerpPoint(rt.marker.x, rt.marker.y, rt.edge.x, rt.edge.y, f);
          ctx.beginPath();
          ctx.moveTo(rt.marker.x, rt.marker.y);
          ctx.lineTo(endR.x, endR.y);
          ctx.lineWidth = loginLineStrokeWidthPx();
          ctx.strokeStyle = ROLE_COLORS[seat - 1];
          ctx.stroke();
        }
        continue;
      }
      delete retractingFloorLines[key];
      const elapsed = (loginAtMs == null || REDUCED_MOTION) ? null : now - loginAtMs;
      const progress = loginLineProgress(elapsed);
      const marker = markerPosition(seat, p.x, p.y, CFG.RING_ORIENTATION_DEG, MARKER_CENTER_RADIUS_PX);
      const live = wallAnchorsByKey[key];
      const fixed = TABLE_WALL_S_M[p.table];
      const anchor = live || (fixed && { wall: fixed[0], sM: fixed[1] });
      const edge = (anchor && wallAnchorToFloorPoint(anchor.wall, anchor.sM, CFG.CANVAS_W, CFG.CANVAS_H))
        || nearestWallEdgePoint(marker.x, marker.y, CFG.CANVAS_W, CFG.CANVAS_H);
      const end = lerpPoint(marker.x, marker.y, edge.x, edge.y, progress.floor);
      loginLineByKey[key] = { floorFraction: progress.floor, edge: edge.edge };
      lastDrawnFloorLine[key] = { fraction: progress.floor, marker: { x: marker.x, y: marker.y },
        edge: { x: edge.x, y: edge.y } };
      ctx.beginPath();
      ctx.moveTo(marker.x, marker.y);
      ctx.lineTo(end.x, end.y);
      ctx.lineWidth = loginLineStrokeWidthPx();
      ctx.strokeStyle = ROLE_COLORS[seat - 1];
      ctx.stroke();
    }
  }

  drawMarkers(ctx, POSITIONS, CFG.RING_ORIENTATION_DEG, seatsByTable, iconLoader, MARKER_CENTER_RADIUS_PX,
    (tableKey, seat) => modeByKey[`${tableKey}-${seat}`]);

  for (const p of POSITIONS) {
    const tableKey = String(p.table).padStart(2, "0");
    const seatsPayload = seatsByTable[tableKey] || null;
    for (let seat = 1; seat <= SEATS_PER_GROUP; seat += 1) {
      const key = `${tableKey}-${seat}`;
      if (modeByKey[key] !== "qr") continue;
      const url = seatShortLinkUrl(seatsPayload, tableKey, seat);
      const qr = qrFor(key, url);
      const marker = markerPosition(seat, p.x, p.y, CFG.RING_ORIENTATION_DEG, MARKER_CENTER_RADIUS_PX);
      drawSeatQr(ctx, qr, marker.x, marker.y, marker.angleDeg, QR_PLATE_PX, ROLE_COLORS[seat - 1], seat);
    }
  }
}

function draw() {
  if (LOOK === "ring") drawRing();
  else if (LOOK === "spot") drawSpot();
  else drawMarkersLook();
}

draw();

const SEATS_POLL_MS = 1000;
const SEATS_REDRAW_MS = 150;
async function pollSeats() {
  try {
    const r = await fetch("/floor/seats.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) seatsByTable = await r.json();
  } catch (e) {
    // Keep the last known seats and try again; same "no error shown" posture as pollStatus() below.
  }
  setTimeout(pollSeats, SEATS_POLL_MS);
}
if (LOOK === "markers") {
  pollSeats();
  setInterval(() => drawMarkersLook(), SEATS_REDRAW_MS);
}

// `?status_url=` may only name this page's own origin.
const statusUrl = (() => {
  const raw = params.get("status_url");
  if (!raw) return null;
  try {
    const url = new URL(raw, location.href);
    return url.origin === location.origin ? url.href : null;
  } catch (e) {
    return null;
  }
})();
if (statusUrl) {
  async function pollStatus() {
    try {
      const r = await fetch(statusUrl, { cache: "no-store" });
      if (r.ok) {
        status = await r.json();
        draw();
      }
    } catch (e) {
      // Keep the last known state and try again; the floor shows no error.
    }
    setTimeout(pollStatus, 2000);
  }
  pollStatus();
}

if (CFG.CALIBRATE) {
  import("./floor-testgrid.js");
}

const STATE_TOKEN = params.get("t") || "";
let roomState = "start";

async function pollRoomState() {
  try {
    const r = await fetch("/wall/state.json?t=" + encodeURIComponent(STATE_TOKEN), { cache: "no-store" });
    if (r.ok) {
      const wallState = await r.json();
      if (typeof wallState.room_state === "string") roomState = wallState.room_state;
      if (Array.isArray(wallState.groups)) {
        loginLineVisibleByTable = loginLineVisibleTables(wallState.groups);
        wallAnchorsByKey = wallAnchorByKey(wallState.groups);
      }
      if (wallState.grid_hidden_for_time_travel === true && !gridHiddenForTimeTravel) {
        hideGridPastTimeTravel();
        gridCanvas.style.opacity = "0";
      }
      roomCueIndex = typeof wallState.room_cue_index === "number" ? wallState.room_cue_index : null;
      if (typeof wallState.room_cue_index === "number") {
        roomMilestones = wallState.cue_milestones || {};
        setFeedbackLook(milestoneReached(roomMilestones, "feedback", wallState.room_cue_index));
        cueAwareRing = true;
        setFeedbackCircleMode(milestoneReached(roomMilestones, "feedback_ring", wallState.room_cue_index));
      }
      resetOneWayLatches(wallState.reset_at);
    }
  } catch (e) {
    // Keep the last known state and try again; same "no error shown" posture as pollStatus() above.
  }
  setTimeout(pollRoomState, 2000);
}
if (!window.FLOOR_DEMO_STATIC) pollRoomState();


const CONTROL_POLL_MS = 1000;
const DEFAULT_SPOT_INTENSITY = SPOT.intensity;
const DEFAULT_SPOT_R0 = SPOT.r0;
let lastControl = null;
let blackoutEl = null;
let testgridEl = null;

const DEFAULT_GRID_PITCH_PX = gridPitchPx(params);
let currentGridColor = CFG.FLOOR_GRID_COLOR;
let currentGridLineWidth = CFG.FLOOR_GRID_WIDTH_PX;
let currentGridPitchPx = DEFAULT_GRID_PITCH_PX;

function repaintGrid() {
  paintMetreGrid(gridCanvas.getContext("2d"), CFG.CANVAS_W, CFG.CANVAS_H,
    currentGridPitchPx, currentGridColor, currentGridLineWidth);
}

let currentGridAlpha = FLOOR_GRID_ALPHA;

let gridHiddenForTimeTravel = false;
function hideGridPastTimeTravel() {
  gridHiddenForTimeTravel = true;
}

let lastFloorResetAt;
function resetOneWayLatches(resetAt) {
  if (typeof resetAt !== "number") return;
  if (lastFloorResetAt === undefined) { lastFloorResetAt = resetAt; return; }
  if (resetAt === lastFloorResetAt) return;
  lastFloorResetAt = resetAt;
  if (!gridFaded && !gridHiddenForTimeTravel && !feedbackCircleMode) return;
  gridFaded = false;
  gridHiddenForTimeTravel = false;
  feedbackCircleMode = false;
  gridCanvas.style.transition = "none";
  applyGridControl(lastControl || {});
  if (LOOK === "markers") drawMarkersLook();
}

function applyGridControl(c) {
  const opacity = typeof c.grid_brightness === "number" ? c.grid_brightness
    : typeof CFG.GRID_BRIGHTNESS === "number" ? CFG.GRID_BRIGHTNESS : FLOOR_GRID_ALPHA;
  currentGridAlpha = opacity;
  gridCanvas.style.opacity = (gridFaded || gridHiddenForTimeTravel) ? "0" : String(opacity);
  const color = typeof c.grid_color === "string" && c.grid_color ? c.grid_color : CFG.FLOOR_GRID_COLOR;
  const lineWidth = typeof c.grid_line_width === "number" && c.grid_line_width > 0 ? c.grid_line_width
    : typeof CFG.GRID_LINE_WIDTH_PX === "number" && CFG.GRID_LINE_WIDTH_PX > 0 ? CFG.GRID_LINE_WIDTH_PX
    : CFG.FLOOR_GRID_WIDTH_PX;
  const subdivisions = typeof c.grid_subdivisions === "number" && c.grid_subdivisions > 0 ? c.grid_subdivisions : null;
  const roomLookPitchPx = typeof CFG.GRID_PITCH_M === "number" && CFG.GRID_PITCH_M > 0
    ? CFG.GRID_PITCH_M * PX_PER_M : null;
  const pitchPx = subdivisions ? CFG.CANVAS_W / subdivisions : (roomLookPitchPx || DEFAULT_GRID_PITCH_PX);
  if (color === currentGridColor && lineWidth === currentGridLineWidth && pitchPx === currentGridPitchPx) return;
  currentGridColor = color;
  currentGridLineWidth = lineWidth;
  currentGridPitchPx = pitchPx;
  repaintGrid();
}

// `?feather` at page load picks SPOT.r0 via spotParams()'s own formula
// (r0 = (1 - feather) * r1) -- this control mirrors that same formula so a
// live operator change behaves exactly like reloading with a different
// `?feather=`, same "live value wins over the URL default" posture as
// applyFloorSpotIntensity() right below.
function applyFloorSpotFeather(v) {
  const next = typeof v === "number" ? (1 - v) * SPOT.r1 : DEFAULT_SPOT_R0;
  if (next === SPOT.r0) return;
  SPOT.r0 = next;
  draw();
}

function applyBlackout(on) {
  if (on && !blackoutEl) {
    blackoutEl = document.createElement("div");
    blackoutEl.id = "control-blackout";
    Object.assign(blackoutEl.style, { position: "fixed", inset: "0", background: "#000", zIndex: "9999" });
    document.body.appendChild(blackoutEl);
  } else if (!on && blackoutEl) {
    blackoutEl.remove();
    blackoutEl = null;
  }
}

function applyTestgrid(on) {
  if (on && !testgridEl) {
    testgridEl = document.createElement("div");
    testgridEl.id = "control-testgrid";
    Object.assign(testgridEl.style, {
      position: "fixed", inset: "0", pointerEvents: "none", zIndex: "9998",
      backgroundImage:
        "repeating-linear-gradient(to right, rgba(255,255,255,0.5) 0 1px, transparent 1px 100px), "
        + "repeating-linear-gradient(to bottom, rgba(255,255,255,0.5) 0 1px, transparent 1px 100px)",
    });
    document.body.appendChild(testgridEl);
  } else if (!on && testgridEl) {
    testgridEl.remove();
    testgridEl = null;
  }
}

function applyFloorSpotIntensity(v) {
  const next = v != null ? v : DEFAULT_SPOT_INTENSITY;
  if (next === SPOT.intensity) return;
  SPOT.intensity = next;
  draw();
}

function applySeatQrGate(open) {
  if (open === seatQrGateOpen) return;
  seatQrGateOpen = open;
  if (LOOK === "markers") drawMarkersLook();
}

let controlSeatQrGateOpen = false;
let hubSeatQrGateState = null;   // null = the hub has not reported for this run yet

function recomputeSeatQrGate() {
  applySeatQrGate(hubSeatQrGateState !== null ? hubSeatQrGateState === "open" : controlSeatQrGateOpen);
}

function applyControl(c) {
  const first = lastControl === null;
  if (!first && (c.reload_pages_seq || 0) > (lastControl.reload_pages_seq || 0)) {
    location.reload();
    return;
  }
  applyBlackout(!!(c.blackout && c.blackout.floor));
  applyTestgrid(!!(c.show_testgrid && c.show_testgrid.floor));
  applyFloorSpotIntensity(c.floor_spot_intensity);
  controlSeatQrGateOpen = c.seat_qr_gate === "open";
  recomputeSeatQrGate();
  applyFloorSpotFeather(c.floor_spot_feather);
  applyGridControl(c);
  lastControl = c;
}

async function pollControl() {
  try {
    const r = await fetch("/wall/control.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) applyControl(await r.json());
  } catch (e) {
    // Keep the last known control state and try again; same posture as pollStatus() above.
  }
  setTimeout(pollControl, CONTROL_POLL_MS);
}
if (!window.FLOOR_DEMO_STATIC) pollControl();

const HUB_SEAT_QR_GATE_POLL_MS = 1000;

async function pollHubSeatQrGate() {
  try {
    const r = await fetch("/wall/seat_qr_gate.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) {
      const g = await r.json();
      hubSeatQrGateState = g.state === "open" ? "open" : (g.state === "closed" ? "closed" : null);
      recomputeSeatQrGate();
    }
  } catch (e) {
    // Keep the last known state and try again; same posture as pollControl() above.
  }
  setTimeout(pollHubSeatQrGate, HUB_SEAT_QR_GATE_POLL_MS);
}
if (!window.FLOOR_DEMO_STATIC) pollHubSeatQrGate();

const ROOM_LOOK_POLL_MS = 1000;
const CFG_BASE = { ...CFG };
let lastRoomLook = null;
let feedbackLookOn = false;
function fbLook(roomLook, field, dflt) {
  const v = roomLook ? roomLook["FB_" + field] : undefined;
  return v !== null && v !== undefined ? v : dflt;
}
function setFeedbackLook(on) {
  if (on === feedbackLookOn) return;
  feedbackLookOn = on;
  applyRoomLook(lastRoomLook);
}
function applyRoomLook(roomLook) {
  lastRoomLook = roomLook;
  const merged = mergeRoomLook(CFG_BASE, roomLook);
  if (feedbackLookOn) {
    for (const key of Object.keys(merged)) {
      const v = fbLook(roomLook, key, undefined);
      if (v !== undefined) merged[key] = v;
    }
    const fbFill = fbLook(roomLook, "BIG_RING_INNER_FILL_FACTOR", undefined);
    if (fbFill !== undefined) merged.BIG_RING_INNER_FILL_FACTOR_Q8 = fbFill;
    const f = Number(fbLook(roomLook, "LIGHT_FACTOR", 1.3)) || 1;
    merged.LIGHT_BRIGHTNESS = merged.LIGHT_BRIGHTNESS * f;
    merged.LIGHT_RADIUS_M = merged.LIGHT_RADIUS_M * f;
  }
  Object.assign(CFG, merged);
  ({
    MARKER_CENTER_RADIUS_PX, CHAIR_RADIUS_PX, QR_PLATE_PX, LIGHT_RADIUS_PX,
    CHAIR_MARK_WIDTH_PX, CHAIR_MARK_HEIGHT_PX, CHAIR_MARK_FEATHER_PX,
    BIG_RING_A_PX, BIG_RING_B_PX, BIG_RING_BAND_WIDTH_PX, BIG_RING_FEATHER_PX,
  } = floorDerivedPx(CFG, PX_PER_M));
  applyGridControl(lastControl || {});
}
async function pollRoomLook() {
  try {
    const r = await fetch("/wall/room-look.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) applyRoomLook(await r.json());
  } catch (e) {
    // Keep the last known Room Look and try again; same posture as pollControl() above.
  }
  setTimeout(pollRoomLook, ROOM_LOOK_POLL_MS);
}
if (!window.FLOOR_DEMO_STATIC) pollRoomLook();

const ROOM_MODE_POLL_MS = 1000;

// Same split as wall.js's own roomModeKey(): label_key is "room.<phase>",
// this returns just "<phase>" ("timeTravel", "envision", "backPresent", ...).
function roomModeKey(labelKey) {
  return typeof labelKey === "string" ? labelKey.split(".")[1] : null;
}

function applyRoomMode(mode) {
  const on = !!(mode && mode.mode === "transition");
  fadeGridOnTimeTravel(mode);
  if (on && roomModeKey(mode.label_key) === "timeTravel") hideGridPastTimeTravel();
  if (on && roomModeKey(mode.label_key) === "backPresent") enterFeedbackCircleMode();
}

async function pollRoomMode() {
  try {
    const r = await fetch("/wall/room_mode.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) applyRoomMode(await r.json());
  } catch (e) {
    // Keep the last known room_mode and try again; same posture as pollControl() above.
  }
  setTimeout(pollRoomMode, ROOM_MODE_POLL_MS);
}
if (!window.FLOOR_DEMO_STATIC) pollRoomMode();

window.floorDebug = {
  look: () => LOOK,
  positions: () => POSITIONS,
  cfg: () => CFG,
  spot: () => SPOT,
  applyRoomLook: (v) => applyRoomLook(v),
  roomState: () => roomState,
  seatsByTable: () => seatsByTable,
  setSeatsByTable: (v) => { seatsByTable = v; drawMarkersLook(); },
  seatMode: (tableNN, seat) => lastModeByKey[`${tableNN}-${seat}`],
  loginLine: (tableNN, seat) => lastLoginLineByKey[`${tableNN}-${seat}`],
  tableComplete: (tableNN) => isTableComplete(seatsByTable[tableNN] || null),
  micConnected: (tableNN, seat) => isMicConnected(seatsByTable[tableNN] || null, seat),
  seatQrUrl: (tableNN, seat) => seatShortLinkUrl(seatsByTable[tableNN] || null, tableNN, seat),
  gridAlpha: () => parseFloat(gridCanvas.style.opacity),
  gridConfig: () => ({
    opacity: gridCanvas.style.opacity, color: currentGridColor,
    lineWidth: currentGridLineWidth, pitchPx: currentGridPitchPx,
  }),
  gridFaded: () => gridFaded,
  gridFadeS: () => GRID_FADE_S,
  blackoutOn: () => !!blackoutEl,
  testgridOn: () => !!testgridEl,
  seatQrGateOpen: () => seatQrGateOpen,
  roomCueIndex: () => roomCueIndex,
  feedbackCircleOn: () => feedbackCircleMode,
  bigRing: () => ({
    cx: CFG.RING_CENTER_X, cy: CFG.RING_CENTER_Y,
    aInPx: BIG_RING_A_PX - BIG_RING_BAND_WIDTH_PX / 2, bInPx: BIG_RING_B_PX - BIG_RING_BAND_WIDTH_PX / 2,
    aCPx: BIG_RING_A_PX, bCPx: BIG_RING_B_PX,
    aOutPx: BIG_RING_A_PX + BIG_RING_BAND_WIDTH_PX / 2, bOutPx: BIG_RING_B_PX + BIG_RING_BAND_WIDTH_PX / 2,
    featherPx: BIG_RING_FEATHER_PX,
    coreColor: CFG.BIG_RING_CORE_COLOR, edgeColor: CFG.BIG_RING_EDGE_COLOR,
    brightness: CFG.BIG_RING_BRIGHTNESS, innerFillFactor: feedbackLookOn ? CFG.BIG_RING_INNER_FILL_FACTOR_Q8 : CFG.BIG_RING_INNER_FILL_FACTOR,
  }),
};
