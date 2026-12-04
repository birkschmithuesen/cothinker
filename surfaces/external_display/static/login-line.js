// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { token } from "./token-colors.js";
import { PX_PER_M } from "./floor-config.js";

/** Each segment of the two-part draw-in (floor, then wall), in ms -- MUST 2:
 * "waechst ueber ca. 1.5 s". */
export const LOGIN_LINE_SEGMENT_MS = 1500;

/** The 5 seat-role colours (floor-markers.js's own mockup values) -- defined
 * HERE, not there, so wall.js can draw its login-line segment in the exact
 * same colour as the floor's without pulling in floor-markers.js's own
 * floor-config.js/floor-layout.js import chain just for 5 strings.
 * floor-markers.js re-exports this constant rather than redefining it, so
 * every existing import of `ROLE_COLORS` from there keeps working. */
export const ROLE_COLORS = ["signal", "muted", "accent", "ok", "warn"].map(token);

/** Standard cubic ease-in-out, clamped to [0, 1] -- slow at both ends, fast
 * through the middle, symmetric (0.5 -> 0.5). */
export function easeInOutLoginLine(t) {
  const c = Math.max(0, Math.min(1, t));
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

/** How far along the floor segment and the wall segment a login line is,
 * `elapsedMs` after the login moment. `null` means "already connected
 * before this page even started watching" (MUST 2: a page load never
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

export function loginLineRetract(elapsedMs, fromFraction = 1, segmentMs = LOGIN_LINE_SEGMENT_MS) {
  const from = Math.max(0, Math.min(1, fromFraction));
  if (elapsedMs == null || elapsedMs <= 0) return from;
  if (elapsedMs >= segmentMs) return 0;
  return from * (1 - easeInOutLoginLine(elapsedMs / segmentMs));
}

/** `workshop/persons.py`'s own "P<seat>" placeholder format (PERSONS =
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

export function loginLineEligible(groups) {
  const rows = [];
  for (const g of groups || []) {
    if (!g || !g.login_line) continue;
    for (const p of g.persons || []) {
      if (p && p.person && p.pos) {
        rows.push({ table: g.table, person: p.person, pos: p.pos, fading: !!p.fading,
                   loginAtMs: typeof p.login_at === "number" ? p.login_at : null });
      }
    }
  }
  return rows;
}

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
 * already logged in) gets `loginAtMs: null` -- MUST 2's "no replay",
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

export { wallAnchorToFloorPoint } from "./floor-config.js";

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

export const LOGIN_LINE_WIDTH_CM = 5;

export function loginLineStrokeWidthPx(widthCm = LOGIN_LINE_WIDTH_CM, pxPerM = PX_PER_M) {
  return (widthCm / 100) * pxPerM;
}
