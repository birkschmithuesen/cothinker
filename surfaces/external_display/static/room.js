// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { ROOM_W, ROOM_H, ROOM_FLOOR_RECT, ROOM_WALL_NAMES, roomTransform } from "./room-config.js";

const params = new URLSearchParams(location.search);
const token = params.get("t") || "";
const PROJECTION = params.get("mode") === "projection";

function withToken(path, extra) {
  const p = new URLSearchParams();
  if (token) p.set("t", token);
  for (const [k, v] of Object.entries(extra || {})) p.set(k, String(v));
  const q = p.toString();
  return q ? `${path}?${q}` : path;
}

const root = document.getElementById("room");
root.style.width = ROOM_W + "px";
root.style.height = ROOM_H + "px";

function addIframe(src, w, h, transformCss) {
  const f = document.createElement("iframe");
  f.src = src;
  f.width = w;
  f.height = h;
  f.scrolling = "no";
  f.tabIndex = -1;
  f.style.position = "absolute";
  f.style.left = "0px";
  f.style.top = "0px";
  f.style.width = w + "px";
  f.style.height = h + "px";
  f.style.border = "0";
  f.style.transformOrigin = "0 0";
  f.style.transform = transformCss;
  root.appendChild(f);
  return f;
}

// The floor, centred, at its own real size -- no crop, no rotation.
addIframe(withToken("/floor", {}), ROOM_FLOOR_RECT.width, ROOM_FLOOR_RECT.height,
          `translate(${ROOM_FLOOR_RECT.x}px, ${ROOM_FLOOR_RECT.y}px)`);

const panels = ROOM_WALL_NAMES.map((name) => {
  const t = roomTransform(name);
  const src = withToken("/wall", { wall: name, w: t.width, h: t.height, mode: "projection" });
  addIframe(src, t.width, t.height, t.css);
  return { name, ...t };
});

function fitToWindow() {
  if (PROJECTION) {
    root.style.transform = "none";
    return;
  }
  const scale = Math.min(window.innerWidth / ROOM_W, window.innerHeight / ROOM_H);
  root.style.transformOrigin = "0 0";
  root.style.transform = `scale(${scale})`;
}
root.style.transformOrigin = "0 0";
fitToWindow();
if (!PROJECTION) window.addEventListener("resize", fitToWindow);

// Test hook, same posture as wall.js's window.wallDebug / floor.js's window.floorDebug.
window.roomDebug = {
  size: () => ({ w: ROOM_W, h: ROOM_H }),
  panels: () => panels.map((p) => ({ name: p.name })),
};
