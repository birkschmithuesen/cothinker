// CoThinker — wall mechanics sizes.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Mechanics, not aesthetics: colour and font rules live in wall-theme.css/js and never
// touch this file. Every flag here is overridable by a query parameter of
// the same name (e.g. ?TERM_FONT_PX=28), for on-site tuning.
import { separatorPositions, phaseTimerBoxes, wifiQrBoxes, doorStairBoxes } from "./wall-separators.js";
// motion-values.js, NOT motion-tokens.js -- this file has no DOM
// dependency of its own (multiple node harnesses import it in isolation) and
// motion-tokens.js's cssVar() needs getComputedStyle(document...), which does not exist
// under plain node. wall.js (always browser-run) still reads the DOM-aware MOTION/
// motion-patterns.js directly for its own .animate() calls; this file's WALL_CONFIG
// values only need the plain numbers, already re-overridable via its own query
// parameters below, so the live-CSS-override path is not needed here.
import { MOTION_MS } from "./motion-values.js";

// The venue's real format, from the venue's spec sheet.
// Ring order (panorama seen from inside, turning right): strip, front,
// right, back, left. This table is the ONLY place the venue's wall sizes
// may be hand-typed in wall*.js -- `REFERENCE_W`/`REFERENCE_H`, every separator position and every per-wall crop
// (`?wall=<name>`) are derived from it, never written out again.
//
// 1000-px walls are top-aligned in the 1050-px strip (the 50 px below stay
// black, wall-separators.js's blackBars). ASSUMPTION, not
// confirmed by the venue: `TOP_ALIGN_WALLS` is the one place to flip that to
// bottom-align once the venue answers.
export const WALLS = [
  { name: "strip", width: 284, height: 1000 },
  { name: "front", width: 1635, height: 1000 },
  { name: "right", width: 3710, height: 1050 },
  { name: "back", width: 1920, height: 1000 },
  { name: "left", width: 3500, height: 1050 },
];
export const TOP_ALIGN_WALLS = true;

export const REFERENCE_W = WALLS.reduce((sum, w) => sum + w.width, 0);
export const REFERENCE_H = Math.max(...WALLS.map((w) => w.height));
export const SEPARATOR_X = separatorPositions(WALLS);

// The wall layout's binding `timer` block is the
// source of truth for the timer, hand-typed here like WALLS above -- this file is the
// only place either may be hand-typed (browser JS has no filesystem access to read the
// reference file at runtime). Keep both in sync with the wall layout
// by hand.
// TIMER_WALLS_M is front/back's own metres width/height (that file's `walls.<name>`);
// front/back only is deliberate -- the `timer` block's `only_on`, "never on long walls".
export const TIMER_WALLS_M = {
  front: { width: 8.23, height: 4.29 },
  back: { width: 8.23, height: 4.29 },
};
// TIMER_LAYOUT is that file's `timer` block verbatim (minus `only_on`/`form`, which
// `TIMER_WALLS_M`'s own front/back-only keys and wall.js's ring+digits markup already
// express structurally).
//
// Front's `s` is 1.75; an older value was 6.7725. wall_layout.py's own TIMER
// dict carries the same contract (front's timer moved from s 6.7725 to 1.75,
// since G1 moved to s 6.0), and this file's hand-typed copy must match it.
export const TIMER_LAYOUT = {
  positions: { front: { s: 1.75, t: 1.05 }, back: { s: 1.7575, t: 1.05 } },
  ring_radius: 0.14,
  digits_height: 0.22,
  max_height: 0.30,
};
export const TIMER_BOXES = phaseTimerBoxes(WALLS, TIMER_WALLS_M, TIMER_LAYOUT);

// Wi-Fi QR on the wall: every physical wall's
// own real width/height (the wall layout's `walls` block, same transcription
// discipline as TIMER_WALLS_M above) plus `centerS`, the centre of that wall's
// own USABLE s-range ("usable" in the same file) -- front/right have no
// exclusion, left's centre sits in the segment clear of the stair offset.
//
// The door wall's QR goes ABOVE the
// door, not merely clear of it. The wall layout's door is s0=3.515/s1=4.715
// (centre 4.115) and 2.80 m tall against the wall's own 4.29 m height, so the
// headroom above it runs t=0 (ceiling) .. 1.49 m (door top). `back`'s own
// `centerT`/`sizeM` centre a 0.9 m QR (still > the 0.6 m) plus its label
// stack (heading above, SSID/"PW " lines below, wall.js) inside that 1.49 m
// strip, never over the door itself.
//
// The long-wall QR covered group places, so the
// Wi-Fi QR sits on the END walls only (front + back); right/left dropped. The
// grid's per-wall metres (WALL_SIZES_M below) keep all four walls.
export const WIFI_WALLS_M = {
  front: { width: 8.23, height: 4.29, centerS: 4.115 },
  back: { width: 8.23, height: 4.29, centerS: 4.115, centerT: 0.675, sizeM: 0.9 },
};
// Physical size of every wall in metres -- paintWallGrid()'s width/height source
// (used to be WIFI_WALLS_M, which now lists only the QR walls).
export const WALL_SIZES_M = {
  front: { width: 8.23, height: 4.29 },
  right: { width: 15.90, height: 4.50 },
  back: { width: 8.23, height: 4.29 },
  left: { width: 15.00, height: 4.50 },
};
export const WIFI_QR_SIZE_M = 1.2;
export const WIFI_QR_BOXES = wifiQrBoxes(WALLS, WIFI_WALLS_M, WIFI_QR_SIZE_M);

// "Goodbye" shows exactly TWO QR side by side on
// the FRONT wall, right next to the stairs (area s ~1.4 m .. ~3.5 m), instead of the
// newsletter QR at all four Wi-Fi spots. Same height/size/plate as the
// front Wi-Fi QR (WIFI_WALLS_M.front + WIFI_QR_SIZE_M, buildWifiQrInstance());
// only the horizontal centres (metres from the front wall's left edge) differ.
// Two 1.2 m plates need 2.4 m, a bit more than the 1.4..3.5 m area: the left plate's
// edge stays clear of the stairs at 1.4 m, the pair runs to ~3.9 m with a 0.1 m gap.
// Tune here.
// The pair is derived from ONE live-tunable
// number, the LEFT EDGE of the left plate (WALL_CONFIG.GOODBYE_QR_START_S_M, Room
// Look slider "Goodbye QR start s (m)"); the right plate follows at GOODBYE_QR_GAP_M.
// goodbyeQrCentresS(1.4) == the old fixed [2.0, 3.3].
export const GOODBYE_QR_START_S_M_DEFAULT = 1.4;
export const GOODBYE_QR_GAP_M = 0.1;
export function goodbyeQrCentresS(startS) {
  const half = WIFI_QR_SIZE_M / 2;
  return [startS + half, startS + WIFI_QR_SIZE_M + GOODBYE_QR_GAP_M + half];
}
export function goodbyeQrBoxes(startS) {
  return goodbyeQrCentresS(startS).map((centerS) =>
    wifiQrBoxes(WALLS, { front: { ...WIFI_WALLS_M.front, centerS } }, WIFI_QR_SIZE_M)[0]);
}
export const NEWSLETTER_QR_FRONT_S_M = goodbyeQrCentresS(GOODBYE_QR_START_S_M_DEFAULT);

// a term's font growth in px (at REFERENCE_H) above TERM_FONT_PX. Grows from
// the 2nd mention on: weight 1 -> 0, weight 2 -> one step; capped at
// TERM_WEIGHT_CAP_PX, both scaled by TERM_GROWTH_FACTOR. Pure, so node can test it.
export function termGrowthExtraPx(weight, cfg) {
  const step = cfg.TERM_WEIGHT_STEP_PX * cfg.TERM_GROWTH_FACTOR;
  const cap = cfg.TERM_WEIGHT_CAP_PX * cfg.TERM_GROWTH_FACTOR;
  return Math.min(cap, step * Math.max(0, (weight || 0) - 1));
}
export const GOODBYE_QR_ITEMS = [
  { key: "newsletter", url: "https://example.org/newsletter" },
  { key: "results", url: "https://example.org/results" },
];
export const GOODBYE_QR_BOXES = goodbyeQrBoxes(GOODBYE_QR_START_S_M_DEFAULT);

// The door and stairs zones
// (the wall layout's own `walls.<name>.door`/`.stairs`, the SAME `{s0, s1}`
// metres the server's `WALLS_M`/`exclusion_zones_m()` already
// carries for GROUP placement) -- hand-typed here like TIMER_WALLS_M/
// WIFI_WALLS_M above, so wall.js can keep a term off them too (today only a
// group is kept out of these).
export const OBSTACLE_WALLS_M = {
  back: { width: 8.23, door: { s0: 3.515, s1: 4.715 } },
  left: { width: 15.00, stairs: { s0: 0.0, s1: 1.35 } },
};
export const OBSTACLE_BOXES = doorStairBoxes(WALLS, OBSTACLE_WALLS_M);

// The QR's own payload -- default EMPTY = no element at all, same "nobody has
// decided the final content yet" posture as MOTTO_TEXT below (a WIFI: string
// is venue-specific and not invented here).
export const WIFI_QR_TEXT = "";

// The on-wall labels next to the QR -- a static
// "Wi-Fi" heading (wall.js, not here: it never changes, so it is not a
// configurable text), the network name and the password shown in the clear
// so a guest can type it by hand if the camera scan fails. Same "empty =
// nobody has set it yet, no line at all" posture as WIFI_QR_TEXT/MOTTO_TEXT.
export const WIFI_SSID_TEXT = "";
export const WIFI_PASSWORD_TEXT = "";

export const WALL_CONFIG = {
  POLL_MS: 2000,
  // Values from the one motion token library's pure data module
  // (motion-values.js), not a local literal -- still overridable per-key by a query
  // parameter of the same name (readOverrides() below), unchanged.
  GLIDE_MS: MOTION_MS.glide,
  FADE_IN_MS: MOTION_MS.termAppear,
  SEAM_MARGIN_PX: 600,
  MAX_STEP_DEG: 2.0,

  TERM_FONT_PX: 22,
  GROUP_FONT_PX: 34,
  GROUP_DIAMETER_PX: 48,
  TERM_WEIGHT_STEP_PX: 2,     // +2 px (x TERM_GROWTH_FACTOR) per mention from the 2nd on 
  TERM_WEIGHT_CAP_PX: 12,     // capped at +12
  // A theme anchor names a whole cluster of
  // terms, so its label reads clearly larger than a plain term label (font
  // FAMILY/weight are an aesthetic choice, Unbounded/800 via wall-theme.css's
  // own --theme-label-font/-weight; the size itself is a mechanics constant,
  // scaled the same H/REFERENCE_H way as TERM_FONT_PX/GROUP_FONT_PX above).
  // 30 still read too close to a term's own 22 px
  // from across the room -- 36 px is the chosen value.
  THEME_LABEL_FONT_PX: 36,
  // "Minimum distance between two labels = one line height" --
  // resolveOverlaps()'s own `padding` option
  // (wall-repel.js). 26.4 = TERM_FONT_PX (22, above) * 1.2, wall-theme.css's
  // own line-height ratio (its `.wall-hint`/body text rules) -- reused here
  // rather than inventing a second one just for cytoscape labels, which carry
  // no CSS line-height of their own. A plain literal, not a cross-reference
  // to TERM_FONT_PX above: this object is a single literal, built before any
  // of its own keys exist to read back (same reason TIMER_BOXES/WIFI_QR_BOXES
  // above are derived OUTSIDE their own source objects, not inside one).
  TERM_LABEL_GAP_PX: 26.4,   // at REFERENCE_H

  QUOTE_MAX_LANES: 4,
  QUOTE_SPEED_PX_S: 60,       // at REFERENCE_W; one revolution is always REFERENCE_W/speed = 128 s
  QUOTE_GAP_PX: 480,
  QUOTE_FONT_PX: 44,          // at REFERENCE_H
  QUOTE_MIN_FONT_PX: 28,

  POSTER_FADE_MS: MOTION_MS.poster,  // fade in when ready, fade out on withdrawal
  POSTER_TITLE_FONT_PX: 20,   // at REFERENCE_H; at most 2 lines, cut with "…"
  // black outline width around poster titles, in em (wall-theme.css
  // .wall-poster-title); 0 = outline and soft shadow off. Room Look slider.
  POSTER_TITLE_STROKE_EM: 0.03,
  // The client's own copy of the
  // poster's u-half-width, independent of `wall.params.poster_half_u` -- that wire
  // field is only ever sent `if self.poster_slot:` (the server), which left
  // the poster's own obstacle math (computeRepelTargets()) AND whether a poster is
  // shown at all (updatePosters()) silently dependent on that unrelated rollout
  // flag. The server's own POSTER_HALF_U (0.0125, own-term SLOT
  // skipping, server-side only, untouched) is scaled by the same ~1.4x the poster's
  // own render box gets below (POSTER_DV_TOP/POSTER_DV_BOTTOM) -- "bigger poster"
  // means its own obstacle grows with it. `?POSTER_HALF_U=0` is
  // the mutation-kill lever (no poster ever shown).
  POSTER_HALF_U: 0.0175,
  // The rendered poster read too large against the
  // projector image. The exclusion box it still reserves
  // (POSTER_HALF_U above / POSTER_DV_TOP/POSTER_DV_BOTTOM in wall.js) is
  // deliberately left alone by THIS factor -- own-term slot skipping (server-side
  // wall_layout.POSTER_HALF_U/POSTER_V_RANGE) stays exactly as designed. Only the
  // image fitted inside the client's own box (wall.js's posterSize(), via
  // wall-repel.js's posterFitSize()) shrinks by this extra factor. `?POSTER_SHRINK=1`
  // is the mutation-kill lever (reproduces the old, unshrunk size) -- 1 is a normal
  // nonzero override, no
  // ALLOW_ZERO entry needed.
  POSTER_SHRINK: 0.8,

  // Term overlap relaxation (dot+label boxes, cylinder-periodic,
  // groups fixed -- wall-repel.js). REPEL_ITERATIONS=0 is the
  // documented mutation-kill lever for the no-overlap test (?REPEL_ITERATIONS=0
  // disables it entirely; every other override below stays "> 0 or ignored").
  REPEL_ITERATIONS: 300,
  REPEL_MAX_PX: 400,          // at REFERENCE_H; a term may never drift further from its anchor
  // Once repelling alone hits that REPEL_MAX_PX
  // cap for several terms of the SAME group at once (still crowded right outside
  // its own circle), they switch to an even spread on a ring this far past the
  // circle's own edge, instead of staying clamped at the cap (still liable to end
  // up between two seats again, repel's own job for a lone clamped term).
  TERM_RING_MARGIN_PX: 20,

  // The thin line at every wall boundary (SEPARATOR_X,
  // above). SEPARATOR_WIDTH_PX=0 is its own mutation-kill lever, same
  // shape as REPEL_ITERATIONS=0 above -- it switches the separator layer off
  // without touching the positions it would otherwise draw at.
  SEPARATOR_WIDTH_PX: 2,      // at REFERENCE_W

  // Mouse pan/zoom, default ON: the page always PAINTS the
  // fixed full-ring view on load regardless of this flag -- nothing pans or zooms by
  // itself -- so the default stays safe even for an unattended projection output. The
  // flag exists for the one case that still needs it: an operator who wants the
  // projection output to have no live mouse/wheel/keyboard listener AT ALL (so a stray
  // mouse near the server can never move the picture), set with `?interactive=0`.
  INTERACTIVE: 1,

  // The wall's own half of "switch everything to
  // instant" (the other half is prefers-reduced-motion, read directly in wall.js --
  // a query parameter cannot reach that OS-level signal, and OS-level reduced-motion
  // cannot reach an operator who wants the SAME room instant for a reason that is
  // not their own accessibility setting, e.g. a tech run-through). 0 is
  // normal motion, same "off by default, > 0 turns it on" shape as INTERACTIVE
  // above; `?INSTANT_MODE=1` for the one case that needs it.
  INSTANT_MODE: 0,

  // The four-step band at the bottom
  // edge. STEPS_BAND_V0 is the top of its reserved v-range -- the quote ring's own
  // documented range is "0.81-0.98", so
  // 0.98-1.0 is free of every existing element (groups/terms/quotes/separators) and
  // this band is the first thing to ever use it.
  STEPS_BAND_V0: 0.98,
  STEPS_FONT_PX: 18,            // at REFERENCE_H; quiet by design (goal: never disrupt the room)

  // An earlier version placed the hint line in the quiet bottom band
  // (HINT_BAND_V0 0.955, HINT_FONT_PX 16px grey); the placement below
  // replaces that: the hint is needed at the TOP, readable from the circles, not reusing the quiet
  // STEPS_BAND_V0 posture. Kept as one definition, not two, so no reader of
  // this file sees a value that silently gets overwritten further down.

  // The motto line's two sizes -- quiet during normal operation,
  // larger only during arrival (reuses body[data-wall-empty], wall.js's existing
  // "no term has ever existed" signal -- no second arrival detector).
  MOTTO_FONT_PX: 28,             // at REFERENCE_H, normal operation
  MOTTO_ARRIVAL_FONT_PX: 64,     // at REFERENCE_H, arrival only
  MOTTO_V: 0.08,                 // top margin placement, v fraction of H

  // The wall's own master timer
  // for the whole phase (first use: the interview step; built as its own reusable component
  // so discussion/feedback can reuse it unchanged once those steps exist).
  // Plain text next to the steps band, no colour/motion decisions of its own.
  // PHASE_MAX_S mirrors the hub Table's interview_max_s default (the server
  // HubConfig, 1080 s / 18 min) --
  // duplicated here deliberately: wall.py runs as its own process, with no access to a
  // table's hub config, so this is a wall-side display default, not a second source of
  // truth for the actual limit.
  PHASE_MAX_S: 1080,

  // The collapsed master timer's own ring+digits row --
  // digits font size at REFERENCE_H, same "digits_height (0.22 m) converted
  // via the shared front/back wall height" arithmetic buildPhaseTimerInstance()
  // used to inline per-wall (front/back share the same TIMER_WALLS_M height,
  // so one shared constant loses nothing) -- now a named, overridable flag
  // instead, same posture as every other *_FONT_PX above.
  PHASE_TIMER_FONT_PX: TIMER_LAYOUT.digits_height * (1000 / TIMER_WALLS_M.front.height),

  // An empty chair-circle seat's own disc diameter --
  // smaller than a logged-in person's dot (14 px, wall.js's own node.person
  // style), subordinate to it, same "diameter flag" convention as
  // GROUP_DIAMETER_PX above.
  SEAT_DIAMETER_PX: 12,

  // The wall layout's `group_circle.person_disc_radius`:
  // a logged-in person's own disc on the wall, in metres -- wall.js converts it through
  // the one metres->px scale (room-grid.js's PX_PER_METRE). Was a fixed 14 px (~0.03 m).
  // Keep in sync with the wall layout by hand, like TIMER_LAYOUT above.
  PERSON_DISC_RADIUS_M: 0.17,

  // How long the discussion-step cluster-layout reveal
  // glide takes -- the token (motion-values.js), not a literal, so this file's
  // own token-lint stays clean; still overridable like every other flag
  // here (?CLUSTER_TRANSITION_MS=15000) for tuning within the
  // "~10-15 s" range.
  CLUSTER_TRANSITION_MS: MOTION_MS.clusterTransition,

  // The hint line, TOP of the canvas and readable
  // from the circles -- never the
  // quiet bottom-band posture STEPS_BAND_V0/STEPS_FONT_PX use above. HINT_FONT_PX is
  // close to GROUP_FONT_PX (the wall's other large label), not the steps band's
  // quiet 18px.

  // HINT_BAND_V0 no longer places the
  // hint line -- it stays only as the term vertical-clamp margin (wall.js
  // computeRepelTargets). The line itself sits at the wall layout's
  // `hint_line.t` (0.6 m from the wall's TOP edge, every wall): HINT_T_M is the
  // CENTRE of the text line, in metres (room-grid.js's PX_PER_METRE at
  // REFERENCE_H). HINT_FONT_PX x1.5 (30 -> 45); HINT_SIZE_FACTOR multiplies it
  // (Room Look slider). Both live-tunable through room-look.json.
  HINT_BAND_V0: 0.02,
  HINT_FONT_PX: 45,
  HINT_T_M: 0.6,
  HINT_SIZE_FACTOR: 1.0,
  // Goodbye QR pair's left edge (front wall,
  // metres from its left edge) and the front-wall legend's left inset (metres) --
  // both Room Look sliders. LEGEND_FRONT_S_M 1.8 == the old fixed 358 px.
  GOODBYE_QR_START_S_M: GOODBYE_QR_START_S_M_DEFAULT,
  LEGEND_FRONT_S_M: 1.8,

  // The hint line must still fit on the narrowest physical wall
  // (a ?wall=<name> crop, as narrow as 284 px -- wall-separators.js's own comment) without
  // ever overflowing it -- never below this floor (same floor-not-ceiling posture as
  // QUOTE_MIN_FONT_PX above), and never using more than this fraction of the current
  // render width W (not REFERENCE_W: a per-wall crop's W already IS that wall's own
  // native width, so fitting to W handles the narrow case with no separate WALLS lookup).
  HINT_MIN_FONT_PX: 10,
  HINT_MAX_WIDTH_FRAC: 0.92,

  // The Wi-Fi join QR's own minimum on-wall size
  // (at least ~60 cm wide) -- 233.3 px/m is the same floor/wall
  // metre-to-pixel scale room-grid.js's own PX_PER_METRE and
  // floor-config.js's own PX_PER_M both already use at REFERENCE_H, scaled
  // like every other size flag here by H/REFERENCE_H in wall.js. Kept as
  // its own inline literal rather than importing room-grid.js (this file
  // has no DOM dependency of its own and several node harnesses import it
  // in isolation -- see the file's own header comment above; an
  // import here would pull canvas-only room-grid.js code into every one of
  // them). WIFI_QR_V is its own vertical centre, v fraction of H -- the
  // arrival scene shows nothing else (applyGlided's own
  // before-first-Go clamp blanks groups/terms/steps/timer entirely), so
  // this value only has to clear the hint band at the very top
  // (HINT_BAND_V0 0.02) and the steps band at the very bottom
  // (STEPS_BAND_V0 0.98), never an actual on-screen element.
  WIFI_QR_WIDTH_PX: Math.round(0.6 * 233.3),
  WIFI_QR_V: 0.4,

  // The wall's own grid
  // line thickness (same `GRID_PITCH` as the floor -- room-grid.js's shared
  // DEFAULT_GRID_M, "same pitch" per the accepted values, not duplicated
  // here) and alpha, dimmer than the floor's fully-opaque line.
  WALL_GRID_WIDTH_PX: 4,
  WALL_GRID_ALPHA: 0.4,

  // The room-start grid's brightness/line-width/
  // pitch, now live-tunable from the desk's 'Room look' popup, driving wall
  // AND floor together (room-look-apply.js's own ROOM_LOOK_FIELDS, merged
  // generically into whichever page's CFG already carries the key).
  // `null` (never a real literal) -- WALL_GRID_ALPHA/WALL_GRID_WIDTH_PX
  // above (and room-grid.js's own ?grid_m= pitch default) already own the
  // page's own accepted default + ?wgrid_a=/?grid_w= query override; a real
  // number here would permanently shadow that existing path the moment
  // wall.js's applyGridControl() checks `typeof CFG.GRID_BRIGHTNESS ===
  // "number"` (true even with nothing ever set). `null` keeps this field
  // readable as "has the desk's Room Look popup actually touched this",
  // same contract every other Room Look field in this object already has
  // for ITS OWN "unset" state -- the difference here is that THIS field's
  // "default" lives in a different, older field entirely, not in this one.
  GRID_BRIGHTNESS: null,
  GRID_LINE_WIDTH_PX: null,
  GRID_PITCH_M: null,

  // The moving-grid room-transition
  // ride -- same `null` "unset, room-grid.js's own DEFAULT_GRID_TRANSITION_*
  // wins" posture as the trio just above, read via
  // room-grid.js's resolveGridTransitionParams() rather than a hardcoded
  // fallback inline (unlike GRID_BRIGHTNESS/GRID_LINE_WIDTH_PX/GRID_PITCH_M,
  // this field has no OLDER accepted-default constant of its own to fall
  // back to -- DEFAULT_GRID_TRANSITION_* IS that constant).
  GRID_TRANSITION_ENABLED: null,
  GRID_TRANSITION_DURATION_S: null,
  GRID_TRANSITION_SPEED: null,
  GRID_TRANSITION_DIRECTION_DEG: null,
  GRID_TRANSITION_FADE_IN_S: null,
  GRID_TRANSITION_FADE_OUT_S: null,
  GRID_TRANSITION_BRIGHTNESS: null,
  GRID_TRANSITION_EASING: null,

  // 'SKY': a gradient from the top edge of every wall, full brightness for
  // its own height then a linear fade to 0 -- own layer, wall.js's
  // paintSky() (wall-sky.js). SKY_COLOR (a string) is NOT here, it is its
  // own override below (skyColor()), same posture as MOTTO_TEXT/mottoText().
  SKY_BRIGHTNESS: 0.7,
  SKY_FULL_HEIGHT_M: 0.3,
  SKY_FADE_HEIGHT_M: 1.5,

  // "Readable from ~3 m (text cap
  // height >= 0.08 m)". Front/back are 4.29 m tall at their own native 1000 px
  // (TIMER_WALLS_M/WALLS above -- front/back render at REFERENCE_H's own scale
  // under the default full-ring view, no separate wall-specific factor needed,
  // same simplification TERM_FONT_PX/GROUP_FONT_PX already make), so 1 px here
  // is ~1/233 m. A sans-serif cap height is roughly 0.7x the font-size, so 30 px
  // (~0.129 m font-size -> ~0.09 m cap height) clears the 0.08 m floor with
  // margin.
  LEGEND_FONT_PX: 30,

  // The wall GRAPH's own RELATIVE
  // FACTORS for the desk's Room Look popup -- the server's own
  // comment on these same names has the full rationale (1.0 = this
  // file's own accepted default, unchanged; "_FACTOR" suffix marks a
  // multiplier, never an absolute value like every flag above). Living
  // here as the ACCEPTED (neutral) default, read fresh at every call site
  // that already reads the value it scales, so mergeRoomLook() needs no
  // special-casing -- a Room Look override simply replaces the 1.0, the
  // exact same generic rule every other field in this object already uses.
  TERM_FONT_FACTOR: 1.0,
  THEME_FONT_FACTOR: 1.0,
  // Terms grow visibly from the 2nd mention -- default 3.0,
  // the desk's Room Look slider default follows (the desk page's RL_WALL_DEFAULTS).
  TERM_GROWTH_FACTOR: 3.0,
  EDGE_PERSON_WIDTH_FACTOR: 1.0,
  EDGE_PERSON_OPACITY_FACTOR: 1.0,
  EDGE_THEME_WIDTH_FACTOR: 1.0,
  EDGE_THEME_OPACITY_FACTOR: 1.0,
  RING_MARGIN_FACTOR: 1.0,
  LABEL_GAP_FACTOR: 1.0,
  CLOUD_WIDTH_FACTOR: 1.0,
  PERSON_SYMBOL_FACTOR: 1.0,
  // The Room Look poster-size slider -- multiplies the
  // RENDERED poster's own fitted size (POSTER_HALF_U/POSTER_SHRINK above, consumed by
  // wall.js's posterSize()/wall-repel.js's posterFitSize()), never
  // wall_layout.py's server-side POSTER_HALF_U obstacle constant (which has no
  // slider) -- a size-like factor, never ALLOW_ZERO, same rule
  // every other factor field above follows).
  POSTER_SIZE_FACTOR: 1.0,
  // Room Look feedback group: the anonymous speaker dot
  // diameter (reference px, scaled by H/REFERENCE_H like before), its line width
  // (screen px) and line opacity -- absolute values, accepted defaults unchanged.
  // Clearance (reference px, scaled by
  // H/REFERENCE_H) every frozen poster and goodbye QR plate keeps from a feedback
  // term, theme anchor or speaker dot -- the obstacle box is grown by this much.
  FEEDBACK_POSTER_CLEAR_PX: 16,
  FEEDBACK_SPEAKER_DOT_PX: 10,
  FEEDBACK_SPEAKER_LINE_WIDTH_PX: 1,
  FEEDBACK_SPEAKER_LINE_OPACITY: 0.7,
};

// The steps band's own labels, in order. Index matches the layout data's `workshop_step` field (0 = Interviews); content,
// not a numeric mechanics flag, so (like WALLS above) not run through readOverrides().
export const WORKSHOP_STEPS = ["1 Interviews", "2 Sort + Setting", "3 Prologue", "4 Release"];

// The motto line's text. Default EMPTY = hidden -- the wording is up to
// the instance, which sets it via `?MOTTO_TEXT=`.
export const MOTTO_TEXT = "";

// The role-finding cue's own literal wording -- EN, regardless of the
// wall's own `--language` (the DE/EN split is for OTHER wall-visible strings, not this
// one). Content, not a mechanics flag, same posture as WORKSHOP_STEPS/
// MOTTO_TEXT above -- not run through readOverrides().
export const HINT_TEXT_ROLLE_FINDEN = "We introduce each other.";

const ALLOW_ZERO = new Set([
  "REPEL_ITERATIONS", "INTERACTIVE", "SEPARATOR_WIDTH_PX", "POSTER_HALF_U",
  "WALL_GRID_ALPHA", "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M",
  // Same ALLOW_ZERO reasoning as room_look.py's own set for
  // these three factor fields -- a flat growth curve or a fully transparent
  // edge is a real, usable state, not a broken one.
  "TERM_GROWTH_FACTOR", "EDGE_PERSON_OPACITY_FACTOR", "EDGE_THEME_OPACITY_FACTOR",
  // positions in metres: 0 (the wall's own top/left edge) is a real place.
  "HINT_T_M", "GOODBYE_QR_START_S_M", "LEGEND_FRONT_S_M",
  "FEEDBACK_SPEAKER_LINE_OPACITY",
  "POSTER_TITLE_STROKE_EM",   // 0 = outline off, a real state
]);
// This flag is spelled lowercase, unlike every other
// mechanics flag here -- `?interactive=0` is one of the query param names this
// module reads that is not the exact CFG key, along with the
// reference file's own lowercase sky/grid names.
const ALIASES = {
  interactive: "INTERACTIVE",
  wgrid_a: "WALL_GRID_ALPHA",
  grid_w: "WALL_GRID_WIDTH_PX",
  sky_i: "SKY_BRIGHTNESS",
  sky_h: "SKY_FULL_HEIGHT_M",
  sky_f: "SKY_FADE_HEIGHT_M",
};

function readOverrides(params) {
  const out = { ...WALL_CONFIG };
  for (const key of Object.keys(WALL_CONFIG)) {
    const queryName = Object.keys(ALIASES).find((a) => ALIASES[a] === key) || key;
    if (!params.has(queryName)) continue;  // absent must stay the default, never read as 0
    const v = Number(params.get(queryName));
    const ok = ALLOW_ZERO.has(key) ? Number.isFinite(v) && v >= 0 : Number.isFinite(v) && v > 0;
    if (ok) out[key] = v;
  }
  return out;
}

export function wallConfig(params) {
  return readOverrides(params);
}

// MOTTO_TEXT is a string, not one of WALL_CONFIG's numeric mechanics
// flags, so it gets its own tiny override -- same contract as readOverrides() (absent
// stays the default), except an explicit `?MOTTO_TEXT=` (empty) is itself a valid
// override: the operator must be able to hide the line again without reloading
// without the parameter at all.
export function mottoText(params) {
  return params.has("MOTTO_TEXT") ? params.get("MOTTO_TEXT") : MOTTO_TEXT;
}

// SKY_COLOR is a string, not one of WALL_CONFIG's numeric
// mechanics flags -- same tiny-override contract as mottoText() above
// (absent stays the default), gated by the same #hex/rgb()/rgba() shape
// ops_state.py's GRID_COLOR_RE already validates server-side (this is a
// client-only query override, never sent anywhere unescaped, so a looser
// gate here only risks a silently-ignored bad value, not an injection).
//
// There is no hardcoded hex literal in THIS file (the
// accepted default moved to wall-theme.css's --sky-color /
// wall-theme.js's own SKY_COLOR export, "mechanics, not aesthetics" --
// same move already made for SEPARATOR_COLOR). This file
// stays DOM-free (several node harnesses import it in isolation, see this
// file's own header comment), so it cannot read a CSS custom property
// itself -- `fallback` is the caller's job now, always wall-theme.js's own
// SKY_COLOR in the real page (wall.js).
const SKY_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9.,\s%]+\))$/;
export function skyColor(params, fallback) {
  const v = params.get("sky_c") || params.get("SKY_COLOR");
  return v && SKY_COLOR_RE.test(v) ? v : fallback;
}

// Same override contract as mottoText() above --
// an explicit `?WIFI_QR_TEXT=` (even empty) is itself a valid override, so the
// venue tech can set/clear the real Wi-Fi payload live without a reload-free
// code change.
export function wifiQrText(params) {
  return params.has("WIFI_QR_TEXT") ? params.get("WIFI_QR_TEXT") : WIFI_QR_TEXT;
}

// Same contract as wifiQrText() above, for the two
// label lines next to the QR.
export function wifiSsidText(params) {
  return params.has("WIFI_SSID") ? params.get("WIFI_SSID") : WIFI_SSID_TEXT;
}
export function wifiPasswordText(params) {
  return params.has("WIFI_PASSWORD") ? params.get("WIFI_PASSWORD") : WIFI_PASSWORD_TEXT;
}
