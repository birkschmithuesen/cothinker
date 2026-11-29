// CoThinker — the shared start-screen metre grid. Floor
// and wall both import this so the one pitch-to-pixel scale lives in exactly one
// place, never two hand-typed copies. Drawing is a pure function on a caller-owned
// canvas context -- called once at page load, never per frame/per poll (perf: a
// per-frame redraw is not needed at this resolution).
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// "floor 3710x2015px = 15.90x8.64m" -- the same scale
// floor-config.js's own PX_PER_M already uses for its table/chair layout, and
// cross-checked there against wall-config.js's WALLS table (right wall 3710 px
// wide at the same 233.3 px/m). Kept as its own constant here, not re-imported
// from floor-config.js, so wall.js (served from /wall/static/) never has to pull
// in a module written for the floor's own table-layout concern.
export const PX_PER_METRE = 233.3;

// Pitch 0.75 m, shared by
// floor and wall ("same pitch" in the accepted values) -- this stays the
// ONE place either reads it from (floor.js/wall.js both call gridPitchPx()
// below), never a second hand-typed 0.75 in either page.
//
// DEFAULT_GRID_COLOR's alpha
// was 0.4, making the wall grid visibly darker/thinner than the floor's
// (FLOOR_GRID_COLOR, fully opaque white) at the SAME line width -- full
// brightness for both is the accepted default now, matching floor-config.js's
// FLOOR_GRID_COLOR. DEFAULT_GRID_BRIGHTNESS is its own export (not just
// baked into the rgba() string) so wall-config.js/floor-config.js's own
// GRID_BRIGHTNESS Room Look field has a single numeric source,
// the same "one place" posture DEFAULT_GRID_M already has for the pitch.
export const DEFAULT_GRID_M = 0.75;
export const DEFAULT_GRID_BRIGHTNESS = 1;
export const DEFAULT_GRID_COLOR = `rgba(255, 255, 255, ${DEFAULT_GRID_BRIGHTNESS})`;
export const DEFAULT_GRID_WIDTH_PX = 4;

// the room-transition MOVING grid --
// the "FIRST" option (WebGL shader per surface, grid grows/accelerates into a
// tunnel ride before fading), gated behind the server's
// GRID_TRANSITION_ENABLED ("default off = flat colour as built"). These
// DEFAULT_GRID_TRANSITION_* exports are the ONE place every one of these
// numbers is a literal -- same "single source of truth" role
// DEFAULT_GRID_M/DEFAULT_GRID_BRIGHTNESS/DEFAULT_GRID_WIDTH_PX above already
// have, imported from here by the desk page slider defaults AND by
// resolveGridTransitionParams() below, never hand-typed a second time.
export const DEFAULT_GRID_TRANSITION_ENABLED = 0;
export const DEFAULT_GRID_TRANSITION_DURATION_S = 4;
export const DEFAULT_GRID_TRANSITION_SPEED = 1;
export const DEFAULT_GRID_TRANSITION_DIRECTION_DEG = 0;
export const DEFAULT_GRID_TRANSITION_FADE_IN_S = 0.5;
export const DEFAULT_GRID_TRANSITION_FADE_OUT_S = 1.5;
export const DEFAULT_GRID_TRANSITION_BRIGHTNESS = 1;
export const DEFAULT_GRID_TRANSITION_EASING = 0;

const GRID_TRANSITION_DEFAULTS = {
  GRID_TRANSITION_ENABLED: DEFAULT_GRID_TRANSITION_ENABLED,
  GRID_TRANSITION_DURATION_S: DEFAULT_GRID_TRANSITION_DURATION_S,
  GRID_TRANSITION_SPEED: DEFAULT_GRID_TRANSITION_SPEED,
  GRID_TRANSITION_DIRECTION_DEG: DEFAULT_GRID_TRANSITION_DIRECTION_DEG,
  GRID_TRANSITION_FADE_IN_S: DEFAULT_GRID_TRANSITION_FADE_IN_S,
  GRID_TRANSITION_FADE_OUT_S: DEFAULT_GRID_TRANSITION_FADE_OUT_S,
  GRID_TRANSITION_BRIGHTNESS: DEFAULT_GRID_TRANSITION_BRIGHTNESS,
  GRID_TRANSITION_EASING: DEFAULT_GRID_TRANSITION_EASING,
};

/** `cfg` (wall.js's/table.js's own CFG, already merged through
 * room-look-apply.js's mergeRoomLook()) -> every GRID_TRANSITION_* field,
 * each falling back to its own accepted default above when `cfg` is
 * missing, not an object, or carries `null`/a non-number for that key --
 * same "unset means the accepted default wins" posture every other Room
 * Look field already has (room_look.py's own module comment). Pure, no DOM:
 * the one place either surface resolves these numbers, so wall.js and
 * table.js can never read them two different ways. */
export function resolveGridTransitionParams(cfg) {
  const out = {};
  for (const key of Object.keys(GRID_TRANSITION_DEFAULTS)) {
    const v = cfg && typeof cfg === "object" ? cfg[key] : null;
    out[key] = typeof v === "number" && Number.isFinite(v) ? v : GRID_TRANSITION_DEFAULTS[key];
  }
  return out;
}

/** The desk's `GRID_TRANSITION_EASING` index (0/1/2, clamped/rounded) applied
 * to a 0..1 progress fraction (clamped) -- plain numeric curves, the
 * per-frame-uniform equivalent of motion-values.js's EASE_OUT/
 * EASE_INOUT_SINE named CSS keywords (those describe a CSS transition; a
 * WebGL uniform needs the curve actually evaluated at a given t). 0
 * accelerates (slow start, matching an "accelerates into a tunnel
 * ride"), 1 is linear, 2 decelerates. */
export function gridTransitionEase(index, t) {
  const x = Math.min(1, Math.max(0, t));
  const i = Math.round(index);
  if (i <= 0) return x * x;
  if (i === 1) return x;
  return 1 - (1 - x) * (1 - x);
}

/** The animation's own timeline, `elapsedS` seconds after it started:
 * `progress` is the eased 0..1 fraction through the acceleration ride
 * itself (clamped at 1 once the ride is over, so a caller's draw loop never
 * has to clamp by hand), `alpha` is the fade in/out envelope (0..1, ramping
 * up over GRID_TRANSITION_FADE_IN_S, holding at 1 through the ride, ramping
 * down over GRID_TRANSITION_FADE_OUT_S once the ride ends -- 0 immediately
 * if that duration is 0), and `done` is true only once both the ride and
 * the fade-out are over, the caller's one-shot stop signal. Pure, no
 * `performance.now()`/rAF of its own -- the caller (wall.js's/table.js's
 * DOM-dependent draw loop) supplies `elapsedS`. */
export function gridTransitionStateAt(elapsedS, params) {
  const rideS = Math.max(0.001, params.GRID_TRANSITION_DURATION_S);
  const fadeInS = Math.max(0, params.GRID_TRANSITION_FADE_IN_S);
  const fadeOutS = Math.max(0, params.GRID_TRANSITION_FADE_OUT_S);
  const t = Math.max(0, elapsedS);
  const rawProgress = Math.min(1, t / rideS);
  const progress = gridTransitionEase(params.GRID_TRANSITION_EASING, rawProgress);
  let alpha = fadeInS > 0 && t < fadeInS ? t / fadeInS : 1;
  if (t >= rideS) alpha = Math.min(alpha, fadeOutS > 0 ? Math.max(0, 1 - (t - rideS) / fadeOutS) : 0);
  return { progress, alpha, done: t >= rideS + fadeOutS };
}

/** The tunnel's own vanishing point, as an (x, y) bias in the shader's -1..1
 * uv space, from `directionDeg` (0 = straight ahead, the centred tunnel
 * every other angle shifts away from) -- `amount` caps how far off-centre a
 * full sideways direction (90/270 deg) can push it. Pure trig, shared by
 * wall.js's and table.js's own draw loop ("wall + phones"
 * scope) so the degrees-to-bias math is never re-derived by hand twice. */
export function gridTransitionVanishBias(directionDeg, amount = 0.6) {
  const rad = (directionDeg * Math.PI) / 180;
  return { x: Math.sin(rad) * amount, y: -Math.cos(rad) * amount };
}

/** `?grid_m=<metres>` -> pitch in px; absent or invalid keeps DEFAULT_GRID_M. */
export function gridPitchPx(params, fallbackM = DEFAULT_GRID_M) {
  const v = Number(params.get("grid_m"));
  const m = Number.isFinite(v) && v > 0 ? v : fallbackM;
  return m * PX_PER_METRE;
}

/** Paints a plain grid at `pitchPx` spacing from (0,0) into `ctx`, sized
 * `width` x `height`, `lineWidth` px thick (
 * the live "grid line width" control, default 1 unchanged). One draw call,
 * no state kept -- the caller decides when (startup, or an operator's live
 * control change) to call this.
 *
 * `offsetX`/`offsetY` (room's floor seam): shift the
 * vertical/horizontal line set by that many px before drawing -- default 0
 * keeps every existing caller's grid exactly as before, lines starting at
 * (0,0). Normalised into [0, pitchPx) first, so a caller (room-config.js's
 * roomGridOffset()) never has to pre-reduce a negative or over-pitch value
 * by hand. */
export function paintMetreGrid(ctx, width, height, pitchPx, color = DEFAULT_GRID_COLOR, lineWidth = 1,
                                offsetX = 0, offsetY = 0) {
  const ox = ((offsetX % pitchPx) + pitchPx) % pitchPx;
  const oy = ((offsetY % pitchPx) + pitchPx) % pitchPx;
  ctx.clearRect(0, 0, width, height);
  ctx.strokeStyle = color;
  ctx.lineWidth = lineWidth;
  ctx.beginPath();
  for (let x = ox; x <= width; x += pitchPx) {
    ctx.moveTo(x + 0.5, 0);
    ctx.lineTo(x + 0.5, height);
  }
  for (let y = oy; y <= height; y += pitchPx) {
    ctx.moveTo(0, y + 0.5);
    ctx.lineTo(width, y + 0.5);
  }
  ctx.stroke();
}

// ("corner grid", "fits now"): the room-start grid's own per-wall
// continuation -- lines running ALONG a wall continue the floor's own grid
// (floorGridLinesOnWallM()); height-lines are counted from EACH wall's own
// floor edge, not a shared top-anchored canvas origin, so the same real
// height lands at the same line at every corner even though front/back
// (4.29 m) and right/left (4.50 m) have different total heights and are
// top-aligned in one shared panoramic strip (wall-config.js TOP_ALIGN_WALLS).
//
// Mirrors floor-config.js's own ROOM_UNFOLD/wallAnchorToFloorPoint() geometry
// (front -> floor's own LEFT edge dir -1, right -> TOP dir +1, back -> RIGHT
// edge dir +1, left -> BOTTOM edge dir -1; the two end walls centred on the
// floor's own deeper edge, the left wall's own s scaled up to the floor's
// slightly wider 15.90 m edge) -- duplicated here, not re-imported, same
// "wall.js never pulls in a module written for the floor's own concern"
// posture PX_PER_METRE above already follows.
const END_WALL_WIDTH_M = 8.23;
const LEFT_WALL_WIDTH_M = 15.00;
const LONG_WALL_WIDTH_M = 15.90;    // the right wall's own width AND the floor's own width edge
const ROOM_DEPTH_M = 8.64;          // the floor's own depth edge (front/back's own floor edge)
const END_WALL_OFFSET_M = (ROOM_DEPTH_M - END_WALL_WIDTH_M) / 2;

/** `wall`'s own s-positions (metres from ITS OWN left edge) where a floor grid
 * line (pitch `pitchM`, starting at the floor's own origin corner, same
 * convention gridPitchPx()/paintMetreGrid() already use for the floor itself)
 * continues up onto that wall -- the inverse of floor-config.js's
 * wallAnchorToFloorPoint(), solved for s instead of for the floor point. Kept
 * to that wall's own [0, its real width] range only: a floor line landing
 * past a corner is the NEXT wall's own line to draw, never this one's. An
 * unknown wall name returns an empty list, never a crash. */
export function floorGridLinesOnWallM(wall, pitchM) {
  const out = [];
  if (wall === "front" || wall === "back") {
    const dir = wall === "front" ? -1 : 1;
    for (let t = 0; t <= ROOM_DEPTH_M + 1e-9; t += pitchM) {
      const s = dir === 1 ? t - END_WALL_OFFSET_M : ROOM_DEPTH_M - END_WALL_OFFSET_M - t;
      if (s >= -1e-9 && s <= END_WALL_WIDTH_M + 1e-9) out.push(s);
    }
    return out;
  }
  if (wall === "right" || wall === "left") {
    const wallWidthM = wall === "left" ? LEFT_WALL_WIDTH_M : LONG_WALL_WIDTH_M;
    const scale = LONG_WALL_WIDTH_M / wallWidthM;
    for (let x = 0; x <= LONG_WALL_WIDTH_M + 1e-9; x += pitchM) {
      const s = (wall === "right" ? x : LONG_WALL_WIDTH_M - x) / scale;
      if (s >= -1e-9 && s <= wallWidthM + 1e-9) out.push(s);
    }
    return out;
  }
  return out;
}

/** Every wall's own height-lines, counted from ITS OWN floor edge (k=0 is the
 * floor itself, at `wallHeightPx`; k=1 is `pitchM` metres above it; ...), in
 * that wall's own top-aligned pixel frame (y=0 is the top of the rendered
 * segment). Never a line above the real ceiling (y < 0) -- the SAME
 * `wallHeightPx`/`wallHeightM` ratio IS that wall's own px-per-metre scale,
 * so two walls of different real height get the same real-world heights at
 * different pixel positions, never the same pixel position for different
 * real heights (the acceptance rule: "gleiche Hoehen an jeder Ecke"). */
export function wallFootGridLinesPx(wallHeightPx, wallHeightM, pitchM) {
  const pxPerM = wallHeightPx / wallHeightM;
  const lines = [];
  for (let y = wallHeightPx; y >= -1e-9; y -= pitchM * pxPerM) lines.push(Math.max(0, y));
  return lines;
}

/** Paints the per-wall grid continuation above onto `ctx`, in the SAME
 * panoramic frame blackBars()/separatorPositions() use (x out of the full
 * ring, `topAlign` deciding whether a wall shorter than `referenceH` sits at
 * the top or bottom of its own strip, same flag wall-config.js's own
 * TOP_ALIGN_WALLS already is). `walls` is wall-config.js's own WALLS table
 * (name/width/height in PX, panorama order); `wallsM` is the matching real-
 * world metres table (e.g. wall-config.js's WIFI_QR_... per-wall metres data,
 * reused here for its width/height fields only -- the "one place sizes are
 * hand-typed" discipline every table in this file already follows). A wall
 * absent from `wallsM` (the panorama's own "strip" filler, the SAME physical
 * wall as "front") is skipped, never guessed. */
export function paintWallGrid(ctx, walls, wallsM, pitchM, referenceH, topAlign,
                              color = DEFAULT_GRID_COLOR, lineWidth = 1) {
  ctx.strokeStyle = color;
  ctx.lineWidth = lineWidth;
  ctx.beginPath();
  let x0 = 0;
  for (const w of walls) {
    const m = wallsM[w.name];
    if (m) {
      const y0 = topAlign ? 0 : referenceH - w.height;
      const sScale = w.width / m.width;
      for (const sM of floorGridLinesOnWallM(w.name, pitchM)) {
        const x = x0 + sM * sScale;
        ctx.moveTo(x + 0.5, y0);
        ctx.lineTo(x + 0.5, y0 + w.height);
      }
      for (const yLocal of wallFootGridLinesPx(w.height, m.height, pitchM)) {
        const y = y0 + yLocal;
        ctx.moveTo(x0, y + 0.5);
        ctx.lineTo(x0 + w.width, y + 0.5);
      }
    }
    x0 += w.width;
  }
  ctx.stroke();
}

// --- The moving-grid room-transition
// ride itself -- a plain <canvas>+WebGL shader, no three.js/no build step
// (the preferred option, not the star-ride fallback). Needs a real
// GL context, so (like wall-theme.js's/motion-tokens.js's own cssVar()-reading
// half) this part is exercised by hand/in a real browser, never the node
// harness above -- resolveGridTransitionParams()/gridTransitionEase()/
// gridTransitionStateAt()/gridTransitionVanishBias() above carry every bit of
// this feature's actual LOGIC in a form the node harness above DOES cover;
// everything below is thin GL plumbing around that pure math.

const TUNNEL_VERTEX_SRC = `
attribute vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`;

// Square (max(|x|,|y|)), not circular, rings -- a receding grid corridor, not
// a tunnel of circles, matching "grid" rather than inventing a new shape.
// `1.0 / d` is the classic tunnel-shader trick: distance from the vanishing
// point diverges there, so a constant on-screen speed in `t` reads as
// ACCELERATING motion toward the viewer as d shrinks, without a separate
// easing term inside the shader itself (uProgress, already eased by
// gridTransitionEase() on the JS side, just scrolls `t` linearly in time).
const TUNNEL_FRAGMENT_SRC = `
precision mediump float;
uniform vec2 uResolution;
uniform vec2 uVanish;
uniform float uProgress;
uniform float uSpeed;
uniform float uBrightness;
uniform float uPitch;
uniform vec3 uColor;
void main() {
  vec2 uv = (gl_FragCoord.xy / uResolution) * 2.0 - 1.0;
  uv.x *= uResolution.x / uResolution.y;
  uv -= uVanish;
  float d = max(abs(uv.x), abs(uv.y));
  float depth = 1.0 / max(d, 0.001);
  float t = depth * uPitch - uProgress * uSpeed * 12.0;
  float line = abs(fract(t) - 0.5) * 2.0;
  float edge = 1.0 - smoothstep(0.0, 0.15, line);
  float fall = clamp(1.0 - d * 0.35, 0.0, 1.0);
  float a = edge * fall * uBrightness;
  gl_FragColor = vec4(uColor * a, a);
}
`;

function compileShader(gl, type, src) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, src);
  gl.compileShader(shader);
  return shader;
}

function createTunnelProgram(gl) {
  const program = gl.createProgram();
  gl.attachShader(program, compileShader(gl, gl.VERTEX_SHADER, TUNNEL_VERTEX_SRC));
  gl.attachShader(program, compileShader(gl, gl.FRAGMENT_SHADER, TUNNEL_FRAGMENT_SRC));
  gl.linkProgram(program);
  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const aPos = gl.getAttribLocation(program, "aPos");
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
  return {
    program, aPos,
    uResolution: gl.getUniformLocation(program, "uResolution"),
    uVanish: gl.getUniformLocation(program, "uVanish"),
    uProgress: gl.getUniformLocation(program, "uProgress"),
    uSpeed: gl.getUniformLocation(program, "uSpeed"),
    uBrightness: gl.getUniformLocation(program, "uBrightness"),
    uPitch: gl.getUniformLocation(program, "uPitch"),
    uColor: gl.getUniformLocation(program, "uColor"),
  };
}

/** One frame of the tunnel ride onto `gl`, `loc` from createTunnelProgram()
 * above. `frame` carries everything that varies per frame (progress/alpha
 * already resolved by gridTransitionStateAt() on the caller's side) --
 * this function itself does no timing, no easing, just the GL calls, so
 * every actual decision stays in the pure functions above. */
function drawTunnelFrame(gl, loc, canvas, frame) {
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.useProgram(loc.program);
  gl.uniform2f(loc.uResolution, canvas.width, canvas.height);
  gl.uniform2f(loc.uVanish, frame.vanish.x, frame.vanish.y);
  gl.uniform1f(loc.uProgress, frame.progress);
  gl.uniform1f(loc.uSpeed, frame.speed);
  gl.uniform1f(loc.uBrightness, frame.brightness);
  gl.uniform1f(loc.uPitch, frame.pitch);
  gl.uniform3f(loc.uColor, frame.color[0], frame.color[1], frame.color[2]);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

/** Starts the moving-grid room-transition ride on `canvas` (its own WebGL
 * canvas, never the permanent 2D #room-grid one -- a canvas keeps whichever
 * context type first created on it for its whole lifetime). `cfg` is the
 * caller's own resolved Room Look config (wall.js's/table.js's CFG, already
 * merged through room-look-apply.js's mergeRoomLook()); `gridColor` is the
 * [r,g,b] (0..1 each) the lines render in -- the SAME accepted grid colour
 * the permanent grid uses, not a second colour field this change's list
 * never asked for. Returns `{stop()}`; calls `onDone()` once, either when
 * the ride+fade-out finishes on its own or when `stop()` is called first.
 * No GL context available (older/headless browser) -> calls `onDone()` at
 * once, same "never block the next thing" posture every other best-effort
 * visual feature in this repo already has. */
export function runGridTransition(canvas, cfg, gridColor = [1, 1, 1], { onDone, now, raf } = {}) {
  const nowFn = now || (() => performance.now());
  const rafFn = raf || ((cb) => requestAnimationFrame(cb));
  const params = resolveGridTransitionParams(cfg);
  const gl = canvas.getContext("webgl") || canvas.getContext("experimental-webgl");
  let stopped = false;
  const finish = () => { if (!stopped) { stopped = true; if (onDone) onDone(); } };
  if (!gl) { finish(); return { stop: finish }; }
  const loc = createTunnelProgram(gl);
  const vanish = gridTransitionVanishBias(params.GRID_TRANSITION_DIRECTION_DEG);
  const startMs = nowFn();
  function tick() {
    if (stopped) return;
    const elapsedS = (nowFn() - startMs) / 1000;
    const { progress, alpha, done } = gridTransitionStateAt(elapsedS, params);
    drawTunnelFrame(gl, loc, canvas, {
      vanish, progress, speed: params.GRID_TRANSITION_SPEED,
      brightness: params.GRID_TRANSITION_BRIGHTNESS * alpha, pitch: 18, color: gridColor,
    });
    if (done) { finish(); return; }
    rafFn(tick);
  }
  rafFn(tick);
  return { stop: finish };
}
