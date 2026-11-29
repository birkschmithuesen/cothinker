// CoThinker — login line: seat -> wall person draw-in.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Pure draw-in timing + nearest-canvas-edge geometry, no DOM, no clock of its
// own: like floor-layout.js, every function here is a pure
// function of the numbers it is given, so it can be run directly in node.
// floor.js/wall.js (not touched by this
// module) are the only callers: this module never draws, it only computes
// WHERE and HOW FAR ALONG a seat's login line currently is.
//
// Scope: the line's wall-side endpoint is whatever the live person
// node already sits at (the server's _person_pos, the even-spread ring
// model) -- NOT the wall layout's group_circle, which has no live
// counterpart yet.
// nearestWallEdgePoint() below needs no venue numbers: plain distance-to-
// boundary math against the floor canvas a seat marker already sits on --
// that stays the "even" wall-anchor mode's own floor-side projection.
//
// In FIXED-wall mode, the floor segment
// instead runs to the seat's group's OWN wall edge, at the exact metre
// coordinate the wall canvas's own segment starts from -- `wallAnchorToFloorPoint()`
// below, fed by the server's `wall_anchor_from_u()` (the
// person's LIVE panorama position resolved server-side, the one place a
// table is assigned to a wall) via the layout data's `groups[].persons[].wall_anchor`.
// That needs `floor-config.js`'s `ROOM_UNFOLD` (which floor edge each wall is
// folded out from) and `PX_PER_M` (the SAME scale the server
// pins) -- this module's one venue-geometry import.
import { PX_PER_M } from "./floor-config.js";

/** Each segment of the two-part draw-in (floor, then wall), in ms:
 * "waechst ueber ca. 1.5 s". */
export const LOGIN_LINE_SEGMENT_MS = 1500;

/** The 5 seat-role colours (floor-markers.js's own mockup values) -- defined
 * HERE, not there, so wall.js can draw its login-line segment in the exact
 * same colour as the floor's without pulling in floor-markers.js's own
 * floor-config.js/floor-layout.js import chain just for 5 strings.
 * floor-markers.js re-exports this constant rather than redefining it, so
 * every existing import of `ROLE_COLORS` from there keeps working. */
export const ROLE_COLORS = ["#c0623b", "#7d8f99", "#8a5a7c", "#5f7d5a", "#b5793f"];

/** Standard cubic ease-in-out, clamped to [0, 1] -- slow at both ends, fast
 * through the middle, symmetric (0.5 -> 0.5). */
export function easeInOutLoginLine(t) {
  const c = Math.max(0, Math.min(1, t));
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

/** How far along the floor segment and the wall segment a login line is,
 * `elapsedMs` after the login moment. `null` means "already connected
 * before this page even started watching" (a page load never
 * replays the animation) -- drawn fully, both segments. A negative
 * `elapsedMs` (clock skew) draws nothing rather than going negative. The
 * floor segment runs first and is fully eased to 1 before the wall segment
 * starts easing from 0 -- never overlapping, never overshooting past 1. */
export function loginLineProgress(elapsedMs, segmentMs = LOGIN_LINE_SEGMENT_MS) {
  if (elapsedMs == null) return { floor: 1, wall: 1 };
  if (elapsedMs <= 0) return { floor: 0, wall: 0 };
  const floor = easeInOutLoginLine(elapsedMs / segmentMs);
  if (elapsedMs < segmentMs) return { floor, wall: 0 };
  const wall = easeInOutLoginLine((elapsedMs - segmentMs) / segmentMs);
  return { floor: 1, wall };
}

/** Retract over ~1.5 s: on logout a login line runs
 * BACK from wherever it currently is (`fromFraction`, 0..1) to 0 over ONE
 * segment length, eased -- wall and floor run this at the same moment, each
 * on its own segment, so the whole line retracts together instead of
 * vanishing instantly. Returns the remaining fraction; 0 once done. */
export function loginLineRetract(elapsedMs, fromFraction = 1, segmentMs = LOGIN_LINE_SEGMENT_MS) {
  const from = Math.max(0, Math.min(1, fromFraction));
  if (elapsedMs == null || elapsedMs <= 0) return from;
  if (elapsedMs >= segmentMs) return 0;
  return from * (1 - easeInOutLoginLine(elapsedMs / segmentMs));
}

/** The server's own "P<seat>" placeholder format (PERSONS =
 * tuple(f"P{i}" ...), seat 1-based) -> the seat number, the SAME number
 * floor-markers.js's ROLE_COLORS is indexed by (seat - 1) -- so the wall
 * segment of a login line can share the floor segment's exact colour,
 * never a second, re-guessed colour table. `null` for anything that is not
 * that exact format, never a crash. */
export function seatFromPersonId(personId) {
  if (typeof personId !== "string") return null;
  const m = /^P(\d+)$/.exec(personId);
  return m ? Number(m[1]) : null;
}

/** The point on the NEAREST edge of a `w`x`h` canvas straight out from
 * `(x, y)` (perpendicular projection, same convention as
 * floor-markers.js's markerPosition()/badgePosition(): unit-agnostic, the
 * caller's own px scale). Ties (equally close to two edges) favour the
 * declared order top > right > bottom > left. */
export function nearestWallEdgePoint(x, y, w, h) {
  const distances = { top: y, right: w - x, bottom: h - y, left: x };
  const order = ["top", "right", "bottom", "left"];
  let edge = order[0];
  for (const candidate of order) {
    if (distances[candidate] < distances[edge]) edge = candidate;
  }
  const points = {
    top: { x, y: 0 },
    right: { x: w, y },
    bottom: { x, y: h },
    left: { x: 0, y },
  };
  return { edge, ...points[edge] };
}

/** The point `t` of the way from `(x0, y0)` to `(x1, y1)`, clamped to
 * [0, 1] -- the drawn line's growing endpoint for a given draw-in fraction
 * (loginLineProgress()'s `floor`/`wall`), unit-agnostic like the rest of
 * this module. */
export function lerpPoint(x0, y0, x1, y1, t) {
  const c = Math.max(0, Math.min(1, t));
  return { x: x0 + (x1 - x0) * c, y: y0 + (y1 - y0) * c };
}

/** Which (table, person) pairs
 * across a layout data pass's `groups` should still show a login line (lines must
 * not disappear once the interviews start) -- only
 * a group whose OWN `login_line` is `true` (the server's
 * `table_login_line_visible()`, early cues only) contributes any rows at
 * all, same safe-default-hidden posture as that function's own: a group
 * with the field simply absent (should not happen once wall.py always emits
 * it) is treated as `false`, never as `true`. Within an eligible group, only
 * a person who already carries a `pos` qualifies (the "logged in right
 * now" gate, unchanged). Pure filter, no DOM, no id scheme of its own --
 * wall.js's updatePersons() is the only caller and still owns
 * personNodeId(); this only decides WHICH pairs qualify. */
export function loginLineEligible(groups) {
  const rows = [];
  for (const g of groups || []) {
    if (!g || !g.login_line) continue;
    for (const p of g.persons || []) {
      if (p && p.person && p.pos) {
        // carries wall.py's own server login_at straight through --
        // wall.js no longer needs createLoginLineTracker()'s client-side
        // "first seen on this page" guess once this is present.
        rows.push({ table: g.table, person: p.person, pos: p.pos, fading: !!p.fading,
                   loginAtMs: typeof p.login_at === "number" ? p.login_at : null });
      }
    }
  }
  return rows;
}

/** The floor page's own per-table view of the same
 * gate `loginLineEligible()` above uses for the wall -- floor.js has no
 * per-person `pos` concept (seats sit at fixed geometry, not a live
 * position), only "is this table's login line still shown at all right
 * now", straight from the layout data's own `groups[].login_line`. Pure, no DOM:
 * `"<table>" -> boolean`, one entry per group that is actually IN `groups`;
 * a group whose own `login_line` field happens to be missing coerces to
 * `false`, the same safe-default-hidden posture `loginLineEligible()` above
 * already applies. A table not present in `groups` at all (not yet known
 * to the aggregator) is simply absent from the returned map; floor.js's
 * own caller decides what "not yet known" should mean for such a table. */
export function loginLineVisibleTables(groups) {
  const out = {};
  for (const g of groups || []) {
    if (g && typeof g.table === "string") out[g.table] = !!g.login_line;
  }
  return out;
}

/** One stateful tracker per page load, one entry per seat key (callers use
 * the same `"<table>-<seat>"` convention as floor-markers.js's
 * createSeatGraceTracker()): remembers the exact moment a seat's OWN
 * transition from disconnected to connected happened. A seat already
 * connected on its VERY FIRST observation (page load, or a reload while
 * already logged in) gets `loginAtMs: null` -- the "no replay" rule,
 * handled by loginLineProgress()'s own null case above. A later, real login
 * mid-session gets the actual timestamp to animate from; logging out clears
 * it, so a later re-login gets its own fresh timestamp rather than the
 * stale one. */
export function createLoginLineTracker(nowFn = Date.now) {
  const state = new Map();
  return function track(key, connectedNow) {
    const now = nowFn();
    const prev = state.get(key);
    let loginAtMs;
    if (!prev) {
      loginAtMs = null;
    } else if (connectedNow && !prev.connectedNow) {
      loginAtMs = now;
    } else if (!connectedNow) {
      loginAtMs = null;
    } else {
      loginAtMs = prev.loginAtMs;
    }
    state.set(key, { connectedNow, loginAtMs });
    return { connected: connectedNow, loginAtMs };
  };
}

/** ONE projection of a
 * server-resolved (wall, s in metres) onto the floor canvas edge that wall unfolds
 * from -- floor-config.js's contract version (ROOM_UNFOLD per the wall layout,
 * dir -1 for front/left, centred end walls, left wall scaled 15.00 -> 15.90 m),
 * re-exported here so no second, diverging copy exists. */
export { wallAnchorToFloorPoint } from "./floor-config.js";

/** floor.js's own per-seat view of the layout data's
 * `groups[].persons[].wall_anchor` (fixed-wall mode only, additive --
 * `loginLineEligible()`'s own `"<table>-<seat>"` convention) -- a person
 * with no `wall_anchor` at all (even mode, or no `pos` yet) or a malformed
 * one contributes no entry, never a crash; `drawMarkersLook()`'s caller
 * then falls back to `nearestWallEdgePoint()` for that seat. */
export function wallAnchorByKey(groups) {
  const out = {};
  for (const g of groups || []) {
    if (!g || typeof g.table !== "string") continue;
    for (const p of g.persons || []) {
      const seat = seatFromPersonId(p && p.person);
      const wa = p && p.wall_anchor;
      if (seat == null || !wa || typeof wa.wall !== "string" || typeof wa.s_m !== "number") continue;
      out[`${g.table}-${seat}`] = { wall: wa.wall, sM: wa.s_m };
    }
  }
  return out;
}

/** The login line's physical stroke width, driven by
 * a round centimetre number (same "draft default, round metric number"
 * convention as floor-config.js's QR_CM/MARKER_R_M) through the SAME
 * PX_PER_M scale wallAnchorToFloorPoint() above uses -- so the floor
 * segment and the wall segment render at the identical physical width,
 * never two independently-tuned pixel numbers. */
export const LOGIN_LINE_WIDTH_CM = 5;

export function loginLineStrokeWidthPx(widthCm = LOGIN_LINE_WIDTH_CM, pxPerM = PX_PER_M) {
  return (widthCm / 100) * pxPerM;
}
