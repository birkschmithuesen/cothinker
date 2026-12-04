// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { STRINGS } from "./strings.js";
import { symbolColors, symbolDataUrl, SYMBOL_BOX_RATIO, SYMBOL_RIM_RATIO } from "./person-symbol.js";
import { wallConfig, WALLS, REFERENCE_W, REFERENCE_H, SEPARATOR_X,
        TOP_ALIGN_WALLS, WORKSHOP_STEPS, mottoText, TIMER_BOXES, skyColor,
        WIFI_QR_BOXES, goodbyeQrBoxes, GOODBYE_QR_ITEMS, wifiQrText, wifiSsidText, wifiPasswordText, WIFI_WALLS_M, WALL_SIZES_M,
        OBSTACLE_BOXES, termGrowthExtraPx } from "./wall-config.js";
import { WALL_THEME, BG_COLOR, SEPARATOR_COLOR, RING_COLOR, QUOTE_COLOR, LABEL_COLOR, PERSON_COLOR, LABEL_OUTLINE_COLOR,
        SKY_COLOR, EDGE_THEME_MEMBER_WIDTH_PX, EDGE_THEME_MEMBER_OPACITY_DEFAULT } from "./wall-theme.js";
import { MOTION, prefersReducedMotion } from "./motion-tokens.js";
import { appear, dissolve, glide, barGrow, resolveInstant } from "./motion-patterns.js";
import { resolveOverlaps, horizontalSweep, posterFitSize, posterFixedBox, clampBoxShift } from "./wall-repel.js";
import { blackBars, wallSlice, clampFromSeparators, wallSegmentFor } from "./wall-separators.js";
import { gridPitchPx, paintMetreGrid, DEFAULT_GRID_COLOR, PX_PER_METRE, DEFAULT_GRID_M,
        paintWallGrid, resolveGridTransitionParams, runGridTransition } from "./room-grid.js";
import { phaseTimerFrac } from "./timer.js";
import { ROOM_WALLS, roomGridOffset, endWallRoomX } from "./room-config.js";
import { formatCountdown, effectiveWallHint, effectiveWorkshopStep,
        wifiQrVisible, inQ0Window, q0WallHint, milestoneReached } from "./wall-hint-timer.js";
import { paintSky, colorWithAlpha } from "./wall-sky.js";
import { cssVar } from "./token-colors.js";
import { fitHintFontPx, hintNeedsWrap } from "./wall-hint-fit.js";
import { loginLineProgress, createLoginLineTracker, lerpPoint, seatFromPersonId, ROLE_COLORS,
        loginLineEligible, loginLineStrokeWidthPx, loginLineRetract } from "./login-line.js";
import { wifiUri } from "./wall-wifi.js";
import { encodeQr } from "./floor-qrcode.js";
import { mergeRoomLook } from "./room-look-apply.js";
import { LEGEND_ITEM_IDS, LEGEND_TEXT, visibleLegendItems } from "./wall-legend.js";

const params = new URLSearchParams(location.search);
const token = params.get("t") || "";
const CFG = wallConfig(params);
export const POLL_MS = CFG.POLL_MS;
const INSTANT = resolveInstant(CFG.INSTANT_MODE, prefersReducedMotion());

const QUOTE_LOOK = ["a", "b", "c"].includes(params.get("quote_look")) ? params.get("quote_look") : null;
if (QUOTE_LOOK) document.body.dataset.quoteLook = QUOTE_LOOK;

function sizeParam(name, fallback) {
  const v = Number(params.get(name));
  return Number.isFinite(v) && v > 0 ? v : fallback;
}

const WALL_NAME = params.get("wall");
const WALL_CROP = wallSlice(WALLS, REFERENCE_W, WALL_NAME);

const W = sizeParam("w", WALL_CROP ? WALL_CROP.width : REFERENCE_W);
const H = sizeParam("h", WALL_CROP ? WALL_CROP.height : REFERENCE_H);

const ROOM_WALL = ROOM_WALLS[WALL_NAME];
const IN_ROOM_SLOT = !!(WALL_CROP && ROOM_WALL && W === ROOM_WALL.width && H === ROOM_WALL.height);
function roomGridPhase(pitchPx) {
  return IN_ROOM_SLOT ? roomGridOffset(WALL_NAME, pitchPx) : { offsetX: 0, offsetY: 0 };
}
// The slice of the ring this output shows (spec §7.2, several-outputs case).
// Default: the whole ring. `?wall=` sets it to that wall's own slice AND turns
// off the periodic wrap below -- a per-wall crop shows only its own wall, not
// every other wall aliased into the same narrow window.
const WRAP_U = !WALL_CROP;
const U0 = WALL_CROP ? WALL_CROP.u0 : Math.min(1, Math.max(0, Number(params.get("u0")) || 0));
const U1R = Number(params.get("u1"));
const U1 = WALL_CROP ? WALL_CROP.u1 : (Number.isFinite(U1R) && U1R > U0 ? Math.min(1, U1R) : 1);

function uToX(u, w) {
  const t = (u - U0) / (U1 - U0);
  const frac = WRAP_U ? (((t % 1) + 1) % 1) : t;
  return frac * w;
}

export function toPixels(pos, w, h) {
  const roomX = IN_ROOM_SLOT ? endWallRoomX(WALL_NAME, pos.u, w) : null;
  return { x: roomX !== null ? roomX : uToX(pos.u, w), y: pos.v * h };
}

const INTERIOR_SEPARATORS_PX = CFG.SEPARATOR_WIDTH_PX > 0
  ? SEPARATOR_X.slice(1).map((x) => uToX(x / REFERENCE_W, W))
  : [];

export function groupLabel(table) {
  return STRINGS.wall.group.replace("{n}", String(Number(table)));
}

function termFontPx(weight) {
  return (CFG.TERM_FONT_PX * CFG.TERM_FONT_FACTOR + termGrowthExtraPx(weight, CFG)) * (H / REFERENCE_H);
}

const EDGE_PERSON_WIDTH_PX = 2;
const EDGE_PERSON_OPACITY = 0.85;

function clampOpacity(v) {
  return Math.max(0, Math.min(1, v));
}

const box = document.getElementById("wall");
box.style.width = W + "px";
box.style.height = H + "px";
const quoteBox = document.getElementById("quotes");
quoteBox.style.width = W + "px";
quoteBox.style.height = H + "px";

const surfaceBox = document.getElementById("surfaces");
surfaceBox.style.width = W + "px";
surfaceBox.style.height = H + "px";

const loginLineSvg = document.getElementById("login-lines");
loginLineSvg.setAttribute("width", String(W));
loginLineSvg.setAttribute("height", String(H));
loginLineSvg.style.width = W + "px";
loginLineSvg.style.height = H + "px";

function gridFadeSeconds(p) {
  const v = Number(p.get("grid_fade_s"));
  return Number.isFinite(v) && v > 0 ? v : MOTION.room / 1000;
}
const GRID_FADE_S = INSTANT ? 0 : gridFadeSeconds(params);
const gridCanvas = document.getElementById("room-grid");
gridCanvas.width = W;
gridCanvas.height = H;
const WALL_GRID_PITCH_M = DEFAULT_GRID_M;
const WALL_GRID_LINE_WIDTH_PX = CFG.WALL_GRID_WIDTH_PX;

function paintRoomGrid(ctx, pitchPx, color, lineWidth) {
  const pitchM = pitchPx / PX_PER_METRE;
  if (IN_ROOM_SLOT || !(WALL_CROP || (W === REFERENCE_W && H === REFERENCE_H))) {
    const phase = roomGridPhase(pitchPx);
    paintMetreGrid(ctx, W, H, pitchPx, color, lineWidth, phase.offsetX, phase.offsetY);
    return;
  }
  ctx.clearRect(0, 0, W, H);
  if (WALL_CROP) {
    paintWallGrid(ctx, [{ name: WALL_NAME, width: W, height: H }], WALL_SIZES_M,
                  pitchM, H, TOP_ALIGN_WALLS, color, lineWidth);
  } else {
    paintWallGrid(ctx, WALLS, WALL_SIZES_M, pitchM, REFERENCE_H, TOP_ALIGN_WALLS, color, lineWidth);
  }
}
paintRoomGrid(gridCanvas.getContext("2d"), gridPitchPx(params, WALL_GRID_PITCH_M), DEFAULT_GRID_COLOR,
              WALL_GRID_LINE_WIDTH_PX);
const skyCanvas = document.getElementById("room-sky");
skyCanvas.width = W;
skyCanvas.height = H;
function repaintSky() {
  paintSky(skyCanvas.getContext("2d"), W, H, CFG, PX_PER_METRE, CFG.SKY_COLOR);
}
CFG.SKY_COLOR = skyColor(params, SKY_COLOR);
repaintSky();
const gridTransitionCanvas = document.getElementById("room-grid-transition");
gridTransitionCanvas.width = W;
gridTransitionCanvas.height = H;
// wall.html's own CSS rule already sets display:none, but that is the COMPUTED
// style, not the inline `style.display` this file's own on/off checks (below,
// and window.wallDebug.gridTransitionOn()) read -- set it here too so the
// inline property starts in the same "off" state the stylesheet already shows.
gridTransitionCanvas.style.display = "none";
const wallContentEl = document.getElementById("wall-content");
gridCanvas.style.opacity = "1";
wallContentEl.style.opacity = "0";
wallContentEl.style.transition = `opacity ${GRID_FADE_S}s ease`;

let roomStarted = false;

let gridHiddenForTimeTravel = false;
let feedbackGridOverride = false;
// Where the layout's milestones sit in the phase bar (state.cue_milestones: name -> index);
// a milestone the layout does not name is never reached.
let cueMilestones = {};
let cueGridAuthority = false;
export function gridOnForCue(cueIndex, feedbackGridOn, milestones = cueMilestones) {
  if (typeof cueIndex !== "number") return null;
  if (milestoneReached(milestones, "feedback", cueIndex)) return !!feedbackGridOn;
  return !milestoneReached(milestones, "grid_hidden", cueIndex);
}
// Applies the cue's grid state; returns without effect when the cue is unknown.
function applyCueGrid(cueIndex) {
  const on = gridOnForCue(cueIndex, feedbackLookGridOn());
  if (on === null) return;
  cueGridAuthority = true;
  if (!on) {
    gridHiddenForTimeTravel = true;
    feedbackGridOverride = false;
    if (!gridHideScheduled) scheduleGridHideForTimeTravel();
    else if (!gridTransitionRide || gridTransitionCanvas.style.display === "none") {
      gridCanvas.style.opacity = "0";
    }
    return;
  }
  // on: un-latch everything so a later cue can hide it again (Go back and forth).
  const wasHidden = gridHiddenForTimeTravel || gridHideScheduled;
  gridHiddenForTimeTravel = false;
  gridHideScheduled = false;
  gridFaded = false;
  feedbackGridOverride = false;
  gridTransitionCanvas.style.display = "none";
  if (wasHidden) gridCanvas.style.transition = `opacity ${GRID_FADE_S}s ease`;
  applyGridControl(lastControl || {});
}
function feedbackLookGridOn() {
  return Number(feedbackLookValue(lastRoomLook, "GRID_ON")) > 0.5;
}
function hideGridPastTimeTravel() {
  if (cueGridAuthority) return;
  if (gridHiddenForTimeTravel) return;
  gridHiddenForTimeTravel = true;
  scheduleGridHideForTimeTravel();
}

let gridHideScheduled = false;
let gridTransitionRide = null;
function scheduleGridHideForTimeTravel() {
  if (gridHideScheduled) return;
  gridHideScheduled = true;
  const transitionParams = resolveGridTransitionParams(CFG);
  // `INSTANT` already is resolveInstant(CFG.INSTANT_MODE, prefersReducedMotion())
  // (W9 MUST 4, read once at wall start) -- the SAME combined signal every other
  // motion feature in this file already gates on, not a second direct
  // prefersReducedMotion() read.
  if (transitionParams.GRID_TRANSITION_ENABLED > 0.5 && !INSTANT) {
    startGridTransitionRide(transitionParams);
    return;
  }
  gridCanvas.style.transition = `opacity ${GRID_FADE_S}s ease`;
  gridCanvas.style.opacity = feedbackGridOverride ? "1" : "0";
}

function startGridTransitionRide(transitionParams) {
  gridTransitionCanvas.style.display = "block";
  gridTransitionRide = runGridTransition(gridTransitionCanvas, transitionParams, undefined, {
    onDone: () => { gridTransitionCanvas.style.display = "none"; },
  });
  gridCanvas.style.transition = `opacity ${transitionParams.GRID_TRANSITION_FADE_OUT_S}s ease`;
  setTimeout(() => { gridCanvas.style.opacity = "0"; }, transitionParams.GRID_TRANSITION_DURATION_S * 1000);
}

function applyRoomState(state, { instant = false } = {}) {
  if (state === "start" || roomStarted) return;
  roomStarted = true;
  if (instant) {
    wallContentEl.style.transition = "none";
  }
  wallContentEl.style.opacity = "1";
}

function drawSeparators() {
  if (CFG.SEPARATOR_WIDTH_PX <= 0) return;   // mutation-kill lever: ?SEPARATOR_WIDTH_PX=0
  const width = CFG.SEPARATOR_WIDTH_PX * (W / REFERENCE_W);
  for (const sepX of SEPARATOR_X) {
    const x = uToX(sepX / REFERENCE_W, W);
    if (x < -width || x > W + width) continue;   // not visible in this crop/window
    const el = document.createElement("div");
    el.className = "wall-separator";
    el.style.position = "absolute";
    el.style.top = "0";
    el.style.left = (x - width / 2) + "px";
    el.style.width = width + "px";
    el.style.height = H + "px";
    el.style.background = SEPARATOR_COLOR;
    surfaceBox.appendChild(el);
  }
}

function drawBlackBars() {
  if (WALL_CROP) return;   // a per-wall crop ends at that wall's own native height -- no bar
  for (const bar of blackBars(WALLS, REFERENCE_H, TOP_ALIGN_WALLS)) {
    const x0 = uToX(bar.x0 / REFERENCE_W, W);
    const x1 = uToX(bar.x1 / REFERENCE_W, W);
    if (WRAP_U && x1 <= x0) continue;   // wrapped across the seam -- not expected for any bar
    const el = document.createElement("div");
    el.className = "wall-black-bar";
    el.style.position = "absolute";
    el.style.left = x0 + "px";
    el.style.top = ((bar.y0 / REFERENCE_H) * H) + "px";
    el.style.width = (x1 - x0) + "px";
    el.style.height = (((bar.y1 - bar.y0) / REFERENCE_H) * H) + "px";
    el.style.background = BG_COLOR;
    surfaceBox.appendChild(el);
  }
}

const STEPS_BAND_TOP_PX = CFG.STEPS_BAND_V0 * H;
const STEPS_BAND_FONT_PX = CFG.STEPS_FONT_PX * (H / REFERENCE_H);
let currentStep = null;

function updateSteps(idx) {
  const hide = idx === null;
  const i = hide ? -1 : (Number.isInteger(idx) && idx >= 0 && idx < WORKSHOP_STEPS.length ? idx : 0);
  if (i === currentStep) return;        // no idle DOM churn (spec acceptance 20's rule)
  currentStep = i;
  if (hide) {
    delete document.body.dataset.wallStep;
    return;
  }
  document.body.dataset.wallStep = String(i);
}

function hintCentrePx() {
  const refH = WALL_CROP ? WALL_CROP.height : REFERENCE_H;
  return CFG.HINT_T_M * PX_PER_METRE * (H / refH);
}
function hintNominalPx() {
  return CFG.HINT_FONT_PX * CFG.HINT_SIZE_FACTOR * (H / REFERENCE_H);
}
function placeHint(el) {
  el.style.top = hintCentrePx() + "px";
}
function buildHint() {
  const el = document.createElement("p");
  el.className = "wall-hint";
  el.style.position = "absolute";
  el.style.left = "0";
  el.style.width = W + "px";
  el.style.margin = "0";
  el.style.textAlign = "center";
  el.style.lineHeight = "1.2";
  el.style.transform = "translateY(-50%)";   // HINT_T_M is the line's centre
  el.style.fontSize = hintNominalPx() + "px";
  placeHint(el);
  el.style.overflow = "hidden";
  el.style.whiteSpace = "nowrap";
  quoteBox.appendChild(el);
  return el;
}
const hintEl = buildHint();
let currentHint = null;

// The measured box of the current hint text (canvas px, centre/half extents) --
// a FIXED obstacle for computeRepelTargets(), so terms give way to the line.
function hintObstacleBox() {
  if (!currentHint) return null;
  const fontPx = parseFloat(hintEl.style.fontSize) || hintNominalPx();
  const w = Math.min(measureHintWidth(currentHint, fontPx), W);
  return { cx: W / 2, cy: hintCentrePx(), halfW: w / 2, halfH: fontPx * 0.6 };
}
// Measured in the hint's OWN computed font (the heading font at weight 800 plus its
// tracking, wall-theme.css .wall-hint), never measureWidth()'s default quote font -- the
// two faces differ in width, so fitting with the quote font could let long hints overflow
// the wall.
function measureHintWidth(text, fontPx) {
  const cs = getComputedStyle(hintEl);
  return measureWidth(text, fontPx, { fontFamily: cs.fontFamily, fontWeight: cs.fontWeight,
                                      letterSpacing: cs.letterSpacing });
}
// Q0b only: the back wall's Wi-Fi QR sits ABOVE the door (t 0.225..1.125 m,
// WIFI_WALLS_M.back) and so straddles t 0.6 m -- while any shown QR plate overlaps
// the line, the line drops just below that plate instead of being covered.
function clearHintOfQr() {
  hintEl.style.marginTop = "0";
  if (!hintEl.textContent) return;
  const hr = hintEl.getBoundingClientRect();
  let push = 0;
  for (const el of document.querySelectorAll(".wall-wifi-box")) {
    if (el.style.display === "none") continue;
    const r = el.getBoundingClientRect();
    if (r.right < hr.left || r.left > hr.right || r.bottom < hr.top || r.top > hr.bottom) continue;
    push = Math.max(push, r.bottom - hr.top + hr.height * 0.2);
  }
  if (push > 0) hintEl.style.marginTop = push + "px";
}
function refitHint() {
  const text = currentHint || "";
  placeHint(hintEl);
  const nominal = hintNominalPx();
  const min = CFG.HINT_MIN_FONT_PX * (H / REFERENCE_H);
  const measured = text ? measureHintWidth(text, nominal) : 0;
  const maxWidth = W * CFG.HINT_MAX_WIDTH_FRAC;
  const fitted = fitHintFontPx(measured, nominal, min, maxWidth);
  hintEl.style.fontSize = fitted + "px";
  // a line that still overflows at the minimum font wraps; it is never clipped
  const wrap = hintNeedsWrap(measured, nominal, fitted, maxWidth);
  hintEl.style.whiteSpace = wrap ? "normal" : "nowrap";
  hintEl.style.overflow = wrap ? "visible" : "hidden";
  hintEl.style.padding = wrap ? `0 ${(W - maxWidth) / 2}px` : "0";
  hintEl.style.boxSizing = "border-box";
  clearHintOfQr();
}
// The webfont arrives async (font-display: swap): re-fit once the heading font at 800 is
// really loaded, so the fit never keeps a fallback-font width.
if (document.fonts && document.fonts.load) {
  document.fonts.load(`800 45px ${cssVar("--heading-font", "sans-serif")}`).then(() => refitHint(), () => {});
}

let liveCueIndex = null, liveCueHint, lastHintSpeaking = false, lastHintFallback = null;
function refreshHint() {
  const cueKey = liveCueHint;   // undefined: the layout does not know this cue, the tables decide
  updateHint(roomModeEl || lastHintSpeaking ? null : cueKey !== undefined ? cueKey : lastHintFallback);
}
const CUE_POLL_MS = 300;
async function pollCue() {
  try {
    const r = await fetch("/wall/cue.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) {
      const c = await r.json();
      const idx = c && Number.isInteger(c.index) && c.index >= 0 ? c.index : null;
      const hint = typeof c.hint === "string" ? c.hint : undefined;
      if (idx !== liveCueIndex || hint !== liveCueHint) { liveCueIndex = idx; liveCueHint = hint; refreshHint(); }
    }
  } catch (e) {
    // keep the last headline, same posture as poll()
  }
  setTimeout(pollCue, CUE_POLL_MS);
}

function updateHint(key) {
  const text = (typeof key === "string" && key !== "feedback" && STRINGS.wallHint[key]) || "";
  hintEl.classList.toggle("wall-hint-feedback", key === "feedback");
  if (text === currentHint) return;     // no idle DOM churn, same rule as updateSteps()
  currentHint = text;
  hintEl.textContent = text;
  refitHint();
}

const SPEAK_QUEUE_U = [0, 0.25, 0.5, 0.75];

function buildSpeakQueue() {
  return SPEAK_QUEUE_U.map((u) => {
    const el = document.createElement("div");
    el.className = "wall-speak-queue";
    el.style.position = "absolute";
    el.style.top = STEPS_BAND_TOP_PX + "px";
    el.style.left = uToX(u, W) + "px";
    el.style.fontSize = STEPS_BAND_FONT_PX + "px";
    quoteBox.appendChild(el);
    return el;
  });
}
const speakQueueEls = buildSpeakQueue();
let speakQueueText = null;
let lastSpeakingTable = null;

function speakQueueLine(speakQueue) {
  const sf = speakQueue && speakQueue.speaking_from;
  if (!sf || typeof sf.name !== "string" || !sf.name) return "";
  return typeof sf.table === "string" ? `${sf.name} (${sf.table})` : sf.name;
}

function updateSpeakQueue(speakQueue) {
  const text = speakQueueLine(speakQueue);
  if (text === speakQueueText) return;   // no idle DOM churn (spec acceptance 20's rule)
  speakQueueText = text;
  for (const el of speakQueueEls) el.textContent = "";
  const sf = speakQueue && speakQueue.speaking_from;
  const table = sf && typeof sf.table === "string" ? sf.table : null;
  if (table && table !== lastSpeakingTable) {
    const gnode = cy.getElementById("g" + table);
    if (!gnode.empty()) {
      try { WALL_THEME.onQuoteLaunch(gnode); } catch (e) { /* theme hook, never fatal */ }
    }
  }
  lastSpeakingTable = table;
}

const MOTTO_TEXT_RESOLVED = mottoText(params);
let mottoEl = null;
if (MOTTO_TEXT_RESOLVED) {
  mottoEl = document.createElement("div");
  mottoEl.className = "wall-motto";
  mottoEl.textContent = MOTTO_TEXT_RESOLVED;
  mottoEl.style.top = (CFG.MOTTO_V * H) + "px";
  quoteBox.appendChild(mottoEl);
}

function updateMotto(empty) {
  if (!mottoEl) return;
  const px = (empty ? CFG.MOTTO_ARRIVAL_FONT_PX : CFG.MOTTO_FONT_PX) * (H / REFERENCE_H);
  mottoEl.style.fontSize = px + "px";
}

function buildPhaseTimerInstance(box) {
  // box.x/box.y/box.*Px are native pixels in THIS wall's own top-aligned frame (same
  // convention as blackBars()'s native y0/y1) -- under the default full ring, that frame
  // IS the REFERENCE_H canvas (front/back sit at its own top, unstretched, the rest padded
  // by a black bar below), so REFERENCE_H is the right divisor there; under a `?wall=`
  // crop, the output canvas height (H) already IS that wall's own native height (no
  // REFERENCE_H padding exists at all, wall.js's own H/W assignment above), so scaling by
  // REFERENCE_H there would wrongly compress it by height/REFERENCE_H -- blackBars()
  // sidesteps this by not drawing under a crop at all; this element has to, so it picks
  // the right divisor explicitly instead.
  const refH = WALL_CROP ? WALL_CROP.height : REFERENCE_H;
  const scale = H / refH;
  const wrap = document.createElement("div");
  wrap.className = "wall-phase-timer";
  wrap.dataset.wall = box.name;
  wrap.dataset.wallTimer = "1";
  wrap.style.position = "absolute";
  wrap.style.display = "flex";
  wrap.style.alignItems = "center";
  wrap.style.left = uToX(box.x / REFERENCE_W, W) + "px";
  wrap.style.top = ((box.y / refH) * H) + "px";
  wrap.style.height = (box.maxHeightPx * scale) + "px";
  const ringPx = box.ringRadiusPx * 2 * scale;
  wrap.style.gap = (ringPx * 0.3) + "px";
  const ring = document.createElement("span");
  ring.className = "wall-phase-timer-ring";
  ring.style.display = "inline-block";
  ring.style.boxSizing = "border-box";
  ring.style.borderRadius = "50%";
  ring.style.width = ringPx + "px";
  ring.style.height = ringPx + "px";
  ring.style.border = "none";
  const ringBorderPx = Math.max(2, ringPx * 0.15);
  wrap.appendChild(ring);
  const digits = document.createElement("span");
  digits.className = "wall-phase-timer-digits";
  digits.style.fontSize = (CFG.PHASE_TIMER_FONT_PX * (H / REFERENCE_H)) + "px";
  digits.style.whiteSpace = "nowrap";
  wrap.appendChild(digits);
  quoteBox.appendChild(wrap);
  return { wrap, digits, ring, ringBorderPx };
}

function buildPhaseTimer() {
  const names = WALL_CROP ? [params.get("wall")] : TIMER_BOXES.map((b) => b.name);
  return TIMER_BOXES.filter((b) => names.includes(b.name)).map(buildPhaseTimerInstance);
}
let phaseTimerInstances = [];
let lastPhaseTimerText = null;

const LEGEND_BAND_BOTTOM_V0 = 0.95;   // the BOTTOM edge of its v-range (unlike the
                                       // *_BAND_V0 constants above, which mark a top
                                       // edge) -- leaves 0.95-0.98 clear above the
                                       // steps band (STEPS_BAND_V0 0.98).
const LEGEND_LEFT_MARGIN_PX = 60;     // at REFERENCE_W; inset from the wall's own left
function legendMarginPx(name) {
  if (name !== "front") return LEGEND_LEFT_MARGIN_PX;
  const w = WALLS.find((x) => x.name === "front");
  return CFG.LEGEND_FRONT_S_M * (w.width / WALL_SIZES_M.front.width);
}

const LEGEND_WALLS = ["front", "back"];

function legendDotSpan(className, px) {
  const dot = document.createElement("span");
  dot.className = className;
  Object.assign(dot.style, { display: "inline-block", borderRadius: "50%",
    width: px + "px", height: px + "px" });
  return dot;
}

function legendIconContent(id, dotPx, fontPx) {
  if (id === "said" || id === "contrast") {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const w = fontPx * (id === "said" ? 2.2 : 2.6);
    const h = dotPx * 1.6;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    svg.classList.add("wall-legend-icon");
    const midY = h / 2;
    if (id === "said") {
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", "0"); line.setAttribute("y1", String(midY));
      line.setAttribute("x2", String(w * 0.65)); line.setAttribute("y2", String(midY));
      line.setAttribute("stroke-width", String(dotPx * 0.3));
      line.setAttribute("stroke", ROLE_COLORS[0]);
      svg.appendChild(line);
      const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      dot.setAttribute("r", String(dotPx / 2));
      dot.setAttribute("cx", String(w * 0.82)); dot.setAttribute("cy", String(midY));
      dot.classList.add("wall-legend-dot-said");
      svg.appendChild(dot);
    } else {
      const r = dotPx * 0.3;
      for (const cx of [r * 1.3, w - r * 1.3]) {
        const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        dot.setAttribute("r", String(r));
        dot.setAttribute("cx", String(cx)); dot.setAttribute("cy", String(midY));
        dot.classList.add("wall-legend-dot-said");
        svg.appendChild(dot);
      }
      const armLen = w * 0.2, armRise = h * 0.35, gapHalf = w * 0.1;
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d",
        `M${w / 2 - gapHalf} ${midY} h${-armLen} m${-armLen} 0 l${armLen * 0.5} ${-armRise} ` +
        `m${-armLen * 0.5} ${armRise} l${armLen * 0.5} ${armRise} ` +
        `M${w / 2 + gapHalf} ${midY} h${armLen} m${armLen} 0 l${-armLen * 0.5} ${-armRise} ` +
        `m${-armLen * 0.5} ${armRise} l${-armLen * 0.5} ${armRise}`);
      path.setAttribute("stroke-width", String(dotPx * 0.22));
      path.setAttribute("fill", "none");
      svg.appendChild(path);
    }
    return svg;
  }
  if (id === "speaker") {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const w = fontPx * 2.2;
    const h = dotPx * 1.6;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    svg.classList.add("wall-legend-icon");
    const midY = h / 2;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", "0"); line.setAttribute("y1", String(midY));
    line.setAttribute("x2", String(w * 0.65)); line.setAttribute("y2", String(midY));
    line.setAttribute("stroke-width", String(Math.max(1, dotPx * 0.12)));
    line.setAttribute("stroke", LABEL_COLOR);
    line.setAttribute("stroke-opacity", "0.7");
    svg.appendChild(line);
    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("r", String(dotPx * 0.35));
    dot.setAttribute("cx", String(w * 0.82)); dot.setAttribute("cy", String(midY));
    dot.classList.add("wall-legend-dot-speaker");
    svg.appendChild(dot);
    return svg;
  }
  if (id === "weight") {
    const wrap = document.createElement("span");
    wrap.style.display = "inline-flex";
    wrap.style.alignItems = "center";
    wrap.style.gap = (dotPx * 0.4) + "px";
    wrap.append(legendDotSpan("wall-legend-dot-said", dotPx * 0.5),
                legendDotSpan("wall-legend-dot-said", dotPx * 1.1));
    return wrap;
  }
  return legendDotSpan(id === "theme" ? "wall-legend-dot-theme" : "wall-legend-dot-feedback", dotPx);
}

function buildLegendRow(id, fontPx, dotPx) {
  const row = document.createElement("div");
  row.className = "wall-legend-row";
  row.dataset.item = id;
  row.style.display = "none";
  row.style.alignItems = "center";
  row.style.gap = (fontPx * 0.5) + "px";
  row.style.opacity = "0";
  const iconWrap = document.createElement("span");
  iconWrap.style.display = "inline-flex";
  iconWrap.style.alignItems = "center";
  iconWrap.style.justifyContent = "center";
  iconWrap.style.width = (fontPx * 2.6) + "px";
  iconWrap.appendChild(legendIconContent(id, dotPx, fontPx));
  const text = document.createElement("span");
  text.className = "wall-legend-text";
  text.style.fontFamily = "var(--label-font)";
  text.style.fontWeight = "400";
  text.style.fontSize = fontPx + "px";
  if (id === "theme" && LEGEND_TEXT.theme.startsWith("Theme")) {
    const word = document.createElement("span");
    word.className = "wall-legend-theme-word";
    word.textContent = "Theme";
    word.style.fontFamily = "var(--heading-font)";
    word.style.fontWeight = "800";
    text.appendChild(word);
    text.appendChild(document.createTextNode(LEGEND_TEXT.theme.slice("Theme".length)));
  } else if (id === "speaker") {
    text.textContent = (STRINGS.wall && STRINGS.wall.legendSpeaker) || LEGEND_TEXT.speaker;
  } else {
    text.textContent = LEGEND_TEXT[id];
  }
  row.append(iconWrap, text);
  return row;
}

function buildLegendInstance(wallDef) {
  const fontPx = CFG.LEGEND_FONT_PX * (H / REFERENCE_H);
  const dotPx = fontPx * 0.5;
  const slice = wallSlice(WALLS, REFERENCE_W, wallDef.name);
  const wrap = document.createElement("div");
  wrap.className = "wall-legend";
  wrap.dataset.wall = wallDef.name;
  wrap.style.position = "absolute";
  wrap.style.display = "none";
  wrap.style.flexDirection = "column";
  wrap.style.gap = (fontPx * 0.35) + "px";
  wrap.style.left = uToX((slice.x0 + legendMarginPx(wallDef.name)) / REFERENCE_W, W) + "px";
  wrap.style.bottom = ((1 - LEGEND_BAND_BOTTOM_V0) * H) + "px";
  const rows = new Map();
  for (const id of LEGEND_ITEM_IDS) {
    const row = buildLegendRow(id, fontPx, dotPx);
    wrap.appendChild(row);
    rows.set(id, row);
  }
  quoteBox.appendChild(wrap);
  return { wrap, rows, slice, name: wallDef.name };
}
function placeLegends() {
  for (const inst of legendInstances) {
    inst.wrap.style.left = uToX((inst.slice.x0 + legendMarginPx(inst.name)) / REFERENCE_W, W) + "px";
  }
}

function buildLegend() {
  const names = WALL_CROP ? LEGEND_WALLS.filter((name) => name === params.get("wall")) : LEGEND_WALLS;
  return WALLS.filter((w) => names.includes(w.name)).map(buildLegendInstance);
}
const legendInstances = buildLegend();
let legendStarted = false;
let legendTransitionOn = false;
let legendThemeSeen = false;
let legendContrastSeen = false;
let legendFeedbackSeen = false;
let legendSpeakerSeen = false;
let legendItemsShown = [];

function animateLegendRowAppear(row) {
  row.style.opacity = "0";
  const anim = row.animate({ opacity: [0, 1] },
    { duration: INSTANT ? 0 : MOTION.termAppear, easing: MOTION.easeOut });
  anim.onfinish = () => { row.style.opacity = "1"; };
  const dot = row.querySelector(
    ".wall-legend-dot-said, .wall-legend-dot-theme, .wall-legend-dot-feedback, .wall-legend-dot-speaker, .wall-legend-icon");
  if (dot) {
    dot.animate({ transform: ["scale(0.4)", "scale(1.3)", "scale(1)"] },
      { duration: INSTANT ? 0 : MOTION.pulse, easing: "ease-in-out" });
  }
}

function updateLegend() {
  const q8q9 = !!(latestRawWall && (isFeedbackActive(latestRawWall) || latestRawWall.goodbye));
  const items = q8q9 ? [] : visibleLegendItems({ started: legendStarted, transition: legendTransitionOn,
    theme: legendThemeSeen, contrast: legendContrastSeen, feedback: legendFeedbackSeen,
    speaker: legendSpeakerSeen });
  if (items.length === legendItemsShown.length && items.every((v, i) => v === legendItemsShown[i])) {
    return;   // no idle DOM churn (spec acceptance 20's rule)
  }
  const previouslyShown = legendItemsShown;
  legendItemsShown = items;
  for (const { wrap, rows } of legendInstances) {
    wrap.style.display = items.length ? "flex" : "none";
    for (const id of LEGEND_ITEM_IDS) {
      const row = rows.get(id);
      const nowVisible = items.includes(id);
      row.style.display = nowVisible ? "flex" : "none";
      if (nowVisible && !previouslyShown.includes(id)) animateLegendRowAppear(row);
    }
  }
}

function paintPhaseTimerRing(inst, frac) {
  const { ring, ringBorderPx } = inst;
  if (frac == null) {
    ring.style.background = "none";
    ring.style.webkitMask = "none";
    ring.style.mask = "none";
    return;
  }
  const deg = (frac * 360).toFixed(2);
  ring.style.background =
    `conic-gradient(var(--timer-arc-color) 0deg ${deg}deg, var(--timer-track-color) ${deg}deg 360deg)`;
  const maskImg = `radial-gradient(farthest-side, transparent calc(100% - ${ringBorderPx}px), var(--timer-ring-mask-color) calc(100% - ${ringBorderPx}px))`;
  ring.style.webkitMask = maskImg;
  ring.style.mask = maskImg;
}

function masterTimerMinutes() {
  return { role_finding: 3, introduce: 6, interview: CFG.PHASE_MAX_S / 60, sort: 17 };
}

function masterTimerText(phaseKey, startedAtMs, nowMs) {
  const minutes = masterTimerMinutes()[phaseKey];
  if (!minutes || !Number.isFinite(startedAtMs)) return "";
  const remaining = minutes * 60000 - Math.max(0, nowMs - startedAtMs);
  return formatCountdown(remaining);
}

function updatePhaseTimer(phaseKey, startedAtMs, roleFindingStartedAtMs, masterTimerPhaseKey) {
  const cueAware = masterTimerPhaseKey !== undefined;
  const key = cueAware ? masterTimerPhaseKey : phaseKey;
  // No cue pointer (older runs, fixtures): main's legacy gate, unchanged -- the timer
  // exists once cue 1's own Go happened, whatever phase_key reads.
  const eligible = cueAware ? !!masterTimerMinutes()[key] : Number.isFinite(roleFindingStartedAtMs);
  if (!eligible) {
    if (phaseTimerInstances.length) {
      for (const inst of phaseTimerInstances) inst.wrap.remove();
      phaseTimerInstances = [];
    }
    if (lastPhaseTimerText !== null) lastPhaseTimerText = null;
    return;
  }
  if (!phaseTimerInstances.length) phaseTimerInstances = buildPhaseTimer();
  const nowMs = Date.now();
  const minutes = masterTimerMinutes()[key];
  const frac = minutes && Number.isFinite(startedAtMs) ? phaseTimerFrac(nowMs - startedAtMs, minutes * 60000) : null;
  for (const inst of phaseTimerInstances) paintPhaseTimerRing(inst, frac);
  const text = masterTimerText(key, startedAtMs, nowMs);
  if (text === lastPhaseTimerText) return;       // no idle DOM churn (spec acceptance 20's rule)
  lastPhaseTimerText = text;
  for (const inst of phaseTimerInstances) inst.digits.textContent = text;
}
// Ticks every second so the countdown actually counts down between state.json polls
// (CFG.POLL_MS is 2000ms, too coarse for mm:ss) -- the same dedicated-setInterval pattern
// the old Q1-only countdown this collapse absorbed already used, never piggy-backed on
// the aggregator poll, never a second ticking mechanism next to it.
setInterval(() => {
  if (lastWall) updatePhaseTimer(lastWall.phase_key, lastWall.phase_started_at_ms, lastWall.role_finding_started_at,
                                 lastWall.master_timer_phase_key);
}, 1000);

function buildWifiQrInstance(box, qr, ssid, password) {
  const refH = WALL_CROP ? WALL_CROP.height : REFERENCE_H;
  const scale = H / refH;
  const sizePx = box.sizePx * scale;

  const wrap = document.createElement("div");
  wrap.className = "wall-wifi-box";
  wrap.dataset.wall = box.name;
  wrap.style.position = "absolute";
  wrap.style.left = uToX(box.x / REFERENCE_W, W) + "px";
  wrap.style.top = ((box.y / refH) * H) + "px";
  wrap.style.transform = "translate(-50%, -50%)";
  wrap.style.display = "none";

  const heading = document.createElement("div");
  heading.className = "wall-wifi-heading";
  heading.textContent = "Wi-Fi";
  heading.style.fontSize = (sizePx * 0.16) + "px";
  wrap.appendChild(heading);

  const canvas = document.createElement("canvas");
  canvas.className = "wall-wifi-qr";
  canvas.width = sizePx;
  canvas.height = sizePx;
  canvas.style.width = sizePx + "px";
  canvas.style.height = sizePx + "px";
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = LABEL_COLOR;   // QR needs light plate/dark modules: theme tokens, no hex literals
  ctx.fillRect(0, 0, sizePx, sizePx);
  const quiet = sizePx * 0.08;
  const inner = sizePx - 2 * quiet;
  const moduleSize = inner / qr.size;
  ctx.fillStyle = BG_COLOR;
  for (let row = 0; row < qr.size; row += 1) {
    for (let col = 0; col < qr.size; col += 1) {
      if (qr.modules[row][col]) {
        ctx.fillRect(quiet + col * moduleSize, quiet + row * moduleSize, moduleSize, moduleSize);
      }
    }
  }
  wrap.appendChild(canvas);

  if (ssid) {
    const ssidEl = document.createElement("div");
    ssidEl.className = "wall-wifi-ssid";
    ssidEl.textContent = ssid;
    ssidEl.style.fontSize = (sizePx * 0.14) + "px";
    wrap.appendChild(ssidEl);
  }
  if (password) {
    const pwEl = document.createElement("div");
    pwEl.className = "wall-wifi-pw";
    pwEl.textContent = "PW " + password;
    pwEl.style.fontSize = (sizePx * 0.14) + "px";
    wrap.appendChild(pwEl);
  }

  quoteBox.appendChild(wrap);
  return wrap;
}

let wifiQrInstances = [];
let wifiQr = null;
let wifiQrKey = null;
let wifiQrShown = false;
function updateWifiQr(wifi, wallHint) {
  const override = params.has("WIFI_QR_TEXT");
  const text = override ? wifiQrText(params) : (wifi && wifi.ssid ? wifiUri(wifi.ssid, wifi.password || "") : "");
  const ssid = params.has("WIFI_SSID") ? wifiSsidText(params) : ((wifi && wifi.ssid) || "");
  const password = params.has("WIFI_PASSWORD") ? wifiPasswordText(params) : ((wifi && wifi.password) || "");
  const key = text ? text + "\u0000" + ssid + "\u0000" + password : null;
  if (key !== wifiQrKey) {
    wifiQrKey = key;
    for (const el of wifiQrInstances) el.remove();
    wifiQrInstances = [];
    wifiQr = text ? encodeQr(text, "L") : null;
    wifiQrShown = false;
    if (wifiQr) {
      const names = WALL_CROP ? [WALL_NAME] : WIFI_QR_BOXES.map((b) => b.name);
      wifiQrInstances = WIFI_QR_BOXES.filter((b) => names.includes(b.name))
        .map((box) => buildWifiQrInstance(box, wifiQr, ssid, password));
    }
  }
  if (!wifiQrInstances.length) return;
  const show = wifiQrVisible(wallHint);
  if (show === wifiQrShown) return;    // no idle DOM churn (spec acceptance 20's rule)
  wifiQrShown = show;
  for (const el of wifiQrInstances) el.style.display = show ? "block" : "none";
  clearHintOfQr();
}

let newsletterQrInstances = null;
let newsletterQrShown = false;
// Session A add-on: CFG.GOODBYE_QR_START_S_M (Room Look "Q9 QR start s (m)") moves
// already-built plates live -- same left/top math as buildWifiQrInstance().
function placeGoodbyeQr() {
  if (!newsletterQrInstances || !newsletterQrInstances.length) return;
  const boxes = goodbyeQrBoxes(CFG.GOODBYE_QR_START_S_M);
  const refH = WALL_CROP ? WALL_CROP.height : REFERENCE_H;
  newsletterQrInstances.forEach((el, i) => {
    const box = boxes[i];
    if (!box) return;
    el.style.left = uToX(box.x / REFERENCE_W, W) + "px";
    el.style.top = ((box.y / refH) * H) + "px";
  });
}
function updateNewsletterQr(show) {
  if (show !== newsletterQrShown) {
    newsletterQrShown = show;
    if (show && !newsletterQrInstances) {
      const onFront = !WALL_CROP || WALL_NAME === "front";
      const qrBoxes = goodbyeQrBoxes(CFG.GOODBYE_QR_START_S_M).slice(0, GOODBYE_QR_ITEMS.length);
      newsletterQrInstances = !onFront ? [] : qrBoxes.map((box, i) => {
        const item = GOODBYE_QR_ITEMS[i];
        const el = buildWifiQrInstance(box, encodeQr(item.url, "L"), "", "");
        el.classList.add("wall-newsletter-box");
        el.dataset.goodbyeQr = item.key;
        el.dataset.goodbyeQrIndex = String(i);
        el.querySelector(".wall-wifi-heading").textContent =
          item.key === "results" ? STRINGS.wallResults.heading : STRINGS.wallNewsletter.heading;
        return el;
      });
    }
    for (const el of newsletterQrInstances || []) {
      el.style.display = show ? "block" : "none";
      if (show && !INSTANT) {
        el.animate({ opacity: [0, 1] }, { duration: MOTION.appear, easing: "ease-out" });
      }
    }
  }
  const vis = show ? "hidden" : "";
  for (const inst of phaseTimerInstances) if (inst.wrap.dataset.wall === "front") inst.wrap.style.visibility = vis;
  for (const { wrap } of legendInstances) wrap.style.visibility = vis;
}

drawBlackBars();
drawSeparators();

const PROJECTION = params.get("mode") === "projection";
const INTERACTIVE = CFG.INTERACTIVE > 0 && !PROJECTION;

const feedbackSpeakerDotPx = () => CFG.FEEDBACK_SPEAKER_DOT_PX * (H / REFERENCE_H);
const feedbackSpeakerLineOpacity = () => clampOpacity(CFG.FEEDBACK_SPEAKER_LINE_OPACITY);
const FEEDBACK_SPEAKER_DROP_PX = 70;

function isFeedbackActive(wall) {
  return !!(wall && wall.feedback_wall && wall.feedback_wall.active);
}

const cy = cytoscape({
  container: box,
  elements: [],
  layout: { name: "preset", fit: false },
  zoom: 1,
  pan: { x: 0, y: 0 },
  minZoom: 0.5,
  maxZoom: 16,
  // Cytoscape's own wheel-zoom already zooms toward the pointer; drag-to-pan
  // is the background drag (autoungrabify below rules out a node drag instead).
  userZoomingEnabled: INTERACTIVE,
  userPanningEnabled: INTERACTIVE,
  boxSelectionEnabled: false,
  autoungrabify: true,
  autounselectify: true,
  style: [
    {
      selector: "node.group",
      style: { width: CFG.GROUP_DIAMETER_PX, height: CFG.GROUP_DIAMETER_PX,
              "font-size": CFG.GROUP_FONT_PX * (H / REFERENCE_H), opacity: 0 },
    },
    {
      selector: "node.theme-anchor",
      style: { "font-size": CFG.THEME_LABEL_FONT_PX * CFG.THEME_FONT_FACTOR * (H / REFERENCE_H) },
    },
    { selector: "node.group-point-replaced", style: { opacity: 0 } },
    { selector: "node.group-point-empty", style: { opacity: 0 } },
    { selector: "node.person-point-replaced", style: { opacity: 0 } },
    { selector: "node.term", style: { width: 10, height: 10 } },
    {
      selector: "node.person",
      style: {
        width: personDiscPx(1),
        height: personDiscPx(1),
        "background-color": (n) => symbolColors(n.data("loggedIn") !== false,
                                                personRoleColor({ person: n.data("person") })).fill,
        "border-color": (n) => personRoleColor({ person: n.data("person") }),
        "border-width": personRimPx(1),
        label: "data(label)",
        color: RING_COLOR,
        "font-family": cssVar("--label-font", "sans-serif"),
        "font-size": CFG.GROUP_FONT_PX * 0.6 * (H / REFERENCE_H),
        "text-valign": "top",
        "text-margin-y": -6,
        "text-outline-width": 2,
        "text-outline-color": LABEL_OUTLINE_COLOR,
        "background-fit": "none", "background-clip": "none",
        "background-width": `${SYMBOL_BOX_RATIO * 100}%`, "background-height": `${SYMBOL_BOX_RATIO * 100}%`,
      },
    },
    // A person who dropped out of rollen.json within the last PERSON_LOGOUT_GRACE_S
    // (workshop/wall.py) keeps showing, faded -- updatePersons() below toggles this
    // class from state.json's own `fading` flag, every pass.
    { selector: "node.person-fading", style: { opacity: 0.35 } },
    {
      selector: "node.person-speaking",
      style: { width: personDiscPx(18 / 14), height: personDiscPx(18 / 14) },
    },
    { selector: "node.seat", style: { width: CFG.SEAT_DIAMETER_PX, height: CFG.SEAT_DIAMETER_PX,
                                      "background-color": PERSON_COLOR, "border-width": 0,
                                      label: "" } },
    { selector: "node.seat.seat-symbol", style: {
        width: personDiscPx(1), height: personDiscPx(1),
        "background-color": (n) => symbolColors(false, ROLE_COLORS[n.data("seatIdx")] || PERSON_COLOR).fill,
        "border-color": (n) => ROLE_COLORS[n.data("seatIdx")] || PERSON_COLOR,
        "border-width": personRimPx(1),
        "background-fit": "none", "background-clip": "none",
        "background-width": `${SYMBOL_BOX_RATIO * 100}%`, "background-height": `${SYMBOL_BOX_RATIO * 100}%`,
      } },
    ...WALL_THEME.nodeStyle,
    ...WALL_THEME.edgeStyle,
    {
      selector: "edge.edge-person",
      style: {
        "line-color": (e) => {
          const seat = seatFromPersonId(e.source().data("person"));
          return seat != null ? ROLE_COLORS[seat - 1] : RING_COLOR;
        },
        opacity: clampOpacity(EDGE_PERSON_OPACITY * CFG.EDGE_PERSON_OPACITY_FACTOR),
        width: EDGE_PERSON_WIDTH_PX * CFG.EDGE_PERSON_WIDTH_FACTOR,
      },
    },
    {
      selector: "edge.edge-theme-member",
      style: {
        width: EDGE_THEME_MEMBER_WIDTH_PX * CFG.EDGE_THEME_WIDTH_FACTOR,
        opacity: clampOpacity(EDGE_THEME_MEMBER_OPACITY_DEFAULT * CFG.EDGE_THEME_OPACITY_FACTOR),
      },
    },
    {
      selector: "node.feedback-speaker",
      style: {
        "background-color": LABEL_COLOR,
        "border-width": 0,
        label: "",
        width: feedbackSpeakerDotPx(),
        height: feedbackSpeakerDotPx(),
      },
    },
    {
      selector: "edge.edge-feedback-speaker",
      style: {
        "line-color": LABEL_COLOR,
        width: CFG.FEEDBACK_SPEAKER_LINE_WIDTH_PX,
        opacity: feedbackSpeakerLineOpacity(),
        "curve-style": "straight",
        "target-arrow-shape": "none",
      },
    },
  ],
});

// Horizontal pan wraps endlessly around the ring (MUST 3): the model repeats
// with period W (the seam, spec §7.2), so once the user has panned a full
// period away, snapping `pan.x` back by one period shows the identical
// picture -- the margin ghosts already cover the join, so the snap is not
// visible. Vertical pan and zoom are never touched here.
function wrapPan() {
  const z = cy.zoom();
  const period = W * z;
  const p = cy.pan();
  if (p.x > period / 2) cy.pan({ x: p.x - period, y: p.y });
  else if (p.x < -period / 2) cy.pan({ x: p.x + period, y: p.y });
}

// Double-click/double-tap or the `0`/`r`/`Home` key returns to the configured
// full-ring view -- the exact initial preset, not merely "a" reset.
function resetView() {
  cy.zoom(1);
  cy.pan({ x: 0, y: 0 });
}

const AUTO_RESET_S = (() => {
  const v = Number(params.get("auto_reset_s"));
  return Number.isFinite(v) && v >= 0 ? v : 20;
})();
let idleTimer = null;
let suppressRearm = false;

function armIdleTimer() {
  if (idleTimer) clearTimeout(idleTimer);
  if (AUTO_RESET_S <= 0) return;
  idleTimer = setTimeout(() => {
    suppressRearm = true;
    resetView();
    suppressRearm = false;
  }, AUTO_RESET_S * 1000);
}

function noteActivity() {
  if (suppressRearm) return;
  armIdleTimer();
}

if (INTERACTIVE) {
  cy.on("pan", () => { wrapPan(); noteActivity(); });
  cy.on("zoom", noteActivity);
  cy.on("tap", noteActivity);
  cy.on("dbltap", (e) => {
    noteActivity();
    if (e.target === cy) resetView();   // background only -- a node double-click must not reset
  });
  document.addEventListener("keydown", (e) => {
    noteActivity();
    if (e.key === "0" || e.key === "r" || e.key === "R" || e.key === "Home") resetView();
  });
  armIdleTimer();
}

let seq = null;
let lastWall = null;
let lastLoginRows = [];
const retractingLoginLines = new Map();
const lastWallFraction = new Map();
const seenTermIds = new Set();
const termsWithoutPerson = new Set();
let glideBusy = false;
let pendingWall = null;
const themeState = new Map();      // scope key -> {version, pairs: Map(pairKey -> {a, b})}
let lastThemeGlideMs = null;       // wallDebug: the duration of the latest theme glide
// Node ids whose glide this pass is the FIRST reveal of a scope's themes, with the duration
// they take (a table: CFG.CLUSTER_TRANSITION_MS; Q8: CFG.GLIDE_MS). Rebuilt by ensureThemeScope().
let revealNodeIds = new Map();     // node id -> glide ms
// Ids whose long reveal glide is still running: a newer poll must not start a second
// animation on the same node (two position animations would fight).
const longGlideIds = new Set();
let feedbackStarted = false;
let feedbackDissolved = false;
let latestRawWall = null;          // the newest state.json, re-applied when the dissolve ends

function seamGhostId(id) {
  return id + "__ghost";
}

// The ghost mirrors the real node's CURRENT rendered position at x +/- W
// (spec §7.2), one copy within SEAM_MARGIN_PX of either edge. Ghosts jump
// instead of gliding -- a glide step is at most a couple of pixels (R10), so
// the ghost is never visibly behind, and only the real node's motion is a
// promise to the room (spec §6.7).
function syncGhost(id) {
  const node = cy.getElementById(id);
  if (node.empty()) return;
  const pos = node.position();
  const gid = seamGhostId(id);
  // A per-wall crop (?wall=) has no wrap seam -- nodes OUTSIDE the
  // crop read as "near the edge" and their ghost (x +/- crop width) landed INSIDE it,
  // so other walls' tables showed up doubled/at wrong places. No ghosts when not wrapping.
  if (!WRAP_U) { cy.getElementById(gid).remove(); return; }
  const nearLeft = pos.x < CFG.SEAM_MARGIN_PX;
  const nearRight = pos.x > W - CFG.SEAM_MARGIN_PX;
  if (nearLeft || nearRight) {
    const gpos = { x: nearLeft ? pos.x + W : pos.x - W, y: pos.y };
    const ghost = cy.getElementById(gid);
    const classes = node.classes().filter((c) => c !== "term-new").concat("seam-ghost").join(" ");
    if (ghost.empty()) {
      cy.add({ group: "nodes", data: { ...node.data(), id: gid }, classes, position: gpos });
      cy.getElementById(gid).style("font-size", node.style("font-size"));
    } else {
      ghost.position(gpos);
      ghost.classes(classes);
      ghost.style("font-size", node.style("font-size"));
    }
  } else {
    cy.getElementById(gid).remove();
  }
}

function isShown(t) {
  return !!(t && t.pos && (t.slot != null || t.lane != null)) && onThisWall(t);
}

export function termWallName(t, groups) {
  if (!t || !t.pos) return null;
  let u = t.pos.u;
  if (t.slot && t.slot.table != null) {
    const g = (groups || []).find((x) => x && x.pos && Number(x.table) === Number(t.slot.table));
    if (g) u = g.pos.u;
  }
  if (!Number.isFinite(u)) return null;
  const seg = wallSegmentFor(WALLS, REFERENCE_W, u * REFERENCE_W);
  return seg ? seg.name : null;
}
function onThisWall(t) {
  if (!WALL_CROP) return true;
  return physicalWallOf(termWallName(t, latestRawWall ? latestRawWall.groups : null)) === WALL_NAME;
}

export function physicalWallOf(segName) {
  return segName === "strip" ? "front" : segName;
}
export function wallNameOfU(u) {
  if (!Number.isFinite(u)) return null;
  const seg = wallSegmentFor(WALLS, REFERENCE_W, u * REFERENCE_W);
  return seg ? physicalWallOf(seg.name) : null;
}
function ownsU(u) {
  if (!WALL_CROP) return true;
  return wallNameOfU(u) === WALL_NAME;
}

function personDiscPx(factor) {
  return 2 * CFG.PERSON_DISC_RADIUS_M * CFG.PERSON_SYMBOL_FACTOR * PX_PER_METRE * factor * (H / REFERENCE_H);
}
function personRimPx(factor) {
  return Math.max(2, SYMBOL_RIM_RATIO * personDiscPx(factor));
}

function personNodeId(table, person) {
  return "p" + table + "_" + person;
}

function personLabel(p) {
  return "";
}

const ICON_SVG_BLACK = ["#", "000"].join("");
export function withIntrinsicSize(svgText) {
  return svgText.replace(/<svg\b([^>]*)>/, (m, attrs) => {
    const a = attrs.replace(/\s(width|height)="[^"]*"/g, "");
    return `<svg width="24" height="24"${a}>`;
  });
}

function recolorPersonIconSvg(svgText, color) {
  return withIntrinsicSize(svgText).replace(new RegExp(`stroke="${ICON_SVG_BLACK}"`, "g"), `stroke="${color}"`)
                .replace(new RegExp(`fill="${ICON_SVG_BLACK}"`, "g"), `fill="${color}"`);
}

const personIconTexts = {};

function personRoleColor(p) {
  const seat = seatFromPersonId(p && p.person);
  return seat != null ? ROLE_COLORS[seat - 1] : RING_COLOR;
}

function applyPersonIcon(node, p, color) {
  if (!p.icon) {
    node.removeStyle("background-image");
    return;
  }
  const text = personIconTexts[p.icon];
  if (text != null) {
    node.style("background-image", symbolDataUrl(text, p.icon, color));
    return;
  }
  fetch(`/wall/static/icon-${p.icon}.svg`)
    .then((r) => r.text())
    .then((txt) => {
      personIconTexts[p.icon] = txt;
      if (!node.removed()) node.style("background-image", symbolDataUrl(txt, p.icon, color));
    });
}

function personLoggedIn(table, p) {
  if (p && p.fading) return false;
  const seat = seatFromPersonId(p && p.person);
  const payload = micSeatsByTable ? micSeatsByTable[String(table).padStart(2, "0")] : null;
  if (seat == null || payload == null || !Array.isArray(payload.connected)) return true;
  return payload.connected.includes(seat);
}

function applyPersonSymbol(node, table, p) {
  const loggedIn = personLoggedIn(table, p);
  if (node.data("loggedIn") !== loggedIn) node.data("loggedIn", loggedIn);
  applyPersonIcon(node, p, symbolColors(loggedIn, personRoleColor(p)).fg);
}

function seatSymbolLook(node, i) {
  const icon = "object-" + i;
  node.addClass("seat-symbol");
  if (node.data("seatIdx") !== i) node.data("seatIdx", i);
  applyPersonIcon(node, { icon }, symbolColors(false, ROLE_COLORS[i] || PERSON_COLOR).fg);
}

function seatIndexOf(personId, seatCount) {
  const m = typeof personId === "string" ? /^P(\d+)$/.exec(personId) : null;
  if (!m) return -1;
  const idx = parseInt(m[1], 10) - 1;
  return idx >= 0 && idx < seatCount ? idx : -1;
}


function themeAnchorPx(theme, dx) {
  const p = toPixels(theme.pos, W, H);
  return dx ? { x: p.x + dx, y: p.y } : p;
}

// Fades an element out with dissolve()'s default token, then removes it.
function dissolveAndRemove(ele, durationMs) {
  const spec = dissolve(durationMs);
  if (INSTANT || ele.removed()) { if (!ele.removed()) ele.remove(); return; }
  ele.animate({ style: { opacity: 0 } }, { duration: spec.durationMs, easing: spec.easing, queue: false,
    complete: () => { if (!ele.removed()) ele.remove(); } });
}

function themeScopesOf(wall, groupDx) {
  if (isFeedbackActive(wall)) {
    const fw = wall.feedback_wall;
    return [{ key: "feedback", themes: fw.themes || [], contrasts: fw.contrasts || [], version: fw.version || 0,
              termNode: (wid) => "ff_" + wid, dx: 0, firstGlideMs: CFG.GLIDE_MS, prologue: false }];
  }
  return (wall.groups || []).filter((g) => g && g.pos).map((g) => ({
    key: "g" + g.table, themes: g.themes || [], contrasts: g.theme_contrasts || [], version: g.themes_version || 0,
    termNode: (wid) => "t" + wid, dx: groupDx.get(g.table) || 0, firstGlideMs: CFG.CLUSTER_TRANSITION_MS,
    prologue: g.step === "prologue", u: g.pos.u }));
}

function pairKeyOf(c) { return c.a < c.b ? c.a + "|" + c.b : c.b + "|" + c.a; }

function ensureThemeScope(scope) {
  const prev = themeState.get(scope.key);
  const state = prev || { version: scope.version, pairs: new Map() };
  themeState.set(scope.key, state);
  // the anchors and member edges of this scope as they exist right now
  const anchorId = (th) => "th_" + th.id;
  const mine = (ele) => ele.data("scope") === scope.key;
  const themeOwned = (th) => ownsU(Number.isFinite(scope.u) ? scope.u : th.pos.u);
  const wantAnchors = new Set(scope.themes.filter((th) => th && th.pos && themeOwned(th)).map(anchorId));
  cy.nodes(".theme-anchor").filter(mine).forEach((n) => {
    if (!wantAnchors.has(n.id()) && !n.hasClass("seam-ghost")) dissolveAndRemove(n, MOTION.appear);
  });
  for (const th of scope.themes) {
    if (!th || !th.pos || !themeOwned(th)) continue;
    const id = anchorId(th);
    const node = cy.getElementById(id);
    if (node.empty()) {
      const fresh = cy.add({ group: "nodes", data: { id, label: th.name, scope: scope.key },
                             classes: "theme-anchor", position: themeAnchorPx(th, scope.dx) })[0];
      const spec = appear(CFG.FADE_IN_MS);
      fresh.style("opacity", 0);
      fresh.animate({ style: { opacity: 1 } }, { duration: INSTANT ? 0 : spec.durationMs, easing: spec.easing, queue: false });
    } else if (node.data("label") !== th.name) {
      node.data("label", th.name);
    }
  }
  // commonality: an edge from each anchor to each of its shown member terms
  const wantEdges = new Set();
  for (const th of scope.themes) {
    if (!th) continue;
    for (const wid of th.term_ids || []) {
      const term = scope.termNode(wid);
      if (cy.getElementById(term).empty() || cy.getElementById(anchorId(th)).empty()) continue;
      const eid = "etm_" + th.id + "_" + wid;
      wantEdges.add(eid);
      if (!cy.getElementById(eid).empty()) continue;
      const edge = cy.add({ group: "edges", data: { id: eid, source: anchorId(th), target: term, scope: scope.key },
                            classes: "edge-theme-member" })[0];
      legendThemeSeen = true;
      const rest = Number(edge.style("opacity"));
      const spec = appear(CFG.FADE_IN_MS);
      edge.style("opacity", 0);
      edge.animate({ style: { opacity: rest } }, { duration: INSTANT ? 0 : spec.durationMs, easing: spec.easing,
        queue: false, complete: () => edge.removeStyle("opacity") });
    }
  }
  cy.edges(".edge-theme-member").filter(mine).forEach((e) => {
    if (!wantEdges.has(e.id())) dissolveAndRemove(e, MOTION.appear);
  });
  // a version change: the first reveal glides long, later ones at GLIDE_MS
  const changed = !!prev && scope.version !== state.version;
  const desired = new Map(scope.contrasts.map((c) => [pairKeyOf(c), c]));
  if (changed) {
    const first = state.version < 1 && scope.version >= 1;
    const glideMs = first ? scope.firstGlideMs : CFG.GLIDE_MS;
    lastThemeGlideMs = glideMs;
    if (first) {
      for (const th of scope.themes) {
        for (const wid of th.term_ids || []) revealNodeIds.set(scope.termNode(wid), glideMs);
        revealNodeIds.set(anchorId(th), glideMs);
      }
    }
    // the transient contrast line: new pairs, and pairs of the previous version that are gone
    const lines = [];
    for (const [k, c] of desired) if (!state.pairs.has(k)) lines.push(c);
    for (const [k, c] of state.pairs) if (!desired.has(k)) lines.push(c);
    for (const c of lines) {
      const a = cy.getElementById(scope.termNode(c.a));
      const b = cy.getElementById(scope.termNode(c.b));
      if (a.empty() || b.empty() || INSTANT) continue;   // INSTANT: it would be removed in the same frame
      const eid = "etc_" + scope.key + "_" + pairKeyOf(c);
      if (!cy.getElementById(eid).empty()) continue;
      const line = cy.add({ group: "edges", data: { id: eid, source: a.id(), target: b.id(), scope: scope.key },
                            classes: "edge-theme-contrast" })[0];
      legendContrastSeen = true;
      setTimeout(() => { if (!line.removed()) dissolveAndRemove(line); }, glideMs);
    }
  }
  state.version = scope.version;
  state.pairs = desired;
}

function upsertTermNode(id, t, cls, pos) {
  let node;
    if (cy.getElementById(id).empty()) {
      seenTermIds.add(t.id);
      const fontPx = termFontPx(t.weight);
      node = cy.add({ group: "nodes", data: { id, label: t.label, weight: t.weight,
                                                   tables: Object.keys(t.tables || {}).length,
                                                   _fontPx: fontPx },
                          classes: cls + " term-new", position: pos })[0];
      node.style("font-size", fontPx);
      node.style("opacity", 0);
      node.animate({ style: { opacity: 1 } }, { duration: INSTANT ? 0 : MOTION.termAppear, queue: false,
        complete: () => node.removeClass("term-new") });
    } else {
      node = cy.getElementById(id);
      node.removeClass("term-new");
      const fontPx = termFontPx(t.weight);
      const prevFontPx = node.data("_fontPx");
      if (prevFontPx != null && Math.abs(prevFontPx - fontPx) >= 0.5 && !INSTANT) {
        const growSpec = barGrow(MOTION.termAppear, "ease-in-out");
        node.animate({ style: { "font-size": fontPx } },
          { duration: growSpec.durationMs, easing: growSpec.easing, queue: false });
      } else {
        node.style("font-size", fontPx);
      }
      node.data("_fontPx", fontPx);
      // the live weight too: tickRoomLookGraphFactors() re-derives font-size from it
      // every frame, so a stale creation-time weight would undo the growth.
      node.data("weight", t.weight);
      if (t.label !== node.data("label") && !INSTANT) {
        const half = MOTION.termAppear / 2;
        node.animate({ style: { opacity: 0 } }, {
          duration: dissolve(half).durationMs, easing: dissolve(half).easing, queue: false,
          complete: () => {
            node.data("label", t.label);
            node.animate({ style: { opacity: 1 } },
              { duration: appear(half).durationMs, easing: appear(half).easing, queue: false });
          },
        });
      } else {
        node.data("label", t.label);
      }
    }
  return node;
}

export function staleTermIds(nodeIds, wantIds) {
  const want = new Set(wantIds);
  return nodeIds.filter((id) => !want.has(id));
}

function pruneStaleNodes(wall) {
  const feedback = isFeedbackActive(wall);
  if (feedback && !feedbackDissolved) return;   // startFeedbackDissolve() owns that removal
  const want = [];
  if (feedback) {
    for (const t of (wall.feedback_wall && wall.feedback_wall.terms) || []) {
      if (t && typeof t.id === "string" && t.pos && ownsU(t.pos.u)) want.push("ff_" + t.id);
    }
  } else {
    for (const t of wall.terms || []) if (isShown(t)) want.push("t" + t.id);
  }
  const real = cy.nodes(".term").not(".seam-ghost").map((n) => n.id());
  for (const id of staleTermIds(real, want)) {
    cy.getElementById(id).remove();
    longGlideIds.delete(id);
  }
  cy.nodes(".seam-ghost").forEach((g) => {
    const baseId = g.id().slice(0, -"__ghost".length);
    if (cy.getElementById(baseId).empty()) g.remove();
  });
}

function ensureElements(wall) {
  pruneStaleNodes(wall);
  if (isFeedbackActive(wall)) {
    if (feedbackDissolved) ensureFeedbackLayer(wall);
    return;
  }
  for (const g of wall.groups || []) {
    if (!g || !g.pos || !cy.getElementById("g" + g.table).empty()) continue;
    const anchor = toPixels(g.pos, W, H);
    // Create at the plain anchor first (groupRenderPos needs the node's own
    // measured box, which does not exist before cy.add()), then correct in
    // the same tick if it would straddle the seam -- still "at its final
    // position" by the time the browser paints a frame, nothing to glide from.
    const node = cy.add({ group: "nodes", data: { id: "g" + g.table, table: g.table, label: groupLabel(g.table) },
                         classes: "group", position: anchor })[0];
    const pos = groupRenderPos(g);
    if (pos.x !== anchor.x) node.position(pos);
  }
  for (const g of wall.groups || []) {
    if (!g || !g.pos || !ownsU(g.pos.u)) continue;
    for (const p of g.persons || []) {
      if (!p || !p.pos || !p.person) continue;
      const id = personNodeId(g.table, p.person);
      const node = cy.getElementById(id);
      if (node.empty()) {
        const newNode = cy.add({ group: "nodes", data: { id, table: g.table, person: p.person, label: personLabel(p) },
                classes: "person", position: toPixels(p.pos, W, H) })[0];
        applyPersonSymbol(newNode, g.table, p);
      } else {
        node.data("label", personLabel(p));
        applyPersonSymbol(node, g.table, p);
      }
    }
  }
  for (const g of wall.groups || []) {
    if (!g || !Array.isArray(g.seats)) continue;
    const occupied = new Set();
    for (const p of g.persons || []) {
      const idx = seatIndexOf(p && p.person, g.seats.length);
      if (idx >= 0) occupied.add(idx);
    }
    for (let i = 0; i < g.seats.length; i++) {
      const id = "s" + g.table + "_" + i;
      const node = cy.getElementById(id);
      if (occupied.has(i)) {
        if (!node.empty()) node.remove();
        continue;
      }
      const pos = toPixels(g.seats[i], W, H);
      if (node.empty()) {
        seatSymbolLook(cy.add({ group: "nodes", data: { id, table: g.table, seatIdx: i }, classes: "seat",
                                position: pos })[0], i);
      } else {
        node.position(pos);
        seatSymbolLook(node, i);
      }
    }
  }
  const groupDx = groupDxMap(wall);
  for (const t of wall.terms || []) {
    if (!isShown(t)) continue;
    const id = "t" + t.id;
    const own = t.lane == null;
    {
      const node = upsertTermNode(id, t, "term " + (own ? "term-own" : "term-shared"),
                                  cy.getElementById(id).empty() ? termRenderPos(t, groupDx, wall) : null);
      node.removeClass(own ? "term-shared" : "term-own").addClass(own ? "term-own" : "term-shared");
    }
    {
      const edgeCls = own ? "edge-own" : "edge-shared";
      const authors = own ? termAuthors(t) : [];
      if (own && authors.length === 0) termsWithoutPerson.add(t.id);
      else termsWithoutPerson.delete(t.id);
      for (const nn of Object.keys(t.tables || {})) {
        const eid = "e" + nn + "_" + t.id;
        const present = authors.map((p) => personNodeId(nn, p))
          .filter((pid) => !cy.getElementById(pid).empty());
        const wanted = new Map();   // edge id -> [source, class]
        if (present.length === 0) {
          wanted.set(eid, ["g" + nn, edgeCls]);
        } else {
          present.forEach((pid, i) => {
            wanted.set(i === 0 ? eid : eid + "_" + cy.getElementById(pid).data("person"), [pid, "edge-person"]);
          });
        }
        cy.edges().filter((e) => (e.id() === eid || e.id().startsWith(eid + "_")) && !wanted.has(e.id()))
          .remove();
        for (const [edgeId, [source, cls]] of wanted) {
          if (cy.getElementById(source).empty()) continue;
          const edge = cy.getElementById(edgeId);
          if (edge.empty()) {
            cy.add({ group: "edges", data: { id: edgeId, source, target: id }, classes: cls });
          } else if (edge.source().id() !== source) {
            // The author became known (or lost) on a later pass -- cytoscape edges
            // cannot be re-pointed in place, so drop and recreate under the same id.
            edge.remove();
            cy.add({ group: "edges", data: { id: edgeId, source, target: id }, classes: cls });
          } else {
            edge.classes(cls);
          }
        }
      }
    }
  }
  for (const scope of themeScopesOf(wall, groupDx)) ensureThemeScope(scope);
}

function ensureFeedbackLayer(wall) {
  const fw = wall.feedback_wall;
  for (const t of fw.terms || []) {
    if (!t || typeof t.id !== "string" || !t.pos || !ownsU(t.pos.u)) continue;
    const id = "ff_" + t.id;
    upsertTermNode(id, { id: t.id, label: t.label, weight: t.weight || 1 }, "term term-feedback",
                   cy.getElementById(id).empty() ? toPixels(t.pos, W, H) : null);
    legendFeedbackSeen = true;
  }
  ensureFeedbackLinks(fw);
  for (const scope of themeScopesOf(wall, new Map())) ensureThemeScope(scope);
}

function ensureFeedbackLinks(fw) {
  const want = new Set();
  for (const ln of fw.links || []) {
    const a = "ff_" + ln.a, b = "ff_" + ln.b;
    if (cy.getElementById(a).empty() || cy.getElementById(b).empty()) continue;
    const id = "efl_" + ln.a + "_" + ln.b;
    want.add(id);
    if (!cy.getElementById(id).empty()) continue;
    const edge = cy.add({ group: "edges", data: { id, source: a, target: b }, classes: "edge-feedback-link" })[0];
    edge.style("opacity", 0);
    edge.animate({ style: { opacity: 0.45 } }, { duration: INSTANT ? 0 : MOTION.appear, queue: false });
  }
  cy.edges(".edge-feedback-link").forEach((e) => { if (!want.has(e.id())) dissolveAndRemove(e, MOTION.appear); });
  cy.nodes(".feedback-speaker").remove();          // a page loaded with an older state.json
  cy.edges(".edge-feedback-speaker").remove();
}

function startFeedbackDissolve() {
  feedbackStarted = true;
  feedbackDissolved = false;
  const spec = dissolve(MOTION.room);
  const ms = INSTANT ? 0 : spec.durationMs;
  hideGridPastTimeTravel();
  const els = cy.nodes(".group, .person, .term, .theme-anchor, .seat").union(cy.edges());
  cy.nodes(".person").forEach((n) => removeLoginLine(n.id()));
  for (const s of posterState.values()) s.frozen = true;
  for (const q of quoteState.values()) {
    q.dissolving = true;
    for (const el of [q.el, q.ghostEl, q.trailEl]) {
      if (!el) continue;
      const anim = el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ms, easing: spec.easing, fill: "forwards" });
      anim.onfinish = () => el.remove();
    }
  }
  const quotesEnd = () => { for (const [table, q] of Array.from(quoteState)) if (q.dissolving) quoteState.delete(table); };
  const finishDissolve = () => {
    if (!els.empty()) cy.remove(els);
    quotesEnd();
    themeState.clear();
    if (!feedbackStarted) { if (latestRawWall) apply(latestRawWall); return; }   // the round ended while it was fading: redraw the work view now, not at the next seq
    feedbackDissolved = true;
    if (latestRawWall) apply(latestRawWall);
  };
  if (ms === 0 || els.empty()) { finishDissolve(); return; }
  let left = els.length;
  els.forEach((ele) => {
    ele.animate({ style: { opacity: 0 } }, { duration: ms, easing: spec.easing, queue: false,
      complete: () => { left -= 1; if (left === 0) finishDissolve(); } });
  });
}

// The round ended (feedback_wall gone): drop the feedback layer; the next pass redraws
// the work view from state.json like at any other time.
function endFeedback() {
  feedbackStarted = false;
  feedbackDissolved = false;
  for (const s of posterState.values()) s.frozen = false;
  cy.nodes(".theme-anchor, .term-feedback").union(cy.edges()).remove();
  themeState.delete("feedback");
}

function nodeAnchorBox(node, anchorPx) {
  const bb = node.boundingBox({ includeLabels: true });
  const pos = node.position();
  const halfW = (bb.x2 - bb.x1) / 2;
  const halfH = (bb.y2 - bb.y1) / 2;
  const cx = anchorPx.x + ((bb.x1 + bb.x2) / 2 - pos.x);
  const cy = anchorPx.y + ((bb.y1 + bb.y2) / 2 - pos.y);
  return { cx, cy, halfW, halfH };
}

function groupAnchorBox(node, anchorPx) {
  const pos = node.position();
  const dotHalf = (CFG.GROUP_DIAMETER_PX * (H / REFERENCE_H)) / 2;
  const lbb = node.boundingBox({ includeLabels: true, includeNodes: false });
  const hasLabel = lbb.w > 0 && lbb.h > 0;
  const x1 = Math.min(-dotHalf, hasLabel ? lbb.x1 - pos.x : -dotHalf);
  const x2 = Math.max(dotHalf, hasLabel ? lbb.x2 - pos.x : dotHalf);
  const y1 = Math.min(-dotHalf, hasLabel ? lbb.y1 - pos.y : -dotHalf);
  const y2 = Math.max(dotHalf, hasLabel ? lbb.y2 - pos.y : dotHalf);
  return { cx: anchorPx.x + (x1 + x2) / 2, cy: anchorPx.y + (y1 + y2) / 2,
          halfW: (x2 - x1) / 2, halfH: (y2 - y1) / 2 };
}

function groupRenderPos(g) {
  const anchor = toPixels(g.pos, W, H);
  const node = cy.getElementById("g" + g.table);
  if (node.empty()) return anchor;
  const box = groupAnchorBox(node, anchor);
  if (box.cx + box.halfW < 0 || box.cx - box.halfW > W) return anchor;
  const cx = clampFromSeparators(box.cx, box.halfW, W, INTERIOR_SEPARATORS_PX);
  return cx === box.cx ? anchor : { x: anchor.x + (cx - box.cx), y: anchor.y };
}

// table -> pixel dx applied to that group's own dot+label this pass; only
// present for a table that actually needed clamping (the common case is an
// empty map, zero overhead).
function groupDxMap(wall) {
  const dx = new Map();
  for (const g of wall.groups || []) {
    if (!g || !g.pos) continue;
    const anchor = toPixels(g.pos, W, H);
    const pos = groupRenderPos(g);
    if (pos.x !== anchor.x) dx.set(g.table, pos.x - anchor.x);
  }
  return dx;
}

function termRenderPos(t, groupDx, wall) {
  const p = toPixels(t.pos, W, H);
  const d = t.slot ? groupDx.get(t.slot.table) : null;
  const slotPx = d ? { x: p.x + d, y: p.y } : p;
  const near = wall ? authorAnchorPx(wall, t, slotPx, groupDx) : null;
  return near || slotPx;
}

function termAuthors(t) {
  if (!t || t.lane != null) return [];
  if (Array.isArray(t.persons)) return t.persons.filter((p) => typeof p === "string");
  return typeof t.person === "string" ? [t.person] : [];
}

const TERM_AUTHOR_FAN_X = 0.5;
const TERM_AUTHOR_FAN_V = 0.7;
function authorAnchorPx(wall, t, slotPx, groupDx) {
  const authors = termAuthors(t);
  if (!authors.length || !t.slot) return null;
  const g = (wall.groups || []).find((x) => x && x.table === t.slot.table);
  if (!g || !g.pos) return null;
  const gp = toPixels(g.pos, W, H);
  const pts = [];
  for (const a of authors) {
    const p = (g.persons || []).find((x) => x && x.person === a && x.pos);
    if (p) pts.push(toPixels(p.pos, W, H));
  }
  if (!pts.length) return null;
  const unwrapNear = (x, ref) => {
    const delta = x - ref;
    if (delta > W / 2) return x - W;
    if (delta < -W / 2) return x + W;
    return x;
  };
  const cxRaw = pts.reduce((s, q) => s + unwrapNear(q.x, gp.x), 0) / pts.length;
  const c = { x: ((cxRaw % W) + W) % W, y: pts.reduce((s, q) => s + q.y, 0) / pts.length };
  if (pts.length >= 2) return c;
  const d = groupDx.get(g.table) || 0;
  return { x: c.x + TERM_AUTHOR_FAN_X * (slotPx.x - gp.x - d), y: c.y + TERM_AUTHOR_FAN_V * (slotPx.y - gp.y) };
}

function updateGroupPointReplacement(groups) {
  for (const g of groups || []) {
    if (!g) continue;
    const replaced = !!g.poster;
    const groupReplaced = replaced || g.step === "prologue";
    const node = cy.getElementById("g" + g.table);
    if (!node.empty() && node.hasClass("group-point-replaced") !== groupReplaced) {
      node.toggleClass("group-point-replaced", groupReplaced);
    }
    for (const p of g.persons || []) {
      if (!p || !p.person) continue;
      const pnode = cy.getElementById(personNodeId(g.table, p.person));
      if (!pnode.empty() && pnode.hasClass("person-point-replaced") !== replaced) {
        pnode.toggleClass("person-point-replaced", replaced);
      }
    }
  }
}

function updateEmptyGroups(groups, feedbackActive) {
  for (const g of groups || []) {
    if (!g) continue;
    const node = cy.getElementById("g" + g.table);
    if (node.empty()) continue;
    const hasPersons = !!(g.persons && g.persons.length > 0);
    const hasTerms = !!(g.term_ids && g.term_ids.length > 0);
    const empty = !!feedbackActive || (!hasPersons && !hasTerms && !g.quote && !g.poster);
    if (node.hasClass("group-point-empty") !== empty) node.toggleClass("group-point-empty", empty);
  }
}

function computeRepelTargets(wall, extra = [], extraFixed = []) {
  const targets = new Map();
  if (CFG.REPEL_ITERATIONS <= 0) return targets;   // the mutation-kill lever (?REPEL_ITERATIONS=0)
  const groupDx = groupDxMap(wall);
  const halfU = CFG.POSTER_HALF_U;
  const fixed = [];
  for (const ob of OBSTACLE_BOXES) {
    const x0 = ob.x0 * (W / REFERENCE_W);
    const x1 = ob.x1 * (W / REFERENCE_W);
    fixed.push({ cx: (x0 + x1) / 2, cy: H / 2, halfW: (x1 - x0) / 2, halfH: H / 2 });
  }
  for (const g of wall.groups || []) {
    if (!g || !g.pos) continue;
    const node = cy.getElementById("g" + g.table);
    if (node.empty()) continue;
    const pos = groupRenderPos(g);
    fixed.push(groupAnchorBox(node, pos));
    if (halfU > 0 && g.poster) {
      fixed.push(posterFixedBox(pos, posterSize(g.poster, halfU)));
    }
  }
  for (const b of extraFixed) fixed.push(b);
  const hintBox = hintObstacleBox();
  if (hintBox) fixed.push(hintBox);
  const movable = [];
  const anchors = new Map();
  for (const t of wall.terms || []) {
    if (!isShown(t)) continue;
    const node = cy.getElementById("t" + t.id);
    if (node.empty()) continue;
    const anchorPx = termRenderPos(t, groupDx, wall);
    anchors.set(t.id, anchorPx);
    const box = nodeAnchorBox(node, anchorPx);
    movable.push({ id: t.id, ...box, maxDisplace: CFG.REPEL_MAX_PX * CFG.CLOUD_WIDTH_FACTOR * (H / REFERENCE_H) });
  }
  const groupCircles = new Map();
  if (!isFeedbackActive(wall)) {
    for (const g of wall.groups || []) {
      if (!g || !g.pos) continue;
      if (Array.isArray(g.seats)) {
        const seatPts = g.seats.map((s) => toPixels(s, W, H));
        if (seatPts.length) {
          const ccx = seatPts.reduce((s, p) => s + p.x, 0) / seatPts.length;
          const ccy = seatPts.reduce((s, p) => s + p.y, 0) / seatPts.length;
          const discHalf = personDiscPx(1) / 2;
          const r = Math.max(...seatPts.map((p) => Math.hypot(p.x - ccx, p.y - ccy))) + discHalf * 1.6;
          fixed.push({ cx: ccx, cy: ccy, r });
          groupCircles.set(g.table, { cx: ccx, cy: ccy, r });
        }
        continue;
      }
      for (const p of g.persons || []) {
        if (!p || !p.pos || !p.person) continue;
        const id = personNodeId(g.table, p.person);
        const node = cy.getElementById(id);
        if (node.empty()) continue;
        fixed.push(nodeAnchorBox(node, toPixels(p.pos, W, H)));
      }
    }
  }
  for (const x of extra) {
    const node = cy.getElementById(x.id);
    if (node.empty()) continue;
    anchors.set(x.id, x.anchorPx);
    movable.push({ id: x.id, ...nodeAnchorBox(node, x.anchorPx), maxDisplace: CFG.REPEL_MAX_PX * CFG.CLOUD_WIDTH_FACTOR * (H / REFERENCE_H) });
  }
  const resolved = resolveOverlaps(movable, fixed, W,
    { iterations: CFG.REPEL_ITERATIONS, padding: CFG.TERM_LABEL_GAP_PX * CFG.LABEL_GAP_FACTOR * (H / REFERENCE_H) });
  for (const r of resolved) {
    const anchorPx = anchors.get(r.id);
    targets.set(r.id, { x: anchorPx.x + r.dx, y: anchorPx.y + r.dy });
  }
  const capPx = CFG.REPEL_MAX_PX * CFG.CLOUD_WIDTH_FACTOR * (H / REFERENCE_H);
  for (const [table, circle] of groupCircles) {
    const overflow = [];
    for (const r of resolved) {
      const t = (wall.terms || []).find((x) => x && x.id === r.id && x.slot && x.slot.table === table);
      if (!t || Math.hypot(r.dx, r.dy) < capPx - 0.5) continue;
      const anchorPx = anchors.get(r.id);
      const angle = Math.atan2(anchorPx.y + r.dy - circle.cy, anchorPx.x + r.dx - circle.cx);
      overflow.push({ id: r.id, angle });
    }
    if (overflow.length < 2) continue;
    overflow.sort((a, b) => a.angle - b.angle);
    const ringR = circle.r + CFG.TERM_RING_MARGIN_PX * CFG.RING_MARGIN_FACTOR * (H / REFERENCE_H);
    const base = overflow[0].angle;
    overflow.forEach((o, i) => {
      const angle = base + (2 * Math.PI * i) / overflow.length;
      targets.set(o.id, { x: circle.cx + ringR * Math.cos(angle), y: circle.cy + ringR * Math.sin(angle) });
    });
  }
  for (const t of wall.terms || []) {
    if (!isShown(t) || !t.slot) continue;
    const target = targets.get(t.id);
    if (!target) continue;
    const g = (wall.groups || []).find((x) => x && x.table === t.slot.table);
    if (!g || !g.pos || !Array.isArray(g.seats)) continue;
    const seg = wallSegmentFor(WALLS, REFERENCE_W, groupRenderPos(g).x * (REFERENCE_W / W));
    if (!seg) continue;
    const segX0 = seg.x0 * (W / REFERENCE_W);
    const segX1 = seg.x1 * (W / REFERENCE_W);
    const node = cy.getElementById("t" + t.id);
    if (node.empty()) continue;
    const halfW = nodeAnchorBox(node, target).halfW;
    if (segX1 - segX0 <= halfW * 2) continue;   // segment narrower than the label: nothing sane to do
    target.x = Math.min(Math.max(target.x, segX0 + halfW), segX1 - halfW);
  }
  for (const t of wall.terms || []) {
    if (!isShown(t)) continue;
    const target = targets.get(t.id);
    if (!target) continue;
    const node = cy.getElementById("t" + t.id);
    if (node.empty()) continue;
    let wallH = H;
    if (!WALL_CROP) {
      const seg = wallSegmentFor(WALLS, REFERENCE_W, target.x * (REFERENCE_W / W));
      const wdef = seg && WALLS.find((w) => w.name === seg.name);
      if (wdef && wdef.height) wallH = wdef.height * (H / REFERENCE_H);
    }
    const box = nodeAnchorBox(node, target);
    const margin = (CFG.HINT_BAND_V0 || 0) * wallH;
    const lo = Math.max(margin, hintFloorPx(wall)) + box.halfH, hi = wallH - margin - box.halfH;
    if (hi <= lo) continue;                       // wall lower than the label: nothing sane to do
    const dy = box.cy - target.y;                 // label offset from the node position
    const cyClamped = Math.min(Math.max(box.cy, lo), hi);
    target.y = cyClamped - dy;
  }
  for (const x of extra) {
    const target = targets.get(x.id);
    if (!target) continue;
    const node = cy.getElementById(x.id);
    if (node.empty()) continue;
    const rect = ownWallRect(x.anchorPx.x, wall);
    const sh = clampBoxShift(nodeAnchorBox(node, target), rect);
    target.x += sh.dx;
    target.y += sh.dy;
  }
  const finalBoxesOf = (maxDisplace) => {
    const list = [];
    for (const t of wall.terms || []) {
      if (!isShown(t)) continue;
      const target = targets.get(t.id);
      if (!target) continue;
      const node = cy.getElementById("t" + t.id);
      if (node.empty()) continue;
      list.push({ id: t.id, ...nodeAnchorBox(node, target), maxDisplace });
    }
    for (const x of extra) {
      const target = targets.get(x.id);
      if (!target) continue;
      const node = cy.getElementById(x.id);
      if (node.empty()) continue;
      list.push({ id: x.id, ...nodeAnchorBox(node, target), maxDisplace });
    }
    return list;
  };
  const finalCapPx = CFG.REPEL_MAX_PX * CFG.CLOUD_WIDTH_FACTOR * (H / REFERENCE_H);
  const finalPadding = CFG.TERM_LABEL_GAP_PX * CFG.LABEL_GAP_FACTOR * (H / REFERENCE_H);
  const finalResolved = resolveOverlaps(finalBoxesOf(finalCapPx), fixed, W,
    { iterations: CFG.REPEL_ITERATIONS, padding: finalPadding });
  for (const r of finalResolved) {
    const target = targets.get(r.id);
    if (!target) continue;
    target.x += r.dx;
    target.y += r.dy;
  }
  const swept = horizontalSweep(finalBoxesOf(finalCapPx), fixed, W,
    { iterations: CFG.REPEL_ITERATIONS, padding: finalPadding });
  for (const r of swept) {
    const target = targets.get(r.id);
    if (!target) continue;
    target.x += r.dx;
  }
  return targets;
}

function hintFloorPx(wall) {
  if (isFeedbackActive(wall)) return 0;
  const fontPx = parseFloat(hintEl.style.fontSize) || hintNominalPx();
  return hintCentrePx() + fontPx * 0.6 + (CFG.TERM_LABEL_GAP_PX || 0) * 0.5 * (H / REFERENCE_H);
}

function ownWallRect(x, wall) {
  let x0 = 0, x1 = W, wallH = H;
  if (!WALL_CROP) {
    const seg = wallSegmentFor(WALLS, REFERENCE_W, x * (REFERENCE_W / W));
    if (seg) {
      x0 = seg.x0 * (W / REFERENCE_W);
      x1 = seg.x1 * (W / REFERENCE_W);
      const wdef = WALLS.find((w) => w.name === seg.name);
      if (wdef && wdef.height) wallH = wdef.height * (H / REFERENCE_H);
    }
  }
  const margin = (CFG.HINT_BAND_V0 || 0) * wallH;
  return { x0, x1, y0: Math.max(margin, hintFloorPx(wall)), y1: wallH - margin };
}

function syncAllGhosts(wall) {
  for (const g of wall.groups || []) {
    if (g && g.pos) syncGhost("g" + g.table);
  }
  for (const t of wall.terms || []) {
    if (isShown(t)) syncGhost("t" + t.id);
  }
  cy.nodes(".theme-anchor, .term-feedback").not(".seam-ghost").forEach((n) => syncGhost(n.id()));
}

function updatePersons(wall) {
  const present = new Set();
  const fading = new Set();
  const speaking = new Set();
  const micAllowed = new Set();
  const iconOf = new Map();
  for (const g of wall.groups || []) {
    for (const p of (g && g.persons) || []) {
      if (!p || !p.person) continue;
      const id = personNodeId(g.table, p.person);
      present.add(id);
      if (p.fading) fading.add(id);
      if (p.mic_allowed) micAllowed.add(id);
      if (p.icon) iconOf.set(id, p.icon);
    }
    if (g && typeof g.speaking_person === "string") {
      speaking.add(personNodeId(g.table, g.speaking_person));
    }
  }
  cy.nodes(".person").forEach((node) => {
    if (!present.has(node.id())) {
      node.remove();
      removeLoginLine(node.id());
      return;
    }
    node.toggleClass("person-fading", fading.has(node.id()));
    const isSpeaking = speaking.has(node.id());
    node.toggleClass("person-speaking", isSpeaking);
    if (!isSpeaking) { node.removeStyle("width"); node.removeStyle("height"); }
    node.toggleClass("person-mic-allowed", micAllowed.has(node.id()));
    if (!iconOf.get(node.id())) node.removeStyle("background-image");
  });
  const loginRows = loginLineEligible(wall.groups).filter((r) => !r.fading).map((r) =>
    ({ id: personNodeId(r.table, r.person), person: r.person, pos: r.pos,
      loginAtMs: r.loginAtMs }));
  const loginRowIds = new Set(loginRows.map((r) => r.id));
  const nowMs = Date.now();
  for (const prev of lastLoginRows) {
    if (loginRowIds.has(prev.id) || retractingLoginLines.has(prev.id)) continue;
    const from = INSTANT ? 0 : (lastWallFraction.has(prev.id) ? lastWallFraction.get(prev.id) : 1);
    retractingLoginLines.set(prev.id, { startMs: nowMs, from, pos: prev.pos, person: prev.person });
  }
  for (const id of loginRowIds) retractingLoginLines.delete(id);   // re-login: grows again
  for (const id of present) {
    if (!loginRowIds.has(id) && !retractingLoginLines.has(id)) removeLoginLine(id);
  }
  lastLoginRows = loginRows;
  updateLoginLines(loginRows);
}

const SVG_NS = "http://www.w3.org/2000/svg";

function loginLineEl(id) {
  let el = loginLineSvg.querySelector(`line[data-id="${id}"]`);
  if (!el) {
    el = document.createElementNS(SVG_NS, "line");
    el.dataset.id = id;
    el.setAttribute("stroke-width", String(loginLineStrokeWidthPx()));
    loginLineSvg.appendChild(el);
  }
  return el;
}

function removeLoginLine(id) {
  const el = loginLineSvg.querySelector(`line[data-id="${id}"]`);
  if (el) el.remove();
}

function updateLoginLines(rows) {
  const now = Date.now();
  for (const r of rows) {
    const top = toPixels(r.pos, W, H);
    const bottom = { x: top.x, y: H };
    const elapsed = (r.loginAtMs == null || INSTANT) ? null : now - r.loginAtMs;
    const wallFraction = loginLineProgress(elapsed).wall;
    lastWallFraction.set(r.id, wallFraction);
    const end = lerpPoint(bottom.x, bottom.y, top.x, top.y, wallFraction);
    const seat = seatFromPersonId(r.person);
    const color = seat != null ? ROLE_COLORS[seat - 1] : RING_COLOR;
    const el = loginLineEl(r.id);
    el.setAttribute("x1", bottom.x);
    el.setAttribute("y1", bottom.y);
    el.setAttribute("x2", end.x);
    el.setAttribute("y2", end.y);
    el.setAttribute("stroke", color);
  }
}

function updateRetractingLoginLines() {
  const now = Date.now();
  for (const [id, r] of retractingLoginLines) {
    const f = loginLineRetract(now - r.startMs, r.from);
    if (f <= 0) {
      retractingLoginLines.delete(id);
      lastWallFraction.delete(id);
      removeLoginLine(id);
      continue;
    }
    const top = toPixels(r.pos, W, H);
    const bottom = { x: top.x, y: H };
    const end = lerpPoint(bottom.x, bottom.y, top.x, top.y, f);
    const seat = seatFromPersonId(r.person);
    const el = loginLineEl(id);
    el.setAttribute("x1", bottom.x);
    el.setAttribute("y1", bottom.y);
    el.setAttribute("x2", end.x);
    el.setAttribute("y2", end.y);
    el.setAttribute("stroke", seat != null ? ROLE_COLORS[seat - 1] : RING_COLOR);
  }
}

function tickLoginLines() {
  updateLoginLines(lastLoginRows);
  updateRetractingLoginLines();
  requestAnimationFrame(tickLoginLines);
}
requestAnimationFrame(tickLoginLines);

const MIC_BADGE_GREEN = ["#", "1a7f37"].join("");   // floor-markers.js's mic colour (W9 lint: no literal)
const MIC_BADGE_R_FACTOR = 0.32;                      // floor-markers.js: br = r * 0.32
const MIC_BADGE_ICON_FACTOR = 1.5;                    // floor-markers.js: size = br * 1.5
const micBadgeSvg = document.createElementNS(SVG_NS, "svg");
micBadgeSvg.id = "person-mic-badges";
micBadgeSvg.setAttribute("width", String(W));
micBadgeSvg.setAttribute("height", String(H));
micBadgeSvg.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px;pointer-events:none;overflow:visible`;
box.insertAdjacentElement("afterend", micBadgeSvg);
let micBadgeHref = null;
fetch("/wall/static/icon-mic.svg")
  .then((r) => r.text())
  .then((txt) => {
    micBadgeHref = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(recolorPersonIconSvg(txt, MIC_BADGE_GREEN));
  })
  .catch(() => {});
let micSeatsByTable = null;
async function pollMicSeats() {
  try {
    const r = await fetch("/floor/seats.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) micSeatsByTable = await r.json();
  } catch (e) {
    // keep the last known seats, same posture as floor.js's pollSeats()
  }
  setTimeout(pollMicSeats, 1000);
}
if (!(Array.isArray(window.WALL_DEMO_FRAMES) && window.WALL_DEMO_FRAMES.length > 0)) {
  pollMicSeats();
}
function wallMicConnected(n) {
  if (micSeatsByTable == null) return false;
  const seat = seatFromPersonId(n.data("person"));
  const payload = micSeatsByTable[String(n.data("table")).padStart(2, "0")];
  if (seat == null || payload == null || !Array.isArray(payload.mic)) return false;
  return payload.mic[seat - 1] === "allowed";
}

function setAttrIfChanged(el, name, value) {
  const v = String(value);
  if (el.getAttribute(name) !== v) el.setAttribute(name, v);
}

function micBadgeEl(id) {
  let g = micBadgeSvg.querySelector(`g[data-id="${id}"]`);
  if (!g) {
    g = document.createElementNS(SVG_NS, "g");
    g.dataset.id = id;
    const c = document.createElementNS(SVG_NS, "circle");
    c.setAttribute("fill", LABEL_COLOR);
    const img = document.createElementNS(SVG_NS, "image");
    g.appendChild(c);
    g.appendChild(img);
    micBadgeSvg.appendChild(g);
  }
  return g;
}

function updateMicBadges() {
  const want = new Set();
  cy.nodes(".person").forEach((n) => {
    if (n.hasClass("person-fading") || !wallMicConnected(n) || !n.visible() || n.effectiveOpacity() <= 0.01) return;
    const id = n.id();
    want.add(id);
    const pos = n.renderedPosition();
    // Symbol radius at REST (personDiscPx(1)), not the pulsing speaking size.
    const r = (personDiscPx(1) / 2) * cy.zoom();
    const br = Math.max(4, r * MIC_BADGE_R_FACTOR);
    // Centred on the disc's own edge, lower right (45 deg), like the floor badge at its marker rim.
    const d = r * Math.SQRT1_2;
    const bx = Math.round((pos.x + d) * 10) / 10;
    const by = Math.round((pos.y + d) * 10) / 10;
    const size = Math.round(br * MIC_BADGE_ICON_FACTOR * 10) / 10;
    const g = micBadgeEl(id);
    const c = g.firstChild;
    setAttrIfChanged(c, "cx", bx);
    setAttrIfChanged(c, "cy", by);
    setAttrIfChanged(c, "r", Math.round(br * 10) / 10);
    const img = c.nextSibling;
    if (micBadgeHref) {
      setAttrIfChanged(img, "href", micBadgeHref);
      setAttrIfChanged(img, "x", Math.round((bx - size / 2) * 10) / 10);
      setAttrIfChanged(img, "y", Math.round((by - size / 2) * 10) / 10);
      setAttrIfChanged(img, "width", size);
      setAttrIfChanged(img, "height", size);
    }
  });
  micBadgeSvg.querySelectorAll("g[data-id]").forEach((g) => {
    if (!want.has(g.dataset.id)) g.remove();
  });
}

function tickMicBadges() {
  updateMicBadges();
  requestAnimationFrame(tickMicBadges);
}
requestAnimationFrame(tickMicBadges);

function finish(wall) {
  if (typeof wall.workshop_step === "number" && wall.workshop_step >= 1) hideGridPastTimeTravel();
  // The start image (spec §6.1): group points only, no term has ever existed.
  const empty = seenTermIds.size === 0;
  if (empty) {
    document.body.dataset.wallEmpty = "1";
  } else {
    delete document.body.dataset.wallEmpty;
  }
  seq = wall.seq;
  document.body.dataset.wallSeq = String(seq);
  lastWall = wall;
  // Q8: posters and persons were dissolved with the work layer and stay gone.
  if (!isFeedbackActive(wall)) {
    updateQuotes();
    updatePosters(wall.groups || [], wall.params || {});
    updatePersons(wall);
  }
  updateSteps(effectiveWorkshopStep(wall.workshop_step, wall.room_cue_index));
  const inQ8 = isFeedbackActive(wall);
  const someoneSpeaking = !!speakQueueLine(wall.speak_queue);
  lastHintSpeaking = someoneSpeaking;
  lastHintFallback = wall.goodbye ? "goodbye"
    : effectiveWallHint(inQ8 ? "feedback" : wall.wall_hint, inQ8 || !!wall.feedback_round);
  if (typeof wall.room_cue_index === "number" && liveCueIndex === null) liveCueIndex = wall.room_cue_index;
  refreshHint();
  updatePhaseTimer(wall.phase_key, wall.phase_started_at_ms, wall.role_finding_started_at, wall.master_timer_phase_key);
  updateMotto(empty);
  updateSpeakQueue(wall.speak_queue);
  updateWifiQr(wall.wifi, wall.wall_hint);
  if (!empty) legendStarted = true;
  updateLegend();
  updateNewsletterQr(!!wall.goodbye);
}

let glideStartedAt = 0;
let glideTimeouts = 0;
let glideWatchdog = null;
function glideLimitMs() { return 2 * Math.max(CFG.GLIDE_MS || 0, CFG.CLUSTER_TRANSITION_MS || 0, 1000); }
let lastResetAt;
function resetOneWayLatches(resetAt) {
  const r = typeof resetAt === "number" ? resetAt : null;
  if (lastResetAt === undefined) { lastResetAt = r; return; }
  if (r === null || r === lastResetAt) return;
  lastResetAt = r;
  clearWorkshopLayers();
  if (gridHiddenForTimeTravel) {
    gridHiddenForTimeTravel = false;
    gridCanvas.style.transition = "none";
    gridCanvas.style.opacity = "1";
  }
  if (roomStarted) {
    roomStarted = false;
    wallContentEl.style.transition = "none";
    wallContentEl.style.opacity = "0";
  }
  feedbackStarted = false;
  feedbackDissolved = false;
}

function clearWorkshopLayers() {
  if (typeof cy !== "undefined" && cy) cy.elements().remove();
  seenTermIds.clear();
  termsWithoutPerson.clear();
  themeState.clear();
  revealNodeIds = new Map();
  longGlideIds.clear();
  for (const q of quoteState.values()) {
    for (const el of [q.el, q.ghostEl, q.trailEl]) if (el) el.remove();
  }
  quoteState.clear();
  for (const st of posterState.values()) {
    if (st.el) st.el.remove();
    if (st.ghostEl) st.ghostEl.remove();
  }
  posterState.clear();
  for (const item of posterFading) if (item.el) item.el.remove();
  posterFading.clear();
  lastLoginRows = [];
  retractingLoginLines.clear();
  lastWallFraction.clear();
  micBadgeSvg.querySelectorAll("g[data-id]").forEach((g) => g.remove());
  legendStarted = false;
  legendSpeakerSeen = false;
  pendingWall = null;
}

function apply(wall) {
  resetOneWayLatches(wall.reset_at);
  if (glideBusy && glideStartedAt && performance.now() - glideStartedAt > glideLimitMs()) {
    glideTimeouts += 1;
    glideBusy = false;
  }
  if (glideBusy) {
    pendingWall = wall;
    return;
  }
  glideBusy = true;
  glideStartedAt = performance.now();
  let done = false;
  if (glideWatchdog) clearTimeout(glideWatchdog);
  const afterGlide = () => {
    if (done) return;
    done = true;
    if (glideWatchdog) { clearTimeout(glideWatchdog); glideWatchdog = null; }
    glideBusy = false;
    glideStartedAt = 0;
    if (pendingWall) setTimeout(() => {
      if (!pendingWall || glideBusy) return;
      const next = pendingWall;
      pendingWall = null;
      apply(next);
    }, 0);
  };
  glideWatchdog = setTimeout(() => {
    glideWatchdog = null;
    if (!done) { glideTimeouts += 1; afterGlide(); }
  }, glideLimitMs());
  applyGlided(wall, afterGlide);
}

function applyGlided(rawWall, done) {
  if (rawWall.grid_hidden_for_time_travel) hideGridPastTimeTravel();
  latestRawWall = rawWall;
  const feedback = isFeedbackActive(rawWall);
  cueMilestones = rawWall.cue_milestones || {};
  setFeedbackLook(typeof rawWall.room_cue_index === "number"
    ? milestoneReached(cueMilestones, "feedback", rawWall.room_cue_index) : isFeedbackActive(rawWall));
  if (typeof rawWall.room_cue_index === "number") {
    applyCueGrid(rawWall.room_cue_index);
  } else if ((feedback && feedbackLookGridOn()) !== feedbackGridOverride) {
    feedbackGridOverride = feedback && feedbackLookGridOn();
    applyGridControl(lastControl || {});
  }
  const anyLoggedIn = (rawWall.groups || []).some((g) => g && Array.isArray(g.persons) && g.persons.length > 0);
  const wall = inQ0Window(rawWall.room_cue_index, rawWall.room_started_at, cueMilestones) && !isFeedbackActive(rawWall)
    ? { ...rawWall, groups: anyLoggedIn || rawWall.room_cue_index === cueMilestones.login ? rawWall.groups : [],
        workshop_step: null,
        wall_hint: q0WallHint(rawWall.room_cue_index, anyLoggedIn, cueMilestones), phase_started_at_ms: null }
    : rawWall;
  if (feedback && !feedbackStarted) startFeedbackDissolve();
  if (!feedback && feedbackStarted) endFeedback();
  revealNodeIds = new Map();
  ensureElements(wall);
  if (feedback) {
    seedFeedbackPosters(wall);   // before the glide: feedbackObstacleBoxes() reads them
    applyFeedbackGlide(wall, done);
    return;
  }
  updateGroupPointReplacement(wall.groups || []);
  updateEmptyGroups(wall.groups || [], feedback);
  const moves = [];
  for (const g of wall.groups || []) {
    if (!g || !g.pos) continue;
    const node = cy.getElementById("g" + g.table);
    if (!node.empty()) moves.push(node);
  }
  for (const t of wall.terms || []) {
    if (!isShown(t)) continue;
    const node = cy.getElementById("t" + t.id);
    if (!node.empty()) moves.push(node);
  }
  for (const g of wall.groups || []) {
    if (!g || !g.pos) continue;
    for (const p of g.persons || []) {
      if (!p || !p.pos || !p.person) continue;
      const node = cy.getElementById(personNodeId(g.table, p.person));
      if (!node.empty()) moves.push(node);
    }
  }
  const groupDx = groupDxMap(wall);
  const scopes = themeScopesOf(wall, groupDx);
  const anchorTargets = new Map();
  for (const sc of scopes) {
    for (const th of sc.themes) {
      if (!th || !th.pos) continue;
      const node = cy.getElementById("th_" + th.id);
      if (node.empty()) continue;
      anchorTargets.set(node.id(), themeAnchorPx(th, sc.dx));
      moves.push(node);
    }
  }
  const targets = new Map();
  for (const g of wall.groups || []) if (g && g.pos) targets.set("g" + g.table, groupRenderPos(g));
  let repelled;
  try {
    repelled = computeRepelTargets(wall, Array.from(anchorTargets, ([id, anchorPx]) => ({ id, anchorPx })));
  } catch (e) {
    repelled = new Map();   // never let the relaxation pass stall the glide pipeline
  }
  for (const t of wall.terms || []) {
    if (!isShown(t)) continue;
    const id = "t" + t.id;
    targets.set(id, repelled.get(t.id) || termRenderPos(t, groupDx, wall));
  }
  for (const [id, anchorPx] of anchorTargets) targets.set(id, repelled.get(id) || anchorPx);
  for (const g of wall.groups || []) {
    if (!g || !g.pos || !ownsU(g.pos.u)) continue;
    for (const p of g.persons || []) {
      if (!p || !p.pos || !p.person) continue;
      const id = personNodeId(g.table, p.person);
      targets.set(id, repelled.get(id) || toPixels(p.pos, W, H));
    }
  }

  glideMoves(wall, moves, targets, new Map(), done);
}

function applyFeedbackGlide(wall, done) {
  const moves = [];
  const targets = new Map();
  if (feedbackDissolved) {
    const fw = wall.feedback_wall;
    const own = new Map();
    for (const t of fw.terms || []) {
      const node = cy.getElementById("ff_" + t.id);
      if (node.empty() || !t.pos) continue;
      own.set(node.id(), toPixels(t.pos, W, H));
      moves.push(node);
    }
    for (const th of fw.themes || []) {
      const node = cy.getElementById("th_" + th.id);
      if (node.empty() || !th.pos) continue;
      own.set(node.id(), toPixels(th.pos, W, H));
      moves.push(node);
    }
    let repelled;
    try {
      updateNewsletterQr(!!wall.goodbye);
      repelled = computeRepelTargets({ groups: [], terms: [], params: wall.params, feedback_wall: fw },
                                     Array.from(own, ([id, anchorPx]) => ({ id, anchorPx })),
                                     feedbackObstacleBoxes());
    } catch (e) {
      repelled = new Map();
    }
    for (const [id, anchorPx] of own) {
      const t = repelled.get(id) || anchorPx;
      const n = cy.getElementById(id);
      const half = n.empty() ? 0 : n.boundingBox({ includeLabels: true }).w / 2;
      targets.set(id, { x: clampFromSeparators(t.x, half, W, INTERIOR_SEPARATORS_PX), y: t.y });
    }
    feedbackLayoutSig = feedbackSizeSig();
  }
  glideMoves(wall, moves, targets, new Map(), done);
}

// Q8/Q9 fixed obstacles: every frozen poster (and its seam ghost) and every shown goodbye
// QR plate, in canvas px, grown by CFG.FEEDBACK_POSTER_CLEAR_PX.
function feedbackObstacleBoxes() {
  const pad = (CFG.FEEDBACK_POSTER_CLEAR_PX || 0) * (H / REFERENCE_H);
  const out = [];
  const add = (left, top, w, h) => out.push({ cx: left + w / 2, cy: top + h / 2, halfW: w / 2 + pad, halfH: h / 2 + pad });
  for (const s of posterState.values()) {
    if (!s.at) continue;
    add(s.at.left, s.at.top, s.w, s.h);
    if (s.at.ghostLeft !== null && s.at.ghostLeft !== undefined) add(s.at.ghostLeft, s.at.top, s.w, s.h);
  }
  if (newsletterQrShown) {
    const origin = box.getBoundingClientRect();
    for (const el of newsletterQrInstances || []) {
      if (el.style.display === "none") continue;
      const r = el.getBoundingClientRect();
      add(r.left - origin.left, r.top - origin.top, r.width, r.height);
    }
  }
  return out;
}

let feedbackLayoutSig = "";
function feedbackSizeSig() {
  return cy.nodes(".term-feedback, .theme-anchor").not(".seam-ghost").map((n) => {
    const bb = n.boundingBox({ includeLabels: true });
    return n.id() + ":" + Math.round(bb.w / 2) + "x" + Math.round(bb.h / 2);
  }).sort().join("|");
}
function tickFeedbackRelayout() {
  // Every frame, not every 15th: a full-ring canvas renders at ~5-7 fps, so a 15-frame
  // throttle left grown labels sitting on a poster for 2-5 s after a font change.
  if (feedbackStarted && feedbackDissolved && !glideBusy
      && latestRawWall && isFeedbackActive(latestRawWall)
      && !cy.nodes(".term-feedback").some((n) => n.animated())) {
    if (feedbackSizeSig() !== feedbackLayoutSig) apply(latestRawWall);
  }
  requestAnimationFrame(tickFeedbackRelayout);
}
requestAnimationFrame(tickFeedbackRelayout);

// Moves every node in `moves` to its entry in `targets`. A node in `revealNodeIds` (the
// first reveal of a scope's themes) glides over its own reveal duration; every other
// node at glide()'s default.
function glideMoves(wall, moves, targets, _unused, done) {
  let pending = moves.length;
  const settle = () => {
    pending -= 1;
    if (pending === 0) {
      syncAllGhosts(wall);
      finish(wall);
      done();
    }
  };
  if (pending === 0) {
    syncAllGhosts(wall);
    finish(wall);
    return done();
  }
  for (const node of moves) {
    const target = targets.get(node.id());
    const from = node.position();
    syncGhost(node.id());
    if (Math.abs(from.x - target.x) < 0.5 && Math.abs(from.y - target.y) < 0.5) {
      settle();
      continue;
    }
    // INSTANT (reduced motion): set the end position now. A duration-0 animate() only
    // lands on cytoscape's next animation-loop tick; on a fresh Q8 crop that tick could
    // stall past the glide watchdog, leaving terms frozen on a poster (animated() true).
    if (INSTANT) {
      node.position(target);
      syncGhost(node.id());
      settle();
      continue;
    }
    // the wall's own "glide" pattern (motion-patterns.js): duration/easing both
    // match glide()'s own default exactly, so this is the one call site that can
    // take its descriptor whole, no override needed.
    const glideSpec = glide(CFG.GLIDE_MS);
    if (longGlideIds.has(node.id())) {   // its reveal glide is still running: leave it be
      settle();
      continue;
    }
    if (revealNodeIds.has(node.id())) {
      // The first reveal of a table's themes (cue-sheet cue nr 5, "weich ... ins
      // vorberechnete Layout animiert"). CLUSTER_TRANSITION_MS (~10-20 s) is deliberately
      // much longer than GLIDE_MS -- counted toward `pending` like every other move it would
      // stall the WHOLE glide pipeline (next poll's apply(), finish()/seq/quotes/posters) for
      // that long. So it is fired and forgotten: `settle()` is called right away, the visual
      // animation keeps running via its own step callback, which only ever syncs ghosts.
      const nodeId = node.id();
      longGlideIds.add(nodeId);
      node.animate({ position: target }, {
        duration: INSTANT ? 0 : revealNodeIds.get(nodeId), easing: glideSpec.easing, queue: false,
        step: () => syncGhost(nodeId),
        complete: () => longGlideIds.delete(nodeId),
      });
      settle();
      continue;
    }
    node.animate({ position: target }, {
      duration: INSTANT ? 0 : glideSpec.durationMs * animationTempo, easing: glideSpec.easing, queue: false,
      step: () => syncGhost(node.id()),
      complete: settle,
    });
  }
}

// --- the quote ring (DOM ticker, not cytoscape -- spec §6.5) --------------

const quoteState = new Map();      // table -> {lane, entryX, enterAt, text, version, el, ghostEl, width}
let quoteFontPx = null;            // current (possibly capacity-scaled) quote font size in px

function nominalQuoteFontPx() {
  return CFG.QUOTE_FONT_PX * (H / REFERENCE_H);
}

function minQuoteFontPx() {
  return CFG.QUOTE_MIN_FONT_PX * (H / REFERENCE_H);
}

function measureWidth(text, fontPx, font = null) {
  const span = document.createElement("span");
  span.style.position = "absolute";
  span.style.visibility = "hidden";
  span.style.whiteSpace = "nowrap";
  span.style.fontFamily = (font && font.fontFamily)
    || (WALL_THEME.quoteStyle && WALL_THEME.quoteStyle.fontFamily) || "sans-serif";
  if (font && font.fontWeight) span.style.fontWeight = font.fontWeight;
  if (font && font.letterSpacing && font.letterSpacing !== "normal") span.style.letterSpacing = font.letterSpacing;
  span.style.fontSize = fontPx + "px";
  span.textContent = text;
  document.body.appendChild(span);
  const w = span.getBoundingClientRect().width;
  span.remove();
  return w;
}

function laneOverlap(lane, x, width, speedPxS, now) {
  for (const q of quoteState.values()) {
    if (q.lane !== lane) continue;
    const qx = positionAt(q, speedPxS, now);
    const d = Math.min(Math.abs(qx - x), W - Math.abs(qx - x));
    if (d < (width + q.width) / 2 + CFG.QUOTE_GAP_PX) return true;
  }
  return false;
}

function positionAt(q, speedPxS, now) {
  const elapsed = (now - q.enterAt) / 1000;
  return (((q.entryX - speedPxS * elapsed) % W) + W) % W;
}

// Capacity check (spec §6.5): sum of every active quote's width + QUOTE_GAP_PX against
// QUOTE_MAX_LANES * W. Over capacity scales the font down for every active quote in one
// animated step (same mechanic as the existing `.animate()` calls elsewhere in this file),
// never below QUOTE_MIN_FONT_PX. Never scales back up -- that is not the capacity case.
function enforceQuoteCapacity() {
  if (quoteFontPx == null || quoteState.size === 0) return;
  const capacity = CFG.QUOTE_MAX_LANES * W;
  let total = 0;
  for (const q of quoteState.values()) total += q.width + CFG.QUOTE_GAP_PX;
  if (total <= capacity) return;
  const min = minQuoteFontPx();
  if (quoteFontPx <= min + 0.01) return;
  const next = Math.max(min, quoteFontPx * (capacity / total));
  if (next >= quoteFontPx - 0.01) return;
  const from = quoteFontPx;
  const growSpec = barGrow(CFG.GLIDE_MS, "ease-in-out");
  for (const q of quoteState.values()) {
    for (const el of [q.el, q.ghostEl]) {
      if (!el) continue;
      el.animate([{ fontSize: from + "px" }, { fontSize: next + "px" }],
                 { duration: INSTANT ? 0 : growSpec.durationMs * animationTempo, easing: growSpec.easing, fill: "forwards" });
    }
    q.width = measureWidth(q.text, next);
  }
  quoteFontPx = next;
}

function buildQuoteContent(el, text, table) {
  el.replaceChildren();
  if (QUOTE_LOOK === "a") {
    const body = document.createElement("span");
    body.className = "wq-text";
    body.textContent = text;
    const tag = document.createElement("span");
    tag.className = "wq-tag";
    tag.textContent = groupLabel(table);
    el.append(body, tag);
  } else if (QUOTE_LOOK === "b") {
    const body = document.createElement("span");
    body.className = "wq-text";
    body.textContent = text;
    const glow = document.createElement("span");
    glow.className = "wq-glow";
    glow.setAttribute("aria-hidden", "true");
    el.append(body, glow);
  } else if (QUOTE_LOOK === "c") {
    const body = document.createElement("span");
    body.className = "wq-text";
    body.textContent = text;
    el.append(body);
  } else {
    el.textContent = text;
  }
}

// variant c: a one-shot pulse ring born at the table's own point, pure CSS
// (@keyframes, transform+opacity only) -- no per-frame JS, self-removing.
function spawnPulseRing(x, y) {
  const ring = document.createElement("div");
  ring.className = "wall-quote-pulse";
  ring.style.left = x + "px";
  ring.style.top = y + "px";
  quoteBox.appendChild(ring);
  ring.addEventListener("animationend", () => ring.remove(), { once: true });
}

// variant c: the thin trail connecting a travelling quote back to its table.
// Positioned (left/top) once, at the table's point, at creation; every frame
// after that only `transform` (rotate + scaleX) changes, in tickQuotes below.
function createTrailElement(x, y) {
  const trail = document.createElement("div");
  trail.className = "wall-quote-trail";
  trail.style.left = x + "px";
  trail.style.top = y + "px";
  quoteBox.appendChild(trail);
  return trail;
}

function updateQuotes() {
  for (const [, q] of quoteState) {
    q.el.remove();
    if (q.ghostEl) q.ghostEl.remove();
    if (q.trailEl) q.trailEl.remove();
  }
  quoteState.clear();
}

// variant b: a bright band sweeps across the quote's own text, pixel widths
// pinned to its measured box so the sweep never runs past the actual text --
// transform only (translateX), one write per quote per frame, no DOM growth.
const QUOTE_GLOW_CYCLE_MS = 2200;

function tickQuotes() {
  const speedPxS = CFG.QUOTE_SPEED_PX_S * (W / REFERENCE_W);
  const now = performance.now();
  for (const q of quoteState.values()) {
    const x = positionAt(q, speedPxS, now);
    q.el.style.left = x + "px";
    q.ghostEl.style.left = (x - W) + "px";
    q.lastX = x;
    if (QUOTE_LOOK === "b" && q.glowWidth > 0) {
      const phase = ((now - q.enterAt) % QUOTE_GLOW_CYCLE_MS) / QUOTE_GLOW_CYCLE_MS;
      const offset = -q.glowWidth + phase * (q.width + q.glowWidth);
      const glowEl = q.el.querySelector(".wq-glow");
      if (glowEl) glowEl.style.transform = `translateX(${offset}px)`;
    }
    if (q.trailEl) {
      const dx = x - q.tableX;
      const dy = q.y - q.tableY;
      const len = Math.max(1, Math.hypot(dx, dy));
      const angle = Math.atan2(dy, dx) * (180 / Math.PI);
      q.trailEl.style.transform = `rotate(${angle}deg) scaleX(${len})`;
    }
  }
  requestAnimationFrame(tickQuotes);
}
requestAnimationFrame(tickQuotes);


const posterBox = document.getElementById("posters");
posterBox.style.width = W + "px";
posterBox.style.height = H + "px";
const POSTER_DV_TOP = -0.378;
const POSTER_DV_BOTTOM = -0.042;
const posterState = new Map();     // table -> {table, version, title, el, ghostEl, w, h, at}
const posterFading = new Set();    // {table, el, ghost} of removed posters while they fade out

function posterSize(p, halfU) {
  const boxW = ((2 * halfU) / (U1 - U0)) * W;
  const boxH = (POSTER_DV_BOTTOM - POSTER_DV_TOP) * H;
  return posterFitSize(p, boxW, boxH, CFG.POSTER_SHRINK * CFG.POSTER_SIZE_FACTOR);
}

function posterElement(table, p, size) {
  const el = document.createElement("div");
  el.className = "wall-poster wall-poster-new";
  el.dataset.table = table;
  el.style.width = size.w + "px";
  el.style.height = size.h + "px";
  el.style.opacity = "0";
  const img = document.createElement("img");
  img.alt = "";
  img.src = p.src + "&t=" + encodeURIComponent(token);
  el.appendChild(img);
  el.dataset.title = p.title || "";
  return el;
}

function fadePoster(el, from, to, done, durationMs) {
  // the wall's "appear"/"dissolve" pair (motion-patterns.js), one shared helper for
  // both directions (showPoster calls 0->1, dropPoster calls 1->0) -- duration/easing
  // are identical either way today, so one descriptor covers both; its own "ease-in-out"
  // curve (not appear()'s default --ease-out) stays explicit, unchanged from before.
  const fadeSpec = appear(CFG.POSTER_FADE_MS, "ease-in-out");
  // durationMs: Q8's poster dissolve runs on the room-level token, the same as the rest of the wall
  const ms = durationMs != null ? durationMs : fadeSpec.durationMs * animationTempo;
  const anim = el.animate([{ opacity: from }, { opacity: to }],
                          { duration: INSTANT ? 0 : ms, easing: fadeSpec.easing, fill: "forwards" });
  anim.onfinish = () => {
    el.style.opacity = String(to);
    anim.cancel();
    if (done) done();
  };
}

function showPoster(s) {
  for (const el of [s.el, s.ghostEl]) {
    fadePoster(el, 0, 1, () => el.classList.remove("wall-poster-new"));
  }
}

function dropPoster(s, durationMs) {
  for (const [el, ghost] of [[s.el, false], [s.ghostEl, true]]) {
    const item = { table: s.table, el, ghost };
    posterFading.add(item);
    const from = Number(getComputedStyle(el).opacity);
    el.getAnimations().forEach((a) => a.cancel());
    fadePoster(el, from, 0, () => { el.remove(); posterFading.delete(item); }, durationMs);
  }
}

function placePoster(s) {
  if (s.frozen && s.at) return;
  const node = cy.getElementById("g" + s.table);
  if (node.empty()) return;
  const pos = node.position();
  const left = pos.x - s.w / 2;
  const top = pos.y - s.h / 2;
  const nearLeft = WRAP_U && pos.x < CFG.SEAM_MARGIN_PX;
  const nearRight = WRAP_U && pos.x > W - CFG.SEAM_MARGIN_PX;
  const ghostLeft = nearLeft ? left + W : (nearRight ? left - W : null);
  const at = s.at;
  if (at && Math.abs(at.left - left) < 0.5 && Math.abs(at.top - top) < 0.5
      && (at.ghostLeft === null) === (ghostLeft === null)) return;
  s.el.style.left = left + "px";
  s.el.style.top = top + "px";
  if (ghostLeft === null) {
    s.ghostEl.style.display = "none";
  } else {
    s.ghostEl.style.left = ghostLeft + "px";
    s.ghostEl.style.top = top + "px";
    s.ghostEl.style.display = "";
  }
  s.at = { left, top, ghostLeft };
}

function updatePosters(groups) {
  const halfU = CFG.POSTER_HALF_U;
  const want = new Map();
  if (halfU > 0) {
    for (const g of groups) if (g && g.poster && g.pos && ownsU(g.pos.u)) want.set(g.table, g.poster);
  }
  for (const [table, s] of posterState) {
    const p = want.get(table);
    if (!p || p.version !== s.version) {
      dropPoster(s);
      posterState.delete(table);
    } else if ((p.title || "") !== s.title) {
      s.title = p.title || "";
      for (const el of [s.el, s.ghostEl]) el.dataset.title = s.title;
    }
  }
  for (const [table, p] of want) {
    if (posterState.has(table)) continue;
    const size = posterSize(p, halfU);
    const el = posterElement(table, p, size);
    const ghostEl = el.cloneNode(true);
    ghostEl.removeAttribute("data-table");
    ghostEl.classList.add("seam-ghost");
    ghostEl.style.display = "none";
    posterBox.appendChild(el);
    posterBox.appendChild(ghostEl);
    const s = { table, version: p.version, title: p.title || "", el, ghostEl, w: size.w, h: size.h, at: null };
    posterState.set(table, s);
    el.querySelector("img").addEventListener("load", () => {
      if (posterState.get(table) === s) showPoster(s);
    }, { once: true });
    placePoster(s);
  }
  const n = String(posterState.size);
  if (document.body.dataset.wallPosters !== n) document.body.dataset.wallPosters = n;
}

function seedFeedbackPosters(wall) {
  const halfU = CFG.POSTER_HALF_U;
  const fw = wall.feedback_wall || {};
  if (!(halfU > 0) || !Array.isArray(fw.posters)) return;
  const groupOf = new Map((wall.groups || []).filter((g) => g && g.pos).map((g) => [g.table, g]));
  for (const p of fw.posters) {
    const g = p && groupOf.get(p.table);
    if (!g || posterState.has(p.table) || !ownsU(g.pos.u)) continue;
    const size = posterSize(p, halfU);
    const el = posterElement(p.table, p, size);
    el.classList.remove("wall-poster-new");
    el.style.opacity = "1";
    const ghostEl = el.cloneNode(true);
    ghostEl.removeAttribute("data-table");
    ghostEl.classList.add("seam-ghost");
    ghostEl.style.display = "none";
    posterBox.appendChild(el);
    posterBox.appendChild(ghostEl);
    const s = { table: p.table, version: p.version, title: p.title || "", el, ghostEl,
                w: size.w, h: size.h, at: null, frozen: true };
    const pos = groupRenderPos(g);
    const left = pos.x - size.w / 2;
    const top = pos.y - size.h / 2;
    const nearLeft = WRAP_U && pos.x < CFG.SEAM_MARGIN_PX;
    const nearRight = WRAP_U && pos.x > W - CFG.SEAM_MARGIN_PX;
    const ghostLeft = nearLeft ? left + W : (nearRight ? left - W : null);
    el.style.left = left + "px";
    el.style.top = top + "px";
    if (ghostLeft !== null) {
      ghostEl.style.left = ghostLeft + "px";
      ghostEl.style.top = top + "px";
      ghostEl.style.display = "";
    }
    s.at = { left, top, ghostLeft };
    posterState.set(p.table, s);
  }
  const n = String(posterState.size);
  if (document.body.dataset.wallPosters !== n) document.body.dataset.wallPosters = n;
}

function tickPosters() {
  for (const s of posterState.values()) placePoster(s);
  requestAnimationFrame(tickPosters);
}
requestAnimationFrame(tickPosters);

function describePoster(table, el, ghost) {
  const r = el.getBoundingClientRect();
  return { table, x: r.left + r.width / 2, y: r.bottom, w: r.width, h: r.height,
           title: el.dataset.title || "",
           opacity: Number(getComputedStyle(el).opacity), ghost };
}

// --- the idle "breathing" start image (spec §6.1) --------------------------

let idlePhase = 0;
let idleTicks = 0;
function tickIdle() {
  idlePhase += 0.03;
  idleTicks += 1;
  if (!glideBusy) {
    cy.nodes(".group").forEach((n) => {
      try { WALL_THEME.idle(n, idlePhase); } catch (e) { /* theme hook, never fatal */ }
    });
  }
  requestAnimationFrame(tickIdle);
}
requestAnimationFrame(tickIdle);


const SPEAKING_SCALE_AMPLITUDE = 0.22;
let speakingPhase = 0;
let speakingTicks = 0;
function tickSpeaking() {
  speakingPhase += 0.12;
  speakingTicks += 1;
  if (!glideBusy) {
    const scale = 1 - SPEAKING_SCALE_AMPLITUDE * (1 - Math.sin(speakingPhase)) / 2;
    cy.nodes(".person-speaking").forEach((n) => {
      n.style("width", personDiscPx(18 / 14) * scale);
      n.style("height", personDiscPx(18 / 14) * scale);
    });
  }
  requestAnimationFrame(tickSpeaking);
}
requestAnimationFrame(tickSpeaking);

function tickRoomLookGraphFactors() {
  if (!glideBusy) {
    cy.nodes(".person").not(".person-speaking").forEach((n) => {
      n.style("width", personDiscPx(1));
      n.style("height", personDiscPx(1));
    });
    cy.nodes(".theme-anchor").forEach((n) => n.style("font-size", CFG.THEME_LABEL_FONT_PX * CFG.THEME_FONT_FACTOR * (H / REFERENCE_H)));
    cy.nodes(".term-own, .term-shared, .term-feedback").forEach((n) => {
      if (!n.hasClass("term-feedback") || !n.animated()) n.style("font-size", termFontPx(n.data("weight")));
    });
    cy.edges(".edge-person").forEach((e) => {
      e.style("width", EDGE_PERSON_WIDTH_PX * CFG.EDGE_PERSON_WIDTH_FACTOR);
      if (!e.animated()) e.style("opacity", clampOpacity(EDGE_PERSON_OPACITY * CFG.EDGE_PERSON_OPACITY_FACTOR));
    });
    cy.edges(".edge-theme-member").forEach((e) => {
      e.style("width", EDGE_THEME_MEMBER_WIDTH_PX * CFG.EDGE_THEME_WIDTH_FACTOR);
      if (!e.animated()) e.style("opacity", clampOpacity(EDGE_THEME_MEMBER_OPACITY_DEFAULT * CFG.EDGE_THEME_OPACITY_FACTOR));
    });
    cy.nodes(".feedback-speaker").forEach((n) => {
      n.style("width", feedbackSpeakerDotPx());
      n.style("height", feedbackSpeakerDotPx());
    });
    cy.edges(".edge-feedback-speaker").forEach((e) => {
      e.style("width", CFG.FEEDBACK_SPEAKER_LINE_WIDTH_PX);
      if (!e.animated()) e.style("opacity", feedbackSpeakerLineOpacity());
    });
  }
  requestAnimationFrame(tickRoomLookGraphFactors);
}
requestAnimationFrame(tickRoomLookGraphFactors);

const CONTROL_POLL_MS = 1000;
let lastControl = null;
let blackoutEl = null;
let testgridEl = null;

const DEFAULT_GRID_PITCH_PX = gridPitchPx(params, WALL_GRID_PITCH_M);
let currentGridColor = DEFAULT_GRID_COLOR;
let currentGridLineWidth = CFG.WALL_GRID_WIDTH_PX;
let currentGridPitchPx = DEFAULT_GRID_PITCH_PX;
let animationTempo = 1;

function repaintGrid() {
  paintRoomGrid(gridCanvas.getContext("2d"), currentGridPitchPx, currentGridColor, currentGridLineWidth);
}

const ROOM_LOOK_POLL_MS = 1000;
let lastRoomLookRaw = null;
const CFG_BASE = { ...CFG };
let lastRoomLook = null;
let feedbackLookOn = false;
export const FEEDBACK_LOOK_PREFIX = "FB_";
export const FEEDBACK_LOOK_DEFAULTS = { SKY_BRIGHTNESS: 1.0, SKY_FULL_HEIGHT_M: 1.2, SKY_FADE_HEIGHT_M: 2.5, GRID_ON: 0 };
export function feedbackLookValue(roomLook, field) {
  const v = roomLook ? roomLook[FEEDBACK_LOOK_PREFIX + field] : undefined;
  return v !== null && v !== undefined ? v : FEEDBACK_LOOK_DEFAULTS[field];
}
export function effectiveLookCfg(base, roomLook, feedback) {
  const out = mergeRoomLook(base, roomLook);
  if (!feedback) return out;
  for (const key of Object.keys(out)) {
    const v = feedbackLookValue(roomLook, key);
    if (v !== null && v !== undefined) out[key] = v;
  }
  return out;
}
// Called by applyGlided() on every poll; a profile switch (Go into/out of Q8/Q9)
// re-applies the look and fades sky + grid over --motion-room.
function setFeedbackLook(on) {
  if (on === feedbackLookOn) return;
  feedbackLookOn = on;
  const ms = INSTANT ? 0 : MOTION.room;
  skyCanvas.style.transition = `opacity ${ms / 2}ms ease`;
  gridCanvas.style.transition = `opacity ${ms}ms ease`;
  skyCanvas.style.opacity = "0";
  const swap = () => {
    lastRoomLookRaw = null;
    applyRoomLook(lastRoomLook);
    skyCanvas.style.opacity = "1";
  };
  if (ms === 0) swap(); else setTimeout(swap, ms / 2);
}
function applyRoomLook(roomLook) {
  const raw = JSON.stringify(roomLook);
  if (raw === lastRoomLookRaw) return;
  lastRoomLookRaw = raw;
  lastRoomLook = roomLook;
  Object.assign(CFG, effectiveLookCfg(CFG_BASE, roomLook, feedbackLookOn));
  repaintSky();
  refitHint();
  placeLegends();
  placeGoodbyeQr();
  if (latestRawWall && typeof latestRawWall.room_cue_index === "number") applyCueGrid(latestRawWall.room_cue_index);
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

function applyGridControl(c) {
  const opacity = typeof c.grid_brightness === "number" ? c.grid_brightness
    : typeof CFG.GRID_BRIGHTNESS === "number" ? CFG.GRID_BRIGHTNESS : 1;
  gridCanvas.style.opacity = (gridHiddenForTimeTravel && !feedbackGridOverride) ? "0" : String(opacity);
  const color = typeof c.grid_color === "string" && c.grid_color ? c.grid_color : DEFAULT_GRID_COLOR;
  const lineWidth = typeof c.grid_line_width === "number" && c.grid_line_width > 0 ? c.grid_line_width
    : typeof CFG.GRID_LINE_WIDTH_PX === "number" && CFG.GRID_LINE_WIDTH_PX > 0 ? CFG.GRID_LINE_WIDTH_PX
    : CFG.WALL_GRID_WIDTH_PX;
  const subdivisions = typeof c.grid_subdivisions === "number" && c.grid_subdivisions > 0 ? c.grid_subdivisions : null;
  const roomLookPitchPx = typeof CFG.GRID_PITCH_M === "number" && CFG.GRID_PITCH_M > 0
    ? CFG.GRID_PITCH_M * PX_PER_METRE : null;
  const pitchPx = subdivisions ? W / subdivisions : (roomLookPitchPx || DEFAULT_GRID_PITCH_PX);
  if (color === currentGridColor && lineWidth === currentGridLineWidth && pitchPx === currentGridPitchPx) return;
  currentGridColor = color;
  currentGridLineWidth = lineWidth;
  currentGridPitchPx = pitchPx;
  repaintGrid();
}

// `animation_tempo` scales the duration of the three cytoscape/Web-Animations
// calls that already reuse a named motion-patterns.js pattern (glide/
// bar-grow/appear -- see their own call sites below); term-appear
// (CFG.FADE_IN_MS) and the cluster transition (CFG.CLUSTER_TRANSITION_MS)
// stay untouched on purpose (the feedback names "Dons Motion-Tokens" via
// these three named patterns, not every duration in this file -- a wider
// change is a follow-up, not guessed here).
function applyAnimationTempo(v) {
  animationTempo = typeof v === "number" && v > 0 ? v : 1;
}

function applyBlackout(on) {
  if (on && !blackoutEl) {
    blackoutEl = document.createElement("div");
    blackoutEl.id = "control-blackout";
    Object.assign(blackoutEl.style, { position: "fixed", inset: "0", background: BG_COLOR, zIndex: "9999" });
    document.body.appendChild(blackoutEl);
  } else if (!on && blackoutEl) {
    blackoutEl.remove();
    blackoutEl = null;
  }
}

// A minimal, dedicated overlay -- not the calibration wall-testgrid.js
// module (its own `?grid=`/`?grid_px=` contract is pinned by the demo-build
// tests and stays untouched), just a plain line grid toggled live by the
// operator's own command.
const TESTGRID_LINE = colorWithAlpha(LABEL_COLOR, 0.5);
function applyTestgrid(on) {
  if (on && !testgridEl) {
    testgridEl = document.createElement("div");
    testgridEl.id = "control-testgrid";
    Object.assign(testgridEl.style, {
      position: "fixed", inset: "0", pointerEvents: "none", zIndex: "9998",
      backgroundImage:
        `repeating-linear-gradient(to right, ${TESTGRID_LINE} 0 1px, transparent 1px 100px), `
        + `repeating-linear-gradient(to bottom, ${TESTGRID_LINE} 0 1px, transparent 1px 100px)`,
    });
    document.body.appendChild(testgridEl);
  } else if (!on && testgridEl) {
    testgridEl.remove();
    testgridEl = null;
  }
}

function applyControl(c) {
  const first = lastControl === null;
  if (!first && (c.reload_pages_seq || 0) > (lastControl.reload_pages_seq || 0)) {
    location.reload();
    return;
  }
  if (!first && (c.reset_view_seq || 0) > (lastControl.reset_view_seq || 0)) resetView();
  applyBlackout(!!(c.blackout && c.blackout.wall));
  applyTestgrid(!!(c.show_testgrid && c.show_testgrid.wall));
  applyGridControl(c);
  applyAnimationTempo(c.animation_tempo);
  lastControl = c;
}

async function pollControl() {
  try {
    const r = await fetch("/wall/control.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) applyControl(await r.json());
  } catch (e) {
    // Keep the last known control state and try again; same posture as poll().
  }
  setTimeout(pollControl, CONTROL_POLL_MS);
}

const ROOM_MODE_POLL_MS = 1000;
const ROOM_MODE_BACKDROP_ALPHA = 1;
let roomModeEl = null, roomModeWordEl = null, roomModeTextEl = null, roomModeSentenceEl = null,
    roomModeIconEl = null;
let roomModeFadeOutTimer = null, roomModeFadingEl = null;

function roomModeKey(labelKey) {
  return typeof labelKey === "string" ? labelKey.split(".")[1] : null;
}

function roomModeText(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key]) || "";
}

function roomModeSentence(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key + "Sentence"]) || "";
}

function roomModeIconId(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key + "Icon"]) || null;
}

const ROOM_MODE_ICON_PATHS = {
  motion: '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 '
    + '1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 '
    + '0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 '
    + '0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/>',
  all: '<path d="M18 21a8 8 0 0 0-16 0"/><circle cx="10" cy="8" r="5"/><path d="M22 20c0-3.37'
    + '-2-6.5-4-8a5 5 0 0 0-.45-8.3"/>',
  reset: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
};

function buildRoomModeIconEl() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", LABEL_COLOR);
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  Object.assign(svg.style, { width: "min(10vw, 12vh)", height: "min(10vw, 12vh)", marginBottom: "2vh" });
  return svg;
}

// hub.py's ROOM_MODE_PHASES colour is a plain "#rrggbb" string (its own single source
// of truth, never a CSS token) -- converted here, not stored pre-converted, so the
// hex-colour lint (tests/test_motion_design_lint.py) never sees a literal hex outside
// the token files: this reads the VARIABLE `hex`, not a literal.
function hexToRgba(hex, alpha) {
  const digits = (typeof hex === "string" ? hex : "").replace("#", "");
  const six = digits.length === 3 ? digits.split("").map((c) => c + c).join("") : digits.padEnd(6, "0").slice(0, 6);
  const n = parseInt(six, 16) || 0;
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

let gridFaded = false;
function fadeGridOnTimeTravel(mode) {
  if (cueGridAuthority) return;
  if (gridFaded || !mode || mode.mode !== "transition" || mode.label_key !== "room.timeTravel") return;
  gridFaded = true;
  scheduleGridHideForTimeTravel();
}

function applyRoomMode(mode) {
  fadeGridOnTimeTravel(mode);
  const transitionOn = !!(mode && mode.mode === "transition");
  hintEl.style.visibility = transitionOn ? "hidden" : "";
  for (const el of document.querySelectorAll(".wall-phase-timer")) el.style.visibility = transitionOn ? "hidden" : "";
  const on = !!(mode && mode.mode === "transition");
  legendTransitionOn = on;
  updateLegend();
  if (on && !roomModeEl) {
    if (roomModeFadeOutTimer) { clearTimeout(roomModeFadeOutTimer); roomModeFadeOutTimer = null; }
    if (roomModeFadingEl) { roomModeFadingEl.remove(); roomModeFadingEl = null; }
    roomModeEl = document.createElement("div");
    roomModeEl.id = "room-mode-overlay";
    Object.assign(roomModeEl.style, { position: "fixed", inset: "0", zIndex: "999999",
      display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
      textAlign: "center", padding: "5vh", color: LABEL_COLOR,
      transition: `opacity ${GRID_FADE_S}s ease`, opacity: "0" });
    roomModeIconEl = buildRoomModeIconEl();
    roomModeWordEl = document.createElement("p");
    Object.assign(roomModeWordEl.style, { fontSize: "min(16vw, 20vh)",
      fontFamily: "var(--heading-font)", fontWeight: "800", letterSpacing: "0.02em",
      lineHeight: "1.1", margin: "0", textTransform: "uppercase" });
    roomModeSentenceEl = document.createElement("p");
    Object.assign(roomModeSentenceEl.style, { fontSize: "min(4vw, 4vh)",
      fontFamily: "var(--label-font)", fontWeight: "400",
      lineHeight: "1.3", margin: "2vh 0 0 0", maxWidth: "70vw" });
    roomModeEl.append(roomModeIconEl, roomModeWordEl, roomModeSentenceEl);
    document.body.appendChild(roomModeEl);
    const justBuilt = roomModeEl;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (justBuilt.isConnected) justBuilt.style.opacity = "1";
    }));
  } else if (!on && roomModeEl) {
    const leaving = roomModeEl;
    leaving.style.opacity = "0";
    roomModeFadingEl = leaving;
    roomModeFadeOutTimer = setTimeout(() => {
      leaving.remove();
      if (roomModeFadingEl === leaving) roomModeFadingEl = null;
      roomModeFadeOutTimer = null;
    }, GRID_FADE_S * 1000);
    roomModeEl = null;
    roomModeWordEl = null;
    roomModeSentenceEl = null;
    roomModeIconEl = null;
  }
  if (on) {
    roomModeEl.style.backgroundColor = hexToRgba(mode.colour || BG_COLOR, ROOM_MODE_BACKDROP_ALPHA);
    roomModeWordEl.textContent = roomModeText(mode.label_key);
    roomModeSentenceEl.textContent = roomModeSentence(mode.label_key);
    const key = roomModeKey(mode.label_key);
    if (key === "timeTravel") hideGridPastTimeTravel();
    const iconId = roomModeIconId(mode.label_key);
    const iconPath = iconId && ROOM_MODE_ICON_PATHS[iconId];
    roomModeIconEl.innerHTML = iconPath || "";
    roomModeIconEl.style.display = iconPath ? "" : "none";
    if (iconPath) roomModeIconEl.setAttribute("data-room-mode-icon", iconId);
    else roomModeIconEl.removeAttribute("data-room-mode-icon");
  }
}

async function pollRoomMode() {
  try {
    const r = await fetch("/wall/room_mode.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) applyRoomMode(await r.json());
  } catch (e) {
    // Keep the last known room_mode and try again; same posture as poll()/pollControl().
  }
  setTimeout(pollRoomMode, ROOM_MODE_POLL_MS);
}

// --- polling (spec §7.1) ---------------------------------------------------

let pollErrorLogged = false;
async function poll() {
  try {
    const r = await fetch("/wall/state.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) {
      const wall = await r.json();
      applyRoomState(wall.room_state);
      if (wall.seq !== seq) apply(wall);
    }
    pollErrorLogged = false;
  } catch (e) {
    // Keep the last picture and try again; the wall shows no error (spec §7.1).
    if (!pollErrorLogged) {
      pollErrorLogged = true;
      console.error("wall: poll failed, keeping the last picture", e);
    }
  }
  setTimeout(poll, POLL_MS);
}

const DEMO_HOLD_MS = 8000;   // how long the full state holds before looping back

// Clears every piece of per-replay DOM/module state apply()/ensureElements()
// accumulate (cytoscape elements, quote tickers, posters) so looping back to
// the start image is a real restart, not a leftover-littered one -- apply()
// itself only ever ADDS elements, it has no removal path (the live wall never
// shrinks like this).
function resetForDemoReplay() {
  cy.elements().remove();
  seenTermIds.clear();
  for (const q of quoteState.values()) {
    q.el.remove();
    if (q.ghostEl) q.ghostEl.remove();
  }
  quoteState.clear();
  for (const [, s] of posterState) {
    s.el.remove();
    s.ghostEl.remove();
  }
  posterState.clear();
  seq = null;
  themeState.clear();
}

function demoLoop(frames) {
  let i = 0;
  const step = () => {
    apply(frames[i]);
    if (i === frames.length - 1) {
      setTimeout(() => { resetForDemoReplay(); i = 0; step(); }, DEMO_HOLD_MS);
      return;
    }
    i += 1;
    setTimeout(step, CFG.POLL_MS);
  };
  step();
}

window.wallDebug = {
  seq: () => seq,
  glideBusy: () => ({ busy: glideBusy, ageMs: glideBusy && glideStartedAt ? performance.now() - glideStartedAt : 0,
                      limitMs: glideLimitMs(), timeouts: glideTimeouts }),
  size: () => ({ w: W, h: H }),
  rendered: () => cy.nodes().map((n) => ({
    id: n.id(), x: n.renderedPosition("x"), y: n.renderedPosition("y"),
    ghost: n.hasClass("seam-ghost"), label: n.data("label"), opacity: Number(n.style("opacity")),
    pointReplaced: n.hasClass("group-point-replaced"),
  })),
  boxes: () => cy.nodes().map((n) => {
    const bb = n.renderedBoundingBox({ includeLabels: true });
    return { id: n.id(), ghost: n.hasClass("seam-ghost"), x1: bb.x1, y1: bb.y1, x2: bb.x2, y2: bb.y2 };
  }),
  quotes: () => Array.from(quoteState.entries()).map(([table, q]) => ({
    table, lane: q.lane, x: q.lastX != null ? q.lastX : q.entryX, width: q.width,
  })),
  separators: () => Array.from(surfaceBox.querySelectorAll(".wall-separator")).map((el) => ({
    x: parseFloat(el.style.left) + parseFloat(el.style.width) / 2,
    width: parseFloat(el.style.width),
  })),
  blackBars: () => Array.from(surfaceBox.querySelectorAll(".wall-black-bar")).map((el) => ({
    x: parseFloat(el.style.left), y: parseFloat(el.style.top),
    w: parseFloat(el.style.width), h: parseFloat(el.style.height),
  })),
  loginLines: () => Array.from(loginLineSvg.querySelectorAll("line")).map((el) => ({
    id: el.dataset.id,
    x1: Number(el.getAttribute("x1")), y1: Number(el.getAttribute("y1")),
    x2: Number(el.getAttribute("x2")), y2: Number(el.getAttribute("y2")),
    stroke: el.getAttribute("stroke"),
  })),
  posters: () => {
    const out = [];
    for (const [table, s] of posterState) {
      out.push(describePoster(table, s.el, false));
      if (s.ghostEl.style.display !== "none") out.push(describePoster(table, s.ghostEl, true));
    }
    for (const f of posterFading) {
      if (f.el.style.display !== "none") out.push(describePoster(f.table, f.el, f.ghost));
    }
    return out;
  },
  interactive: () => INTERACTIVE,
  zoom: () => cy.zoom(),
  pan: () => cy.pan(),
  resetView,
  nodeStyle: (id, prop) => cy.getElementById(id).style(prop),
  edgeOf: (table, termId) => "e" + table + "_" + termId,
  edgeData: (id, key) => cy.getElementById(id).data(key),
  edgeExists: (id) => !cy.getElementById(id).empty(),
  nodePos: (id) => {
    const n = cy.getElementById(id);
    if (n.empty()) return null;
    const p = n.position();
    return { x: p.x, y: p.y };
  },
  edgesByClass: (cls) => (cls ? cy.edges("." + cls) : cy.edges()).map((e) => ({
    id: e.id(), source: e.source().id(), target: e.target().id(), classes: e.classes(),
  })),
  themeAnchors: () => cy.nodes(".theme-anchor").not(".seam-ghost").map((n) => ({
    id: n.id(), label: n.data("label"), x: n.position("x"), y: n.position("y"),
  })),
  lastThemeGlideMs: () => lastThemeGlideMs,
  nodeOpacity: (selector) => cy.nodes(selector).map((n) => Number(n.style("opacity"))),
  edgeStyle: (id, prop) => cy.getElementById(id).style(prop),
  feedbackState: () => ({ active: feedbackStarted, dissolved: feedbackDissolved }),
  motionMs: () => ({ room: MOTION.room, appear: MOTION.appear }),
  groupNodes: () => cy.nodes(".group").map((n) => ({
    table: n.data("table"), empty: n.hasClass("group-point-empty"),
    opacity: Number(n.style("opacity")),
  })),
  personNodes: () => cy.nodes(".person").map((n) => ({
    id: n.id(), table: n.data("table"), x: n.renderedPosition("x"), y: n.renderedPosition("y"),
    ghost: n.hasClass("seam-ghost"),
    speaking: n.hasClass("person-speaking"),
    micAllowed: n.hasClass("person-mic-allowed"),
    micBadge: !!micBadgeSvg.querySelector(`g[data-id="${n.id()}"]`),
    label: n.data("label"),
    icon: n.style("background-image"),
    hasIcon: n.style("background-image") !== "none",
    width: n.width(),
  })),
  seatNodes: () => cy.nodes(".seat").map((n) => ({
    id: n.id(), table: n.data("table"), x: n.renderedPosition("x"), y: n.renderedPosition("y"),
  })),
  termsWithoutPerson: () => termsWithoutPerson.size,
  termAnchor: (termId) => {
    const t = ((lastWall || {}).terms || []).find((x) => x.id === termId);
    return t ? termRenderPos(t, groupDxMap(lastWall), lastWall) : null;
  },
  personEdgesOf: (termId) => cy.edges(".edge-person").filter((e) => e.target().id() === "t" + termId)
    .map((e) => ({ id: e.id(), source: e.source().id() })),
  idleTicks: () => idleTicks,
  workshopStep: () => (currentStep < 0 ? null : currentStep),
  speakingTicks: () => speakingTicks,
  hint: () => hintEl.textContent,
  wifi: () => {
    const el = wifiQrShown ? wifiQrInstances[0] : null;
    if (!el || !wifiQr) return null;
    const rect = el.querySelector(".wall-wifi-qr").getBoundingClientRect();
    return {
      version: wifiQr.version, size: wifiQr.size, modules: wifiQr.modules,
      ssidText: el.querySelector(".wall-wifi-ssid")?.textContent ?? "",
      passwordText: el.querySelector(".wall-wifi-pw")?.textContent ?? "",
      box: { x1: rect.left, x2: rect.right, y1: rect.top, y2: rect.bottom },
    };
  },
  motto: () => (mottoEl ? { text: mottoEl.textContent, fontPx: parseFloat(mottoEl.style.fontSize) } : null),
  wifiQr: () => wifiQrInstances.map((el) => ({
    wall: el.dataset.wall,
    shown: el.style.display !== "none",
    heading: el.querySelector(".wall-wifi-heading")?.textContent ?? null,
    ssid: el.querySelector(".wall-wifi-ssid")?.textContent ?? null,
    pw: el.querySelector(".wall-wifi-pw")?.textContent ?? null,
  })),
  interviewHint: () => (currentHint ? currentHint : null),
  timers: () => phaseTimerInstances.map((inst) => {
    const ring = inst.wrap.querySelector(".wall-phase-timer-ring");
    return {
      wall: inst.wrap.dataset.wall, text: inst.digits.textContent,
      x: parseFloat(inst.wrap.style.left), y: parseFloat(inst.wrap.style.top),
      height: parseFloat(inst.wrap.style.height), ringDiameter: parseFloat(ring.style.width),
    };
  }),
  roomGrid: () => ({ opacity: gridCanvas.style.opacity, fadeS: GRID_FADE_S, faded: gridFaded }),
  gridTransitionOn: () => gridTransitionCanvas.style.display !== "none",
  hideGridForTest: () => hideGridPastTimeTravel(),
  wallContentOpacity: () => wallContentEl.style.opacity,
  roomStarted: () => roomStarted,
  blackoutOn: () => !!blackoutEl,
  testgridOn: () => !!testgridEl,
  quoteLook: () => (lastControl ? lastControl.quote_look : null),
  gridConfig: () => ({
    opacity: gridCanvas.style.opacity, color: currentGridColor,
    lineWidth: currentGridLineWidth, pitchPx: currentGridPitchPx,
  }),
  animationTempo: () => animationTempo,
  roomModeOn: () => !!roomModeEl,
  roomModeWord: () => (roomModeWordEl ? roomModeWordEl.textContent : null),
  roomModeColour: () => (roomModeEl ? roomModeEl.style.backgroundColor : null),
  roomModeSentence: () => (roomModeSentenceEl ? roomModeSentenceEl.textContent : null),
  roomModeIconId: () => (roomModeIconEl ? roomModeIconEl.getAttribute("data-room-mode-icon") : null),
  roomModeGridOn: () => !!(roomModeEl && roomModeEl.getAttribute("data-room-mode-grid") === "1"),
  cfg: () => CFG,
  applyRoomLook: (v) => applyRoomLook(v),
};

if (Array.isArray(window.WALL_DEMO_FRAMES) && window.WALL_DEMO_FRAMES.length > 0) {
  // The demo build never polls state.json (no backend, no room_state to read) --
  // it is a growth replay for technicians, so it starts already "running",
  // with no multi-second start-screen fade a demo viewer never asked to wait
  // through (applyRoomState's `instant` option, above).
  applyRoomState("running", { instant: true });
  demoLoop(window.WALL_DEMO_FRAMES);
} else {
  poll();
  pollControl();
  pollRoomMode();
  pollCue();
  pollRoomLook();
}
