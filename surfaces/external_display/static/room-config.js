// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { CANVAS_W as FLOOR_W, CANVAS_H as FLOOR_H, ROOM_HEIGHT_M, END_WALL_OFFSET_M }
  from "./floor-config.js";
import { WALLS, REFERENCE_W } from "./wall-config.js";
import { PHYSICAL } from "./page-layout.js";
import { wallSlice } from "./wall-separators.js";
import { PX_PER_METRE } from "./room-grid.js";

export const ROOM_WALL_HEIGHT_PX = WALLS.find((w) => w.name === "right").height;
const ROOM_LEFT_WALL_HEIGHT_PX = ROOM_WALL_HEIGHT_PX - 1;   // the left wall is trimmed by 1 px

// The room image: the floor with a wall's height on each side (less the 1 px trim).
export const ROOM_W = FLOOR_W + 2 * ROOM_WALL_HEIGHT_PX;
export const ROOM_H = FLOOR_H + 2 * ROOM_WALL_HEIGHT_PX - 1;

// The floor sits dead centre, at its own real size -- no crop, no scale.
export const ROOM_FLOOR_RECT = { x: ROOM_WALL_HEIGHT_PX, y: ROOM_WALL_HEIGHT_PX, width: FLOOR_W, height: FLOOR_H };

// Each wall's own NATIVE render size (pre-rotation, at the layout's px/m) and
// rotation in degrees: right 0, back +90, left 180, front -90.
export const ROOM_WALLS = {
  right: { width: FLOOR_W, height: ROOM_WALL_HEIGHT_PX, rotate: 0 },
  left: { width: FLOOR_W, height: ROOM_LEFT_WALL_HEIGHT_PX, rotate: 180 },
  front: { width: FLOOR_H, height: ROOM_WALL_HEIGHT_PX, rotate: -90 },
  back: { width: FLOOR_H, height: ROOM_WALL_HEIGHT_PX, rotate: 90 },
};
export const ROOM_WALL_NAMES = Object.keys(ROOM_WALLS);

export function roomSlot(name) {
  const h = ROOM_WALL_HEIGHT_PX;
  switch (name) {
    case "right": return { x: h, y: 0, width: FLOOR_W, height: h };
    case "left": return { x: h, y: h + FLOOR_H, width: FLOOR_W, height: ROOM_LEFT_WALL_HEIGHT_PX };
    case "front": return { x: 0, y: h, width: h, height: FLOOR_H };
    case "back": return { x: h + FLOOR_W, y: h, width: h, height: FLOOR_H };
    default: return null;
  }
}

export function roomTransform(name) {
  const wall = ROOM_WALLS[name];
  const slot = roomSlot(name);
  if (!wall || !slot) return null;
  const { width: w, height: h, rotate } = wall;
  let tx, ty;
  if (rotate === 0) { tx = slot.x; ty = slot.y; }
  else if (rotate === 90) { tx = slot.x + h; ty = slot.y; }
  else if (rotate === 180) { tx = slot.x + w; ty = slot.y + h; }
  else if (rotate === -90) { tx = slot.x; ty = slot.y + w; }
  else throw new Error(`roomTransform: unsupported rotation ${rotate}`);
  return { width: w, height: h, rotate, slot, tx, ty, css: `translate(${tx}px, ${ty}px) rotate(${rotate}deg)` };
}

export function roomGridOffset(name, pitchPx) {
  const t = roomTransform(name);
  if (!t) return { offsetX: 0, offsetY: 0 };
  const mod = (v) => ((v % pitchPx) + pitchPx) % pitchPx;
  const { tx, ty, rotate } = t;
  if (rotate === 0) return { offsetX: mod(ROOM_FLOOR_RECT.x - tx), offsetY: 0 };
  if (rotate === 180) return { offsetX: mod(tx - ROOM_FLOOR_RECT.x), offsetY: 0 };
  if (rotate === 90) return { offsetX: mod(ROOM_FLOOR_RECT.y - ty), offsetY: 0 };
  return { offsetX: mod(ty - ROOM_FLOOR_RECT.y), offsetY: 0 };   // rotate === -90
}

const PHYSICAL_WALL_OFFSET_PX = {
  front: wallSlice(WALLS, REFERENCE_W, PHYSICAL.front.first_segment).x0,
  back: wallSlice(WALLS, REFERENCE_W, PHYSICAL.back.first_segment).x0,
};

/** The IN_ROOM_SLOT-correct local pixel X (pre-rotation, within the wall's
 * own `w`-wide /room render) for a front/back wall's own content, given the
 * FULL-PANORAMA `u` fraction state.json already carries on every position
 * (pos.u/group pos.u alike -- wall.js never needs a second, wall_anchor-
 * specific code path, since `u` and `wall_anchor.s_m` encode the exact same
 * physical point, workshop/wall_layout.py's wall_anchor_from_u() is this
 * same inversion server-side). Mirrors floor-config.js's own
 * wallAnchorToFloorPoint() dir/offset formula exactly, then maps the result
 * through THIS wall's own rotation (roomTransform()'s own tx/ty derivation)
 * back onto its local x-axis -- front's rotate=-90 inverts the axis (local x
 * decreases as the floor-side tM increases), back's rotate=+90 does not;
 * verified against real rendered screenshots, not re-derived from the
 * rotation matrix alone, since a wall's local x can map to either the
 * floor's +t or -t direction depending on rotation sign AND ROOM_UNFOLD's
 * own dir. `name` not front/back -> null (right/left need no such
 * correction, their own real width already matches the floor edge they
 * stretch to, no centring, wall.js's plain uToX() already agrees). */
export function endWallRoomX(name, u, w) {
  const offsetPx = PHYSICAL_WALL_OFFSET_PX[name];
  if (offsetPx === undefined) return null;
  const sM = (u * REFERENCE_W - offsetPx) / PX_PER_METRE;
  const dir = name === "back" ? 1 : -1;
  const tM = dir === 1 ? END_WALL_OFFSET_M + sM : ROOM_HEIGHT_M - END_WALL_OFFSET_M - sM;
  const scaled = tM * (w / ROOM_HEIGHT_M);
  return name === "back" ? scaled : w - scaled;
}
