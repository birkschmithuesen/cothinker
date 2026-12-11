// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Metres onto panorama pixels, from the room the pages receive (/wall/layout.json). As on the
// previous pages, a physical wall's metres span its LAST segment: a wall made of a strip and a
// front segment maps its whole width onto the front segment, the strip carries no metres.
import { phaseTimerBoxes, wifiQrBoxes, doorStairBoxes } from "./wall-separators.js";

export const WIFI_QR_SIZE_M = 1.2;
export const GOODBYE_QR_GAP_M = 0.1;

export function segmentsMOf(geometry, extra) {
  const out = {};
  for (const [wall, p] of Object.entries(geometry.physical)) {
    out[p.segment] = { width: p.width_m, height: p.height_m, wall, ...(extra ? extra(wall, p) : {}) };
  }
  return out;
}

export function wallBoxes(geometry) {
  const walls = geometry.walls;
  const allM = segmentsMOf(geometry);
  const endWalls = geometry.timer.walls.filter((name) => allM[name]);
  const timerWallsM = Object.fromEntries(
    endWalls.map((name) => [name, { width: allM[name].width, height: allM[name].height }]));
  const timerLayout = {
    positions: Object.fromEntries(endWalls.map((name) => [name, { ...geometry.timer.positions[name] }])),
    ring_radius: 0.14,
    digits_height: 0.22,
    max_height: 0.30,
  };
  // the QR plate on each end wall: centred; the second end wall's sits just under the hint line
  const wifiWallsM = Object.fromEntries(endWalls.map((name, i) => {
    const m = allM[name];
    const plate = { width: m.width, height: m.height, centerS: m.width / 2 };
    return [name, i === 0 ? plate : { ...plate, centerT: geometry.hint_t_m + 0.075, sizeM: 0.9 }];
  }));
  const goodbyeQrCentresS = (startS) => {
    const half = WIFI_QR_SIZE_M / 2;
    return [startS + half, startS + WIFI_QR_SIZE_M + GOODBYE_QR_GAP_M + half];
  };
  const goodbyeQrBoxes = (startS) => {
    const first = endWalls[0];
    if (!first) return [];
    return goodbyeQrCentresS(startS).map((centerS) =>
      wifiQrBoxes(walls, { [first]: { ...wifiWallsM[first], centerS } }, WIFI_QR_SIZE_M)[0]);
  };
  const obstacleWallsM = Object.fromEntries(
    Object.entries(segmentsMOf(geometry, (wall, p) => ({ door: p.door, stairs: p.stairs })))
      .filter(([, m]) => m.door || m.stairs)
      .map(([name, m]) => [name, { width: m.width, door: m.door, stairs: m.stairs }]));
  return {
    allM, endWalls, timerWallsM, timerLayout,
    timerBoxes: phaseTimerBoxes(walls, timerWallsM, timerLayout),
    wifiWallsM, wifiBoxes: wifiQrBoxes(walls, wifiWallsM, WIFI_QR_SIZE_M),
    goodbyeQrCentresS, goodbyeQrBoxes, obstacleWallsM,
    obstacleBoxes: doorStairBoxes(walls, obstacleWallsM),
  };
}
