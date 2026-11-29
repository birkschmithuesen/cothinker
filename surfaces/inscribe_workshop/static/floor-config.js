// CoThinker — floor projection: mechanics sizes for /floor/.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Mechanics, not aesthetics: colours and fonts stay in wall-theme.css/wall-theme.js
// and are reused as-is (floor.js reads the same CSS custom properties through the
// same <link>) -- never forked into a second colours/fonts file here. Every flag
// below is overridable by a query parameter of the same name, same convention as
// wall-config.js's WALL_CONFIG/readOverrides() (ALLOW_ZERO/ALIASES included).
import { gridPositions, optimizedPositions } from "./floor-layout.js";
// personWallSM() below converts a person's own panorama `u` into a
// metre offset along their group's wall -- REFERENCE_W is the one px/metre
// scale (with PX_PER_M) the whole panorama shares, same constant
// that wall_layout.py's REFERENCE_W_PX is meant to match. wall-config.js has no DOM
// side effects at module load (it is already imported into a bare Node
// harness by that same test), so this is safe to import into floor.js too.
import { REFERENCE_W } from "./wall-config.js";

// The venue's plain floor canvas: 4 projectors, the media server does the
// warp/blend, we deliver one flat image -- same model as the wall's
// REFERENCE_W/REFERENCE_H (wall-config.js).
export const CANVAS_W = 3710;
export const CANVAS_H = 2015;

// Dimensions come from the venue's dimension sheet.
// Floor 15.90 x 8.64 m on the pixel canvas above -> one uniform scale for
// the whole room. Cross-checked against wall-config.js's own
// WALLS table, built from the SAME venue sheet: the side walls' 4.50 m
// projection height is 1050 px there (1050/4.50 = 233.33) and the left
// wall's 15.00 m run is 3500 px there (3500/15.00 = 233.33) -- the identical
// scale, verified against the live WALLS table, not just typed here twice. Every
// table/chair/margin size below is given in METRES and derived into px
// through this one constant -- never a second, separately hand-typed px
// constant (same "one place sizes are hand-typed" discipline as
// wall-config.js's own WALLS comment).
export const PX_PER_M = 233.3;
export const ROOM_WIDTH_M = 15.90;
export const ROOM_HEIGHT_M = 8.64;

const px = (m) => Math.round(m * PX_PER_M);

export const TABLE_COUNT = 8;

// The 4x2 grid's
// table numbering, in ring order matching the wall ring's own direction so
// floor and wall numbering agree -- top row left-to-right (1-4), bottom row
// right-to-left (5-8), so table 4/5 and table 8/1 are ring neighbours, a
// proper ring, not two independent rows. Exported as its OWN list -- the
// one place this numbering lives; any per-table map (e.g. a start-role-per-table
// map) should import RING_ORDER instead of re-deriving the ring order a second
// time. No such map is wired up here.
export const RING_ORDER = [1, 2, 3, 4, 8, 7, 6, 5];

// The wall ring's home-angle offset: wall_layout.py's home_angles() default
// and the server's --ring-offset-deg CLI default are both 0.0, so the
// deployed value is 0.0 and is used here. An older note claiming 33 deg is
// stale and not carried into the code.
export const RING_OFFSET_DEG = 0.0;

// ASSUMPTION: the floor's orientation relative to the front wall is still
// not known (the venue sheet gives the room's footprint, not which way it
// faces). Kept as its OWN knob, separate from RING_OFFSET_DEG (which only
// has to match the wall's own ring phase so table N's floor circle faces
// table N's wall point) -- the venue tech can turn this one once they
// measure which way the room actually faces, without touching the
// wall-matching phase at all. Keep ?calibrate=1 live until this is answered.
export const RING_ORIENTATION_DEG = 0.0;

// Corrected mapping (the floor login line used to run to the wrong wall):
// the floor-edge <-> wall mapping for the room-start grid (room-grid.js) and for
// wallAnchorToFloorPoint() below -- which wall sits against which floor edge, and
// which way that wall's own s-axis (the wall layout's "s = metres along the wall
// ... from the wall's LEFT edge as seen from inside the room") runs along that
// edge. This is the ONLY place that mapping is encoded; the composite "Abwicklung"
// render and wallAnchorToFloorPoint() are its
// only readers, so fixing a wrong guess is a one-edit change here, nothing
// downstream to touch.
//
// `floorEdge` names the floor's own edge this wall is folded out from ("top" =
// the floor's y=0 row, "bottom" = y=CANVAS_H, "left" = x=0, "right" = x=CANVAS_W).
// `dir` is +1 when the wall's own s=0 sits at the floor edge's own coordinate 0
// (same corner as the floor's origin), -1 if it is mirrored. The previous
// all-dir+1 table here was an unconfirmed ASSUMPTION ("the simplest guess");
// measured against the wall layout's own floor coordinates (x = 0 front wall
// ... 15.90 back/door wall, y = 0 right long wall ... 8.64 left long wall) and
// a direct check, it was wrong for front and left;
// this is now the CONFIRMED mapping, not a guess.
export const ROOM_UNFOLD = {
  strip: { floorEdge: "left", dir: -1 },
  front: { floorEdge: "left", dir: -1 },
  right: { floorEdge: "top", dir: 1 },
  back: { floorEdge: "right", dir: 1 },
  left: { floorEdge: "bottom", dir: -1 },
};

// The two end walls (front/back) are narrower than the floor's own depth edge
// they unfold onto (8.23 m wall vs. 8.64 m floor edge) and sit CENTRED on it, same
// "projected end wall, centred on the room width" note the wall layout's own
// `walls.front`/`walls.back` carry -- half the slack on each side.
// Exported: room-config.js's own endWallRoomX() needs these
// SAME two numbers to keep wall.js's /room-mode group/person/term/login-line
// positions on front/back consistent with this file's own wallAnchorToFloorPoint()
// below, rather than a second, hand-typed copy.
export const END_WALL_WIDTH_M = 8.23;
export const END_WALL_OFFSET_M = (ROOM_HEIGHT_M - END_WALL_WIDTH_M) / 2;

// The left wall is 15.00 m, 0.90 m short of the floor's own 15.90 m width edge --
// room.html stretches its own s-axis to fill that edge anyway (the wall layout's
// own groups[].note: "left wall s scaled by 15.00/15.90"), so a wall-anchor's s in
// metres along the REAL wall is scaled up by this factor before it lands on the
// floor. The right wall's real width already equals the floor's width edge
// (15.90 m both), so it needs no such scale (scale 1, the ROOM_WIDTH_M default
// below never applies to it).
const LEFT_WALL_WIDTH_M = 15.00;

/** `wall`'s own anchor at `sM` metres along its own s-axis (the wall layout's "s
 * = metres along the wall ... from the wall's LEFT edge as seen from inside the
 * room") -> the point on the FLOOR canvas where that wall is unfolded from, per
 * ROOM_UNFOLD above -- `{ edge, x, y }` in the SAME px space `canvasW`/`canvasH`
 * describe (unit-agnostic like login-line.js's nearestWallEdgePoint(), so a node
 * test can hand it metres-as-px for a direct, no-scale-factor comparison against
 * the wall layout's own numbers). `wall` not in ROOM_UNFOLD at all -> `null`,
 * never a crash (the caller falls back to nearestWallEdgePoint(), the "even"
 * mode's own projection, unchanged).
 *
 * The two end walls (front/back) are centred on the floor's own depth edge
 * (END_WALL_OFFSET_M); the two long walls (right/left) run the FULL width edge,
 * the left wall's own s additionally scaled up to fill it (LEFT_WALL_WIDTH_M vs.
 * ROOM_WIDTH_M) since room.html stretches that wall's atlas over the wider floor
 * edge. Checked against reference values:
 * G1 -> (0, 4.32), G2/3/4 -> x 5.47/9.77/14.07 on the top edge, G5 -> (15.90,
 * 6.68), G6/7/8 -> x 10.53/6.23/1.93 on the bottom edge. */
export function wallAnchorToFloorPoint(wall, sM, canvasW, canvasH) {
  const spec = ROOM_UNFOLD[wall];
  if (!spec) return null;
  const scaleX = canvasW / ROOM_WIDTH_M;
  const scaleY = canvasH / ROOM_HEIGHT_M;
  if (spec.floorEdge === "left" || spec.floorEdge === "right") {
    const tM = spec.dir === 1 ? END_WALL_OFFSET_M + sM : ROOM_HEIGHT_M - END_WALL_OFFSET_M - sM;
    return { edge: spec.floorEdge, x: spec.floorEdge === "left" ? 0 : canvasW, y: tM * scaleY };
  }
  const wallWidthM = wall === "left" ? LEFT_WALL_WIDTH_M : ROOM_WIDTH_M;
  const scale = ROOM_WIDTH_M / wallWidthM;
  const sScaledM = spec.dir === 1 ? sM * scale : ROOM_WIDTH_M - sM * scale;
  return { edge: spec.floorEdge, x: sScaledM * scaleX, y: spec.floorEdge === "top" ? 0 : canvasH };
}

// For floor.js's login-line draw-in: each
// table's own wall anchor (wall name + s in metres from that wall's own left
// edge) -- the SAME numbers the server's GROUP_WALL_S_M already
// renders the group onto on the live wall (that file's own transcription of
// the wall layout's "groups" table), typed once more here, pinned equal to the
// live Python by a cross-check, same "pin the copy
// against the source" discipline as VENUE_B_POSITIONS_M above -- the floor's own
// login line must end where the group ACTUALLY sits on the wall today, not where
// a newer, not-yet-synced revision of the wall layout would place it.
// Every group but G5
// moved off the even spread above -- pinned equal to the server's
// GROUP_WALL_S_M by a node cross-check, change numbers
// there first.
export const TABLE_WALL_S_M = {
  1: ["front", 6.0],
  2: ["right", 5.47],
  3: ["right", 9.77],
  4: ["right", 14.07],
  5: ["back", 6.4725],
  6: ["left", 3.766],
  7: ["left", 7.573],
  8: ["left", 11.379],
};

/** One path from the seat, along the floor edge below the wall person, straight up to the person: the
 * floor segment of a seat's login line used to end at the GROUP's own fixed
 * wall anchor (TABLE_WALL_S_M), while the wall segment (wall.js's
 * updateLoginLines()) starts at the PERSON's own live ring position (pos.u)
 * two different x's, so the two halves never actually met (the wall stroke
 * sits at the person's x ... the floor stroke ends at wall_anchor.s_m ... the
 * two ends differ). This converts the SAME person.pos.u wall.js already
 * anchors on into metres along the group's own wall (REFERENCE_W/PX_PER_M is
 * the one px/metre scale the whole panorama shares, so the group's own fixed
 * anchor PLUS the person's angular offset from its group's own CURRENT ring
 * angle -- never the frozen home_deg, the ring may have drifted it, same
 * live anchor wall.js's own person node already sits at -- lands exactly on
 * that live x), ready to feed into wallAnchorToFloorPoint() alongside the
 * group's own wall name. Wraps the delta into [-0.5, 0.5) first (same
 * shortest-path convention as wall_layout.py's signed_delta_deg(), just in
 * `u` units) so a group sitting right on the panorama seam (u near 0/1)
 * never produces a wild, wrapped-around metre offset. */
export function personWallSM(groupSM, groupAngleDeg, personU) {
  let deltaU = personU - groupAngleDeg / 360;
  deltaU -= Math.round(deltaU);
  return groupSM + deltaU * REFERENCE_W / PX_PER_M;
}

export const RING_CENTER_X = CANVAS_W / 2;
export const RING_CENTER_Y = CANVAS_H / 2;

// Table diameter, venue sheet default 1.6 m.
export const TABLE_DIAMETER_M = 1.6;
export const TABLE_DIAMETER_PX = px(TABLE_DIAMETER_M);

// The chairs, drawn as a second, fainter ring around each table (floor.js).
// Venue sheet default 3.0 m across.
export const CHAIR_RING_DIAMETER_M = 3.0;
export const CHAIR_RING_DIAMETER_PX = px(CHAIR_RING_DIAMETER_M);
export const CHAIR_RING_ALPHA = 0.35;

// Geometry correction (overrides the earlier table-based text): the table is gone from this layout, only a
// chair circle remains, people sit closer together. ASSUMPTION (not yet
// confirmed on site): the circle's own diameter -- named so it reads as an
// assumption, not a measured venue number like TABLE_DIAMETER_M above.
//
// The earlier 2.4 m diameter is gone, replaced by the accepted "chair circle radius = chair
// position" of 0.65 m (CHAIR_R_M below) -- this constant now only feeds that
// radius, never read directly for drawing.
export const CHAIR_CIRCLE_DIAMETER_M = 1.3;
export const CHAIR_CIRCLE_DIAMETER_PX = px(CHAIR_CIRCLE_DIAMETER_M);

// The seat marker (role colour + object icon + seat number, floor-markers.js):
// diameter, INSIDE the chair circle -- in front of each chair, not on the
// chair circle itself. Independent of TABLE_DIAMETER_M/CHAIR_RING_DIAMETER_M
// above: those two still serve the old ?look=ring rendering only, the
// marker layer never reads them.
export const MARKER_DIAMETER_M = 0.5;
export const MARKER_DIAMETER_PX = px(MARKER_DIAMETER_M);

// The marker geometry was originally left open (to be decided in a separate
// room/floor session); the accepted values close that: `MARKER_R_M` now sits
// BEHIND the chair (further from the group centre than the chair circle,
// not inside it) -- the QR/object symbol moved outward, from 0.66 m to
// 1.35 m. `CHAIR_R_M` is the chair-circle's own RADIUS, independent of
// CHAIR_CIRCLE_DIAMETER_M's diameter (still derived from it, but a venue
// session may move one without the other) -- still each wired through the
// SAME override mechanism as every other size in this file
// (readOverrides()/ALIASES below), now the accepted default rather than a
// draft guess.
export const MARKER_R_M = 1.35;
export const MARKER_R_PX = px(MARKER_R_M);
export const CHAIR_R_M = CHAIR_CIRCLE_DIAMETER_M / 2;
export const CHAIR_R_PX = px(CHAIR_R_M);

// The QR plate's physical size (50 cm, superseding an earlier 40 cm draft). In
// CENTIMETRES, the unit the venue tech printing/cutting the plate actually
// thinks in, like WALL_MARGIN_M's own metres convention.
export const QR_CM = 50;
export const QR_PX = px(QR_CM / 100);

// --- Room Look defaults: every number
// below is the EXACT default from the reference file's own `P` slider
// array, ported here as the one place floor.js/floor-markers.js read them
// (never a second hand-typed copy); each is wired through readOverrides()/
// ALIASES below under the reference's own lowercase query-param name, so it
// can still be overridden live by URL exactly like every other size in
// this file. ---

// The warm light pool per group (floor-markers.js's drawLightPool()):
// radius and brightness, now their OWN config entries -- previously the
// radius silently reused CHAIR_R_PX and brightness was a hardcoded 0.45
// inside drawLightPool() itself.
export const LIGHT_RADIUS_M = 2.1;
export const LIGHT_RADIUS_PX = px(LIGHT_RADIUS_M);
export const LIGHT_BRIGHTNESS = 1.0;

// The chair-circle's own outline (floor-markers.js's drawChairRingLine()):
// white, `RING_ALPHA` opacity, `RING_WIDTH_PX` thick -- a plain geometry
// line, not the per-seat role-coloured arc that was removed (that stays
// removed; this is a different, single-colour circle).
export const RING_ALPHA = 0.55;
export const RING_WIDTH_PX = 4;

// The chair position mark per seat (floor-markers.js's drawChairMark()): a
// bright, soft-edged rectangle ON the chair circle, rotated to face the
// group centre (the OPPOSITE facing from the QR/object marker, which faces
// outward for the seated person to read) -- width/height/brightness/feather,
// plus its own warm-white colour. In CENTIMETRES like QR_CM above (the
// reference file's own chair_w_cm/chair_h_cm/chair_f_cm convention).
export const CHAIR_MARK_WIDTH_CM = 45;
export const CHAIR_MARK_HEIGHT_CM = 45;
export const CHAIR_MARK_WIDTH_PX = px(CHAIR_MARK_WIDTH_CM / 100);
export const CHAIR_MARK_HEIGHT_PX = px(CHAIR_MARK_HEIGHT_CM / 100);
export const CHAIR_MARK_BRIGHTNESS = 0.6;
export const CHAIR_MARK_FEATHER_CM = 6;
export const CHAIR_MARK_FEATHER_PX = px(CHAIR_MARK_FEATHER_CM / 100);
export const CHAIR_MARK_COLOR = "rgb(255, 236, 210)";

// The "one big circle" is
// really the ELLIPSE `big_ring` block of the wall layout file --
// a 1 m soft band around the room, not a hard-stroked gold circle. Geometry
// and colour below are its own numbers verbatim: centreline half-axes
// (BIG_RING_A_M along x/long side, BIG_RING_B_M along y), BAND_WIDTH_M added
// on BOTH axes equally to get the inner/outer edges (4.9+/-0.5 = 5.4/4.4,
// 3.3+/-0.5 = 3.8/2.8 -- matches the block's own `band.outer`/`band.inner`
// exactly), CORE_COLOR at the centreline fading to EDGE_COLOR at either band
// edge. FEATHER_M (how far PAST the inner/outer edge the band keeps fading
// to nothing) and INNER_FILL_FACTOR (the "inner fill at 30-40% of ring
// brightness" -- the reference's own "already bright, dim inner glow" wording reads as
// a smaller fraction, no exact number given for either in the block) are
// NOT in that block -- the block only says "edges: feathered (soft
// gradient)" and gives no metres; these two are chosen
// defaults (not invented geometry, just a starting point to correct
// live without a redeploy, same posture as every Room Look slider below).
export const BIG_RING_A_M = 4.9;
export const BIG_RING_B_M = 3.3;
export const BIG_RING_BAND_WIDTH_M = 1.0;
export const BIG_RING_FEATHER_M = 0.15;
export const BIG_RING_BRIGHTNESS = 1.0;
// Two ring variants have SEPARATE inner fills -- 14 % and 38 %
// of the ring brightness. BIG_RING_INNER_FILL_FACTOR is the first value,
// BIG_RING_INNER_FILL_FACTOR_Q8 the second; both are Room Look sliders.
export const BIG_RING_INNER_FILL_FACTOR = 0.14;
export const BIG_RING_INNER_FILL_FACTOR_Q8 = 0.38;
// the ring fades in on entry over this many seconds; 0 = instant.
export const BIG_RING_FADE_IN_S = 2.0;
export const BIG_RING_CORE_COLOR = "#FFD9A0";
export const BIG_RING_EDGE_COLOR = "#E0A050";

// The permanent floor grid backdrop (the #floor-grid canvas,
// floor.js): pitch, line alpha and line width, now the accepted defaults
// instead of room-grid.js's own generic 1 m/1 px/0.4-alpha fallback. The
// PITCH is shared infrastructure (room-grid.js's own DEFAULT_GRID_M, the one
// place both floor and wall read it from, so both show the "same pitch") -- only the per-surface
// alpha/colour/width live here, since floor and wall deliberately differ
// there (floor fully opaque white, wall dimmer, see wall-config.js).
export const FLOOR_GRID_ALPHA = 1.0;
export const FLOOR_GRID_WIDTH_PX = 4;
export const FLOOR_GRID_COLOR = "rgba(255, 255, 255, 1)";

// The room-start grid's brightness/line-width/
// pitch, now live-tunable from the desk's 'Room look' popup, driving wall
// AND floor together -- ONE generic field name both FLOOR_CONFIG and
// wall-config.js's WALL_CONFIG carry (room-look-apply.js's own
// ROOM_LOOK_FIELDS merges whichever key a page's CFG already has).
// `null` (never a real literal) -- FLOOR_GRID_ALPHA/FLOOR_GRID_WIDTH_PX
// above (and room-grid.js's own ?grid_m= pitch default) already own this
// page's own accepted default + ?grid_a=/?grid_w= query override; a real
// number here would permanently shadow that existing path the moment
// floor.js's applyGridControl() checks `typeof CFG.GRID_BRIGHTNESS ===
// "number"` (true even with nothing ever set). `null` keeps this field
// readable as "has the desk's Room Look popup actually touched this" --
// same reasoning wall-config.js's own WALL_CONFIG.GRID_BRIGHTNESS comment
// gives.
export const GRID_BRIGHTNESS = null;
export const GRID_LINE_WIDTH_PX = null;
export const GRID_PITCH_M = null;

// A seat's marker reverts to showing its login QR only after staying
// disconnected this long -- a brief
// reconnect/screen-lock must not flash the QR. Seconds, since nothing here
// is measured in metres. 5 s: the
// earlier 15 s draft read as "the project has no content" for too long.
export const RECONNECT_GRACE_S = 5;

// "Table complete": once every seat of a group
// is connected at once, that group's warm light pool brightens in a single
// ~2 s pulse, then SETTLES and stays at the brightened level -- not a
// repeating pulse. `TABLE_COMPLETE_PULSE_MS` is the one-shot pulse's own
// duration; `TABLE_COMPLETE_BRIGHTEN` is how much brighter the settled
// light pool gets afterwards (added to the base light intensity, 0..1 scale).
export const TABLE_COMPLETE_PULSE_MS = 2000;
export const TABLE_COMPLETE_BRIGHTEN = 0.35;

// The clear floor edge the chair ring's OUTER edge must keep -- a margin to
// the room's own wall, not to the table. Venue sheet default 1.0 m. Still
// used by the alternative ?layout=grid preset below, kept at its own,
// unchanged value (a later change only replaces the ELLIPSE
// default, not this preset).
export const FLOOR_MARGIN_M = 1.0;
export const FLOOR_MARGIN_PX = px(FLOOR_MARGIN_M);

// The ellipse default is
// gone. The default layout is now computed by floor-layout.js's
// maxMinLayout() -- place all 8 tables so the SMALLEST centre-to-centre
// distance between any two is as LARGE as possible, subject to this margin
// to every wall (measured from the chair ring's OUTER edge, same convention
// FLOOR_MARGIN_M used). Its own flag, independent of FLOOR_MARGIN_M (which
// the ?layout=grid preset still uses unchanged) -- the two presets are
// allowed to disagree on how much margin they want. Named and overridden in
// METRES, unlike every
// other size here -- the venue tech turning this knob thinks in metres, not
// a pre-multiplied px number; converted to px at the point of use in
// floorPositions() below, through the one PX_PER_M scale.
export const WALL_MARGIN_M = 0.5;

// Alternative 4x2 grid preset (?layout=grid): same table/chair sizes and
// margin, evenly filling the same margin-inset rect from its own corner
// instead of a ring. Exposed as its own named preset so the two can be
// compared by the same layout math rather than a second, hand-typed guess
// (see minClearDistancePx() in floor-layout.js
// for both).
export const GRID_COLS = 4;
export const GRID_ROWS = 2;
export const GRID_ORIGIN_X_PX = FLOOR_MARGIN_PX + CHAIR_RING_DIAMETER_PX / 2;
export const GRID_ORIGIN_Y_PX = FLOOR_MARGIN_PX + CHAIR_RING_DIAMETER_PX / 2;
export const GRID_SPACING_X_PX = (CANVAS_W - 2 * GRID_ORIGIN_X_PX) / (GRID_COLS - 1);
export const GRID_SPACING_Y_PX = (CANVAS_H - 2 * GRID_ORIGIN_Y_PX) / (GRID_ROWS - 1);

// The venue's seating plan (staggered layout B). Metres ONCE, same discipline as every other size in
// this file -- px is derived through the one PX_PER_M scale above, never
// hand-typed twice (not once in metres and again in px).
export const VENUE_B_POSITIONS_M = [
  // Projector setup changed, the stagger collided
  // with the stairs -- vertical offsets swapped within each row (was 2.62/2.00, 6.01/6.64).
  { table: 1, xM: 2.40, yM: 2.00 },
  { table: 2, xM: 6.23, yM: 2.62 },
  { table: 3, xM: 10.07, yM: 2.00 },
  { table: 4, xM: 13.90, yM: 2.61 },
  { table: 5, xM: 13.90, yM: 6.64 },
  { table: 6, xM: 10.07, yM: 6.01 },
  { table: 7, xM: 6.23, yM: 6.64 },
  { table: 8, xM: 2.40, yM: 6.03 },
];

// `?layout=venue-b`: the fixed seating positions above -- table N IS at
// its own given spot, unlike the optimizer/grid presets there is no ring
// slot to assign, so `cfg.ORDER` plays no role here.
function venueBPositions() {
  return VENUE_B_POSITIONS_M.map((p) => ({ table: p.table, x: px(p.xM), y: px(p.yM) }));
}

// The door free-zone constraint
// (DOOR_WIDTH_M/DOOR_CLEARANCE_M/DOOR_WALL/doorZoneRect())
// is dropped entirely -- door position turned out to be irrelevant to this
// layout. The max-min optimiser's only remaining hard constraint is
// WALL_MARGIN_M above.

export const FLOOR_CONFIG = {
  CANVAS_W,
  CANVAS_H,
  TABLE_COUNT,
  RING_OFFSET_DEG,
  RING_ORIENTATION_DEG,
  RING_CENTER_X,
  RING_CENTER_Y,
  WALL_MARGIN_M,
  TABLE_DIAMETER_PX,
  CHAIR_RING_DIAMETER_PX,
  CHAIR_RING_ALPHA,
  GRID_COLS,
  GRID_ROWS,
  GRID_ORIGIN_X_PX,
  GRID_ORIGIN_Y_PX,
  GRID_SPACING_X_PX,
  GRID_SPACING_Y_PX,
  CALIBRATE: 0,   // ?calibrate=1 (grid + corner markers for the venue tech)
  MARKER_R_M,
  CHAIR_R_M,
  QR_CM,
  RECONNECT_GRACE_S,
  TABLE_COMPLETE_PULSE_MS,
  TABLE_COMPLETE_BRIGHTEN,
  // -- see the constants'
  // own comments above.
  LIGHT_RADIUS_M,
  LIGHT_BRIGHTNESS,
  RING_ALPHA,
  RING_WIDTH_PX,
  CHAIR_MARK_WIDTH_CM,
  CHAIR_MARK_HEIGHT_CM,
  CHAIR_MARK_BRIGHTNESS,
  CHAIR_MARK_FEATHER_CM,
  CHAIR_MARK_COLOR,
  // the big_ring ellipse -- see the constants'
  // own comment above.
  BIG_RING_A_M,
  BIG_RING_B_M,
  BIG_RING_BAND_WIDTH_M,
  BIG_RING_FEATHER_M,
  BIG_RING_BRIGHTNESS,
  BIG_RING_INNER_FILL_FACTOR,
  BIG_RING_INNER_FILL_FACTOR_Q8,
  BIG_RING_FADE_IN_S,
  BIG_RING_CORE_COLOR,
  BIG_RING_EDGE_COLOR,
  FLOOR_GRID_ALPHA,
  FLOOR_GRID_WIDTH_PX,
  FLOOR_GRID_COLOR,
  GRID_BRIGHTNESS,
  GRID_LINE_WIDTH_PX,
  GRID_PITCH_M,
};

// Angles, the calibration flag, the centre and grid-origin coordinates may
// legitimately be 0 -- the same "0 is a real value for THIS flag" exception
// as wall-config.js's REPEL_ITERATIONS/INTERACTIVE. Sizes/counts never may:
// 0 tables, 0 radius, 0 diameter or 0 spacing is not a smaller layout, it is
// a broken one.
// LIGHT_BRIGHTNESS/RING_ALPHA/FLOOR_GRID_ALPHA may be 0 (a
// dark pool, an invisible ring line, a hidden grid are real, usable values),
// same "0 is a real value for THIS flag" exception as above -- the sizes
// (radius/width/cm fields) stay in the strictly-positive group below them.
const ALLOW_ZERO = new Set([
  "RING_OFFSET_DEG", "RING_ORIENTATION_DEG", "RING_CENTER_X", "RING_CENTER_Y",
  "GRID_ORIGIN_X_PX", "GRID_ORIGIN_Y_PX", "CALIBRATE",
  "LIGHT_BRIGHTNESS", "RING_ALPHA", "FLOOR_GRID_ALPHA",
  // a hard edge (no feather), a dark ring (0 brightness) or
  // no inner fill at all are real, usable values -- same "0 is a real value
  // for THIS flag" exception as the alpha/brightness fields above.
  "BIG_RING_FEATHER_M", "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR",
  "BIG_RING_INNER_FILL_FACTOR_Q8", "BIG_RING_FADE_IN_S",
]);
// The calibration flag is spelled lowercase, like wall-config.js's own
// lowercase "interactive" -- one of a few query-param names here that are
// not the exact CFG key. The four override params qr_cm/marker_r_m/
// chair_r_m/layout are lowercase too: venue-tech-facing knobs read like the
// metric unit they are, not a shouted constant. The Room Look reference
// file's own lowercase names
// (pool_m/pool_i/ring_a/ring_w/chair_w_cm/chair_h_cm/chair_i/chair_f_cm) follow the
// same convention, so they can be overridden live by URL exactly like
// every value already here.
const ALIASES = {
  calibrate: "CALIBRATE",
  qr_cm: "QR_CM",
  marker_r_m: "MARKER_R_M",
  chair_r_m: "CHAIR_R_M",
  reconnect_grace_s: "RECONNECT_GRACE_S",
  pool_m: "LIGHT_RADIUS_M",
  pool_i: "LIGHT_BRIGHTNESS",
  ring_a: "RING_ALPHA",
  ring_w: "RING_WIDTH_PX",
  chair_w_cm: "CHAIR_MARK_WIDTH_CM",
  chair_h_cm: "CHAIR_MARK_HEIGHT_CM",
  chair_i: "CHAIR_MARK_BRIGHTNESS",
  chair_f_cm: "CHAIR_MARK_FEATHER_CM",
  grid_a: "FLOOR_GRID_ALPHA",
  grid_w: "FLOOR_GRID_WIDTH_PX",
};

function readOverrides(params) {
  const out = { ...FLOOR_CONFIG };
  for (const key of Object.keys(FLOOR_CONFIG)) {
    const queryName = Object.keys(ALIASES).find((a) => ALIASES[a] === key) || key;
    if (!params.has(queryName)) continue;   // absent must stay the default, never read as 0
    const v = Number(params.get(queryName));
    const ok = ALLOW_ZERO.has(key) ? Number.isFinite(v) : Number.isFinite(v) && v > 0;
    if (ok) out[key] = v;
  }
  return out;
}

// `?order=3,1,4,2,...`: the table number placed at each ring slot, the
// floor's equivalent of wall_layout.home_angles()'s `ring_order`. Absent
// keeps the default RING_ORDER (the final 4x2
// numbering, not the plain identity 1..TABLE_COUNT). Accepted only when it
// lists exactly as many tables as TABLE_COUNT (after any override above)
// and every entry is a positive integer -- a malformed list keeps the
// default instead of drawing a confusing, partially-applied ring.
function readOrder(params, tableCount) {
  const defaultOrder = tableCount === RING_ORDER.length
    ? RING_ORDER
    : Array.from({ length: tableCount }, (_, i) => i + 1);
  const raw = params.get("order");
  if (!raw) return defaultOrder;
  const parts = raw.split(",").map((s) => Number(s.trim()));
  const valid = parts.length === tableCount
    && parts.every((n) => Number.isFinite(n) && n > 0 && n === Math.trunc(n));
  return valid ? parts : defaultOrder;
}

// `?layout=grid` switches on the alternative 4x2 preset, `?layout=optimized`
// on the max-min-optimised layout; anything else (absent included, and the
// explicit `?layout=venue-b`) resolves to the venue's own fixed seating
// plan: the English seating plan sent to the venue is
// now the DEFAULT for every look, not just a preset reachable by name, so
// an unrecognised value falls back to THIS default, same "unrecognised
// value falls back to the default" posture as readOrder()'s malformed list.
function readLayout(params) {
  const v = params.get("layout");
  if (v === "grid") return "grid";
  if (v === "optimized") return "optimized";
  return "venue-b";
}

export function floorConfig(params) {
  const cfg = readOverrides(params);
  return {
    ...cfg,
    ORDER: readOrder(params, cfg.TABLE_COUNT),
    LAYOUT: readLayout(params),
  };
}

/** `?look=ring` keeps the previous ring+label rendering, `?look=spot` keeps
 * white feathered spotlight circles -- both still reachable
 * unchanged. Anything else, absent included, is now the
 * default per-seat chair-marker layer (floor-markers.js). */
export function readLook(params) {
  const v = params.get("look");
  if (v === "ring") return "ring";
  if (v === "spot") return "spot";
  return "markers";
}

/** the 'spot' look's own radii, in px, derived from `cfg`
 * (already resolved by floorConfig()) -- pure function of (params, cfg),
 * node-testable like every other override here. `r1` (the radius the spot
 * has fully faded to black by) defaults to the chair ring's radius plus
 * 0.5 m, overridable in METRES via `?spot_m` (the venue tech's own unit,
 * same posture as WALL_MARGIN_M above). `r0` (the radius the solid white
 * centre fades from) defaults to 0.45 * r1, or is re-derived from `?feather`
 * (0..1, the ASSUMED formula `r0 = (1 - feather) * r1`) when given.
 * `?intensity` (0..1) scales the solid centre's alpha, default 1.0. */
export function spotParams(params, cfg) {
  const chairRadiusPx = cfg.CHAIR_RING_DIAMETER_PX / 2;
  let r1 = chairRadiusPx + 0.5 * PX_PER_M;
  if (params.has("spot_m")) {
    const v = Number(params.get("spot_m"));
    if (Number.isFinite(v) && v > 0) r1 = v * PX_PER_M;
  }
  let r0 = 0.45 * r1;
  if (params.has("feather")) {
    const f = Number(params.get("feather"));
    if (Number.isFinite(f) && f >= 0 && f <= 1) r0 = (1 - f) * r1;
  }
  let intensity = 1.0;
  if (params.has("intensity")) {
    const v = Number(params.get("intensity"));
    if (Number.isFinite(v) && v >= 0 && v <= 1) intensity = v;
  }
  return { r0, r1, intensity };
}

/** The 8 circle positions for a resolved config (floorConfig()'s return
 * value), dispatching on cfg.LAYOUT: the venue's own fixed seating plan
 * (default, "venue-b"), the max-min-optimised layout
 * (?layout=optimized -- floor-layout.js's maxMinLayout(),
 * the former default, replacing the earlier ellipse default), or
 * the alternative 4x2 grid (?layout=grid) -- same layout math either way,
 * never a hand-placed guess. */
export function floorPositions(cfg) {
  if (cfg.LAYOUT === "venue-b") {
    return venueBPositions();
  }
  if (cfg.LAYOUT === "grid") {
    return gridPositions(cfg.ORDER, {
      cols: cfg.GRID_COLS,
      rows: cfg.GRID_ROWS,
      originX: cfg.GRID_ORIGIN_X_PX,
      originY: cfg.GRID_ORIGIN_Y_PX,
      spacingX: cfg.GRID_SPACING_X_PX,
      spacingY: cfg.GRID_SPACING_Y_PX,
    });
  }
  const chairRadius = cfg.CHAIR_RING_DIAMETER_PX / 2;
  const wallMarginPx = px(cfg.WALL_MARGIN_M);
  return optimizedPositions(cfg.ORDER, {
    minX: wallMarginPx + chairRadius,
    maxX: cfg.CANVAS_W - wallMarginPx - chairRadius,
    minY: wallMarginPx + chairRadius,
    maxY: cfg.CANVAS_H - wallMarginPx - chairRadius,
  });
}
