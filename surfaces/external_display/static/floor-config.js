// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { token } from "./token-colors.js";
import { gridPositions, optimizedPositions } from "./floor-layout.js";
import { REFERENCE_W } from "./wall-config.js";
import { LAYOUT, FLOOR, PX_PER_M as LAYOUT_PX_PER_M } from "./page-layout.js";

// The room's plain floor canvas: the media server does the warp/blend, we deliver one
// flat image -- same model as the wall's REFERENCE_W/REFERENCE_H (wall-config.js). Its
// size is the floor's footprint at the layout's px per metre.
export const PX_PER_M = LAYOUT_PX_PER_M;
export const ROOM_WIDTH_M = FLOOR.width_m;
export const ROOM_HEIGHT_M = FLOOR.depth_m;
export const CANVAS_W = Math.round(ROOM_WIDTH_M * PX_PER_M);
export const CANVAS_H = Math.round(ROOM_HEIGHT_M * PX_PER_M);

const px = (m) => Math.round(m * PX_PER_M);

export const TABLE_COUNT = Object.keys(LAYOUT.groups).length;

export const RING_OFFSET_DEG = 0.0;

// ASSUMPTION: the floor's orientation relative to the front wall is still
// not known (a floor plan gives the room's footprint, not which way it
// faces). Kept as its OWN knob, separate from RING_OFFSET_DEG (which only
// has to match the wall's own ring phase so table N's floor circle faces
// table N's wall point) -- the installer can turn this one once they
// measure which way the room actually faces, without touching the
// wall-matching phase at all. Keep ?calibrate=1 live until this is answered.
export const RING_ORIENTATION_DEG = 0.0;

export const ROOM_UNFOLD = {
  strip: { floorEdge: "left", dir: -1 },
  front: { floorEdge: "left", dir: -1 },
  right: { floorEdge: "top", dir: 1 },
  back: { floorEdge: "right", dir: 1 },
  left: { floorEdge: "bottom", dir: -1 },
};

export const END_WALL_WIDTH_M = FLOOR.end_wall_width_m;
export const END_WALL_OFFSET_M = (ROOM_HEIGHT_M - END_WALL_WIDTH_M) / 2;

const LEFT_WALL_WIDTH_M = FLOOR.left_wall_width_m;

export function wallAnchorToFloorPoint(wall, sM, canvasW, canvasH) {
  const spec = ROOM_UNFOLD[wall];
  if (!spec) return null;
  const scaleX = canvasW / ROOM_WIDTH_M;
  const scaleY = canvasH / ROOM_HEIGHT_M;
  if (spec.floorEdge === "left" || spec.floorEdge === "right") {
    const tM = spec.dir === 1 ? END_WALL_OFFSET_M + sM : ROOM_HEIGHT_M - END_WALL_OFFSET_M - sM;
    return { edge: spec.floorEdge, x: spec.floorEdge === "left" ? 0 : canvasW, y: tM * scaleY };
  }
  const wallWidthM = wall === "left" ? LEFT_WALL_WIDTH_M : ROOM_WIDTH_M;
  const scale = ROOM_WIDTH_M / wallWidthM;
  const sScaledM = spec.dir === 1 ? sM * scale : ROOM_WIDTH_M - sM * scale;
  return { edge: spec.floorEdge, x: sScaledM * scaleX, y: spec.floorEdge === "top" ? 0 : canvasH };
}

export const TABLE_WALL_S_M = Object.fromEntries(
  Object.entries(LAYOUT.groups).map(([table, anchor]) => [Number(table), anchor]));

export function personWallSM(groupSM, groupAngleDeg, personU) {
  let deltaU = personU - groupAngleDeg / 360;
  deltaU -= Math.round(deltaU);
  return groupSM + deltaU * REFERENCE_W / PX_PER_M;
}

export const RING_CENTER_X = CANVAS_W / 2;
export const RING_CENTER_Y = CANVAS_H / 2;

// Table diameter, default 1.6 m.
export const TABLE_DIAMETER_M = 1.6;
export const TABLE_DIAMETER_PX = px(TABLE_DIAMETER_M);

// The chairs, drawn as a second, fainter ring around each table (floor.js).
// Default 3.0 m across.
export const CHAIR_RING_DIAMETER_M = 3.0;
export const CHAIR_RING_DIAMETER_PX = px(CHAIR_RING_DIAMETER_M);
export const CHAIR_RING_ALPHA = 0.35;

export const CHAIR_CIRCLE_DIAMETER_M = 1.3;
export const CHAIR_CIRCLE_DIAMETER_PX = px(CHAIR_CIRCLE_DIAMETER_M);

// The seat marker (role colour + object icon + seat number, floor-markers.js):
// diameter, INSIDE the chair circle -- in front of each chair, not on the
// chair circle itself. Independent of TABLE_DIAMETER_M/CHAIR_RING_DIAMETER_M
// above: those two still serve the old ?look=ring rendering only, the
// marker layer never reads them.
export const MARKER_DIAMETER_M = 0.5;
export const MARKER_DIAMETER_PX = px(MARKER_DIAMETER_M);

export const MARKER_R_M = 1.35;
export const MARKER_R_PX = px(MARKER_R_M);
export const CHAIR_R_M = CHAIR_CIRCLE_DIAMETER_M / 2;
export const CHAIR_R_PX = px(CHAIR_R_M);

export const QR_CM = 50;
export const QR_PX = px(QR_CM / 100);


// The warm light pool per group (floor-markers.js's drawLightPool()):
// radius and brightness, now their OWN config entries -- previously the
// radius silently reused CHAIR_R_PX and brightness was a hardcoded 0.45
// inside drawLightPool() itself.
export const LIGHT_RADIUS_M = 2.1;
export const LIGHT_RADIUS_PX = px(LIGHT_RADIUS_M);
export const LIGHT_BRIGHTNESS = 1.0;

export const RING_ALPHA = 0.55;
export const RING_WIDTH_PX = 4;

// The chair position mark per seat (floor-markers.js's drawChairMark()): a
// bright, soft-edged rectangle ON the chair circle, rotated to face the
// group centre (the OPPOSITE facing from the QR/object marker, which faces
// outward for the seated person to read) -- width/height/brightness/feather,
// plus its own warm-white colour. In CENTIMETRES like QR_CM above (the
// reference file's own chair_w_cm/chair_h_cm/chair_f_cm convention).
export const CHAIR_MARK_WIDTH_CM = 45;
export const CHAIR_MARK_HEIGHT_CM = 45;
export const CHAIR_MARK_WIDTH_PX = px(CHAIR_MARK_WIDTH_CM / 100);
export const CHAIR_MARK_HEIGHT_PX = px(CHAIR_MARK_HEIGHT_CM / 100);
export const CHAIR_MARK_BRIGHTNESS = 0.6;
export const CHAIR_MARK_FEATHER_CM = 6;
export const CHAIR_MARK_FEATHER_PX = px(CHAIR_MARK_FEATHER_CM / 100);
export const CHAIR_MARK_COLOR = token("ink");

export const BIG_RING_A_M = 4.9;
export const BIG_RING_B_M = 3.3;
export const BIG_RING_BAND_WIDTH_M = 1.0;
export const BIG_RING_FEATHER_M = 0.15;
export const BIG_RING_BRIGHTNESS = 1.0;
export const BIG_RING_INNER_FILL_FACTOR = 0.14;
export const BIG_RING_INNER_FILL_FACTOR_Q8 = 0.38;
export const BIG_RING_FADE_IN_S = 2.0;
export const BIG_RING_CORE_COLOR = token("ink");
export const BIG_RING_EDGE_COLOR = token("warn");

export const FLOOR_GRID_ALPHA = 1.0;
export const FLOOR_GRID_WIDTH_PX = 4;
export const FLOOR_GRID_COLOR = token("ink");

export const GRID_BRIGHTNESS = null;
export const GRID_LINE_WIDTH_PX = null;
export const GRID_PITCH_M = null;

export const RECONNECT_GRACE_S = 5;

// "Table complete" (LATEST CHANGE 2 point (a)): once every seat of a group
// is connected at once, that group's warm light pool brightens in a single
// ~2 s pulse, then SETTLES and stays at the brightened level -- not a
// repeating pulse. `TABLE_COMPLETE_PULSE_MS` is the one-shot pulse's own
// duration; `TABLE_COMPLETE_BRIGHTEN` is how much brighter the settled
// light pool gets afterwards (added to the base light intensity, 0..1 scale).
export const TABLE_COMPLETE_PULSE_MS = 2000;
export const TABLE_COMPLETE_BRIGHTEN = 0.35;

export const FLOOR_MARGIN_M = 1.0;
export const FLOOR_MARGIN_PX = px(FLOOR_MARGIN_M);

export const WALL_MARGIN_M = 0.5;

// Alternative 4x2 grid preset (?layout=grid): same table/chair sizes and
// margin, evenly filling the same margin-inset rect from its own corner
// instead of a ring. Exposed as its own named preset so the two can be
// compared by the same layout math rather than a second, hand-typed guess
// (see tests/test_workshop_floor_layout.py's minClearDistancePx() report
// for both).
export const GRID_COLS = 4;
export const GRID_ROWS = 2;
export const GRID_ORIGIN_X_PX = FLOOR_MARGIN_PX + CHAIR_RING_DIAMETER_PX / 2;
export const GRID_ORIGIN_Y_PX = FLOOR_MARGIN_PX + CHAIR_RING_DIAMETER_PX / 2;
export const GRID_SPACING_X_PX = (CANVAS_W - 2 * GRID_ORIGIN_X_PX) / (GRID_COLS - 1);
export const GRID_SPACING_Y_PX = (CANVAS_H - 2 * GRID_ORIGIN_Y_PX) / (GRID_ROWS - 1);

// The layout's fixed seating positions (`floor.table_positions_m`), if it has any;
// `?layout=fixed`: table N IS at its own given spot, unlike the optimizer/grid presets
// there is no ring slot to assign, so `cfg.ORDER` plays no role here.
export const FIXED_POSITIONS_M = FLOOR.table_positions_m;
function fixedPositions() {
  return FIXED_POSITIONS_M.map((p) => ({ table: p.table, x: px(p.x_m), y: px(p.y_m) }));
}


export const FLOOR_CONFIG = {
  CANVAS_W,
  CANVAS_H,
  TABLE_COUNT,
  RING_OFFSET_DEG,
  RING_ORIENTATION_DEG,
  RING_CENTER_X,
  RING_CENTER_Y,
  WALL_MARGIN_M,
  TABLE_DIAMETER_PX,
  CHAIR_RING_DIAMETER_PX,
  CHAIR_RING_ALPHA,
  GRID_COLS,
  GRID_ROWS,
  GRID_ORIGIN_X_PX,
  GRID_ORIGIN_Y_PX,
  GRID_SPACING_X_PX,
  GRID_SPACING_Y_PX,
  CALIBRATE: 0,   // ?calibrate=1 (grid + corner markers for the installer)
  MARKER_R_M,
  CHAIR_R_M,
  QR_CM,
  RECONNECT_GRACE_S,
  TABLE_COMPLETE_PULSE_MS,
  TABLE_COMPLETE_BRIGHTEN,
  LIGHT_RADIUS_M,
  LIGHT_BRIGHTNESS,
  RING_ALPHA,
  RING_WIDTH_PX,
  CHAIR_MARK_WIDTH_CM,
  CHAIR_MARK_HEIGHT_CM,
  CHAIR_MARK_BRIGHTNESS,
  CHAIR_MARK_FEATHER_CM,
  CHAIR_MARK_COLOR,
  BIG_RING_A_M,
  BIG_RING_B_M,
  BIG_RING_BAND_WIDTH_M,
  BIG_RING_FEATHER_M,
  BIG_RING_BRIGHTNESS,
  BIG_RING_INNER_FILL_FACTOR,
  BIG_RING_INNER_FILL_FACTOR_Q8,
  BIG_RING_FADE_IN_S,
  BIG_RING_CORE_COLOR,
  BIG_RING_EDGE_COLOR,
  FLOOR_GRID_ALPHA,
  FLOOR_GRID_WIDTH_PX,
  FLOOR_GRID_COLOR,
  GRID_BRIGHTNESS,
  GRID_LINE_WIDTH_PX,
  GRID_PITCH_M,
};

const ALLOW_ZERO = new Set([
  "RING_OFFSET_DEG", "RING_ORIENTATION_DEG", "RING_CENTER_X", "RING_CENTER_Y",
  "GRID_ORIGIN_X_PX", "GRID_ORIGIN_Y_PX", "CALIBRATE",
  "LIGHT_BRIGHTNESS", "RING_ALPHA", "FLOOR_GRID_ALPHA",
  "BIG_RING_FEATHER_M", "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR",
  "BIG_RING_INNER_FILL_FACTOR_Q8", "BIG_RING_FADE_IN_S",
]);
const ALIASES = {
  calibrate: "CALIBRATE",
  qr_cm: "QR_CM",
  marker_r_m: "MARKER_R_M",
  chair_r_m: "CHAIR_R_M",
  reconnect_grace_s: "RECONNECT_GRACE_S",
  pool_m: "LIGHT_RADIUS_M",
  pool_i: "LIGHT_BRIGHTNESS",
  ring_a: "RING_ALPHA",
  ring_w: "RING_WIDTH_PX",
  chair_w_cm: "CHAIR_MARK_WIDTH_CM",
  chair_h_cm: "CHAIR_MARK_HEIGHT_CM",
  chair_i: "CHAIR_MARK_BRIGHTNESS",
  chair_f_cm: "CHAIR_MARK_FEATHER_CM",
  grid_a: "FLOOR_GRID_ALPHA",
  grid_w: "FLOOR_GRID_WIDTH_PX",
};

function readOverrides(params) {
  const out = { ...FLOOR_CONFIG };
  for (const key of Object.keys(FLOOR_CONFIG)) {
    const queryName = Object.keys(ALIASES).find((a) => ALIASES[a] === key) || key;
    if (!params.has(queryName)) continue;   // absent must stay the default, never read as 0
    const v = Number(params.get(queryName));
    const ok = ALLOW_ZERO.has(key) ? Number.isFinite(v) : Number.isFinite(v) && v > 0;
    if (ok) out[key] = v;
  }
  return out;
}

function readOrder(params, tableCount) {
  const defaultOrder = Array.from({ length: tableCount }, (_, i) => i + 1);
  const raw = params.get("order");
  if (!raw) return defaultOrder;
  const parts = raw.split(",").map((s) => Number(s.trim()));
  const valid = parts.length === tableCount
    && parts.every((n) => Number.isFinite(n) && n > 0 && n === Math.trunc(n));
  return valid ? parts : defaultOrder;
}

function readLayout(params) {
  const v = params.get("layout");
  if (v === "grid") return "grid";
  if (v === "optimized") return "optimized";
  if (v === "fixed" && FIXED_POSITIONS_M.length) return "fixed";
  return FIXED_POSITIONS_M.length ? "fixed" : "optimized";
}

export function floorConfig(params) {
  const cfg = readOverrides(params);
  return {
    ...cfg,
    ORDER: readOrder(params, cfg.TABLE_COUNT),
    LAYOUT: readLayout(params),
  };
}

export function readLook(params) {
  const v = params.get("look");
  if (v === "ring") return "ring";
  if (v === "spot") return "spot";
  return "markers";
}

export function spotParams(params, cfg) {
  const chairRadiusPx = cfg.CHAIR_RING_DIAMETER_PX / 2;
  let r1 = chairRadiusPx + 0.5 * PX_PER_M;
  if (params.has("spot_m")) {
    const v = Number(params.get("spot_m"));
    if (Number.isFinite(v) && v > 0) r1 = v * PX_PER_M;
  }
  let r0 = 0.45 * r1;
  if (params.has("feather")) {
    const f = Number(params.get("feather"));
    if (Number.isFinite(f) && f >= 0 && f <= 1) r0 = (1 - f) * r1;
  }
  let intensity = 1.0;
  if (params.has("intensity")) {
    const v = Number(params.get("intensity"));
    if (Number.isFinite(v) && v >= 0 && v <= 1) intensity = v;
  }
  return { r0, r1, intensity };
}

export function floorPositions(cfg) {
  if (cfg.LAYOUT === "fixed") {
    return fixedPositions();
  }
  if (cfg.LAYOUT === "grid") {
    return gridPositions(cfg.ORDER, {
      cols: cfg.GRID_COLS,
      rows: cfg.GRID_ROWS,
      originX: cfg.GRID_ORIGIN_X_PX,
      originY: cfg.GRID_ORIGIN_Y_PX,
      spacingX: cfg.GRID_SPACING_X_PX,
      spacingY: cfg.GRID_SPACING_Y_PX,
    });
  }
  const chairRadius = cfg.CHAIR_RING_DIAMETER_PX / 2;
  const wallMarginPx = px(cfg.WALL_MARGIN_M);
  return optimizedPositions(cfg.ORDER, {
    minX: wallMarginPx + chairRadius,
    maxX: cfg.CANVAS_W - wallMarginPx - chairRadius,
    minY: wallMarginPx + chairRadius,
    maxY: cfg.CANVAS_H - wallMarginPx - chairRadius,
    ringRadiusPx: px(cfg.MARKER_R_M + MARKER_DIAMETER_M / 2),   // outer edge of the seat ring
  });
}
