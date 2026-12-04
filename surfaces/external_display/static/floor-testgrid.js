// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { token } from "./token-colors.js";
import { colorWithAlpha } from "./wall-sky.js";
import { CANVAS_W, CANVAS_H } from "./floor-config.js";

const params = new URLSearchParams(location.search);
const num = (name, fallback) => {
  const v = Number(params.get(name));
  return Number.isFinite(v) && v > 0 ? v : fallback;
};
const GRID_PX = num("grid_px", 100);
const MARKER_PX = num("marker_px", 60);
const GRID_COLOR = colorWithAlpha(token("ink"), 0.5);
const MARKER_COLOR = token("ok");

function drawCalibration() {
  const canvas = document.createElement("canvas");
  canvas.id = "floor-calibration";
  canvas.width = CANVAS_W;
  canvas.height = CANVAS_H;
  Object.assign(canvas.style, {
    position: "absolute", left: "0", top: "0", width: CANVAS_W + "px", height: CANVAS_H + "px",
    pointerEvents: "none", zIndex: "1000",
  });
  const g = canvas.getContext("2d");

  g.strokeStyle = GRID_COLOR;
  g.lineWidth = 1;
  g.beginPath();
  for (let x = 0; x <= CANVAS_W; x += GRID_PX) { g.moveTo(x + 0.5, 0); g.lineTo(x + 0.5, CANVAS_H); }
  for (let y = 0; y <= CANVAS_H; y += GRID_PX) { g.moveTo(0, y + 0.5); g.lineTo(CANVAS_W, y + 0.5); }
  g.stroke();

  g.strokeStyle = MARKER_COLOR;
  g.lineWidth = 4;
  const corners = [[0, 0], [CANVAS_W, 0], [0, CANVAS_H], [CANVAS_W, CANVAS_H]];
  for (const [cx, cy] of corners) {
    g.beginPath();
    g.moveTo(cx - MARKER_PX, cy);
    g.lineTo(cx + MARKER_PX, cy);
    g.moveTo(cx, cy - MARKER_PX);
    g.lineTo(cx, cy + MARKER_PX);
    g.stroke();
  }

  const midX = CANVAS_W / 2;
  g.strokeStyle = MARKER_COLOR;
  g.lineWidth = 6;
  g.beginPath();
  g.moveTo(midX, 160);
  g.lineTo(midX, 20);
  g.moveTo(midX - 30, 70);
  g.lineTo(midX, 20);
  g.lineTo(midX + 30, 70);
  g.stroke();
  g.fillStyle = MARKER_COLOR;
  g.font = "bold 48px sans-serif";
  g.textAlign = "center";
  g.textBaseline = "alphabetic";
  g.fillText("FRONT WALL", midX, 210);

  document.body.appendChild(canvas);
}

drawCalibration();
