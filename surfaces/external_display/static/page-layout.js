// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// The room every page lays itself out in: fetched once from /wall/layout.json, which serves
// the instance's external-display/layout.json (or the generic default room). No page keeps
// a room of its own.
const token = new URLSearchParams(location.search).get("t") || "";
const reply = await fetch("/wall/layout.json?t=" + encodeURIComponent(token), { cache: "no-store" });
if (!reply.ok) throw new Error("layout.json: " + reply.status);

export const LAYOUT = await reply.json();
export const PX_PER_M = LAYOUT.px_per_m;
export const WALLS = LAYOUT.walls;            // panorama segments: { name, width, height } in px
export const PHYSICAL = LAYOUT.physical;      // physical walls, in metres
export const FLOOR = LAYOUT.floor;

const SEGMENT_PX = Object.fromEntries(WALLS.map((w) => [w.name, w.width]));

// The metres table the panorama helpers read (wall-separators.js, room-grid.js): one entry per
// physical wall, keyed by the name of its last segment, with the width that segment covers at
// PX_PER_M. `shiftM` is what the wall's earlier segments cover; a position measured from the
// physical wall's left edge loses it. The pages name the end walls "front" and "back".
export function segmentsM(extra) {
  const out = {};
  for (const [wall, p] of Object.entries(PHYSICAL)) {
    out[p.segment] = {
      width: SEGMENT_PX[p.segment] / PX_PER_M,
      height: p.height_m,
      shiftM: p.shift_m,
      wall,
      ...(extra ? extra(wall, p) : {}),
    };
  }
  return out;
}

export function zoneShifted(zone, shiftM) {
  return zone ? { s0: zone.s0 - shiftM, s1: zone.s1 - shiftM } : undefined;
}
