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
