// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { separatorPositions, phaseTimerBoxes, wifiQrBoxes, doorStairBoxes } from "./wall-separators.js";
import { MOTION_MS } from "./motion-values.js";
import { LAYOUT, PX_PER_M, PHYSICAL, WALLS as LAYOUT_WALLS, segmentsM, zoneShifted } from "./page-layout.js";

export const WALLS = LAYOUT_WALLS;
export const TOP_ALIGN_WALLS = true;

export const REFERENCE_W = WALLS.reduce((sum, w) => sum + w.width, 0);
export const REFERENCE_H = Math.max(...WALLS.map((w) => w.height));
export const SEPARATOR_X = separatorPositions(WALLS);

// Every metres table below comes from the layout; a physical wall is keyed by its last segment.
const ALL_M = segmentsM();
const END_WALLS = LAYOUT.timer.walls.filter((name) => ALL_M[name]);

export const TIMER_WALLS_M = Object.fromEntries(
  END_WALLS.map((name) => [name, { width: ALL_M[name].width, height: ALL_M[name].height }]));
export const TIMER_LAYOUT = {
  positions: Object.fromEntries(END_WALLS.map((name) => {
    const pos = LAYOUT.timer.positions[name];
    return [name, { s: pos.s - ALL_M[name].shiftM, t: pos.t }];
  })),
  ring_radius: 0.14,
  digits_height: 0.22,
  max_height: 0.30,
};
export const TIMER_BOXES = phaseTimerBoxes(WALLS, TIMER_WALLS_M, TIMER_LAYOUT);

// The QR plate on each end wall: centred on the wall; the second end wall's sits just under
// the hint line.
export const WIFI_WALLS_M = Object.fromEntries(END_WALLS.map((name, i) => {
  const m = ALL_M[name];
  const plate = { width: m.width, height: m.height,
                  centerS: PHYSICAL[m.wall].width_m / 2 - m.shiftM };
  return [name, i === 0 ? plate : { ...plate, centerT: LAYOUT.hint_t_m + 0.075, sizeM: 0.9 }];
}));
export const WALL_SIZES_M = ALL_M;
export const WIFI_QR_SIZE_M = 1.2;
export const WIFI_QR_BOXES = wifiQrBoxes(WALLS, WIFI_WALLS_M, WIFI_QR_SIZE_M);

export const GOODBYE_QR_START_S_M_DEFAULT = 1.4;
export const GOODBYE_QR_GAP_M = 0.1;
export function goodbyeQrCentresS(startS) {
  const half = WIFI_QR_SIZE_M / 2;
  return [startS + half, startS + WIFI_QR_SIZE_M + GOODBYE_QR_GAP_M + half];
}
export function goodbyeQrBoxes(startS) {
  const first = END_WALLS[0];
  if (!first) return [];
  const shiftM = ALL_M[first].shiftM;
  return goodbyeQrCentresS(startS).map((centerS) =>
    wifiQrBoxes(WALLS, { [first]: { ...WIFI_WALLS_M[first], centerS: centerS - shiftM } },
                WIFI_QR_SIZE_M)[0]);
}
export const NEWSLETTER_QR_FRONT_S_M = goodbyeQrCentresS(GOODBYE_QR_START_S_M_DEFAULT);

export function termGrowthExtraPx(weight, cfg) {
  const step = cfg.TERM_WEIGHT_STEP_PX * cfg.TERM_GROWTH_FACTOR;
  const cap = cfg.TERM_WEIGHT_CAP_PX * cfg.TERM_GROWTH_FACTOR;
  return Math.min(cap, step * Math.max(0, (weight || 0) - 1));
}
export const GOODBYE_QR_ITEMS = LAYOUT.goodbye_items;
export const GOODBYE_QR_BOXES = goodbyeQrBoxes(GOODBYE_QR_START_S_M_DEFAULT);

export const OBSTACLE_WALLS_M = Object.fromEntries(
  Object.entries(segmentsM((wall, p) => ({ door: zoneShifted(p.door, p.shift_m),
                                           stairs: zoneShifted(p.stairs, p.shift_m) })))
    .filter(([, m]) => m.door || m.stairs)
    .map(([name, m]) => [name, { width: m.width, door: m.door, stairs: m.stairs }]));
export const OBSTACLE_BOXES = doorStairBoxes(WALLS, OBSTACLE_WALLS_M);

export const WIFI_QR_TEXT = "";

export const WIFI_SSID_TEXT = "";
export const WIFI_PASSWORD_TEXT = "";

export const WALL_CONFIG = {
  POLL_MS: 2000,
  GLIDE_MS: MOTION_MS.glide,
  FADE_IN_MS: MOTION_MS.termAppear,
  SEAM_MARGIN_PX: 600,
  MAX_STEP_DEG: 2.0,

  TERM_FONT_PX: 22,
  GROUP_FONT_PX: 34,
  GROUP_DIAMETER_PX: 48,
  TERM_WEIGHT_STEP_PX: 2,
  TERM_WEIGHT_CAP_PX: 12,     // capped at +12
  THEME_LABEL_FONT_PX: 36,
  TERM_LABEL_GAP_PX: 26.4,   // at REFERENCE_H

  QUOTE_MAX_LANES: 4,
  QUOTE_SPEED_PX_S: 60,       // at REFERENCE_W; one revolution is always REFERENCE_W/speed = 128 s
  QUOTE_GAP_PX: 480,
  QUOTE_FONT_PX: 44,          // at REFERENCE_H
  QUOTE_MIN_FONT_PX: 28,

  POSTER_FADE_MS: MOTION_MS.poster,  // PH6 §8.4: fade in when ready, fade out on withdrawal
  POSTER_TITLE_FONT_PX: 20,   // at REFERENCE_H; at most 2 lines, cut with "…"
  POSTER_TITLE_STROKE_EM: 0.03,
  POSTER_HALF_U: 0.0175,
  POSTER_SHRINK: 0.8,

  REPEL_ITERATIONS: 300,
  REPEL_MAX_PX: 400,          // at REFERENCE_H; a term may never drift further from its anchor
  TERM_RING_MARGIN_PX: 20,

  SEPARATOR_WIDTH_PX: 2,      // at REFERENCE_W

  INTERACTIVE: 1,

  INSTANT_MODE: 0,

  STEPS_BAND_V0: 0.98,
  STEPS_FONT_PX: 18,            // at REFERENCE_H; quiet by design (goal: never disrupt the room)


  MOTTO_FONT_PX: 28,             // at REFERENCE_H, normal operation
  MOTTO_ARRIVAL_FONT_PX: 64,     // at REFERENCE_H, arrival only
  MOTTO_V: 0.08,                 // top margin placement, v fraction of H

  PHASE_MAX_S: 1080,

  PHASE_TIMER_FONT_PX: TIMER_LAYOUT.digits_height * PX_PER_M,

  SEAT_DIAMETER_PX: 12,

  PERSON_DISC_RADIUS_M: 0.17,

  CLUSTER_TRANSITION_MS: MOTION_MS.clusterTransition,

  HINT_BAND_V0: 0.02,
  HINT_FONT_PX: 45,
  HINT_T_M: LAYOUT.hint_t_m,
  HINT_SIZE_FACTOR: 1.0,
  GOODBYE_QR_START_S_M: GOODBYE_QR_START_S_M_DEFAULT,
  LEGEND_FRONT_S_M: 1.8,

  HINT_MIN_FONT_PX: 10,
  HINT_MAX_WIDTH_FRAC: 0.92,

  WIFI_QR_WIDTH_PX: Math.round(0.6 * PX_PER_M),
  WIFI_QR_V: 0.4,

  WALL_GRID_WIDTH_PX: 4,
  WALL_GRID_ALPHA: 0.4,

  GRID_BRIGHTNESS: null,
  GRID_LINE_WIDTH_PX: null,
  GRID_PITCH_M: null,

  GRID_TRANSITION_ENABLED: null,
  GRID_TRANSITION_DURATION_S: null,
  GRID_TRANSITION_SPEED: null,
  GRID_TRANSITION_DIRECTION_DEG: null,
  GRID_TRANSITION_FADE_IN_S: null,
  GRID_TRANSITION_FADE_OUT_S: null,
  GRID_TRANSITION_BRIGHTNESS: null,
  GRID_TRANSITION_EASING: null,

  // 'SKY': a gradient from the top edge of every wall, full brightness for
  // its own height then a linear fade to 0 -- own layer, wall.js's
  // paintSky() (wall-sky.js). SKY_COLOR (a string) is NOT here, it is its
  // own override below (skyColor()), same posture as MOTTO_TEXT/mottoText().
  SKY_BRIGHTNESS: 0.7,
  SKY_FULL_HEIGHT_M: 0.3,
  SKY_FADE_HEIGHT_M: 1.5,

  LEGEND_FONT_PX: 30,

  TERM_FONT_FACTOR: 1.0,
  THEME_FONT_FACTOR: 1.0,
  TERM_GROWTH_FACTOR: 3.0,
  EDGE_PERSON_WIDTH_FACTOR: 1.0,
  EDGE_PERSON_OPACITY_FACTOR: 1.0,
  EDGE_THEME_WIDTH_FACTOR: 1.0,
  EDGE_THEME_OPACITY_FACTOR: 1.0,
  RING_MARGIN_FACTOR: 1.0,
  LABEL_GAP_FACTOR: 1.0,
  CLOUD_WIDTH_FACTOR: 1.0,
  PERSON_SYMBOL_FACTOR: 1.0,
  POSTER_SIZE_FACTOR: 1.0,
  FEEDBACK_POSTER_CLEAR_PX: 16,
  FEEDBACK_SPEAKER_DOT_PX: 10,
  FEEDBACK_SPEAKER_LINE_WIDTH_PX: 1,
  FEEDBACK_SPEAKER_LINE_OPACITY: 0.7,
};

export const WORKSHOP_STEPS = ["1 Interviews", "2 Sort + Setting", "3 Prologue", "4 Release"];

export const MOTTO_TEXT = "";

const ALLOW_ZERO = new Set([
  "REPEL_ITERATIONS", "INTERACTIVE", "SEPARATOR_WIDTH_PX", "POSTER_HALF_U",
  "WALL_GRID_ALPHA", "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M",
  "TERM_GROWTH_FACTOR", "EDGE_PERSON_OPACITY_FACTOR", "EDGE_THEME_OPACITY_FACTOR",
  // positions in metres: 0 (the wall's own top/left edge) is a real place.
  "HINT_T_M", "GOODBYE_QR_START_S_M", "LEGEND_FRONT_S_M",
  "FEEDBACK_SPEAKER_LINE_OPACITY",
  "POSTER_TITLE_STROKE_EM",
]);
const ALIASES = {
  interactive: "INTERACTIVE",
  wgrid_a: "WALL_GRID_ALPHA",
  grid_w: "WALL_GRID_WIDTH_PX",
  sky_i: "SKY_BRIGHTNESS",
  sky_h: "SKY_FULL_HEIGHT_M",
  sky_f: "SKY_FADE_HEIGHT_M",
};

function readOverrides(params) {
  const out = { ...WALL_CONFIG };
  for (const key of Object.keys(WALL_CONFIG)) {
    const queryName = Object.keys(ALIASES).find((a) => ALIASES[a] === key) || key;
    if (!params.has(queryName)) continue;  // absent must stay the default, never read as 0
    const v = Number(params.get(queryName));
    const ok = ALLOW_ZERO.has(key) ? Number.isFinite(v) && v >= 0 : Number.isFinite(v) && v > 0;
    if (ok) out[key] = v;
  }
  return out;
}

export function wallConfig(params) {
  return readOverrides(params);
}

export function mottoText(params) {
  return params.has("MOTTO_TEXT") ? params.get("MOTTO_TEXT") : MOTTO_TEXT;
}

const SKY_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9.,\s%]+\))$/;
export function skyColor(params, fallback) {
  const v = params.get("sky_c") || params.get("SKY_COLOR");
  return v && SKY_COLOR_RE.test(v) ? v : fallback;
}

export function wifiQrText(params) {
  return params.has("WIFI_QR_TEXT") ? params.get("WIFI_QR_TEXT") : WIFI_QR_TEXT;
}

export function wifiSsidText(params) {
  return params.has("WIFI_SSID") ? params.get("WIFI_SSID") : WIFI_SSID_TEXT;
}
export function wifiPasswordText(params) {
  return params.has("WIFI_PASSWORD") ? params.get("WIFI_PASSWORD") : WIFI_PASSWORD_TEXT;
}
