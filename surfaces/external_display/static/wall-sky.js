// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export function skyAlphaAtM(heightM, cfg) {
  const { SKY_BRIGHTNESS, SKY_FULL_HEIGHT_M, SKY_FADE_HEIGHT_M } = cfg;
  if (heightM <= SKY_FULL_HEIGHT_M) return SKY_BRIGHTNESS;
  if (SKY_FADE_HEIGHT_M <= 0) return 0;
  const fadeEnd = SKY_FULL_HEIGHT_M + SKY_FADE_HEIGHT_M;
  if (heightM >= fadeEnd) return 0;
  const t = (heightM - SKY_FULL_HEIGHT_M) / SKY_FADE_HEIGHT_M;
  return SKY_BRIGHTNESS * (1 - t);
}

/** `rgb(r,g,b)` (or `#rrggbb`) + an alpha -> an `rgba(...)` string, the one
 * place either colour shape is parsed for this layer. */
export function colorWithAlpha(color, alpha) {
  if (color.startsWith("#")) {
    const hex = color.slice(1);
    const six = hex.length === 3 ? hex.split("").map((c) => c + c).join("") : hex.padEnd(6, "0").slice(0, 6);
    const n = parseInt(six, 16) || 0;
    return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
  }
  const m = color.match(/rgba?\(([^)]+)\)/);
  const parts = m ? m[1].split(",").slice(0, 3).map((s) => s.trim()) : ["0", "0", "0"];
  return `rgba(${parts.join(", ")}, ${alpha})`;
}

/** The gradient's own 4 colour stops (offset 0..1 along `heightPx`), the
 * exact shape `paintSky()` below feeds `createLinearGradient().addColorStop`
 * -- pure, node-testable, same "two-root, min(1, ...)" clamp the reference
 * file's own `s`/`e` use (a sky taller than the canvas it is drawn into
 * must still produce valid 0..1 offsets, never throw). */
export function skyGradientStops(cfg, heightPx, pxPerM) {
  const fullPx = cfg.SKY_FULL_HEIGHT_M * pxPerM;
  const fadePx = cfg.SKY_FADE_HEIGHT_M * pxPerM;
  const s = heightPx > 0 ? Math.min(1, fullPx / heightPx) : 1;
  const e = heightPx > 0 ? Math.min(1, (fullPx + fadePx) / heightPx) : 1;
  const edge = Math.max(s, e);
  return [
    { offset: 0, alpha: cfg.SKY_BRIGHTNESS },
    { offset: s, alpha: cfg.SKY_BRIGHTNESS },
    { offset: edge, alpha: 0 },
    { offset: 1, alpha: 0 },
  ];
}

export function paintSky(ctx, width, height, cfg, pxPerM, color) {
  const g = ctx.createLinearGradient(0, 0, 0, height);
  for (const stop of skyGradientStops(cfg, height, pxPerM)) {
    g.addColorStop(stop.offset, colorWithAlpha(color, stop.alpha));
  }
  ctx.save();
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, width, height);
  ctx.restore();
}
