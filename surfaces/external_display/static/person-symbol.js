// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { token } from "./token-colors.js";

export const SYMBOL_BLACK = token("surface");
export const SYMBOL_WHITE = token("ink");
// Symbol box edge / circle DIAMETER -- floor-markers.js: size = r * 1.05 = 0.525 * (2r).
// Its diagonal (0.742 x diameter) stays inside the rim's inner edge (0.94 x diameter).
export const SYMBOL_BOX_RATIO = 0.525;
// Rim width / circle diameter -- floor-markers.js: lineWidth = r * 0.12 = 0.06 * (2r).
export const SYMBOL_RIM_RATIO = 0.06;
export const SYMBOL_RIM_MIN_PX = 2;

/** Fill / rim / symbol colours for one seat, floor and wall alike. */
export function symbolColors(loggedIn, roleColor) {
  return loggedIn ? { fill: roleColor, rim: roleColor, fg: SYMBOL_WHITE }
                  : { fill: SYMBOL_BLACK, rim: roleColor, fg: roleColor };
}

export const SYMBOL_VISIBLE_BBOX = {
  "object-0": [6, 2, 18, 22],
  "object-1": [1, 1, 22, 22.59],
  "object-2": [1.25, 1, 22.75, 23],
  "object-3": [4, 4, 20, 20],
  "object-4": [1, 1, 23, 23],
};

export function symbolSvg(svgText, iconId, color) {
  const bb = SYMBOL_VISIBLE_BBOX[iconId];
  const cx = bb ? (bb[0] + bb[2]) / 2 : 12;
  const cy = bb ? (bb[1] + bb[3]) / 2 : 12;
  const vb = `${+(cx - 12).toFixed(3)} ${+(cy - 12).toFixed(3)} 24 24`;
  return svgText
    .replace(/<svg\b([^>]*)>/, (m, attrs) => {
      const a = attrs.replace(/\s(width|height|viewBox)="[^"]*"/g, "");
      return `<svg width="24" height="24" viewBox="${vb}"${a}>`;
    })
    .replace(/stroke="#0+"/g, `stroke="${color}"`)
    .replace(/fill="#0+"/g, `fill="${color}"`);
}

export function symbolDataUrl(svgText, iconId, color) {
  return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(symbolSvg(svgText, iconId, color));
}
