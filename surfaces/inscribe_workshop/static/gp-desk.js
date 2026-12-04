// CoThinker — God Mode desk: all tables at a glance with traffic-light alerts.
// The wiring is real: one websocket per table (the same desk view
// desk.js's connectLive() uses), the hub's own seats/desk_state/turn/speak_queue/
// talk_share events plus the desk_state.ops block. No
// simulator, no scenario, no playback slider. Tokens come from the URL fragment
// (#01=<tok>&02=<tok>...) so they never reach any server log.
//
// Every text this desk shows lives in ONE place (STRINGS.desk, strings.js) -- the code
// is English, the language comes from the strings file.
//
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// W-question rows reuse table.js's own checklistRows/STRINGS
// catalogue instead of a second id->text map -- the wire event
// (setting_check) only ever carries an id, never its text.
import { checklistRows } from "./table-state.js";
import { STRINGS } from "./strings.js";
import { CUE_SHEET } from "./cue-sheet-data.js";
// the STT-live panel's per-table
// drill-in mounts this shared component unchanged (no second transcript widget) --
// see GodTable.strip/stripSpeaker() and GodDesk._updateSttLive() below.
import { createStrip } from "./transcript-strip.js";
// the room-wide transcript chip's speaker disc uses the floor/wall role colours.
import { ROLE_COLORS } from "./login-line.js";
// the 'Room look' popup's accepted DEFAULTS -- the same plain,
// params-independent constants floor.js/wall.js already use (room_look's own
// module comment: floor-config.js's/wall-config.js's constants ARE the accepted
// defaults, room-look.json only ever carries a deliberate override or nothing).
// Never duplicated as literals here, so the popup can never drift from the page
// it is tuning.
import { CHAIR_R_M as RL_DEF_CHAIR_R_M, MARKER_R_M as RL_DEF_MARKER_R_M, QR_CM as RL_DEF_QR_CM,
        LIGHT_RADIUS_M as RL_DEF_LIGHT_RADIUS_M, LIGHT_BRIGHTNESS as RL_DEF_LIGHT_BRIGHTNESS,
        RING_ALPHA as RL_DEF_RING_ALPHA, RING_WIDTH_PX as RL_DEF_RING_WIDTH_PX,
        CHAIR_MARK_WIDTH_CM as RL_DEF_CHAIR_MARK_WIDTH_CM, CHAIR_MARK_HEIGHT_CM as RL_DEF_CHAIR_MARK_HEIGHT_CM,
        CHAIR_MARK_BRIGHTNESS as RL_DEF_CHAIR_MARK_BRIGHTNESS,
        CHAIR_MARK_FEATHER_CM as RL_DEF_CHAIR_MARK_FEATHER_CM,
        // the Q7/Q8 big_ring ellipse's own accepted defaults.
        BIG_RING_A_M as RL_DEF_BIG_RING_A_M, BIG_RING_B_M as RL_DEF_BIG_RING_B_M,
        BIG_RING_BAND_WIDTH_M as RL_DEF_BIG_RING_BAND_WIDTH_M, BIG_RING_FEATHER_M as RL_DEF_BIG_RING_FEATHER_M,
        BIG_RING_BRIGHTNESS as RL_DEF_BIG_RING_BRIGHTNESS,
        BIG_RING_INNER_FILL_FACTOR as RL_DEF_BIG_RING_INNER_FILL_FACTOR,
        BIG_RING_INNER_FILL_FACTOR_Q8 as RL_DEF_BIG_RING_INNER_FILL_FACTOR_Q8,
        BIG_RING_FADE_IN_S as RL_DEF_BIG_RING_FADE_IN_S,
        BIG_RING_CORE_COLOR as RL_DEF_BIG_RING_CORE_COLOR,
        BIG_RING_EDGE_COLOR as RL_DEF_BIG_RING_EDGE_COLOR } from "./floor-config.js";
import { WALL_CONFIG as RL_WALL_DEFAULTS } from "./wall-config.js";
// SKY_COLOR's own accepted default moved out of
// wall-config.js into wall-theme.css's --sky-color / wall-theme.js's own
// SKY_COLOR export (the "mechanics, not aesthetics" rule, same move card
// already made for SEPARATOR_COLOR) -- but wall-theme.js's
// cssVar() reads `document.documentElement` at module load, and this file
// (unlike wall.js) has to stay importable by a plain node harness with no
// DOM -- every OTHER import
// above is deliberately DOM-free for exactly that reason. A literal here,
// kept in sync with wall-theme.css's --sky-color by hand, is the lesser
// evil; it only feeds the popup's OWN display default (the live value
// still comes from room_look.RoomLookStore, same as every other field).
const RL_DEF_SKY_COLOR = "#6fa8ff";
// the grid sliders' own accepted defaults --
// room-grid.js is the ONE place DEFAULT_GRID_BRIGHTNESS/DEFAULT_GRID_WIDTH_PX/
// DEFAULT_GRID_M live (wall-config.js/floor-config.js each keep their own
// literal copy for their own CFG object, same duplication those two files'
// own comments already accept -- this popup imports the single source
// instead of a THIRD hand-typed copy).
import { DEFAULT_GRID_BRIGHTNESS as RL_DEF_GRID_BRIGHTNESS, DEFAULT_GRID_WIDTH_PX as RL_DEF_GRID_WIDTH_PX,
        DEFAULT_GRID_M as RL_DEF_GRID_PITCH_M,
        // the moving-grid room-transition
        // sliders' own accepted defaults -- same "one single source of truth,
        // imported here rather than a second hand-typed literal" rule the trio
        // above already follows.
        DEFAULT_GRID_TRANSITION_ENABLED as RL_DEF_TRANS_ENABLED,
        DEFAULT_GRID_TRANSITION_DURATION_S as RL_DEF_TRANS_DURATION_S,
        DEFAULT_GRID_TRANSITION_SPEED as RL_DEF_TRANS_SPEED,
        DEFAULT_GRID_TRANSITION_DIRECTION_DEG as RL_DEF_TRANS_DIRECTION_DEG,
        DEFAULT_GRID_TRANSITION_FADE_IN_S as RL_DEF_TRANS_FADE_IN_S,
        DEFAULT_GRID_TRANSITION_FADE_OUT_S as RL_DEF_TRANS_FADE_OUT_S,
        DEFAULT_GRID_TRANSITION_BRIGHTNESS as RL_DEF_TRANS_BRIGHTNESS,
        DEFAULT_GRID_TRANSITION_EASING as RL_DEF_TRANS_EASING } from "./room-grid.js";
// wall-config.js's own neutral default (1.0) for
// each of the 11 factor fields -- `def: RL_WALL_DEFAULTS.<FIELD>` below reads
// that same WALL_CONFIG object, the SKY_* entries' own pattern, so a factor
// row needs no separate import.

// every user-visible string this desk shows lives in
// STRINGS.desk -- a literal that was a function here
// (computing its own dynamic bit) is a {name}-style template there, filled via
// .replace(...) at the call site, same as STRINGS.wall.group.
const DESK = STRINGS.desk;

// one control per room_look ROOM_LOOK_FIELDS/
// COLOR_FIELDS entry, same min/max/step bounds room_look's own
// `validate_value()` enforces server-side (so a slider can never send a value
// the hub would reject) -- `exclusiveMin` mirrors room_look's `allow_zero`
// (False there means the lower bound itself is invalid, never offered here).
// Deliberately NOT the floor/wall grid's own alpha/colour/line-width, and NOT a
// chair-mark/light-circle colour -- room_look's own module comment: the grid
// already has its own live-tuning owner (ops_state's ControlFile), and no accepted-default CONSTANT exists yet for either colour
// (CHAIR_MARK_COLOR is one, but it is not in ROOM_LOOK_FIELDS -- this popup
// shows exactly the store's own fields).
export const ROOM_LOOK_CONTROLS = [
  { group: "floor", field: "CHAIR_R_M", label: DESK.roomLookChairR,
    type: "range", min: 0.3, max: 2.0, step: 0.01, exclusiveMin: true, def: RL_DEF_CHAIR_R_M },
  { group: "floor", field: "MARKER_R_M", label: DESK.roomLookMarkerR,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_DEF_MARKER_R_M },
  { group: "floor", field: "QR_CM", label: DESK.roomLookQrCm,
    type: "range", min: 10, max: 80, step: 1, exclusiveMin: true, def: RL_DEF_QR_CM },
  { group: "floor", field: "LIGHT_RADIUS_M", label: DESK.roomLookLightRadius,
    type: "range", min: 0.5, max: 4.0, step: 0.01, exclusiveMin: true, def: RL_DEF_LIGHT_RADIUS_M },
  { group: "floor", field: "LIGHT_BRIGHTNESS", label: DESK.roomLookLightBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_LIGHT_BRIGHTNESS },
  { group: "floor", field: "RING_ALPHA", label: DESK.roomLookRingAlpha,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_RING_ALPHA },
  { group: "floor", field: "RING_WIDTH_PX", label: DESK.roomLookRingWidth,
    type: "range", min: 1, max: 20, step: 1, exclusiveMin: true, def: RL_DEF_RING_WIDTH_PX },
  { group: "floor", field: "CHAIR_MARK_WIDTH_CM", label: DESK.roomLookMarkWidth,
    type: "range", min: 10, max: 100, step: 1, exclusiveMin: true, def: RL_DEF_CHAIR_MARK_WIDTH_CM },
  { group: "floor", field: "CHAIR_MARK_HEIGHT_CM", label: DESK.roomLookMarkHeight,
    type: "range", min: 10, max: 100, step: 1, exclusiveMin: true, def: RL_DEF_CHAIR_MARK_HEIGHT_CM },
  { group: "floor", field: "CHAIR_MARK_BRIGHTNESS", label: DESK.roomLookMarkBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_CHAIR_MARK_BRIGHTNESS },
  { group: "floor", field: "CHAIR_MARK_FEATHER_CM", label: DESK.roomLookMarkFeather,
    type: "range", min: 0, max: 30, step: 1, exclusiveMin: false, def: RL_DEF_CHAIR_MARK_FEATHER_CM },
  // the Q7/Q8 big_ring ellipse (floor-config.js's own
  // BIG_RING_* constants) -- same "floor" group, min/max/step mirror room_look's
  // own ROOM_LOOK_FIELDS bounds exactly.
  { group: "floor", field: "BIG_RING_A_M", label: DESK.roomLookBigRingA,
    type: "range", min: 2.0, max: 7.0, step: 0.1, exclusiveMin: true, def: RL_DEF_BIG_RING_A_M },
  { group: "floor", field: "BIG_RING_B_M", label: DESK.roomLookBigRingB,
    type: "range", min: 1.5, max: 4.5, step: 0.1, exclusiveMin: true, def: RL_DEF_BIG_RING_B_M },
  { group: "floor", field: "BIG_RING_BAND_WIDTH_M", label: DESK.roomLookBigRingBand,
    type: "range", min: 0.1, max: 2.0, step: 0.05, exclusiveMin: true, def: RL_DEF_BIG_RING_BAND_WIDTH_M },
  { group: "floor", field: "BIG_RING_FEATHER_M", label: DESK.roomLookBigRingFeather,
    type: "range", min: 0, max: 1.0, step: 0.01, exclusiveMin: false, def: RL_DEF_BIG_RING_FEATHER_M },
  { group: "floor", field: "BIG_RING_BRIGHTNESS", label: DESK.roomLookBigRingBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_BIG_RING_BRIGHTNESS },
  { group: "floor", field: "BIG_RING_INNER_FILL_FACTOR", label: DESK.roomLookBigRingInnerFill,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_BIG_RING_INNER_FILL_FACTOR },
  // Q8's own inner fill + the ring's fade-in on entry.
  { group: "floor", field: "BIG_RING_INNER_FILL_FACTOR_Q8", label: DESK.roomLookBigRingInnerFillQ8,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_BIG_RING_INNER_FILL_FACTOR_Q8 },
  { group: "floor", field: "BIG_RING_FADE_IN_S", label: DESK.roomLookBigRingFadeIn,
    type: "range", min: 0, max: 10, step: 0.1, exclusiveMin: false, def: RL_DEF_BIG_RING_FADE_IN_S },
  { group: "floor", field: "BIG_RING_CORE_COLOR", label: DESK.roomLookBigRingCoreColor,
    type: "color", def: RL_DEF_BIG_RING_CORE_COLOR },
  { group: "floor", field: "BIG_RING_EDGE_COLOR", label: DESK.roomLookBigRingEdgeColor,
    type: "color", def: RL_DEF_BIG_RING_EDGE_COLOR },
  { group: "wall", field: "SKY_BRIGHTNESS", label: DESK.roomLookSkyBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.SKY_BRIGHTNESS },
  { group: "wall", field: "SKY_FULL_HEIGHT_M", label: DESK.roomLookSkyFullHeight,
    type: "range", min: 0, max: 4.5, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.SKY_FULL_HEIGHT_M },
  { group: "wall", field: "SKY_FADE_HEIGHT_M", label: DESK.roomLookSkyFadeHeight,
    type: "range", min: 0, max: 4.5, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.SKY_FADE_HEIGHT_M },
  { group: "wall", field: "SKY_COLOR", label: DESK.roomLookSkyColor,
    type: "color", def: RL_DEF_SKY_COLOR },
  // "grid" is its own group, not "floor" or
  // "wall" -- ONE shared field (room_look's own module comment: this is
  // the deliberate exception) drives both pages at once, unlike every
  // other control above. Bounds mirror room_look's own
  // ROOM_LOOK_FIELDS exactly, same convention as every other control here.
  { group: "grid", field: "GRID_BRIGHTNESS", label: DESK.roomLookGridBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_GRID_BRIGHTNESS },
  { group: "grid", field: "GRID_LINE_WIDTH_PX", label: DESK.roomLookGridWidth,
    type: "range", min: 0, max: 20, step: 1, exclusiveMin: true, def: RL_DEF_GRID_WIDTH_PX },
  { group: "grid", field: "GRID_PITCH_M", label: DESK.roomLookGridPitch,
    type: "range", min: 0, max: 3, step: 0.05, exclusiveMin: true, def: RL_DEF_GRID_PITCH_M },
  // The wall GRAPH's own 11 relative
  // factors, own group ("wall-graph", DESK.roomLookWallGraph) so they read as
  // a distinct set from the floor/sky controls above -- `def` is always 1.0
  // (WALL_CONFIG's own neutral default for every one of these, room_look's
  // own comment on the same 11 names). Size-like factors (font/width/margin/
  // gap/symbol) stay strictly positive (exclusiveMin, min 0.2 -- room_look's
  // own validate_value() range); the three where 0 is a real state (a flat
  // growth curve, a fully transparent edge) allow it, same ALLOW_ZERO split.
  { group: "wall-graph", field: "TERM_FONT_FACTOR", label: DESK.roomLookTermFont,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.TERM_FONT_FACTOR },
  { group: "wall-graph", field: "THEME_FONT_FACTOR", label: DESK.roomLookThemeFont,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.THEME_FONT_FACTOR },
  { group: "wall-graph", field: "TERM_GROWTH_FACTOR", label: DESK.roomLookTermGrowth,
    type: "range", min: 0, max: 3.0, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.TERM_GROWTH_FACTOR },
  { group: "wall-graph", field: "EDGE_PERSON_WIDTH_FACTOR", label: DESK.roomLookEdgePersonWidth,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.EDGE_PERSON_WIDTH_FACTOR },
  { group: "wall-graph", field: "EDGE_PERSON_OPACITY_FACTOR", label: DESK.roomLookEdgePersonOpacity,
    type: "range", min: 0, max: 3.0, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.EDGE_PERSON_OPACITY_FACTOR },
  { group: "wall-graph", field: "EDGE_THEME_WIDTH_FACTOR", label: DESK.roomLookEdgeThemeWidth,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.EDGE_THEME_WIDTH_FACTOR },
  { group: "wall-graph", field: "EDGE_THEME_OPACITY_FACTOR", label: DESK.roomLookEdgeThemeOpacity,
    type: "range", min: 0, max: 3.0, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.EDGE_THEME_OPACITY_FACTOR },
  { group: "wall-graph", field: "RING_MARGIN_FACTOR", label: DESK.roomLookRingMargin,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.RING_MARGIN_FACTOR },
  { group: "wall-graph", field: "LABEL_GAP_FACTOR", label: DESK.roomLookLabelGap,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.LABEL_GAP_FACTOR },
  { group: "wall-graph", field: "CLOUD_WIDTH_FACTOR", label: DESK.roomLookCloudWidth,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.CLOUD_WIDTH_FACTOR },
  { group: "wall-graph", field: "PERSON_SYMBOL_FACTOR", label: DESK.roomLookPersonSymbol,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.PERSON_SYMBOL_FACTOR },
  // the moving-grid room-transition ride --
  // its own "transition" group, not "grid" (this is wall + phone, never the floor,
  // unlike the shared grid trio just above). Bounds mirror room_look's own
  // ROOM_LOOK_FIELDS exactly, same convention every control above already follows.
  // GRID_TRANSITION_ENABLED is the "default off" on/off toggle itself (its own
  // instruction: a 0/1 numeric field, step 1, since ROOM_LOOK_FIELDS' validator has
  // only one numeric path); GRID_TRANSITION_EASING is a small curve index (0/1/2,
  // room-grid.js's gridTransitionEase()), same step-1 convention.
  { group: "transition", field: "GRID_TRANSITION_ENABLED", label: DESK.roomLookGridTransitionEnabled,
    type: "range", min: 0, max: 1, step: 1, exclusiveMin: false, def: RL_DEF_TRANS_ENABLED },
  { group: "transition", field: "GRID_TRANSITION_DURATION_S", label: DESK.roomLookGridTransitionDuration,
    type: "range", min: 0.5, max: 15, step: 0.1, exclusiveMin: true, def: RL_DEF_TRANS_DURATION_S },
  { group: "transition", field: "GRID_TRANSITION_SPEED", label: DESK.roomLookGridTransitionSpeed,
    type: "range", min: 0.1, max: 5, step: 0.1, exclusiveMin: true, def: RL_DEF_TRANS_SPEED },
  { group: "transition", field: "GRID_TRANSITION_DIRECTION_DEG", label: DESK.roomLookGridTransitionDirection,
    type: "range", min: 0, max: 360, step: 1, exclusiveMin: false, def: RL_DEF_TRANS_DIRECTION_DEG },
  { group: "transition", field: "GRID_TRANSITION_FADE_IN_S", label: DESK.roomLookGridTransitionFadeIn,
    type: "range", min: 0, max: 5, step: 0.1, exclusiveMin: false, def: RL_DEF_TRANS_FADE_IN_S },
  { group: "transition", field: "GRID_TRANSITION_FADE_OUT_S", label: DESK.roomLookGridTransitionFadeOut,
    type: "range", min: 0, max: 8, step: 0.1, exclusiveMin: false, def: RL_DEF_TRANS_FADE_OUT_S },
  { group: "transition", field: "GRID_TRANSITION_BRIGHTNESS", label: DESK.roomLookGridTransitionBrightness,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_DEF_TRANS_BRIGHTNESS },
  { group: "transition", field: "GRID_TRANSITION_EASING", label: DESK.roomLookGridTransitionEasing,
    type: "range", min: 0, max: 2, step: 1, exclusiveMin: false, def: RL_DEF_TRANS_EASING },
  // poster size slider -- multiplies the prologue
  // poster's own rendered-size factor (wall-config.js POSTER_SIZE_FACTOR).
  { group: "wall-graph", field: "POSTER_SIZE_FACTOR", label: DESK.roomLookPosterSize,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.POSTER_SIZE_FACTOR },
  // Wall hint line size factor + position (centre, m from the TOP edge),
  // Q9 goodbye QR left edge and front legend inset (s, m) -- bounds mirror room_look.
  { group: "wall", field: "HINT_SIZE_FACTOR", label: DESK.roomLookHintSize,
    type: "range", min: 0.2, max: 3.0, step: 0.01, exclusiveMin: true, def: RL_WALL_DEFAULTS.HINT_SIZE_FACTOR },
  { group: "wall", field: "HINT_T_M", label: DESK.roomLookHintT,
    type: "range", min: 0, max: 2.0, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.HINT_T_M },
  { group: "wall", field: "GOODBYE_QR_START_S_M", label: DESK.roomLookGoodbyeQrS,
    type: "range", min: 0, max: 5.7, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.GOODBYE_QR_START_S_M },
  { group: "wall", field: "LEGEND_FRONT_S_M", label: DESK.roomLookLegendFrontS,
    type: "range", min: 0, max: 6.0, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.LEGEND_FRONT_S_M },
  // POSTER_TITLE_STROKE_EM is gone from the popup -- the title is
  // burned into the poster's black strip server-side; room_look still accepts the field.
  // follow-up: Q8 anonymous speaker dots + lines, own "Q8 Feedback" group.
  // Bounds mirror room_look ROOM_LOOK_FIELDS.
  { group: "q8-feedback", field: "FEEDBACK_SPEAKER_DOT_PX", label: DESK.roomLookSpeakerDot,
    type: "range", min: 2, max: 40, step: 1, exclusiveMin: false, def: RL_WALL_DEFAULTS.FEEDBACK_SPEAKER_DOT_PX },
  { group: "q8-feedback", field: "FEEDBACK_SPEAKER_LINE_WIDTH_PX", label: DESK.roomLookSpeakerLineWidth,
    type: "range", min: 0.2, max: 10, step: 0.1, exclusiveMin: false, def: RL_WALL_DEFAULTS.FEEDBACK_SPEAKER_LINE_WIDTH_PX },
  { group: "q8-feedback", field: "FEEDBACK_SPEAKER_LINE_OPACITY", label: DESK.roomLookSpeakerLineOpacity,
    type: "range", min: 0, max: 1, step: 0.01, exclusiveMin: false, def: RL_WALL_DEFAULTS.FEEDBACK_SPEAKER_LINE_OPACITY },
];

// the "Feedback (Q8/Q9)" look profile -- the same sliders for
// sky, grid and floor light/ring/fill, written as `FB_<FIELD>`
// (FEEDBACK_PROFILE_FIELDS), plus grid on/off and a floor-light factor. Start values
// mirror room_look FEEDBACK_DEFAULTS.
const FEEDBACK_LOOK_BASE_FIELDS = ["SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M", "SKY_COLOR",
  "GRID_BRIGHTNESS", "LIGHT_BRIGHTNESS", "LIGHT_RADIUS_M", "RING_ALPHA", "RING_WIDTH_PX",
  "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR"];
const FEEDBACK_LOOK_DEFAULTS = { SKY_BRIGHTNESS: 1.0, SKY_FULL_HEIGHT_M: 1.2, SKY_FADE_HEIGHT_M: 2.5 };
export const FEEDBACK_LOOK_CONTROLS = [
  { group: "grid", field: "FB_GRID_ON", label: DESK.roomLookFeedbackGridOn,
    type: "range", min: 0, max: 1, step: 1, exclusiveMin: false, def: 0 },
  { group: "floor", field: "FB_LIGHT_FACTOR", label: DESK.roomLookFeedbackLightFactor,
    type: "range", min: 0.2, max: 3, step: 0.05, exclusiveMin: true, def: 1.3 },
  ...ROOM_LOOK_CONTROLS.filter((f) => FEEDBACK_LOOK_BASE_FIELDS.includes(f.field)).map((f) => ({
    ...f, field: "FB_" + f.field,
    def: f.field in FEEDBACK_LOOK_DEFAULTS ? FEEDBACK_LOOK_DEFAULTS[f.field] : f.def })),
];
const seatTxt = (seat) => DESK.seatTxt.replace("{seat}", seat);
// a room-transition button's own word comes from STRINGS.room
// (ROOM_TRANSITION_LABEL_KEY), the same text the overlay itself shows -- not
// phaseLabel(), whose "sort"/"prologue" entries mean the real self.step names.
const roomTransitionWord = (phase) => STRINGS.room[ROOM_TRANSITION_LABEL_KEY[phase]] || phase;

// room layout: the fixed 8-group room map
// replaces the old single-row SVG layout -- derived from the room's seating plan: the first row is the back wall
// (farthest from the operator), the last is the operator's own row; col 1 is the left half of the room (G1-G4), col 2
// the right half (G5-G8). `g` is the 1-indexed group number; `nn` (the table id the
// rest of this file, and the wire protocol, already uses) is always `"0" + g`.
// DOM/room order is G4,G5,G3,G6,G2,G7,G1,G8 -- back-wall row first, operator's own row
// last -- the same order the phone view's stacked tiles keep.
export const ROOM_GRID = [
  { g: 4, row: 1, col: 1 }, { g: 5, row: 1, col: 2 },
  { g: 3, row: 2, col: 1 }, { g: 6, row: 2, col: 2 },
  { g: 2, row: 3, col: 1 }, { g: 7, row: 3, col: 2 },
  { g: 1, row: 4, col: 1 }, { g: 8, row: 4, col: 2 },
];

function nnForGroup(g) {
  return String(g).padStart(2, "0");
}

const ROLECOL = ["#a3452f", "#5f6b78", "#6b4378", "#3f6a3f", "#8a5a22"];

// the old room-wide phase bar (driven by
// "which step most tables are in") is gone -- the head now tracks the current CUE, not
// an aggregated step. The separate room-mode Transition/Go buttons below stay, despite
// the "Dropped" list naming them redundant with the cue list's own Go (CUE_ENTRY already
// fires the same room_transition/room_start actions): keeping them is a
// smaller, reversible choice than retiring a separately tested feature.

// the phases the desk can set a room-wide transition for -- the same keys
// as the room's ROOM_MODE_PHASES (the hub resolves target -> label_key/colour
// server-side; this list only drives which "Transition: <phase>" buttons the desk offers).
// "welcome" is the first one, listed/pressed before the room's own Go --
// with --start-from-desk this is the colour shown while people log in.
// "sort"/"prologue" are GONE (those keys fired the
// transition one phase late, see hub's own long comment on ROOM_MODE_PHASES) --
// "time_travel" (before the interview, after "Find role"), "envision" (before the
// discussion) and "feedback" (before the feedback step) replace them. No target
// here ever leads into "prologue": there is no transition screen before it.
const ROOM_TRANSITION_TARGETS = ["welcome", "time_travel", "envision", "feedback"];
// Button label -> strings.js/strings.en.js STRINGS.room key, same "<key>"/"<key>Sentence"
// pair the overlay itself reads (hub's own comment: "ONE strings place") -- kept
// separate from STRINGS.desk.phaseLabel, whose "sort"/"prologue" entries mean the real
// self.step names elsewhere on this page ("Next phase", the jump menu).
const ROOM_TRANSITION_LABEL_KEY = { welcome: "welcome", time_travel: "timeTravel",
  envision: "envision", feedback: "backPresent" };

// The operator cue list -- the 11 cues (0, 0b, 1,
// 1b, 2, 3, 4, 5, 6, 7, 8). Current/next are read straight off the hub's OWN room-wide
// cue pointer, not derived from any table's
// step: the hub's per-table step machine has no state for most cues (0, 0b, the
// transition cues 2/4/7), so every cue can be current only through a pointer of its own.
//
// Pure (cueSheet + a pointer index in, `{currentIndex, current, next}` out) --
// node-testable. `index` undefined/null (no desk_state yet, or an older hub) defaults to
// 0 -- the same Q0 default `read_cue_pointer` uses. An index past the
// last cue shows nothing current and nothing next, rather than crash.
export function cueProgress(cueSheet, index) {
  const cues = cueSheet && Array.isArray(cueSheet.cues) ? cueSheet.cues : [];
  const i = typeof index === "number" && index >= 0 ? index : 0;
  const current = cues[i] || null;
  const next = current ? (cues[i + 1] || null) : null;
  return { currentIndex: current ? i : -1, current, next };
}

// Pure: the CURRENT cue's own planned duration in seconds, straight from the cue
// sheet's `minutes` field -- the desk's header
// timer used to show PHASE_PLAN's one generic "interview" bucket (25 min) for every
// cue whose table step is null, Q0b included (it shares step=null with the actual
// interview), so the denominator at Q0b was the interview's limit, not Q0b's own 5
// minutes. null for an index outside the sheet (or a cue missing `minutes`), same
// never-crash posture as cueProgress() above.
export function cuePlannedSeconds(cueSheet, currentIndex) {
  const cues = cueSheet && Array.isArray(cueSheet.cues) ? cueSheet.cues : [];
  const cue = cues[currentIndex];
  return cue && typeof cue.minutes === "number" ? cue.minutes * 60 : null;
}

// The hub step a table is expected to sit in WHILE cue `nr` is current (what the test
// reads back from desk_state.step). null is the interview step (also the pre-login state);
// "role_finding" spans Q1/Q1b/Q2 (Q2 is the time-travel overlay on top of it, left by Q3's
// room_go); "prologue" spans Q6/Q7 (Q7 is the overlay before feedback).
export const CUE_NR_TO_HUB_STEP = {
  "0": null, "0b": null, "1": "role_finding", "1b": "role_finding", "2": "role_finding",
  "3": null, "4": null, "5": "sort", "6": "prologue", "7": "prologue", "8": "feedback",
  "9": "feedback",
};

// Pure: the hub-step span the pointer sits in AT `index` (not which cue is current --
// that is cueProgress() above). A cue without an entry continues the nearest earlier one.
export function hubStepAtIndex(cueSheet, index) {
  const cues = cueSheet && Array.isArray(cueSheet.cues) ? cueSheet.cues : [];
  let step = null;
  for (let i = 0; i <= index && i < cues.length; i++) {
    const nr = cues[i].nr;
    if (Object.prototype.hasOwnProperty.call(CUE_NR_TO_HUB_STEP, nr)) step = CUE_NR_TO_HUB_STEP[nr];
  }
  return step;
}

// Pure: would moving the pointer back by one from `currentIndex` cross into a different
// hub-step span? `currentIndex <= 0` never crosses -- nowhere further back to go.
export function cueBackCrossesStep(cueSheet, currentIndex) {
  if (currentIndex <= 0) return false;
  return hubStepAtIndex(cueSheet, currentIndex - 1) !== hubStepAtIndex(cueSheet, currentIndex);
}

// Pure: does moving the pointer back by one from
// `currentIndex` leave the "role_finding" span (Q1/Q1b/Q2)? True only when the CURRENT
// cue's hub step is role_finding and the one it backs INTO is not -- a back move WITHIN
// the span (e.g. Q1b -> Q1) must keep every table in role_finding, never leave it. This
// is what `renderCueSheet`'s Go handler below tells the hub via `leave_role_finding`
// (the hub's cue_back trusts the flag, it carries no cue-sheet
// knowledge of its own, same posture as `room_target`).
export function cueBackLeavesRoleFinding(cueSheet, currentIndex) {
  if (currentIndex <= 0) return false;
  return hubStepAtIndex(cueSheet, currentIndex) === "role_finding"
      && hubStepAtIndex(cueSheet, currentIndex - 1) !== "role_finding";
}

// Pure: which table-step target
// (if any) should every table be brought BACKWARD to when moving the pointer back by
// one from `currentIndex`? Only the three room_enter_step/_desk_back_step targets
// ("sort"/"prologue"/"feedback") are in scope here (role_finding/the interview stay
// governed by cueBackLeavesRoleFinding above, unrelated to this) -- null when nothing
// crosses a span boundary, or when the span backed INTO is role_finding/the interview.
export function stepTargetForCueBack(cueSheet, currentIndex) {
  if (!cueBackCrossesStep(cueSheet, currentIndex)) return null;
  const into = hubStepAtIndex(cueSheet, currentIndex - 1);
  return ["sort", "prologue", "feedback"].includes(into) ? into : null;
}

// The cue nrs that are themselves "transition"-kind cues, each one ROOM_MODE_PHASES key
// -- used both to RAISE the overlay when entering such a cue (below) and
// to restore it on cue-back.
const CUE_NR_TO_ROOM_TARGET = { "2": "time_travel", "4": "envision", "7": "feedback" };

// Pure: which ROOM_MODE_PHASES target (if any) cue `nr` is -- null for a plain cue.
export function roomTargetForCueNr(nr) {
  return Object.prototype.hasOwnProperty.call(CUE_NR_TO_ROOM_TARGET, nr) ? CUE_NR_TO_ROOM_TARGET[nr] : null;
}

// The cue-back click handler's own target-state table, alongside
// CUE_NR_TO_ROOM_TARGET above -- CUE_ENTRY's forward actions open the gate entering "0b"
// and never close it again: late-comers and a dropped phone can scan
// their seat QR all workshop long, Q0b..Q9. Only cue "0" (and Reset) keeps it closed.
export function seatQrGateOpenAtCueNr(nr) {
  return nr !== "0";
}

// Pure: whether the room counts as "started" (room-start marker present, wall past
// beforeFirstGo) while the pointer sits on cue `nr` -- every cue except "0" (arrival,
// "only grid + sky"); CUE_ENTRY's own start_wall (entering "0b") and room_start's safety-
// net write (entering "1") already agree on this exact boundary going forward.
export function roomStartedAtCueNr(nr) {
  return nr !== "0";
}

// What Go sends when it ENTERS a cue, per cue nr. Entry is NOT derivable from `kind`
// alone: cue 1 (trigger "Operator: Start") needs room_start (the hub's only entry into
// role_finding -- next_step at step null just swipes the interview), cues 1b/2 are the
// two desk-only sub-phases of role_finding that next_step walks (introductions, then the
// time-travel overlay), cue 3 needs room_go to leave role_finding, and the transition cues
// 4/7 raise their overlay (room_go there would clear it at once and jump a phase). Each
// entry is {action, scope, target?}: scope "room" = once via tables[0] (room-wide),
// "tables" = every non-empty table (same filter as the "next phase (all)" button).
// The unit test pins that EVERY cue of the sheet has an entry here, so a sheet update
// cannot silently fall back to the generic derivation below.
export const CUE_ENTRY = {
  // entering 0b is also the wall/floor work state's own
  // start -- there is no standalone "start room" button, `start_wall` fires here instead,
  // idempotent on the hub side.
  "0b": [{ action: "open_seat_qr_gate", scope: "room" }, { action: "room_mode_end", scope: "room" },
         { action: "start_wall", scope: "room" }],
  // Go into 1/1b does not close the seat QR gate --
  // it stays open Q0b..Q9; Reset still closes it.
  "1": [{ action: "room_start", scope: "room" }],
  "1b": [{ action: "next_step", scope: "tables" }],
  // next_step alone only reaches tables with a phone
  // (scope "tables" filters out `.empty`) -- with zero phones connected anywhere it never
  // runs at all, so the room-wide time-travel transition never raised. The room-scope
  // room_transition below fires unconditionally via tables[0] (room_target "time_travel",
  // same ROOM_MODE_PHASES key `_leave_vorstellen_to_time_travel` already sets per table),
  // same posture as cues 4/7's own room_transition. next_step stays alongside it to still
  // end a connected table's own introductions round (mic release, role-finding state update) --
  // calling `hub.set_room_mode` a second time with the SAME target is a no-op.
  "2": [{ action: "next_step", scope: "tables" }, { action: "room_transition", target: "time_travel", scope: "room" }],
  "3": [{ action: "room_go", scope: "room" }],
  "4": [{ action: "room_transition", target: "envision", scope: "room" }],
  "5": [{ action: "room_enter_step", target: "sort", scope: "room" }],
  "6": [{ action: "room_enter_step", target: "prologue", scope: "room" }],
  "7": [{ action: "room_transition", target: "feedback", scope: "room" }],
  "8": [{ action: "room_enter_step", target: "feedback", scope: "room" }],
  // Q9 "Goodbye" -- no room action of its own; the hub derives the
  // goodbye overlay (wall newsletter QR, phone header) from the cue pointer itself
  // so cue_advance/cue_back alone switch it on/off.
  "9": [],
};

// Pure: the entry actions for `cue`. A cue the table above does not know falls back to
// a derivation from the sheet's own fields (a future cue: trigger "Operator: Start" ->
// room_start, kind "transition" -> room_go, anything else -> next_step on the tables),
// never to a blanket next_step.
export function cueEntryActions(cue) {
  if (!cue) return [];
  if (Object.prototype.hasOwnProperty.call(CUE_ENTRY, cue.nr)) return CUE_ENTRY[cue.nr];
  if (cue.trigger && cue.trigger !== "Operator: Go" && /start/i.test(cue.trigger)) {
    return [{ action: "room_start", scope: "room" }];
  }
  if (cue.kind === "transition") return [{ action: "room_go", scope: "room" }];
  return [{ action: "next_step", scope: "tables" }];
}

// ONE Go for the cue list. Pure (tables + the next cue in, `send()` calls out, nothing
// read back) so it is node-testable with fake tables carrying only a `send` spy and an
// `empty` flag.
//
// every scope:"tables" action carries an
// additive `force: true` -- this IS the Master-Go, sent to every table at once from
// ONE press, so it must always advance every table together with the cue pointer
// (cueGo's own cue_advance below, sent unconditionally). The hub's `_desk_next_step`
// reads it to override the "a Go mid-round must not cut the round
// short" no-op for exactly this caller -- a table's OWN manual "Next" button
// (desk.js) never sets `force` and keeps that guard.
export function fireNextCue(tables, next) {
  for (const a of cueEntryActions(next)) {
    const msg = { action: a.action };
    if (a.target) msg.target = a.target;
    if (a.scope === "tables") {
      msg.force = true;
      tables.filter((t) => !t.empty).forEach((t) => t.send({ ...msg }));
    } else if (tables[0]) {
      tables[0].send(msg);
    }
  }
}

// The cue list's Go click. Disables `btn` at once (the next desk_state re-render builds a
// fresh, correctly enabled one) so a double-click cannot fire the same cue twice, and
// sends `expected` = the cue index this render showed with the advance, so the hub
// refuses it if the pointer already moved on (additive field; old hubs ignore it).
// Returns whether the click went through.
//
// Master-Go ALWAYS advances, also when a cue's time is not over or a group is still
// mid-interview -- `tables`/`progress` here carry no "busy"/"finished" field, and
// none may ever be read by this function. The per-table "next phase" button
// (renderControls() below) is the one, EXTRA and OPTIONAL per-group override (advance
// one group alone); it must never gate this function.
//
// Two-step Q0 Go: while `progress.q0Ready`
// (pointer at Q0, arrival timer not started -- see q0Ready() below) the press only starts
// the Q0 arrival timer (`cue_q0_start`, hub `q0_start`); the pointer stays at Q0 and no
// entry action of 0b fires. The next press is the normal Go into Q0b.
export function cueGo(btn, tables, progress) {
  if (btn.disabled) return false;
  btn.disabled = true;
  if (progress.q0Ready) {
    if (tables[0]) tables[0].send({ action: "cue_q0_start", expected: 0 });
    return true;
  }
  fireNextCue(tables, progress.next);
  if (tables[0]) tables[0].send({ action: "cue_advance", expected: progress.currentIndex });
  return true;
}

// Pure: the room stands in Q0 with its arrival timer NOT running yet
// (after "Restart everything" / a fresh run: the hub's `anchor_ms` is null). Strictly
// null: an older hub without the field (undefined) keeps the one-step Go.
export function q0Ready(currentIndex, desk) {
  return currentIndex === 0 && !!desk && desk.anchor_ms === null;
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); }
function attr(t) { return esc(t).replace(/"/g, "&quot;"); }

function phaseLabel(step) {
  if (step === null || step === undefined) return DESK.interviewLabel;
  return DESK.phaseLabel[step] || step;
}

function fmtClock(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

// Pure: the head countdown for the CURRENT cue -- counts
// the cue's own planned duration DOWN from `desk.actual_start_ms[index]` (the hub's
// real record, present in `_desk_state`), red
// "+MM:SS" once it runs past zero. `actualStartMs` null/undefined (no Go has reached
// this cue yet -- true for Q0, which the hub never stamps) shows the full
// planned duration, static, never a crash or a guess at a start that does not exist.
// Replaces the old `_cueTimer`, which counted UP off a table's own phase timer (the
// generic interview/sort/role_finding clock, wrong denominator and wrong direction
// for most cues) -- node-testable, same posture as cuePlannedSeconds() above.
export function cueCountdown(cueSheet, index, actualStartMs, now) {
  const limitS = cuePlannedSeconds(cueSheet, index);
  if (limitS === null) return { text: "--:--", elapsed: 0, limit: 0, over: false };
  const limitMs = limitS * 1000;
  if (typeof actualStartMs !== "number") return { text: fmtClock(limitMs), elapsed: 0, limit: limitMs, over: false };
  const elapsedMs = Math.max(0, now - actualStartMs);
  const remainingMs = limitMs - elapsedMs;
  if (remainingMs >= 0) return { text: fmtClock(remainingMs), elapsed: elapsedMs, limit: limitMs, over: false };
  return { text: `+${fmtClock(-remainingMs)}`, elapsed: elapsedMs, limit: limitMs, over: true };
}

// Head clock: the real local wall-clock
// hh:mm -- this needs no hub field at all, so it is always shown.
function clockText(d) {
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// Drift chip text from the hub's drift field:
// "+n min behind" plan, "−n min ahead", "±0 min" exactly on time (wording in STRINGS).
function driftText(min) {
  const rounded = Math.round(min);
  if (rounded > 0) return DESK.driftLate.replace("{min}", String(rounded));
  if (rounded < 0) return DESK.driftAhead.replace("{min}", String(-rounded));
  return DESK.driftNone;
}

// "#01=abc&02=def" -> [["01","abc"],["02","def"]], ordered by table number.
export function parseTables(hash) {
  const p = new URLSearchParams(String(hash || "").replace(/^#/, ""));
  const out = [];
  for (const [k, v] of p.entries()) {
    if (/^\d{2}$/.test(k) && v) out.push([k, v]);
  }
  out.sort((a, b) => a[0].localeCompare(b[0]));
  return out;
}

// status badge: check (fine), triangle with ! (warning), circle with x (fault) --
// shape AND colour both carry it.
function badge(level, x, y, r) {
  if (level === "red") return `<g aria-label="${DESK.badgeError}"><circle cx="${x}" cy="${y}" r="${r}" fill="#ff3b30" stroke="#14171b" stroke-width="1"/><path d="M${x - r * .42} ${y - r * .42}L${x + r * .42} ${y + r * .42}M${x + r * .42} ${y - r * .42}L${x - r * .42} ${y + r * .42}" stroke="#fff" stroke-width="${r * .28}" stroke-linecap="round"/></g>`;
  if (level === "amber") return `<g aria-label="${DESK.badgeWarning}"><path d="M${x} ${y - r}L${x + r * 1.05} ${y + r * .8}L${x - r * 1.05} ${y + r * .8}Z" fill="#f2b84b" stroke="#14171b" stroke-width="1" stroke-linejoin="round"/><path d="M${x} ${y - r * .35}L${x} ${y + r * .2}" stroke="#1c1c1e" stroke-width="${r * .24}" stroke-linecap="round"/><circle cx="${x}" cy="${y + r * .52}" r="${r * .13}" fill="#1c1c1e"/></g>`;
  return `<g aria-label="${DESK.badgeOk}"><circle cx="${x}" cy="${y}" r="${r}" fill="#2e8a55" stroke="#14171b" stroke-width="1"/><path d="M${x - r * .45} ${y}L${x - r * .1} ${y + r * .35}L${x + r * .48} ${y - r * .35}" fill="none" stroke="#fff" stroke-width="${r * .26}" stroke-linecap="round" stroke-linejoin="round"/></g>`;
}

// the ops alert text, built from DESK.ops' templates -- the
// placeholder values this file computes itself (ratios, rounded minutes, seat lists)
// go in via .replace(), never a backtick interpolation of display text.
const OPS_TEXT = {
  audio_doubled: (row) => ({ title: DESK.ops.audio_doubled.title,
    why: DESK.ops.audio_doubled.why.replace("{ratio}", row.ratio.toFixed(2)),
    act: DESK.ops.audio_doubled.act }),
  speech_discarded: (row) => ({ title: DESK.ops.speech_discarded.title,
    why: DESK.ops.speech_discarded.why.replace("{pct}", Math.round(row.rate * 100)),
    act: DESK.ops.speech_discarded.act }),
  stt_lag: (row) => ({ title: DESK.ops.stt_lag.title,
    why: DESK.ops.stt_lag.why.replace("{median}", row.median_s.toFixed(1)),
    act: DESK.ops.stt_lag.act }),
  turn_stuck: (row) => ({ title: DESK.ops.turn_stuck.title,
    why: DESK.ops.turn_stuck.why.replace("{seat}", row.seat).replace("{minutes}", Math.round(row.red_s / 60)),
    act: DESK.ops.turn_stuck.act.replace("{seat}", row.seat).replace("{passTurn}", DESK.passTurn),
    seat: row.seat }),
  // the earlier (~20s) warning, before turn_stuck's own 180s
  // boundary -- same seat, same hint, just said before the group has been stuck for minutes.
  turn_no_ack: (row) => ({ title: DESK.ops.turn_no_ack.title,
    why: DESK.ops.turn_no_ack.why.replace("{seat}", row.seat).replace("{secs}", Math.round(row.stuck_s)),
    act: DESK.ops.turn_no_ack.act.replace("{seat}", row.seat).replace("{passTurn}", DESK.passTurn),
    seat: row.seat }),
  reconnects: (row) => {
    const seat = Object.keys(row.per_seat).sort((a, b) => row.per_seat[b] - row.per_seat[a])[0];
    return { title: DESK.ops.reconnects.title,
             why: DESK.ops.reconnects.why.replace("{seat}", seat).replace("{count}", row.per_seat[seat]),
             act: DESK.ops.reconnects.act, seat: Number(seat) };
  },
  tap_bursts: (row) => {
    const person = Object.keys(row.per_person).sort((a, b) => row.per_person[b] - row.per_person[a])[0];
    return { title: DESK.ops.tap_bursts.title,
             why: DESK.ops.tap_bursts.why.replace("{person}", person).replace("{count}", row.per_person[person]),
             act: DESK.ops.tap_bursts.act };
  },
  voiceprint_short: (row) => {
    const person = Object.keys(row.short_clips)[0];
    return { title: DESK.ops.voiceprint_short.title,
             why: DESK.ops.voiceprint_short.why.replace("{person}", person)
               .replace("{secs}", row.short_clips[person].toFixed(1)).replace("{min}", row.min_s),
             act: DESK.ops.voiceprint_short.act };
  },
  nonmic_pcm: (row) => ({ title: DESK.ops.nonmic_pcm.title,
    why: DESK.ops.nonmic_pcm.why.replace("{count}", row.count), act: DESK.ops.nonmic_pcm.act }),
  model_calls: (row) => ({
    title: row.outcome === "timeout" || row.outcome === "timed_out"
      ? DESK.ops.model_calls.titleTimeout : DESK.ops.model_calls.titleSlow,
    why: DESK.ops.model_calls.why.replace("{module}", row.module)
      .replace("{detail}", row.duration_s != null ? row.duration_s.toFixed(1) + "s" : row.outcome),
    act: DESK.ops.model_calls.act }),
  // a seat QR card scanned from a second, different device while the
  // seat is already held (hub _on_seat_hello's refused branch) -- unlike a reconnect,
  // the two phones involved cannot resolve this themselves, so the alert itself carries
  // a "release seat" action (renderCard below), not just words.
  seat_conflict: (seat) => ({ title: DESK.ops.seat_conflict.title,
    why: DESK.ops.seat_conflict.why.replace("{seat}", seat), act: DESK.ops.seat_conflict.act, seat }),
};

// ---- alerts: real data only, no sim scenario. Classic desk-observed ones (not
// registered, role not recognised, empty seats) come from `seats`/`turn`; the GP-lesson
// ones come straight from desk_state.ops. "nobody is asking"
// has no data source yet -- intentionally not wired, not faked.
// the speaking cues -- Q1b/Q3/Q5/Q8 -- the only cues in which a
// seat's turn actually opens a mic. Pure, by the room-wide cue pointer (desk_state's own
// `cue_index`), never by a table's step (Q3's step is null, the same as Q0b's).
export const SPEAKING_CUE_NRS = ["1b", "3", "5", "8"];
export function speakingCueActive(desk) {
  const cue = desk ? cueProgress(CUE_SHEET, desk.cue_index).current : null;
  return !!cue && SPEAKING_CUE_NRS.includes(cue.nr);
}

// the seat whose turn is running right now -- only inside a speaking cue, else
// null (desk_state's `speaking_seat`, hub `_speaking_seat()`).
export function speakingSeat(table) {
  const d = table.desk;
  if (!d || !speakingCueActive(d)) return null;
  return typeof d.speaking_seat === "number" ? d.speaking_seat : null;
}

// the all-tables transcript chip -- "live" (green, speaker's role symbol) while
// someone holds the mic AND its PCM arrives (desk_state.mic_live), "held" (yellow,
// symbol too) while the mic is open but silent, "idle" (red) when nobody holds it.
// The holder is desk_state.speaking_seat (hub `_speaking_seat()` = `_mic_holder_now()`
// as a seat, every phase) -- not cue-gated like speakingSeat() above.
// `icon` is the seat's object icon id (seats.icons, e.g. "object-2"), `color` its role
// colour; both null when idle. No seat number on the chip, only the symbol.
export function roomChipState(table) {
  const d = table && table.desk;
  const seat = d && typeof d.speaking_seat === "number" ? d.speaking_seat : null;
  if (seat === null) return { state: "idle", icon: null, color: null };
  const icons = table.seats && Array.isArray(table.seats.icons) ? table.seats.icons : [];
  return { state: d.mic_live === true ? "live" : "held",
           icon: icons[seat - 1] || `object-${(seat - 1) % 5}`,
           color: ROLE_COLORS[(seat - 1) % ROLE_COLORS.length] };
}

// the tile's own mic line -- "Mic: seat N · speaking" while a speaking turn runs,
// null (hidden) otherwise. Permission is NOT this line's business.
export function micLineText(table) {
  const seat = speakingSeat(table);
  return seat === null ? null : DESK.micSpeaking.replace("{seat}", seat);
}

// first-seen time (ms) per connected seat still without mic permission
// (desk_state.mic_gate.blocked). Pure: previous map + blocked list + now -> new map; a seat
// that got its permission (or left) drops out, so its clock restarts next time.
export const MIC_MISSING_AMBER_MS = 20000;
export function trackMicMissing(prev, blocked, now) {
  const out = {};
  (Array.isArray(blocked) ? blocked : []).forEach((s) => {
    out[s] = prev && typeof prev[s] === "number" ? prev[s] : now;
  });
  return out;
}

export function alertsFor(table, now = Date.now()) {
  const out = [];
  const add = (lvl, title, why, act, owner, seat, release) =>
    out.push({ lvl, title, why, act, owner, seat, release: !!release });
  const ops = table.desk ? table.desk.ops : null;
  const step = table.desk ? table.desk.step : table.step;
  const interview = step === null || step === undefined;
  const ring = table.seats ? table.seats.ring_size : 0;
  const connected = table.seats ? table.seats.connected : [];

  // a textfile (roles/questions/setting_questions/app_strings/
  // strings) that fell back to its last good version on disk --
  // only carries the bare name, DESK.textfileInvalid is where the wording lives.
  if (table.desk && Array.isArray(table.desk.textfile_errors)) {
    table.desk.textfile_errors.forEach((name) => {
      add("red", DESK.textfileInvalidTitle, DESK.textfileInvalid.replace("{name}", name), "", "operator");
    });
  }

  // an interview turn whose asker seat has no logged-in phone (no question cards).
  if (table.desk && table.desk.asker_without_phone) add("red", DESK.askerNoPhoneTitle.replace("{nn}", table.nn), DESK.askerNoPhone, "", "operator");
  // a poster the image service refused (moderated) even after the one softened retry.
  if (table.desk && table.desk.poster && table.desk.poster.status === "refused") {
    add("red", DESK.posterRefusedTitle.replace("{nn}", table.nn), DESK.posterRefused, DESK.posterRefusedAct, "operator");
  }
  if (ops) {
    if (ops.turn_stuck.level === "red") {
      const a = OPS_TEXT.turn_stuck(ops.turn_stuck);
      add("red", a.title, a.why, a.act, "operator", a.seat);
    }
    // fires well before turn_stuck's own red (180s) -- a group with
    // an open turn and nobody's phone showing Start/Done for ~20s already deserves the
    // "reload the phone, then Pass the turn on" hint, not just a silent wait for red.
    // one problem, one line -- the higher level wins. A red turn_stuck already
    // says "the turn is stuck"; the amber turn_no_ack for the SAME table is hidden.
    if (ops.turn_no_ack && ops.turn_no_ack.level === "amber" && ops.turn_stuck.level !== "red") {
      const a = OPS_TEXT.turn_no_ack(ops.turn_no_ack);
      add("amber", a.title, a.why, a.act, "operator", a.seat);
    }
    if (ops.audio_doubled.level === "red") {
      const a = OPS_TEXT.audio_doubled(ops.audio_doubled);
      add("red", a.title, a.why, a.act, "operator");
    }
    const amberOrRed = (row) => row.level === "amber" || row.level === "red";
    if (amberOrRed(ops.model_calls)) {
      const a = OPS_TEXT.model_calls(ops.model_calls);
      add(ops.model_calls.level, a.title, a.why, a.act, "operator");
    }
    if (amberOrRed(ops.speech_discarded)) {
      const a = OPS_TEXT.speech_discarded(ops.speech_discarded);
      add(ops.speech_discarded.level, a.title, a.why, a.act, "facilitator");
    }
    if (amberOrRed(ops.stt_lag)) {
      const a = OPS_TEXT.stt_lag(ops.stt_lag);
      add(ops.stt_lag.level, a.title, a.why, a.act, "operator");
    }
    if (amberOrRed(ops.reconnects)) {
      const a = OPS_TEXT.reconnects(ops.reconnects);
      add(ops.reconnects.level, a.title, a.why, a.act, "operator", a.seat);
    }
    if (amberOrRed(ops.nonmic_pcm)) {
      const a = OPS_TEXT.nonmic_pcm(ops.nonmic_pcm);
      add(ops.nonmic_pcm.level, a.title, a.why, a.act, "operator");
    }
    if (amberOrRed(ops.tap_bursts)) {
      const a = OPS_TEXT.tap_bursts(ops.tap_bursts);
      add(ops.tap_bursts.level, a.title, a.why, a.act, "facilitator");
    }
    if (amberOrRed(ops.voiceprint_short)) {
      const a = OPS_TEXT.voiceprint_short(ops.voiceprint_short);
      add(ops.voiceprint_short.level, a.title, a.why, a.act, "operator");
    }
    // one alert per conflicted seat (never collapsed to "the worst one",
    // unlike reconnects/tap_bursts above) -- each carries its own "release" action, so the
    // operator releases exactly the seat that needs it, not a guess from a single summary.
    // the poster title was rejected/retried/shortened
    // (title notes) -- one amber line, the last note is the outcome.
    const pn = table.desk && table.desk.poster && table.desk.poster.title_notes;
    if (Array.isArray(pn) && pn.length) {
      add("amber", DESK.ops.poster_title.title,
        DESK.ops.poster_title.why.replace("{note}", pn.join(" · ")), DESK.ops.poster_title.act, "operator");
    }
    if (amberOrRed(ops.seat_conflict)) {
      for (const seat of ops.seat_conflict.seats) {
        const a = OPS_TEXT.seat_conflict(seat);
        add(ops.seat_conflict.level, a.title, a.why, a.act, "operator", seat, true);
      }
    }
  }

  // logged-in seats without mic permission -- one line per table, amber once a seat
  // has been missing >= 20 s, red at once if that seat holds the turn in a speaking cue.
  const since = table.micMissingSince || {};
  const blockedNow = table.desk && table.desk.mic_gate && Array.isArray(table.desk.mic_gate.blocked)
    ? table.desk.mic_gate.blocked : [];
  const turnSeat = speakingSeat(table);
  const redMic = turnSeat !== null && blockedNow.includes(turnSeat);
  const overdue = blockedNow.filter((s) => typeof since[s] === "number" && now - since[s] >= MIC_MISSING_AMBER_MS);
  if (redMic || overdue.length) {
    const seats = [...new Set([...overdue, ...(redMic ? [turnSeat] : [])])].sort((a, b) => a - b);
    add(redMic ? "red" : "amber", "", DESK.micMissing.replace("{seats}", seats.join(", ")), "", "operator");
  }

  // "Not registered" + "Empty seats" had the same cause -- one line now,
  // "Seats 1, 4 not connected" (amber in the interview, info otherwise).
  if (table.seats && ring > 0 && connected.length > 0 && connected.length < ring) {
    const missing = [];
    for (let s = 1; s <= ring; s++) if (!connected.includes(s)) missing.push(s);
    add(interview ? "amber" : "info", "", DESK.seatsNotConnected.replace("{seats}", missing.join(", ")),
       "", "operator");
  }
  if (table.turn && table.turn.state === "not_recognised") {
    add("amber", DESK.roleUnrecognised, DESK.roleUnrecognisedWhy, DESK.roleUnrecognisedAct, "facilitator");
  }
  // a late prologue turns the tile amber (with a hint), not just its status text.
  if (step === "prologue" && table.sceneState && table.sceneState.state === "late") {
    add("amber", DESK.sceneLabel.late, DESK.sceneLateAlertWhy, DESK.sceneLateAlertAct, "facilitator");
  }
  return out;
}

function alertLevel(alerts) {
  if (alerts.some((a) => a.lvl === "red")) return "red";
  if (alerts.some((a) => a.lvl === "amber")) return "amber";
  return "ok";
}

class GodTable {
  constructor(nn, token, index) {
    this.nn = nn;
    this.token = token;
    this.index = index;
    this.ws = null;
    this.seats = null;
    this.desk = null;
    this.micMissingSince = {}; // seat -> first-seen ms without mic permission
    this.turn = null;
    this.speakQueue = null;
    this.talkShare = null;
    this.settingCheck = null;
    this.answeredAt = {}; // id -> Date.now of its last NEW answer, for the 10s highlight
    this.settingHint = null;
    this.discussionEval = null; // the Q5 W-line, same emit the phones read
    this.sceneState = null;
    this.result = null;
    this.lastWords = null; // the Live line's source, finals only (see onmessage)
    // set/cleared by GodDesk._updateSttLive -- non-null
    // exactly while the STT-live panel is drilled into THIS table, the mounted
    // transcript-strip.js instance that the "words"/"words_confirmed" cases below
    // forward the raw wire event to, unchanged (createStrip() owns its own state).
    this.strip = null;
    // the CURRENT, still-unconfirmed
    // utterance -- Speechmatics sends the whole partial text so far on every message,
    // so this is overwritten wholesale, never appended to. Cleared the moment this same
    // utterance's own final lands (one way or another, see onmessage) -- there is never
    // a partial AND its own final visible at once.
    this.partial = null;
    this.roomFrom = null; // origin table of the Q8 room-wide speaker (speak_queue)
    this.roomMode = null; // room-wide, but mirrored on every table's own socket
    this.onEvent = null;   // set by GodDesk once all tables exist
    this.connect();
  }

  connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    let ws;
    try {
      ws = new WebSocket(`${proto}://${location.host}/table/${this.nn}/ws?t=${encodeURIComponent(this.token)}`);
    } catch (e) {
      setTimeout(() => this.connect(), 1000);
      return;
    }
    this.ws = ws;
    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "hello", table: this.nn, client: "desk",
                               clock: performance.timeOrigin + performance.now(), view: "all" }));
      if (this.onEvent) this.onEvent();
    };
    ws.onmessage = (m) => {
      if (typeof m.data !== "string") return;
      let ev;
      try { ev = JSON.parse(m.data); } catch (e) { return; }
      if (!ev || typeof ev !== "object") return;
      switch (ev.type) {
        case "seats": this.seats = ev; break;
        case "desk_state":
          this.desk = ev;
          // client-side first-seen clock per mic-less seat.
          this.micMissingSince = trackMicMissing(this.micMissingSince,
            ev.mic_gate && ev.mic_gate.blocked, Date.now());
          break;
        case "turn": this.turn = ev; break;
        case "speak_queue":
          this.speakQueue = ev;
          // Q8's room-wide queue -- remember the table whose phone spoke last
          // (sticky across a pause), see sttLiveLines().
          if (ev.scope === "room" && ev.speaking_from && ev.speaking_from.table) {
            this.roomFrom = ev.speaking_from.table;
          }
          break;
        case "talk_share": this.talkShare = ev; break;
        case "setting_check": {
          // the newest answer gets a 10s highlight -- only a row whose
          // answer text actually CHANGED counts as "newest" (a replay on reconnect, GP
          // finding 29, must not re-flash every already-answered row).
          const prev = this.settingCheck && Array.isArray(this.settingCheck.items) ? this.settingCheck.items : [];
          const prevAnswer = new Map(prev.map((it) => [it.id, it.answer]));
          (ev.items || []).forEach((it) => {
            if (it.state === "answered" && it.answer && it.answer !== prevAnswer.get(it.id)) {
              this.answeredAt[it.id] = Date.now();
            }
          });
          this.settingCheck = ev;
          break;
        }
        case "setting_hint": this.settingHint = ev; break;
        case "discussion_eval": this.discussionEval = ev; break;
        case "scene_state": this.sceneState = ev; break;
        case "desk_control_result": this.result = ev; break;
        // the hub already broadcasts `words` to every socket on this table,
        // desk included (TableHub.serve_socket adds it to the same `self.sockets` emit()
        // reaches) -- no hub change needed.
        // a partial now DOES reach the desk (a 9s intro in Q1b,
        // never finalized -> the desk showed nothing at all while a person was actually talking) -- kept separate from lastWords (finals-only) in
        // its own `partial` field instead.
        case "words":
          // the raw event, unchanged, same as table.js's own
          // onHubEvent() already feeds the phones' strips -- a no-op while this table
          // isn't the one drilled into (this.strip is null outside that).
          if (this.strip) this.strip.onWords(ev);
          if (!ev.final) {
            if (ev.text) this.partial = { person: ev.person, text: ev.text };
            break;
          }
          this.partial = null;   // this utterance is settled now, one way or another
          if (!ev.text) return;
          this.lastWords = { person: ev.person, text: ev.text };
          break;
        // the strip builds confirmed text up fragment by
        // fragment -- same event table.js's own phones already read, now reaching the
        // desk's mounted strip too. Nothing else on GodTable keeps this event.
        case "words_confirmed":
          if (this.strip) this.strip.onWordsConfirmed(ev);
          break;
        // "words_history" (the hub's full-transcript replay on a desk hello, hub's
        // `_words_history_payload()`, unchanged) falls to `default` below on purpose --
        // nothing here keeps a transcript history to replay it into any more.
        case "room_mode": this.roomMode = ev; break;
        default: return;
      }
      if (this.onEvent) this.onEvent();
    };
    ws.onclose = () => {
      this.ws = null;
      if (this.onEvent) this.onEvent();
      setTimeout(() => this.connect(), 1000);
    };
    ws.onerror = () => {};
  }

  get live() { return !!this.ws && this.ws.readyState === WebSocket.OPEN; }
  get step() { return this.desk ? this.desk.step : undefined; }
  // the hub's own _vorstellen_desk_payload,
  // already riding along inside desk_state -- who speaks now, plus the per-seat STT
  // connectivity check.
  get vorstellen() { return this.desk ? this.desk.vorstellen : null; }
  get connectedCount() { return this.seats ? (this.seats.connected || []).length : 0; }
  get ringSize() { return this.seats ? this.seats.ring_size : 0; }
  get empty() { return this.seats !== null && this.connectedCount === 0; }

  send(msg) {
    if (!this.live) {
      this.result = { ok: false, action: msg.action, error: DESK.notConnectedError };
      if (this.onEvent) this.onEvent();
      return;
    }
    this.ws.send(JSON.stringify({ type: "desk_control", table: this.nn, ...msg }));
  }

  // the seat currently holding the mic, while a turn is open (reuses
  // ops.turn_stuck.seat -- set at every turn_start, cleared at turn_done, independent
  // of whether the turn is stuck -- instead of a second hub emission for the same fact).
  micSeat() {
    return this.desk && this.desk.ops ? this.desk.ops.turn_stuck.seat : null;
  }
}

// The per-seat hover (op-seat/seatTip) -- "Table X · Seat Y" + the seat's object (the only
// per-seat identity the hub's `seats` event actually carries, table_views
// connected_seats_payload()'s objects[]) + connected/empty + "on the mic" at the mic.
function seatTip(table, seat, connected, isMic, obj, seatAlerts) {
  let html = `<div class="tt-h">${DESK.tableLabel.replace("{nn}", table.nn)} · ${seatTxt(seat)}</div>`;
  if (obj) html += `<div class="tt-who">${esc(obj)}</div>`;
  html += `<div class="tt-state">${connected ? DESK.phoneConnectedTip : DESK.seatEmptyTip}${isMic ? ` · <b>${DESK.micOnTip}</b>` : ""}</div>`;
  html += seatAlerts.map(ttAlert).join("");
  return html;
}

// the shared mic badge -- the EXACT path/rect
// data of the Lucide mic icon already used elsewhere in this repo (stage/
// the stage assets), scaled
// and positioned like badge() above rather than loaded over the network: the
// desk's own per-table static-asset route
// only ever serves flat `.html`/`.js` files, no image route exists here at
// all, and inline vector primitives are this file's own existing convention
// for every other per-seat badge (badge() itself). `op-mic-ok` is a plain
// hook class, read back by tests the same way `op-turn` already is.
// three seat states -- not logged in = grey seat, no icon; logged in without
// mic permission = RED mic (`op-mic-missing`); logged in + permission = GREEN mic
// (`op-mic-ok`, floor green #1a7f37).
export const MIC_OK_COLOR = "#1a7f37";
export const MIC_MISSING_COLOR = "#d1242f";
// the Q1b "Next person" button -- only while an introductions round still has a
// current seat (desk_state.vorstellen.current; null/absent outside Q1b or once through).
export function vorstellenSkipVisible(desk) {
  return !!(desk && desk.vorstellen && desk.vorstellen.current);
}

function micIcon(cx, cy, r, color = MIC_OK_COLOR, cls = "op-mic-ok") {
  const scale = (2 * r) / 24;
  return `<g class="${cls}"><circle cx="${cx}" cy="${cy}" r="${r + 1.5}" fill="#0b0c0e" stroke="#14171b" stroke-width="1"/>` +
    `<g transform="translate(${cx - r} ${cy - r}) scale(${scale})" fill="none" stroke="${color}" ` +
    `stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">` +
    `<path d="M12 19v3"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><rect x="9" y="2" width="6" height="13" rx="3"/></g></g>`;
}

// seat ring svg (room map scale r=50/26/12 or card scale r=34/14/8, shared layout math).
// `seatTips`/`alerts` on: room map, each seat gets its own `<g class="op-seat"
// data-tip="...">` plus the seat's own problem badge, moved in here from
// roomMap()'s old separate seatBadges loop so the badge sits inside the same hover group.
export function seatRing(table, cx, cy, tableR, seatR, showNumbers, opts) {
  const { seatTips = false, alerts = [] } = opts || {};
  const ring = table.ringSize || 5;
  const connected = table.seats ? table.seats.connected : [];
  const objects = table.seats ? table.seats.objects : null;
  const mic = table.micSeat();
  // a seat's own mic-permission badge -- allowed
  // iff CONNECTED and NOT in desk_state's own `mic_gate.blocked`
  // (the hub's `blocked_seats`: connected seats that have not
  // (yet) allowed their mic, blocked or still pending both count, so "not
  // blocked" among the connected is exactly "allowed"). `table.desk` is null
  // before the first desk_state ever lands -- fail closed, no badge, never a
  // crash, same posture as every other `table.desk && ...` read in this file.
  const micGate = table.desk && table.desk.mic_gate;
  const micBlocked = micGate && Array.isArray(micGate.blocked) ? new Set(micGate.blocked) : null;
  const seatLvl = {};
  if (seatTips) alerts.forEach((a) => { if (a.seat && seatLvl[a.seat] !== "red") seatLvl[a.seat] = a.lvl; });
  let out = `<circle cx="${cx}" cy="${cy}" r="${tableR}" fill="#22262c" stroke="#3a414a" stroke-width="2"/>`;
  for (let s = 1; s <= ring; s++) {
    const a = (-90 + (s - 1) * (360 / ring)) * Math.PI / 180;
    const x = cx + (tableR + seatR + 6) * Math.cos(a), y = cy + (tableR + seatR + 6) * Math.sin(a);
    const pres = connected.includes(s), col = ROLECOL[(s - 1) % ROLECOL.length];
    let seatSvg = "";
    if (mic === s) {
      seatSvg += `<circle cx="${x}" cy="${y}" r="${seatR + 3}" fill="#0b0c0e"/><circle cx="${x}" cy="${y}" r="${seatR + 1.5}" fill="#14171b" class="op-turn" stroke="#fff" stroke-width="1.5"/>`;
    }
    seatSvg += `<circle cx="${x}" cy="${y}" r="${seatR}" fill="${pres ? col : "#2a2e34"}" stroke="${pres ? col : "#2a2e34"}" stroke-width="1.5"/>`;
    if (showNumbers) seatSvg += `<text x="${x}" y="${y + seatR * .35}" text-anchor="middle" font-size="${seatR}" font-weight="700" fill="${pres ? "#fff" : "#6b737d"}">${s}</text>`;
    if (pres && micBlocked && !micBlocked.has(s)) seatSvg += micIcon(x - 9, y - 9, 6);
    else if (pres && micBlocked) seatSvg += micIcon(x - 9, y - 9, 6, MIC_MISSING_COLOR, "op-mic-missing");
    if (seatTips) {
      if (seatLvl[s]) seatSvg += badge(seatLvl[s], x + 9, y + 9, 6);
      const tip = seatTip(table, s, pres, mic === s, objects ? objects[s - 1] : "",
                          alerts.filter((al) => al.seat === s));
      out += `<g class="op-seat" data-tip="${attr(tip)}">${seatSvg}</g>`;
    } else {
      out += seatSvg;
    }
  }
  return out;
}

function ttAlert(a) {
  return `<div class="tt-p tt-${a.lvl}"><div class="tt-t">${a.lvl === "red" ? "✕ " : a.lvl === "amber" ? "⚠ " : ""}${esc(a.title)}</div>` +
    (a.why ? `<div class="tt-why">${esc(a.why)}</div>` : "") + (a.act ? `<div class="tt-do">→ ${esc(a.act)}</div>` : "") + "</div>";
}

// the old single-row SVG room map (roomMap) and
// its side legend are gone -- the fixed 8-tile room map (GodDesk.renderRoomMap() below)
// IS the per-table UI now (seat ring, alerts, controls, all in the tile itself), and the
// map-wide hover tooltip (ttAlert(), still used by seatTip()/seatRing() for per-seat
// hover) has nothing left to attach a room-wide legend to.

function buildFeed(tables, alertsByNn) {
  const feed = [];
  tables.forEach((t) => (alertsByNn.get(t.nn) || []).forEach((a) => feed.push({ nn: t.nn, a })));
  feed.sort((x, y) => (x.a.lvl === "red" ? 0 : 1) - (y.a.lvl === "red" ? 0 : 1) || x.nn.localeCompare(y.nn));
  return feed.slice(0, 10);
}

// one alert line = title and why, the same text on the
// tile's own alert list and in the messages panel -- dropped the remedy (`act`).
export function alertLineText(a, icon) {
  // one line, status only -- the act tip is no longer shown.
  return `${icon || ""}` + (a.title ? `${a.title}: ${a.why}` : a.why);
}

// the hanging-group signal the tile already turns
// red on (ops.turn_stuck, alertsFor()) -- also marks "pass the turn" as the action.
export function turnStuck(table) {
  const ops = table.desk && table.desk.ops;
  return !!(ops && ops.turn_stuck && ops.turn_stuck.level === "red");
}

// cue 6 distinguishes THREE
// states per group (writing / done / poster). `sceneState` alone (waiting/late/
// ready/failed) only reflects the prologue TEXT job; once the separate poster image job
// is also "ok", the group is at "poster".
// Pure (two strings in, a display-state key out). Falsy sceneState -> null.
export function prologueDisplayState(sceneState, posterStatus) {
  if (!sceneState) return null;
  if (sceneState === "ready" && posterStatus === "ok") return "poster";
  return sceneState;
}

// The tile's [data-gm=stage] mark (writing / done / poster) -- only
// while the table is in the prologue step and a scene_state has arrived; a failed
// prologue shows no stage (its red/amber alert and status line say it instead).
export function prologueStage(table) {
  const step = table.desk ? table.desk.step : table.step;
  if (step !== "prologue" || !table.sceneState) return null;
  const posterStatus = table.desk && table.desk.poster ? table.desk.poster.status : null;
  const d = prologueDisplayState(table.sceneState.state, posterStatus);
  return { waiting: "writing", late: "writing", ready: "done", poster: "poster" }[d] || null;
}

// The phase name stays
// visible on every card, not only in the room-wide header above the map. Exported (pure,
// takes only `table`) so the sort/prologue/feedback branches of the status line are unit-testable
// without a real hub having to drive a table all the way through those steps.
export function statusLine(table) {
  const step = table.step;
  const label = phaseLabel(step === undefined ? null : step);
  if (table.seats === null) return `${label} · ${DESK.noneConnected}`;
  if (step === undefined || step === null) {
    const t = table.turn;
    if (!t || !t.state) return label;
    const turnPart = DESK.turnState[t.state] || t.state;
    const lapPart = typeof t.lap === "number" ? DESK.roundLabel.replace("{lap}", t.lap) : "";
    return `${label} · ${turnPart}${lapPart}`;
  }
  if (step === "sort") {
    const chk = table.settingCheck;
    const items = chk && Array.isArray(chk.items) ? chk.items : null;
    const done = items ? items.filter((it) => it.state === "answered").length : 0;
    const total = items ? items.length : 6;
    const hint = table.settingHint;
    const hintPart = hint
      ? DESK.hintPart.replace("{pct}", { 1: "50", 2: "75", 3: "90" }[hint.level] || hint.level) : "";
    const sq = table.speakQueue;
    const sqPart = sq && sq.speaking
      ? DESK.speakingPart.replace("{person}", sq.speaking)
        + (sq.queue && sq.queue.length ? DESK.waitingPart.replace("{names}", sq.queue.join(", ")) : "")
      : DESK.queueEmpty;
    return `${label} · ${DESK.wqSummary.replace("{done}", done).replace("{total}", total)}${hintPart}${sqPart}`;
  }
  if (step === "prologue") {
    const sc = table.sceneState;
    const posterStatus = table.desk && table.desk.poster ? table.desk.poster.status : null;
    const display = sc ? prologueDisplayState(sc.state, posterStatus) : null;
    return display ? (DESK.sceneLabel[display] || label) : label;
  }
  if (step === "feedback") {
    return DESK.feedbackStatus;
  }
  // who speaks now, plus the
  // mic/STT connectivity check -- hub's own _vorstellen_desk_payload() words, shown
  // verbatim (greppable "STT ok (N words)"/"no text").
  if (step === "vorstellen") {
    const v = table.vorstellen;
    if (!v) return label;
    const stt = v.stt || {};
    const sttPart = Object.keys(stt).length
      ? " · " + Object.entries(stt).map(([p, s]) => `${p} ${s}`).join(", ")
      : "";
    const speakingPart = v.speaking ? DESK.speakingPart.replace("{person}", v.speaking) : DESK.waitingForSpeak;
    return `${label}${speakingPart}${sttPart}`;
  }
  return label;
}

// No live transcript on the phones, it shows only in
// God Mode: one line per table card, who spoke last and the last FINAL thing they said --
// never a partial (GodTable's "words" case below already drops those, so `table.lastWords`
// only ever holds a final). Exported, pure (only `table`), same testability pattern as
// statusLine above -- reads the real
// hub's `words`/talk_share events.
// Shared by liveLine() and stripSpeaker() below: the one given-name source that
// actually reaches the desk today is
// `table.talkShare.shares[].given`, the interview-window hint; nothing else is wired
// onto GodTable yet. Falls back to the bare person token outside that window, same as
// liveLine() always has.
function givenNameFor(table, person) {
  const shares = (table.talkShare && table.talkShare.shares) || [];
  const share = shares.find((s) => s.person === person);
  return (share && share.given) || person || "";
}

export function liveLine(table) {
  const w = table.lastWords;
  if (!w || !w.text) return "";
  const who = givenNameFor(table, w.person);
  return who ? `${DESK.live} · ${who}: ${w.text}` : `${DESK.live}: ${w.text}`;
}

// the STT-live panel -- room-wide by default
// (every table's own last final line, the old per-card "Live" line moved here), tap a
// tile to filter to that table, tap a seat to filter further to that person. Pure
// (tables + a filter in, the lines to show out), no DOM -- node-testable the same way
// liveLine() above is.
export function sttLiveLines(tables, filter) {
  const relevant = filter && filter.nn ? tables.filter((t) => t.nn === filter.nn) : tables;
  const lines = [];
  relevant.forEach((t) => {
    // a table with no final yet (e.g. 9s of Q1b intro that never got an EndOfUtterance) is no longer silently
    // skipped if a partial is actually running -- "desk empty" while a person IS
    // speaking was the complaint. `lastWords` (a settled final) still wins when both
    // exist; `partial: true` marks the fallback so the renderer can style it as running.
    const w = t.lastWords;
    const p = t.partial;
    const source = w && w.text ? { person: w.person, text: w.text, partial: false }
      : p && p.text ? { person: p.person, text: p.text, partial: true } : null;
    if (!source) return;
    // the hub fans the room-wide feedback speaker's words to
    // every table channel -- show them once, in the row of the table whose phone is
    // speaking (speak_queue.speaking_from.table, sticky after the turn), not eight times.
    if (t.step === "feedback" && t.speakQueue && t.speakQueue.scope === "room"
        && t.roomFrom !== t.nn) return;
    if (filter && filter.person && source.person !== filter.person) return;
    lines.push({ nn: t.nn, ...source });
  });
  return lines;
}

// the STT-live panel's per-table drill-in used to be a
// self-built, scrollable full-history list (historyLines()/partialLine(), now gone --
// see GodTable.strip) -- it mounts the shared transcript-strip.js's createStrip()
// instead, which never shows WHO is talking (confirmed/tentative TEXT only). This
// supplies that label: a running partial wins over the last settled final, same
// priority liveLine()/sttLiveLines() already use (GodTable clears `partial` the
// moment its own final lands, so the two are never both current at once).
export function stripSpeaker(table) {
  const w = table.partial || table.lastWords;
  if (!w || !w.text) return "";
  return givenNameFor(table, w.person);
}

// one seat tick per person in Q1b "introductions"'s
// own fixed seat order -- "✓"/"✗" once hub's async STT-check call resolves for that
// seat, "·" ("not yet") before its turn, while the call is still in flight, or after any
// failure of the call (hub's own hard rule: a failure never produces "✗", only a
// successful call that judged the text as not meaningful does). Plain data (table in,
// rows out), same testability pattern as settingRows()/discussionWSlots() above --
// renderCard() below is its only DOM consumer.
export function sttTicks(table) {
  const v = table.vorstellen;
  if (!v || !Array.isArray(v.order)) return [];
  const ticks = v.stt_tick || {};
  return v.order.map((person) => ({ person, tick: ticks[person] || "·" }));
}

// the six W-questions per table, label + state + answer text, plus a
// "just answered" flag for the 10s highlight -- a plain data function (table + nowMs
// in, rows out), no DOM, so it is node-testable against a fixture exactly like
// statusLine() above. `table.answeredAt` (set by GodTable on a changed answer) carries
// the timestamp; this function only reads it.
export function settingRows(table, nowMs) {
  const rows = checklistRows(table.settingCheck, STRINGS.settingCheck.questions);
  const answeredAt = table.answeredAt || {};
  return rows.map((r) => ({
    ...r,
    fresh: typeof answeredAt[r.id] === "number" && (nowMs - answeredAt[r.id]) < 10000,
  }));
}

// God Mode's own Q5 W-line, fed from the SAME "discussion_eval"
// emit the phones already read (hub _emit_disc_eval(), table.js renderDiscussionEval())
// -- no second emit mechanism. One slot per W_WORDS key (strings.js discussion.wLabels'
// own fixed order), text + state picked by the same priority the phone's own
// rows_for_display() status already encodes: a confirmed ("standing") answer wins over an
// open/disagreement candidate, which wins over a rejected one that is still visible
// (a rule of its own) -- before any "discussion_eval" event has ever arrived (table.
// discussionEval still null, true for the whole 0-12 min window) every slot shows
// the dash placeholder, never a crash.
export function discussionWSlots(table) {
  const rows = (table.discussionEval && Array.isArray(table.discussionEval.rows))
    ? table.discussionEval.rows : [];
  const byW = {};
  rows.forEach((r) => { byW[r.w] = r; });
  return Object.keys(STRINGS.discussion.wLabels).map((w) => {
    const label = STRINGS.discussion.wLabels[w];
    const r = byW[w];
    if (r && Array.isArray(r.bold) && r.bold.length) {
      return { w, label, text: r.bold.join(" / "), state: "confirmed" };
    }
    if (r && Array.isArray(r.open) && r.open.length) {
      return { w, label, text: r.open.join(" / "), state: "open" };
    }
    if (r && Array.isArray(r.struck) && r.struck.length) {
      return { w, label, text: r.struck.join(" / "), state: "rejected" };
    }
    return { w, label, text: "—", state: "none" };
  });
}

// three target layouts (wide 16:9 desk, tall portrait big screen,
// phone) replace the single `innerWidth < 900` switch this file used to have. A phone
// and a portrait big screen are both taller than wide, so WIDTH tells them apart; wide
// is everything else. `?layout=` always wins over auto-detect.
export function detectLayout(width, height) {
  if (width <= 480) return "phone";
  if (height > width) return "tall";
  return "wide";
}

export function resolveLayout(search, width, height) {
  const want = new URLSearchParams(String(search || "")).get("layout");
  if (want === "wide" || want === "tall" || want === "phone") return want;
  return detectLayout(width, height);
}

// the busy text for the W-row -- names the call AND,
// once the hub carries `started_at` (additive wire field, WALL ms, hub's
// `_emit_disc_eval()`), how long it has already been running, not just a shimmer class.
// `null` whenever there is nothing to show (no event yet, or not busy).
export function discussionEvalStatusText(discussionEval, nowMs) {
  if (!discussionEval || !discussionEval.busy) return null;
  const startedAt = discussionEval.started_at;
  if (typeof startedAt !== "number") return DESK.discEvaluating;
  const secs = Math.max(0, Math.round((nowMs - startedAt) / 1000));
  return DESK.discEvaluatingFor.replace("{s}", secs);
}

// God Mode's own Q5 W-line -- always rendered (unlike the
// W-question rows above, which stay hidden until a setting_check ever arrives), since
// discussionWSlots() already defaults every slot to the dash placeholder before minute
// 12. `.op-disc-busy` carries the shimmer while an evaluation call is in flight
// (table.discussionEval.busy), same posture as the phone's own #discussion-eval-list.busy.
// plus a status line ("evaluating … (Ns)") and an
// "evaluate now" button bound to desk_control action "evaluate_now" -- the SAME
// evaluator hub's automatic speak-end path uses (`_disc_trigger_eval()`).
// built ONCE per table card
// (buildDiscussionWRow), patched in place every tick (updateDiscussionWRow) -- the
// button node never leaves the document between a press and its click.
function buildDiscussionWRow(table) {
  const wrap = el("div", "op-disc");
  wrap.dataset.gm = "w";
  const head = el("div", "op-disc-head");
  const status = el("span", "op-disc-status");
  status.hidden = true;
  const evalBtn = el("button", "op-btn op-disc-evaluate", DESK.discEvaluateNow);
  evalBtn.type = "button";
  evalBtn.addEventListener("click", () => table.send({ action: "evaluate_now" }));
  head.append(status, evalBtn);
  wrap.append(head);
  const rows = discussionWSlots(table).map((s) => {
    const row = el("div", "op-disc-row");
    const answer = el("span", "op-disc-answer");
    row.append(el("span", "op-wq-label", s.label), answer);
    wrap.append(row);
    return { row, answer };
  });
  return { wrap, status, evalBtn, rows };
}

function updateDiscussionWRow(refs, table, now) {
  const busy = !!(table.discussionEval && table.discussionEval.busy);
  refs.wrap.classList.toggle("op-disc-busy", busy);
  const statusText = discussionEvalStatusText(table.discussionEval, now);
  refs.status.hidden = !statusText;
  if (statusText) setText(refs.status, statusText);
  refs.evalBtn.disabled = !table.live;
  discussionWSlots(table).forEach((s, i) => {
    const r = refs.rows[i];
    if (!r) return;
    setClass(r.row, `op-disc-row op-disc-${s.state}`);
    r.row.title = s.text;
    setText(r.answer, s.text);
  });
}

// the cue-list table -- Cue/Title/Moderation/
// Plan · Actual, plus a "Duration" column (cue.minutes, see cueDurationText above)
// between Moderation and Plan · Actual. ALL controls -- Go,
// cue back, restart scene / restart everything, the jump hint -- sit in this widget's own
// header, never a separate row. Current cue
// highlighted (.op-cue-current, reusing .op-wq-row.op-wq-fresh's amber tint), next
// previewed (.op-cue-next, .op-btn.next's blue as a left border). All 11 rows render;
// gp-desk.html caps the scroll box (.op-cuesheet-scroll, [data-gm=cue-scroll]) to about
// three rows -- three visible, the rest by scrolling inside its own box.
function cueNextLabel(cue) {
  return cue ? DESK.cueNextLabel.replace("{nr}", cue.nr).replace("{name}", cue.name) : DESK.cueLastReached;
}

// Plan/Ist cell: the cumulative planned minutes from Q0 up to (not including) `index`.
// Still "actual –" (never a real clock time) -- the hub's own actual-start/drift
// fields (anchor_ms, actual_start_ms, drift_s, projected_end_ms)
// feed the head countdown and the drift chip (cueCountdown()/render()
// above), not this per-row cumulative cell, which did not ask to change.
function cuePlanText(cueSheet, index) {
  const cues = (cueSheet && Array.isArray(cueSheet.cues)) ? cueSheet.cues : [];
  const min = cues.slice(0, index).reduce((n, c) => n + (c.minutes || 0), 0);
  return DESK.cuePlanPending.replace("{min}", String(min));
}

// Pure: the "Duration" column -- cue `index`'s OWN planned
// minutes, straight from the cue sheet's `minutes` field, distinct from
// cuePlanText()'s cumulative total above. "–" for an index outside the sheet or a cue
// missing `minutes`, same never-crash posture as cuePlannedSeconds().
export function cueDurationText(cueSheet, index) {
  const cues = (cueSheet && Array.isArray(cueSheet.cues)) ? cueSheet.cues : [];
  const cue = cues[index];
  return cue && typeof cue.minutes === "number" ? DESK.cueDurationText.replace("{min}", String(cue.minutes)) : "–";
}

// built ONCE (GodDesk._build) --
// every cue row's content is static (CUE_SHEET never changes at runtime), so a
// tick only toggles .op-cue-current/.op-cue-next and the next-cue label
// (updateCueSheet() below). The four buttons are created here once; GodDesk binds
// their listeners once and only patches `.disabled`/`.due` afterwards.
function buildCueSheet(cueSheet) {
  const wrap = el("div", "op-cuesheet");
  wrap.dataset.gm = "cue-list";
  const head = el("div", "op-cuesheet-head");
  const nextLabel = el("span", "");
  head.append(el("span", "op-side-k", DESK.cueListTitle), nextLabel);
  // the colours.op-cue-current/.op-cue-next below
  // already use (yellow/blue) carry no label of their own -- this legend says so, next to
  // the cue-list title where it is read once, not per row.
  const legend = el("span", "op-cuesheet-legend");
  legend.append(el("i", "op-cue-legend-chip op-cue-legend-current"), el("span", "", DESK.cueLegendCurrent),
                el("i", "op-cue-legend-chip op-cue-legend-next"), el("span", "", DESK.cueLegendNext));
  head.append(legend);
  const goBtn = el("button", "op-btn op-cue-go", DESK.cueGo);
  goBtn.type = "button";
  goBtn.dataset.gm = "go";
  // The back/reset/jump-hint controls sit right next to Go on EVERY cue;
  // .op-cue-go's margin-left:auto pushes them to the header's right edge, Go first.
  const backBtn = el("button", "op-btn op-cue-back", DESK.cueBack);
  backBtn.type = "button";
  backBtn.dataset.gm = "cue-back";
  const resetSceneBtn = el("button", "op-btn op-cue-reset-scene", DESK.cueResetScene);
  resetSceneBtn.type = "button";
  resetSceneBtn.dataset.gm = "reset-scene";
  const resetBtn = el("button", "op-btn op-cue-reset", DESK.cueReset);
  resetBtn.type = "button";
  resetBtn.dataset.gm = "reset-all";
  const cuectl = el("span", "op-cuectl");
  cuectl.append(backBtn, resetSceneBtn, resetBtn);
  const jumpHint = el("span", "op-cue-jump", DESK.cueJumpHint);
  jumpHint.dataset.gm = "cue-jump";
  head.append(goBtn, cuectl, jumpHint);
  wrap.append(head);

  const scroll = el("div", "op-cuesheet-scroll");
  scroll.dataset.gm = "cue-scroll";
  const table = el("table");
  const thead = el("thead");
  const headRow = el("tr");
  [DESK.cueLabelHeader, DESK.cueTitleHeader, DESK.cueModHeader, DESK.cueDurationHeader, DESK.cuePlanHeader]
    .forEach((h) => headRow.append(el("th", "", h)));
  thead.append(headRow);
  table.append(thead);

  const tbody = el("tbody");
  const rowEls = (cueSheet.cues || []).map((cue, i) => {
    const row = el("tr");
    row.dataset.gm = "cue-row";
    row.dataset.k = String(i);
    row.append(el("td", "op-cue-nr", cue.nr));
    row.append(el("td", "op-cue-title", cue.name));
    const modCell = el("td");
    modCell.dataset.gm = "cue-mod";
    const modSpan = el("span", "op-cue-cell", cue.Facilitation || "–");
    modSpan.title = cue.Facilitation || "";
    modCell.append(modSpan);
    row.append(modCell);
    const durationCell = el("td", "op-cue-duration-cell", cueDurationText(cueSheet, i));
    durationCell.dataset.gm = "cue-duration";
    row.append(durationCell);
    const planCell = el("td", "op-cue-plan-cell", cuePlanText(cueSheet, i));
    planCell.dataset.gm = "cue-plan";
    row.append(planCell);
    // "Jump to ...: click a row" -- a test-only hint, not a real live-hub jump
    // (no hub action exists to set the cue pointer to an arbitrary index -- a
    // CustomEvent lets external tooling hook the intent without a wire round trip).
    row.addEventListener("click", () => row.dispatchEvent(
      new CustomEvent("cue-jump", { bubbles: true, detail: { nr: cue.nr, index: i } })));
    tbody.append(row);
    return row;
  });
  table.append(tbody);
  scroll.append(table);
  wrap.append(scroll);
  return { wrap, head, cuectl, nextLabel, rowEls, goBtn, backBtn, resetSceneBtn, resetBtn };
}

// DOM patch only (no node creation): current/next row highlight + the next-cue label.
function updateCueSheet(refs, progress) {
  setText(refs.nextLabel, progress.q0Ready ? DESK.cueQ0Ready : cueNextLabel(progress.next));
  setText(refs.goBtn, progress.q0Ready ? DESK.cueGoQ0Start : DESK.cueGo);
  refs.rowEls.forEach((row, i) => {
    setClass(row, i === progress.currentIndex ? "op-cue-current"
      : i === progress.currentIndex + 1 ? "op-cue-next" : "");
  });
  centerCurrentCue(refs, progress.currentIndex);
}

// Exactly three cue rows visible (previous,
// current, next) and the current one always in the middle -- re-centred only when the
// current cue changes, so a manual scroll to look ahead is not snapped back every tick.
function centerCurrentCue(refs, index) {
  const rows = refs.rowEls || [];
  const row = rows[index] || rows[0];
  if (!row) return;
  const box = row.closest(".op-cuesheet-scroll");
  if (!box || !row.offsetHeight) return;
  const head = box.querySelector("thead");
  const headH = head ? head.offsetHeight : 0;
  // rows differ in height (long moderation text): size the box to the real previous +
  // current + next rows, so all three are fully visible and the current one sits between
  const i = rows.indexOf(row);
  const prev = rows[i - 1], next = rows[i + 1];
  const first = prev || row, last = next || row;
  const span = last.offsetTop + last.offsetHeight - first.offsetTop;
  const want = Math.ceil(headH + span + 2) + "px";
  if (box.style.maxHeight !== want) { box.style.maxHeight = want; box.style.height = want; refs.t2CenteredIndex = undefined; }
  if (refs.t2CenteredIndex === index) return;
  refs.t2CenteredIndex = index;
  box.scrollTop = Math.max(0, first.offsetTop - headH);
}

// (Q0b): the per-table mic-permission start gate, from desk_state's own
// `mic_gate` block (hub, always present once desk_state has landed once). `micGate` is
// `table.desk && table.desk.mic_gate` -- undefined/null before the first desk_state.
export function micGateLineText(micGate) {
  const blocked = () => DESK.micGateBlocked.replace("{seats}", micGate.blocked.map(seatTxt).join(", "));
  let text = `${DESK.micGate}: ` + (!micGate ? "–" : micGate.ok ? DESK.micGateOk : blocked());
  if (micGate && micGate.override) text += ` (${DESK.micGateOverrideActive})`;
  return text;
}

// The force-start override button shows only while the gate is actually blocking
// something and nobody has already used the override -- once used, micGateLineText()
// above keeps it visible as "(Override aktiv)", this is only the one-time trigger.
export function forceStartVisible(micGate) {
  return !!(micGate && !micGate.ok && !micGate.override);
}

// "Retry poster" shows only for the one status POSTER_ATTEMPTS
// exhaustion actually produces -- "refused"/"blocked" are a content decision, not
// a stuck job, and "pending" means is already working on it.
// also for "refused" -- BFL moderation is not always a content
// decision (table 08: an age in the motif); poster softens the motif once on refusal.
export function retryPosterVisible(poster) {
  return !!(poster && (poster.status === "failed" || poster.status === "refused"));
}

// the room map is ALWAYS 8 tiles, regardless of
// how many table tokens are in this desk's own URL -- a group whose token is not open
// yet (or not even issued yet) renders this idle placeholder, never a crash, never a
// missing tile.
function renderIdleTile(pos, nn) {
  const card = el("article", "op-card op-tile-idle");
  card.id = `op-t${nn}`;
  card.dataset.gm = "tile";
  card.dataset.g = String(pos.g);
  card.dataset.status = "idle";
  card.style.gridRow = String(pos.row);
  card.style.gridColumn = String(pos.col);
  const title = el("div", "op-title");
  title.append(el("b", "op-tile-g", DESK.tileGroupLabel.replace("{g}", String(pos.g))));
  title.append(el("span", "pill pill-idle", DESK.tileNotConnectedStatus));
  card.append(title, el("p", "op-fine", DESK.tileIdleMsg));
  return card;
}

// small DOM-patch helpers -- a tick
// only ever writes a property when its value actually changed, so an unchanged desk
// costs no DOM mutation at all (and never disturbs a press, a hover or a selection).
function setText(node, text) {
  const s = String(text);
  if (node.textContent !== s) node.textContent = s;
}
function setClass(node, cls) {
  if (node.className !== cls) node.className = cls;
}
function setHTML(node, html) {
  if (node._html !== html) { node.innerHTML = html; node._html = html; }
}
// Rebuilds a button-free leaf list (STT lines, messages, speaker queue, W-question rows)
// only when its content signature changed -- never on a tick where nothing moved.
function rebuildIfChanged(holder, sig, build) {
  if (holder._sig === sig) return;
  holder._sig = sig;
  holder.replaceChildren(...build());
}

class GodDesk {
  constructor(root, tables) {
    this.root = root;
    this.tables = tables;
    // ONE skeleton -- `detectLayout`/`resolveLayout`
    // pick which of the three target layouts this tick uses; the CSS
    // budgets portrait/phone off the resulting data-layout
    // attribute, plus a few node reparentings for phone's sticky top bar, never a
    // second DOM/data-gm contract.
    // STT-live panel filter: null = room-wide, {nn} = one table, {nn, person} = one seat.
    this.sttFilter = null;
    // which table's mounted strip (if any) sttStripEl
    // currently holds -- see _updateSttLive().
    this._stripNn = null;
    this._stripTable = null;
    this.layout = null;            // set by update(); _arrange() runs when it changes
    this._progress = cueProgress(CUE_SHEET, undefined);
    // Go's double-fire guards (see _bindCueControls()): the cue index a Go press fired
    // against (+ when), so a tick in between cannot re-enable Go before the hub's own
    // pointer moved; and the time of the last pointerdown-fired Go, so the click that
    // completes the SAME physical press is consumed instead of firing a second time.
    this._cueGoLockedAt = null;
    this._cueGoLockedTs = 0;
    this._cueGoLockedReady = false;   // the Q0 timer start also unlocks Go
    this._cueGoPointerTs = 0;
    // the desk used to rebuild EVERY node
    // (root.replaceChildren()) every second and on every table event -- a button under a
    // press was often a fresh node by mouseup and its click was lost (Go needed several
    // presses live; pointerdown only papered over it for Go). Now the whole
    // skeleton -- every button, every container on the path from a button to the
    // document -- is built ONCE here; update() only patches text/classes/attributes in
    // place. Browsers drop a press whose target (or any ancestor) leaves the document
    // even for one synchronous instant, so reusing the button node alone is not enough:
    // its ancestors must persist too. Only a layout change (resize/rotate) reparents.
    this._build();
    tables.forEach((t) => { t.onEvent = () => this.update(); });
    this.update();
    setInterval(() => this.update(), 1000);
    window.addEventListener("resize", () => this.update());
  }

  // Kept as an alias: older callers/tests name the tick render().
  render() { this.update(); }

  _build() {
    this.root.replaceChildren();   // the ONLY full rebuild, once at startup
    this.screen = el("div", "op-screen op-desk");
    this.screen.dataset.gm = "desk";

    // ---- head: Q-label/phase/timer · clock/drift/end · KPI
    this.head = el("div", "op-head");
    this.headLeft = el("div");
    this.phaseLbl = el("div", "lbl");
    this.phaseEl = el("div", "op-phase");
    this.phaseEl.dataset.gm = "phase";
    this.timerEl = el("div", "op-left");
    this.timerEl.dataset.gm = "timer";
    // Head clock/drift/end: clock is always the
    // real local time, never dependent on the hub; drift/end fall back to the neutral
    // "±0 min"/"–" placeholders until the anchor/actual-start fields arrive.
    this.sched = el("div", "op-sched");
    this.clockEl = el("div", "op-clock");
    this.clockEl.dataset.gm = "clock";
    this.driftEl = el("span", "op-drift");
    this.driftEl.dataset.gm = "drift";
    this.endEl = el("div", "mut op-end");
    this.endEl.dataset.gm = "end";
    this.counts = el("div", "op-counts");
    this.counts.dataset.gm = "kpi";
    const countBox = (label) => {
      const box = el("div");
      const b = el("b", "", "0");
      box.append(b, el("span", "", label));
      return { box, b };
    };
    this.kpiPhones = countBox(DESK.phonesConnected);
    this.kpiRed = countBox(DESK.tablesRed);
    this.kpiAmber = countBox(DESK.tablesAmber);
    this.counts.append(this.kpiPhones.box, this.kpiRed.box, this.kpiAmber.box);

    this.bar = el("div", "op-bar");
    this.barFill = el("i");
    this.bar.append(this.barFill);

    // ---- cue list (Go/cue back/resets bound once, read this._progress at click time)
    this.cue = buildCueSheet(CUE_SHEET);
    this._bindCueControls();

    // ---- tools: room mode · Show/Probe · seat-QR toggle
    // there is no standalone "start room" button --
    // the wall/floor work state starts with the cue-list Go on Q0b (CUE_ENTRY["0b"]).
    // Dropped: the format switch and "next phase
    // (all)" -- both replaced by the cue list's own Go. The room-mode group stays (see
    // the comment above ROOM_TRANSITION_TARGETS): own feature.
    this.tools = el("div", "op-tools");
    this.tools.append(this._buildRoomMode(), this._buildModeSwitch(), this._buildQrGateToggle(),
      this._buildRoomLookButton());
    // the popup itself is a fixed overlay, appended to <body> ONCE --
    // never a child of `this.root` (_arrange() below calls `this.root.replaceChildren(...)`
    // on every layout change, which would otherwise wipe it out on a resize/rotate while
    // it happens to be open). Reachable on phone too: `_arrange()`'s phone branch
    // reparents the SAME `this.roomLookBtn` node next to the cue list (op-tools is
    // dropped entirely on phone), the modal needs no reparenting
    // of its own since it already lives outside `this.root`.
    document.body.append(this._buildRoomLookModal());

    // ---- body: room map · STT-live · messages + speaker queue
    this.map = this._buildRoomMap();
    this.sttLive = this._buildSttLive();
    this.rightCol = this._buildRightColumn();
    this.body = el("div", "op-body");

    // phone-only wrappers, built once, filled on _arrange
    this.phoneBar = el("div", "op-phone-bar");
    this.phoneBar.dataset.gm = "phone-bar";
    this.sttDetails = el("details", "op-collapsible");
    this.sttDetails.append(el("summary", "", DESK.sttLiveRoomTitle));
    this.rightDetails = el("details", "op-collapsible");
    this.rightDetails.append(el("summary", "", `${DESK.msgTitle} / ${DESK.queueTitle}`));

    this._wireTileHover();
  }

  // Places the persistent nodes for `layout` -- runs only when the layout changes (first
  // tick, resize/rotate, a `?layout=` edit), never on an ordinary poll tick.
  // phone flattens the 3-column body into one
  // stacked column -- top bar (Go + time), tiles, the cue list (back/reset/jump only),
  // then STT-live and messages/speaker queue collapsed; head/bar/tools are not shown at
  // all on phone. The SAME nodes are reparented, never cloned.
  _arrange(layout) {
    if (layout === "phone") {
      this.phoneBar.append(this.cue.goBtn, this.timerEl, this.clockEl, this.driftEl);
      this.sttDetails.append(this.sttLive);
      this.rightDetails.append(this.rightCol);
      // op-tools (and the 'Room look' button inside it) is dropped
      // entirely on phone -- the SAME button node moves here
      // instead, right after the cue list, so it stays reachable without a second
      // "ONLY Go + time" sticky bar the phoneBar's own comment above reserves for less.
      this.screen.replaceChildren(this.phoneBar, this.map, this.cue.wrap, this.roomLookBtn,
        this.sttDetails, this.rightDetails);
      this.root.replaceChildren(this.screen);
    } else {
      this.headLeft.replaceChildren(this.phaseLbl, this.phaseEl, this.timerEl);
      this.sched.replaceChildren(this.clockEl, this.driftEl, this.endEl);
      this.head.replaceChildren(this.headLeft, this.sched, this.counts);
      this.cue.head.insertBefore(this.cue.goBtn, this.cue.cuectl);
      this.body.replaceChildren(this.map, this.sttLive, this.rightCol);
      this.screen.replaceChildren(this.head, this.bar, this.cue.wrap, this.body);
      this.root.replaceChildren(this.tools, this.screen);
    }
  }

  update() {
    const now = performance.timeOrigin + performance.now();
    // `?layout=` always wins, auto-detect otherwise.
    const layout = resolveLayout(window.location.search, window.innerWidth, window.innerHeight);
    if (layout !== this.layout) {
      this.layout = layout;
      this._arrange(layout);
    }
    document.documentElement.dataset.layout = layout;
    this.screen.dataset.layout = layout;

    const alertsByNn = new Map(this.tables.map((t) => [t.nn, alertsFor(t)]));
    const levels = this.tables.map((t) => alertLevel(alertsByNn.get(t.nn) || []));
    const red = levels.filter((l) => l === "red").length;
    const amber = levels.filter((l) => l === "amber").length;
    const phones = this.tables.reduce((a, t) => a + t.connectedCount, 0);
    // KPI denominator is the fixed room (ROOM_GRID.length groups of 5 seats = 40),
    // not just however many table tokens happen to be in THIS desk's own URL.
    const maxPhones = ROOM_GRID.length * 5;

    // current/next cue come straight off the hub's own
    // room-wide cue pointer (any table's desk_state carries the SAME cue_index).
    const cueTable = this.tables.find((t) => t.desk);
    const progress = cueProgress(CUE_SHEET, cueTable ? cueTable.desk.cue_index : undefined);
    progress.q0Ready = q0Ready(progress.currentIndex, cueTable ? cueTable.desk : null);
    this._progress = progress;
    // the transcript strip clears on every cue change (a reset lands
    // on cue 0, so it is one too) -- no old lines from the previous cue/run.
    const cueIdx = cueTable ? cueTable.desk.cue_index : undefined;
    if (cueIdx !== undefined && this._lastCueIdx !== undefined && cueIdx !== this._lastCueIdx) {
      this._clearTranscripts();
    }
    if (cueIdx !== undefined) this._lastCueIdx = cueIdx;
    // the reset ITSELF clears the strip too (reset_at in
    // desk_state changes), even when the cue index stays the same or this desk missed
    // the index change. The first desk_state only records the baseline (a reload shows
    // the hub's words since the last reset -- the reset archived the old transcript).
    const resetAt = cueTable && cueTable.desk ? (cueTable.desk.reset_at ?? null) : undefined;
    if (resetAt !== undefined) {
      if (this._lastResetAt !== undefined && resetAt !== null && resetAt !== this._lastResetAt) {
        this._clearTranscripts();
      }
      this._lastResetAt = resetAt;
    }
    const currentCue = progress.current;
    const actualStarts = cueTable && cueTable.desk ? cueTable.desk.actual_start_ms : null;
    const actualStart = actualStarts ? actualStarts[String(progress.currentIndex)] : undefined;
    const refTimer = cueCountdown(CUE_SHEET, progress.currentIndex, actualStart, now);

    setText(this.phaseLbl, DESK.phaseQLabel.replace("{nr}", currentCue ? currentCue.nr : "–"));
    setText(this.phaseEl, currentCue ? currentCue.name : "");
    setText(this.timerEl, refTimer.text);
    this.timerEl.classList.toggle("over", refTimer.over);
    setText(this.clockEl, clockText(new Date()));
    // drift/end read the hub's real fields (`drift_s`, `projected_end_ms`,
    // present in `_desk_state()`), not the `drift_min`/`plan_end_text`/`end_text` names the
    // wire never sent. Plan end = projected_end_ms minus the live drift.
    const desk = cueTable ? cueTable.desk : null;
    const driftS = desk && typeof desk.drift_s === "number" ? desk.drift_s : null;
    setText(this.driftEl, driftS === null ? DESK.driftNone : driftText(driftS / 60));
    const projectedEndMs = desk && typeof desk.projected_end_ms === "number" ? desk.projected_end_ms : null;
    const planEndMs = projectedEndMs !== null && driftS !== null ? projectedEndMs - driftS * 1000 : null;
    const endAtText = projectedEndMs === null ? DESK.endPending : clockText(new Date(projectedEndMs));
    const planEndText = planEndMs === null ? DESK.endPending : clockText(new Date(planEndMs));
    setText(this.endEl, DESK.endLine.replace("{end}", endAtText).replace("{plan}", planEndText));
    setText(this.kpiPhones.b, `${phones}/${maxPhones}`);
    setText(this.kpiRed.b, red);
    setClass(this.kpiRed.box, red ? "r" : "");
    setText(this.kpiAmber.b, amber);
    setClass(this.kpiAmber.box, amber ? "a" : "");
    const pct = refTimer.limit ? Math.min(100, (refTimer.elapsed / refTimer.limit) * 100) : 0;
    const w = `${pct}%`;
    if (this.barFill.style.width !== w) this.barFill.style.width = w;

    this._updateCueControls(progress);
    updateCueSheet(this.cue, progress);
    this._updateRoomMode();
    this._updateModeSwitch();
    this._updateQrGateToggle();
    this._updateRoomLook();
    this._updateRoomMap(alertsByNn, now);
    this._updateSttLive();
    this._updateRightColumn(alertsByNn);
  }

  // ---- cue-list controls -------------------------------------------------------------
  _bindCueControls() {
    const { goBtn, backBtn, resetSceneBtn, resetBtn } = this.cue;
    const fireGo = () => {
      const p = this._progress;
      if (cueGo(goBtn, this.tables, p)) {
        this._cueGoLockedAt = p.currentIndex;
        this._cueGoLockedReady = !!p.q0Ready;
        this._cueGoLockedTs = Date.now();
      }
    };
    // (live: Go from Q1b needed several presses): Go also fires on pointerdown,
    // before anything else can touch the press. The click that completes the SAME press
    // is then consumed (within 1.5 s of the pointerdown), never a second Go; a keyboard
    // activation (Enter/Space) fires no pointerdown and goes through click alone.
    goBtn.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || goBtn.disabled) return;
      this._cueGoPointerTs = Date.now();
      fireGo();
    });
    goBtn.addEventListener("click", () => {
      if (Date.now() - this._cueGoPointerTs < 1500) { this._cueGoPointerTs = 0; return; }
      fireGo();
    });

    // The cue-back button: pointer (and, via `room_target`, at most the overlay) --
    // plus every table's own "find role" step when the move leaves that
    // span (`leave_role_finding`, cueBackLeavesRoleFinding above; the hub's
    // `cue_back` trusts this flag, it carries no cue-sheet knowledge of its own).
    // Confirmed first if it would cross a hub step span. Disabled at Q0.
    backBtn.addEventListener("click", () => {
      const p = this._progress;
      const newIndex = p.currentIndex - 1;
      if (newIndex < 0 || !this.tables[0]) return;
      const leavesRoleFinding = cueBackLeavesRoleFinding(CUE_SHEET, p.currentIndex);
      const stepTarget = stepTargetForCueBack(CUE_SHEET, p.currentIndex);
      if (cueBackCrossesStep(CUE_SHEET, p.currentIndex)) {
        const tableStep = hubStepAtIndex(CUE_SHEET, p.currentIndex);
        const pointerStep = hubStepAtIndex(CUE_SHEET, newIndex);
        const msg = leavesRoleFinding
          ? DESK.confirmCueBackLeavesRoleFinding.replace("{pointerStep}", phaseLabel(pointerStep))
          : stepTarget
            // sort/prologue/feedback now move WITH the pointer, not left behind.
            ? DESK.confirmCueBackTakesTablesAlong.replace("{pointerStep}", phaseLabel(pointerStep))
            : DESK.confirmCueBack.replace("{pointerStep}", phaseLabel(pointerStep))
              .replace("{tableStep}", phaseLabel(tableStep));
        if (!window.confirm(msg)) return;
      }
      const newCue = CUE_SHEET.cues[newIndex];
      // seat_qr_gate_open/room_started -- the COMPLETE target
      // state for `newCue`, same posture as room_target/leave_role_finding/step_target.
      this.tables[0].send({
        action: "cue_back", room_target: newCue ? roomTargetForCueNr(newCue.nr) : null,
        leave_role_finding: leavesRoleFinding, step_target: stepTarget,
        seat_qr_gate_open: newCue ? seatQrGateOpenAtCueNr(newCue.nr) : null,
        room_started: newCue ? roomStartedAtCueNr(newCue.nr) : null,
      });
    });

    // "restart scene": current-cue-only timer restart -- best-effort
    // (a hub that does not know the action answers {ok:false,error:"bad_action"}).
    resetSceneBtn.addEventListener("click", () => {
      const cur = this._progress.current;
      if (!window.confirm(DESK.confirmCueResetScene.replace("{nr}", cur ? cur.nr : ""))) return;
      if (this.tables[0]) this.tables[0].send({ action: "cue_reset_scene" });
    });

    // "restart everything" → Q0 arrival: confirmed, room-wide, never touches a table.
    resetBtn.addEventListener("click", () => {
      if (!window.confirm(DESK.confirmCueReset)) return;
      if (this.tables[0]) this.tables[0].send({ action: "cue_reset" });
      this._clearTranscripts(); // also when the cue pointer was already 0
    });
  }

  // The red "offline – reconnecting" bar, fixed on top, outside this.root
  // (so _arrange()'s rebuilds never drop it); Go carries the same text as its tooltip.
  _setOffline(offline) {
    if (!this._offlineBar) {
      const bar = el("div", "op-offline-bar", DESK.offlineReconnecting);
      bar.dataset.gm = "offline-bar";
      bar.setAttribute("role", "alert");
      bar.hidden = true;
      document.body.append(bar);
      this._offlineBar = bar;
    }
    if (this._offlineBar.hidden === !offline) return;
    this._offlineBar.hidden = !offline;
    document.body.classList.toggle("op-offline", offline);
    if (offline) this.cue.goBtn.title = DESK.offlineReconnecting;
    else this.cue.goBtn.removeAttribute("title");
  }

  // one table (its own reset) or all (reset / cue change): words, partial, strips.
  _clearTranscripts(only) {
    for (const t of this.tables) {
      if (only && t !== only) continue;
      t.lastWords = null;
      t.partial = null;
      if (t.strip && t.strip.clear) t.strip.clear();
      const room = this._roomStrips ? this._roomStrips.get(t.nn) : null;
      if (room && room.strip && room.strip !== t.strip) room.strip.clear();
    }
  }

  _updateCueControls(progress) {
    const live = this.tables.some((t) => t.live);
    // Go stays disabled after a press until the hub's own pointer moved off the index
    // it fired against (a tick in between must not re-enable it for a second advance);
    // 3 s cap so a refused/lost advance never locks Go for good.
    if (this._cueGoLockedAt !== null
        && (progress.currentIndex !== this._cueGoLockedAt || !!progress.q0Ready !== this._cueGoLockedReady
            || Date.now() - this._cueGoLockedTs > 3000)) {
      this._cueGoLockedAt = null;
    }
    const goDisabled = !progress.next || !live || this._cueGoLockedAt !== null;
    this.cue.goBtn.disabled = goDisabled;
    // A closed hub socket is visible -- red bar + Go disabled with the hint;
    // GodTable.connect()'s own onclose already reconnects every 1 s on its own.
    this._setOffline(!live);
    this.cue.goBtn.classList.toggle("due", !goDisabled);
    this.cue.backBtn.disabled = progress.currentIndex <= 0 || !live;
    this.cue.resetSceneBtn.disabled = !live;
    this.cue.resetBtn.disabled = !live;
  }

  // ---- room map ------------------------------------------------------------------------
  // The fixed 8-tile room map: always exactly 8 tiles, in room order
  // (ROOM_GRID), regardless of how many table tokens are in this desk's own URL -- a group
  // with no desk connection renders as an idle placeholder (renderIdleTile). Built once.
  _buildRoomMap() {
    const byNn = new Map(this.tables.map((t) => [t.nn, t]));
    const map = el("div", "op-map");
    map.dataset.gm = "room-map";
    // Per-seat hover tooltip: _wireTileHover
    // reads [data-tip] off the tile's own seatRing().
    const tip = el("div", "op-tip");
    tip.hidden = true;
    map.append(tip, el("div", "wl far", DESK.roomMapFar),
               el("div", "wl side l", DESK.roomMapSideLeft),
               el("div", "wl side r", DESK.roomMapSideRight));
    const tiles = el("div", "op-tiles");
    this.cards = new Map();   // nn -> refs from _buildCard()
    ROOM_GRID.forEach((pos) => {
      const nn = nnForGroup(pos.g);
      const table = byNn.get(nn);
      if (table) {
        const refs = this._buildCard(table, pos);
        this.cards.set(nn, refs);
        tiles.append(refs.card);
      } else {
        tiles.append(renderIdleTile(pos, nn));
      }
    });
    map.append(tiles, el("div", "wl near", DESK.roomMapNear));
    const source = el("div", "op-map-source", DESK.roomMapSource);
    source.dataset.gm = "map-source";
    map.append(source);
    this.mapTip = tip;
    return map;
  }

  _updateRoomMap(alertsByNn, now) {
    // portrait drops the visible source line in favour of a tooltip on the map.
    if (this.layout === "tall") this.map.title = DESK.roomMapSource;
    else this.map.removeAttribute("title");
    this.tables.forEach((t) => {
      const refs = this.cards.get(t.nn);
      if (refs) this._updateCard(refs, t, alertsByNn.get(t.nn) || [], now);
    });
  }

  _buildCard(table, pos) {
    const card = el("article", "op-card");
    card.dataset.gm = "tile";
    card.dataset.g = String(pos.g);
    card.style.gridRow = String(pos.row);
    card.style.gridColumn = String(pos.col);
    card.id = `op-t${table.nn}`;
    const header = el("header");
    const svgWrap = el("div");
    const titleBox = el("div");
    const title = el("div", "op-title");
    // the room-map's own "G{n}" label and status
    // pill, next to the table label/dot/sub line.
    const badgeWrap = el("span", "op-badge-wrap");
    const dot = el("span", "dot off");
    const sub = el("span", "op-sub");
    // Q6 stage mark writing / done / poster
    // ([data-gm=stage]), shown only in the prologue step.
    const stage = el("span", "op-stage");
    stage.dataset.gm = "stage";
    stage.hidden = true;
    const demo = el("span", "op-demo-badge", DESK.demoBadge);
    demo.hidden = true;
    const pill = el("span", "pill");
    title.append(el("b", "op-tile-g", DESK.tileGroupLabel.replace("{g}", String(pos.g))), badgeWrap,
                 document.createTextNode(`${DESK.tableLabel.replace("{nn}", table.nn)} `), dot, sub,
                 stage, demo, pill);
    const status = el("div", "op-status");
    titleBox.append(title, status);
    header.append(svgWrap, titleBox);

    const liveEl = el("p", "op-live");
    liveEl.hidden = true;
    // one tick span per seat.
    const ticksEl = el("p", "op-stt-ticks");
    ticksEl.hidden = true;
    const shareEl = el("div", "op-share");
    shareEl.hidden = true;
    const fineEl = el("p", "op-fine");
    const alertsEl = el("ul", "op-alerts");
    alertsEl.hidden = true;
    // shown only while a speaking turn runs ("Mic: seat N · speaking").
    const micLine = el("div", "op-mic-na");
    micLine.hidden = true;
    const micGateLine = el("div", "op-mic-gate");
    const dfLine = el("div", "op-df-na");
    const wqEl = el("div", "op-wq");
    wqEl.hidden = true;
    const disc = buildDiscussionWRow(table); // +
    const controls = this._buildControls(table);
    // Every button inside the tile stops the click there
    // (`event.stopPropagation()`) -- otherwise e.g. "next phase" would ALSO
    // flip the STT-live panel's filter below.
    controls.wrap.addEventListener("click", (e) => e.stopPropagation());
    // Landscape order: share bar above the alert list.
    card.append(header, liveEl, ticksEl, shareEl, fineEl, alertsEl, micLine, micGateLine, dfLine,
                wqEl, disc.wrap, controls.wrap);
    // Tap a tile -> the STT-live panel narrows to that table.
    card.addEventListener("click", () => { this.sttFilter = { nn: table.nn }; this.update(); });
    return { card, svgWrap, badgeWrap, dot, sub, stage, demo, pill, status, liveEl, ticksEl, shareEl,
             fineEl, alertsEl, micLine, micGateLine, dfLine, wqEl, disc, controls };
  }

  _updateCard(r, table, alerts, now) {
    const level = alertLevel(alerts);
    setClass(r.card, `op-card op-${level}`);
    if (r.card.dataset.status !== level) r.card.dataset.status = level;
    setHTML(r.svgWrap, `<svg viewBox="-6 -6 80 80" width="60" height="60" aria-hidden="true">${seatRing(table, 34, 34, 14, 8, false, { seatTips: true, alerts })}</svg>`);
    setHTML(r.badgeWrap, level !== "ok"
      ? `<svg class="op-badge" viewBox="0 0 28 28" width="20" height="20">${badge(level, 14, 14, 11)}</svg>` : "");
    setClass(r.dot, `dot ${table.live ? "on" : "off"}`);
    r.dot.title = table.live ? DESK.connected : DESK.off;
    // "table n · starts with X · n/5".
    const startRole = table.turn && table.turn.start_role;
    const seatPart = DESK.seatCount.replace("{connected}", table.seats ? table.connectedCount : "–")
      .replace("{ring}", table.ringSize || "–");
    setText(r.sub, startRole ? DESK.beginsWith.replace("{role}", startRole).replace("{seatCount}", seatPart) : ` ${seatPart}`);
    const stageKey = prologueStage(table);
    r.stage.hidden = !stageKey;
    if (stageKey) {
      setText(r.stage, DESK.stageLabel[stageKey]);
      setClass(r.stage, `op-stage op-stage-${stageKey}`);
    }
    // Probe's demo material, visibly marked -- sticky per table.
    r.demo.hidden = !(table.desk && table.desk.demo_active);
    setClass(r.pill, `pill pill-${level}`);
    setText(r.pill, { red: DESK.tablesRed, amber: DESK.tablesAmber, ok: DESK.badgeOk }[level] || level);
    setText(r.status, statusLine(table));

    const live = liveLine(table);
    r.liveEl.hidden = !live;
    if (live) setText(r.liveEl, live);

    const ticks = sttTicks(table);
    r.ticksEl.hidden = !ticks.length;
    rebuildIfChanged(r.ticksEl, JSON.stringify(ticks), () => ticks.flatMap(({ person, tick }) => {
      const span = el("span", "op-stt-tick", tick);
      span.setAttribute("data-gm", "stt-tick");
      span.setAttribute("data-person", person);
      span.title = `${person}: ${tick}`;
      return [span, document.createTextNode(" ")];
    }));

    const shares = (table.talkShare && table.talkShare.shares) || [];
    r.shareEl.hidden = !shares.length;
    rebuildIfChanged(r.shareEl, JSON.stringify(shares), () => shares.map((s, i) => {
      const span = el("span");
      span.title = s.given || s.person;
      const bar = el("i");
      bar.style.width = `${Math.round(s.share * 100)}%`;
      bar.style.background = ROLECOL[i % ROLECOL.length];
      span.append(bar);
      return span;
    }));

    const showAlerts = !table.empty && alerts.length > 0;
    r.alertsEl.hidden = !showAlerts;
    r.fineEl.hidden = showAlerts;
    setText(r.fineEl, table.empty ? DESK.empty : DESK.allPlan);
    rebuildIfChanged(r.alertsEl, JSON.stringify([showAlerts && alerts, table.live]), () => (showAlerts ? alerts : []).map((a) => {
      // the tile's own alert line carries the remedy
      // sentence too -- the SAME `a.act` the feed and the seat tooltip already show.
      const li = el("li", `op-a-${a.lvl}`, alertLineText(a, a.lvl === "red" ? "✕ " : a.lvl === "amber" ? "⚠ " : ""));
      // a seat conflict is the one alert the two phones involved cannot
      // resolve themselves -- its own button, right next to the words, no separate menu.
      if (a.release && a.seat) {
        const btn = el("button", "op-btn release-seat", DESK.releaseSeat);
        btn.type = "button";
        btn.disabled = !table.live;
        btn.addEventListener("click", () => table.send({ action: "release_seat", target: String(a.seat) }));
        li.append(" ", btn);
      }
      return li;
    }));

    // the running turn's mic, nothing outside a speaking turn.
    const micTxt = micLineText(table);
    r.micLine.hidden = micTxt === null;
    if (micTxt !== null) setText(r.micLine, micTxt);
    // (Q0b): per-seat mic-permission start gate line.
    setText(r.micGateLine, micGateLineText(table.desk && table.desk.mic_gate));
    const dfLevel = table.desk && table.desk.ops ? table.desk.ops.discussion_filter : null;
    setText(r.dfLine, `${DESK.discussionFilter}: ${dfLevel ? DESK.notApplicable : "–"}`);

    // the six W-question rows, once a setting_check arrived.
    const hasWq = !!(table.settingCheck && Array.isArray(table.settingCheck.items) && table.settingCheck.items.length);
    r.wqEl.hidden = !hasWq;
    const wqRows = hasWq ? settingRows(table, now) : [];
    rebuildIfChanged(r.wqEl, JSON.stringify(wqRows), () => wqRows.map((row) => {
      const rowEl = el("div", `op-wq-row op-wq-${row.state}${row.fresh ? " op-wq-fresh" : ""}`);
      rowEl.title = row.answer || "";
      rowEl.append(el("span", "op-wq-label", row.label),
                   el("span", "op-wq-state", row.state === "answered" ? "✓" : "○"),
                   el("span", "op-wq-answer", row.answer || "–"));
      rowEl.addEventListener("click", () => rowEl.classList.toggle("op-wq-expanded"));
      return rowEl;
    }));

    updateDiscussionWRow(r.disc, table, now);
    this._updateControls(r.controls, table);

    // portrait has no room for the controls inside
    // the 840px tile budget -- they move (the SAME node) to an action bar in the STT
    // strip, shown only for the tapped table. Landscape/phone keep them in the tile.
    const inStrip = this.layout === "tall";
    const wantParent = !inStrip ? r.card
      : (this.sttFilter && this.sttFilter.nn === table.nn ? this.sttLive : null);
    r.controls.wrap.classList.toggle("op-tile-actionbar", inStrip);
    if (inStrip) r.controls.wrap.dataset.gm = "tile-actions";
    else delete r.controls.wrap.dataset.gm;
    if (r.controls.wrap.parentNode !== wantParent) {
      if (!wantParent) r.controls.wrap.remove();
      else if (wantParent === this.sttLive) this.sttLive.insertBefore(r.controls.wrap, this.sttLines);
      else wantParent.append(r.controls.wrap);
    }
  }

  // Per-table buttons, built ONCE per table -- every
  // listener bound here exactly once and reads table state at click time.
  _buildControls(table) {
    const footer = el("div", "op-controls");
    const mk = (cls, label) => { const b = el("button", `op-btn ${cls}`, label); b.type = "button"; return b; };
    const skip = mk("skip", DESK.skip);
    // the tile's own three primary buttons --
    // in this order (pass the turn, next phase,
    // reset table) -- all carry data-gm="btn"; skip/force-start/retry-poster
    // are the extra controls.
    const next = mk("next", DESK.next);
    next.dataset.gm = "btn";
    const passTurn = mk("pass-turn", DESK.passTurn);
    passTurn.dataset.gm = "btn";
    const reset = mk("reset", DESK.resetTable);
    reset.dataset.gm = "btn";
    // Q1b only -- pass over the seat whose turn it is, even if it never tapped
    // Speak (dead phone); shown while desk_state.vorstellen is set.
    const vorstellenSkip = mk("vorstellen-skip", DESK.vorstellenSkip);
    vorstellenSkip.dataset.gm = "vorstellen-skip";
    vorstellenSkip.addEventListener("click", () => table.send({ action: "vorstellen_skip" }));
    // (Q0b): the one explicit escape hatch so a mic-blocked seat never
    // hangs the whole table.
    const forceStart = mk("force-start override", DESK.forceStart);
    // shown only for a poster that used up its attempts.
    const retryPoster = mk("retry-poster", DESK.retryPoster);
    skip.addEventListener("click", () => table.send({ action: "skip_roles" }));
    next.addEventListener("click", () => {
      const step = table.step;
      if (step === null || step === undefined) {
        if (table.desk && table.desk.pending) { table.send({ action: "next_step" }); return; }
        if (!window.confirm(DESK.confirmJump.replace("{nn}", table.nn))) return;
        table.send({ action: "jump", target: "sort" });
      } else {
        table.send({ action: "next_step" });
      }
    });
    // "Pass the turn on" works in every phase, never hidden by step.
    passTurn.addEventListener("click", () => {
      if (!window.confirm(DESK.confirmPassTurn.replace("{nn}", table.nn))) return;
      table.send({ action: "pass_turn" });
    });
    forceStart.addEventListener("click", () => {
      const micGate = table.desk && table.desk.mic_gate;
      const seats = ((micGate && micGate.blocked) || []).map(seatTxt).join(", ");
      if (!window.confirm(DESK.confirmForceStart.replace("{nn}", table.nn).replace("{seats}", seats))) return;
      table.send({ action: "force_start" });
    });
    retryPoster.addEventListener("click", () => {
      if (!window.confirm(DESK.confirmRetryPoster.replace("{nn}", table.nn))) return;
      table.send({ action: "retry_poster" });
    });
    reset.addEventListener("click", () => {
      if (!window.confirm(DESK.confirmReset.replace("{nn}", table.nn))) return;
      table.send({ action: "reset" });
      if (this._clearTranscripts) this._clearTranscripts(table);
    });
    footer.append(skip, passTurn, vorstellenSkip, forceStart, retryPoster, next, reset);
    const result = el("div", "op-result");
    const wrap = el("div");
    wrap.append(footer, result);
    return { wrap, skip, next, passTurn, vorstellenSkip, forceStart, retryPoster, reset, result };
  }

  _updateControls(c, table) {
    [c.skip, c.next, c.passTurn, c.vorstellenSkip, c.forceStart, c.retryPoster, c.reset].forEach((b) => { b.disabled = !table.live; });
    c.vorstellenSkip.hidden = !vorstellenSkipVisible(table.desk);
    c.forceStart.hidden = !forceStartVisible(table.desk && table.desk.mic_gate);
    c.retryPoster.hidden = !retryPosterVisible(table.desk && table.desk.poster);
    const pending = table.desk && table.desk.pending;
    setText(c.next, pending ? DESK.nextStart.replace("{phase}", phaseLabel(pending)) : DESK.next);
    c.next.classList.toggle("due", !!pending);
    // a hanging group (ops.turn_stuck red -- the
    // tile is already red via alertsFor()) gets "pass the turn" marked as THE action,
    // the main button for exactly this tile.
    c.passTurn.classList.toggle("due", turnStuck(table));
    const res = table.result;
    setClass(c.result, `op-result${res ? (res.ok === false ? " err" : " ok") : ""}`);
    // Pass the turn after the interview budget ran out is a no-op on the hub --
    // say so in operator words ("Interview over → Go Sort"), not as a raw error code.
    if (res && res.ok === false && res.error === "interview_over") {
      setClass(c.result, "op-result");
      setText(c.result, DESK.interviewOver);
      return;
    }
    setText(c.result, res ? `${res.action || "?"}: ${res.ok === false
      ? DESK.resultError.replace("{error}", res.error || DESK.resultUnknown) : DESK.resultOk}` : "");
  }

  // ---- STT-live panel ------------------------------------------------------------------
  // Room-wide by default (every table's last final line); tap a tile narrows
  // `this.sttFilter`. in portrait, the tapped table's own
  // controls are moved in here (_updateCard()), between the head and the lines.
  _buildSttLive() {
    const panel = el("div", "op-stt-live");
    panel.dataset.gm = "stt-live";
    const head = el("div", "op-stt-head");
    this.sttTitle = el("span", "");
    this.sttBack = el("button", "op-btn op-stt-back", DESK.sttLiveBack);
    this.sttBack.type = "button";
    this.sttBack.hidden = true;
    this.sttBack.addEventListener("click", () => { this.sttFilter = null; this.update(); });
    head.append(this.sttTitle, this.sttBack);
    this.sttLines = el("div", "op-stt-lines");
    this.sttLines.dataset.gm = "stt-lines";
    // Room-wide now mounts its OWN createStrip() per table -- the exact same
    // shared component the narrowed drill-in below uses, "reuse, build nothing new"
    // per the card -- instead of the single settled-line-per-table text rows this used
    // to render. One block per table, built ONCE here and never torn down; createStrip()
    // itself keeps growing/replacing its own lines event-driven, so _updateSttLive()
    // below only toggles which blocks are visible, it never rebuilds their content.
    this._sttEmptyEl = el("div", "mut op-stt-empty", DESK.sttLiveEmpty);
    this._roomStrips = new Map();   // nn -> { root, strip } -- see GodTable.strip below
    this.tables.forEach((t) => {
      const root = el("div", "op-stt-room-table");
      root.dataset.gm = "stt-room-table";
      root.hidden = true;
      const label = el("span", "op-stt-room-label", t.nn); // compact chip, number only
      label.dataset.gm = "stt-room-chip";
      // the speaker's role symbol behind the number (white in a role-colour disc).
      const sym = el("span", "op-stt-room-sym");
      sym.hidden = true;
      label.append(sym);
      const stripEl = el("div", "op-stt-room-strip");
      stripEl.dataset.gm = "stt-room-strip";
      root.append(label, stripEl);
      this.sttLines.append(root);
      const strip = createStrip(stripEl);
      this._roomStrips.set(t.nn, { root, strip, label, sym });
      // Bound from the start -- GodTable's own onmessage("words"/"words_confirmed")
      // feeds it immediately, room-wide or not; _updateSttLive()'s narrowed mount/
      // unmount below swaps this out for the (bigger) drill-in strip only while THIS
      // table is the one drilled into, and restores it the moment that ends.
      t.strip = strip;
    });
    this.sttLines.append(this._sttEmptyEl);
    // the per-table drill-in -- transcript-strip.js's
    // createStrip() mounted into sttStripEl below, unchanged (no second component);
    // sttStripSpeaker names who is talking now (createStrip() itself never does, see
    // stripSpeaker() above). Both start hidden -- _updateSttLive() below shows exactly
    // one of {sttLines, sttStripEl+sttStripSpeaker} depending on the drill-in state.
    this.sttStripSpeaker = el("div", "op-stt-speaker");
    this.sttStripSpeaker.hidden = true;
    this.sttStripEl = el("div", "op-stt-strip");
    this.sttStripEl.dataset.gm = "stt-strip";
    this.sttStripEl.hidden = true;
    panel.append(head, this.sttLines, this.sttStripSpeaker, this.sttStripEl);
    return panel;
  }

  _updateSttLive() {
    const filter = this.sttFilter;
    const narrowed = !!(filter && filter.nn);
    this.sttBack.hidden = !narrowed;
    setText(this.sttTitle, !narrowed ? DESK.sttLiveRoomTitle : filter.person
      ? DESK.sttLiveSeatTitle.replace("{nn}", filter.nn).replace("{person}", filter.person)
      : DESK.sttLiveTableTitle.replace("{nn}", filter.nn));
    const tableForHistory = narrowed ? this.tables.find((t) => t.nn === filter.nn) : null;

    // mount/unmount the shared strip as the drill-in target
    // changes -- createStrip() keeps its own per-utterance state (the one open line),
    // so a fresh instance is made only when the target table actually changes, never on
    // every render. `table.strip` is what GodTable's own onmessage("words"/
    // "words_confirmed") feeds live; while room-wide (nobody drilled into) it is back
    // on that table's OWN room-wide mini-strip, never null.
    if (tableForHistory ? this._stripNn !== tableForHistory.nn : this._stripNn !== null) {
      if (this._stripTable) {
        const roomEntry = this._roomStrips.get(this._stripTable.nn);
        this._stripTable.strip = roomEntry ? roomEntry.strip : null;
      }
      this.sttStripEl.replaceChildren();
      this._stripNn = tableForHistory ? tableForHistory.nn : null;
      this._stripTable = tableForHistory;
      if (tableForHistory) tableForHistory.strip = createStrip(this.sttStripEl);
    }
    this.sttStripEl.hidden = !tableForHistory;
    this.sttStripSpeaker.hidden = !tableForHistory;
    this.sttLines.hidden = !!tableForHistory;
    if (tableForHistory) {
      setText(this.sttStripSpeaker, stripSpeaker(tableForHistory));
      return;   // the strip renders itself, event-driven -- nothing else to rebuild here
    }

    // room-wide overview: a persistent strip per table,
    // built once in _buildSttLive() -- only which blocks are VISIBLE changes here, same
    // activity test sttLiveLines() already applied to its own text rows (a table with
    // neither a settled final nor a running partial stays hidden, "kein Zwang zu einem
    // Strip ohne Inhalt"). The strips themselves render event-driven, nothing to rebuild.
    const activeNns = new Set(sttLiveLines(this.tables, filter).map((l) => l.nn));
    this._roomStrips.forEach((entry, nn) => { entry.root.hidden = !activeNns.has(nn); });
    // chip colour + speaker symbol from desk_state (speaking_seat, mic_live).
    this.tables.forEach((t) => {
      const entry = this._roomStrips.get(t.nn);
      if (!entry || !entry.label) return;
      const chip = roomChipState(t);
      setClass(entry.label, `op-stt-room-label mic-${chip.state}`);
      entry.label.dataset.mic = chip.state;
      entry.sym.hidden = !chip.icon;
      if (chip.icon) {
        entry.sym.dataset.icon = chip.icon;
        entry.sym.style.setProperty("--sym-bg", chip.color);
        entry.sym.style.setProperty("--sym-icon", `url(skin/icon-${chip.icon}.svg)`);
      }
    });
    this._sttEmptyEl.hidden = activeNns.size > 0;
    // Fb 206: auto-scroll to the end unless the operator scrolled up -- unchanged intent,
    // simplified now that room-wide has no other filter to jump on (filter is always
    // null here, the narrowed case already returned above).
    const box = this.sttLines;
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 20;
    if (atBottom) box.scrollTop = box.scrollHeight;
  }

  // ---- right column: messages + speaker queue ------------------------------------------
  // Messages:
  // each line carries the remedy too, the SAME entry
  // the tile shows. Speaker queue = per-table speak queue.
  _buildRightColumn() {
    const col = el("div", "op-right-col");
    const msgs = el("div", "op-msgs");
    this.msgsTitle = el("div", "op-side-k");
    this.msgsList = el("div", "op-msgs-list");
    msgs.append(this.msgsTitle, this.msgsList);
    const queue = el("div", "op-queue");
    queue.dataset.gm = "queue";
    this.queueList = el("div", "op-queue-list");
    queue.append(el("div", "op-side-k", DESK.queueTitle), this.queueList);
    col.append(msgs, queue);
    return col;
  }

  _updateRightColumn(alertsByNn) {
    const feed = buildFeed(this.tables, alertsByNn);
    setText(this.msgsTitle, `${DESK.msgTitle} · ${feed.length}`);
    rebuildIfChanged(this.msgsList, JSON.stringify(feed), () => (feed.length ? feed.map((f) => {
      const where = DESK.tableLabel.replace("{nn}", f.nn) + (f.a.seat ? ` · ${seatTxt(f.a.seat)}` : "");
      const line = el("div", `op-msg op-msg-${f.a.lvl}`, `${where} — ${alertLineText(f.a, f.a.lvl === "red" ? "✕ " : "⚠ ")}`);
      line.dataset.gm = "msg";
      return line;
    }) : [el("p", "op-fine", DESK.msgNone)]));
    const withQueue = this.tables.filter((t) => t.speakQueue && (t.speakQueue.speaking || (t.speakQueue.queue || []).length));
    const rows = withQueue.map((t) => {
      const sq = t.speakQueue;
      const waiting = (sq.queue || []).join(", ");
      return `${DESK.tableLabel.replace("{nn}", t.nn)}: ${sq.speaking || "–"}`
        + (waiting ? DESK.waitingPart.replace("{names}", waiting) : "");
    });
    rebuildIfChanged(this.queueList, JSON.stringify(rows), () => (rows.length
      ? rows.map((txt) => el("div", "op-queue-row", txt)) : [el("p", "op-fine", DESK.queueListEmpty)]));
  }

  // ---- tools -----------------------------------------------------------------------------
  // the desk's own Show/Probe switch -- Show (default) never fills
  // an empty table with demo material on the cue list's Go; Probe does, visibly marked.
  // Room-wide, read off any one table's desk_state, sent over `this.tables[0]`.
  _probeMode() {
    return !!(this.tables[0] && this.tables[0].desk && this.tables[0].desk.probe_mode);
  }

  _buildModeSwitch() {
    const group = el("span", "op-mode");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", DESK.modeSwitchLabel);
    this.modeBtns = [[false, DESK.modeShow], [true, DESK.modeProbe]].map(([on, label]) => {
      const b = el("button", "op-btn", label);
      b.type = "button";
      b.addEventListener("click", () => {
        if (this._probeMode() === on) return;
        if (!window.confirm(on ? DESK.confirmModeProbe : DESK.confirmModeShow)) return;
        this.tables[0].send({ action: "set_probe_mode", value: on });
      });
      group.append(b);
      return [on, b];
    });
    return group;
  }

  _updateModeSwitch() {
    const probeMode = this._probeMode();
    const live = !!this.tables[0] && this.tables[0].live;
    this.modeBtns.forEach(([on, b]) => {
      const pressed = String(probeMode === on);
      if (b.getAttribute("aria-pressed") !== pressed) b.setAttribute("aria-pressed", pressed);
      b.disabled = !live;
    });
  }

  // the manual seat-QR on/off, independent of the
  // cue list. Reads the gate state at click time, not at build time.
  _qrGateOpen() {
    return !!(this.tables[0] && this.tables[0].desk && this.tables[0].desk.seat_qr_gate_open);
  }

  _buildQrGateToggle() {
    this.qrBtn = el("button", "op-btn op-qr-gate", DESK.qrGateClosed);
    this.qrBtn.type = "button";
    this.qrBtn.addEventListener("click", () => {
      const open = this._qrGateOpen();
      if (!window.confirm(open ? DESK.confirmQrGateClose : DESK.confirmQrGateOpen)) return;
      this.tables[0].send({ action: open ? "close_seat_qr_gate" : "open_seat_qr_gate" });
    });
    return this.qrBtn;
  }

  _updateQrGateToggle() {
    const open = this._qrGateOpen();
    this.qrBtn.disabled = !this.tables[0] || !this.tables[0].live;
    setText(this.qrBtn, open ? DESK.qrGateOpen : DESK.qrGateClosed);
    this.qrBtn.classList.toggle("op-gate-open", open);
  }

  // the 'Room look' popup -- one control per ROOM_LOOK_CONTROLS entry
  // above, each sending room_look_set over `this.tables[0]` (room-wide, same convention
  // every other control group on this page already uses). Standard calls
  // room_look_reset. Both hub actions broadcast a fresh desk_state to every table
  // so _updateRoomLook
  // below -- called every update() tick, like _updateRoomMode()/_updateModeSwitch() --
  // picks the new value up the same way those do, no separate fetch/poll of its own.
  _buildRoomLookButton() {
    this.roomLookBtn = el("button", "op-btn op-room-look", DESK.roomLook);
    this.roomLookBtn.type = "button";
    this.roomLookBtn.addEventListener("click", () => this._openRoomLook());
    return this.roomLookBtn;
  }

  _buildRoomLookControl(f) {
    const row = el("div", "rl-row");
    row.append(el("label", "rl-label", f.label));
    const input = document.createElement("input");
    input.type = f.type;
    input.dataset.field = f.field;
    let out = null;
    if (f.type === "range") {
      input.min = String(f.exclusiveMin ? f.min + f.step : f.min);
      input.max = String(f.max);
      input.step = String(f.step);
      out = el("span", "rl-value", "");
    }
    input.addEventListener("input", () => {
      const value = f.type === "range" ? Number(input.value) : input.value;
      if (out) setText(out, input.value);
      this.tables[0].send({ action: "room_look_set", field: f.field, value });
    });
    row.append(input);
    if (out) row.append(out);
    this.roomLookInputs[f.field] = input;
    this.roomLookOuts[f.field] = out;
    this.roomLookDefaults[f.field] = f.def;
    return row;
  }

  _buildRoomLookSection(title, group, controls = ROOM_LOOK_CONTROLS) {
    const section = el("section", "rl-section");
    section.append(el("h3", "", title));
    controls.filter((f) => f.group === group)
      .forEach((f) => section.append(this._buildRoomLookControl(f)));
    return section;
  }

  // the "Look: Workshop | Feedback" switch -- which profile the sliders edit.
  // The rooms themselves pick the profile from the current cue (Q8/Q9 -> Feedback).
  _setRoomLookProfile(profile) {
    this.roomLookProfile = profile;
    this.roomLookWorkshopBox.hidden = profile !== "workshop";
    this.roomLookFeedbackBox.hidden = profile !== "feedback";
    this.roomLookProfileBtns.workshop.classList.toggle("on", profile === "workshop");
    this.roomLookProfileBtns.feedback.classList.toggle("on", profile === "feedback");
  }

  _buildRoomLookModal() {
    this.roomLookInputs = {};     // field -> <input>
    this.roomLookOuts = {};       // field -> <span> readout, range fields only
    this.roomLookDefaults = {};   // field -> accepted-default value (ROOM_LOOK_CONTROLS)
    this.roomLookModal = el("div", "rl-modal");
    this.roomLookModal.hidden = true;
    this.roomLookModal.addEventListener("click", (e) => {
      if (e.target === this.roomLookModal) this._closeRoomLook();
    });
    const panel = el("div", "rl-panel");
    const head = el("div", "rl-head");
    head.append(el("h2", "", DESK.roomLook));
    this.roomLookCloseBtn = el("button", "op-btn rl-close op-room-look-close", DESK.roomLookClose);
    this.roomLookCloseBtn.type = "button";
    this.roomLookCloseBtn.addEventListener("click", () => this._closeRoomLook());
    head.append(this.roomLookCloseBtn);
    panel.append(head);
    // profile switch + one box of sliders per profile.
    const switchRow = el("div", "rl-profile op-room-look-profile");
    this.roomLookProfileBtns = {};
    for (const [key, label] of [["workshop", "Look: Workshop"], ["feedback", "Feedback (Q8/Q9)"]]) {
      const b = el("button", "op-btn rl-profile-btn", label);
      b.type = "button";
      b.dataset.profile = key;
      b.addEventListener("click", () => this._setRoomLookProfile(key));
      this.roomLookProfileBtns[key] = b;
      switchRow.append(b);
    }
    panel.append(switchRow);
    this.roomLookWorkshopBox = el("div", "rl-profile-box");
    const wbox = this.roomLookWorkshopBox;
    wbox.append(this._buildRoomLookSection(DESK.roomLookFloor, "floor"));
    wbox.append(this._buildRoomLookSection(DESK.roomLookWall, "wall"));
    wbox.append(this._buildRoomLookSection(DESK.roomLookGrid, "grid"));
    // The wall GRAPH's own 11 relative
    // factors, their own section so they read as distinct from the wall
    // SKY_* controls just above.
    wbox.append(this._buildRoomLookSection(DESK.roomLookWallGraph, "wall-graph"));
    // the moving-grid room-transition ride -- its own section,
    // same pattern as "grid" just above.
    wbox.append(this._buildRoomLookSection(DESK.roomLookTransition, "transition"));
    // follow-up: Q8 anonymous speaker dots + lines.
    wbox.append(this._buildRoomLookSection(DESK.roomLookQ8Feedback, "q8-feedback"));
    panel.append(wbox);
    this.roomLookFeedbackBox = el("div", "rl-profile-box rl-profile-feedback");
    const fbox = this.roomLookFeedbackBox;
    fbox.append(this._buildRoomLookSection(DESK.roomLookFloor, "floor", FEEDBACK_LOOK_CONTROLS));
    fbox.append(this._buildRoomLookSection(DESK.roomLookWall, "wall", FEEDBACK_LOOK_CONTROLS));
    fbox.append(this._buildRoomLookSection(DESK.roomLookGrid, "grid", FEEDBACK_LOOK_CONTROLS));
    panel.append(fbox);
    this._setRoomLookProfile("workshop");
    const footer = el("div", "rl-footer");
    this.roomLookResetBtn = el("button", "op-btn reset op-room-look-reset", DESK.roomLookStandard);
    this.roomLookResetBtn.type = "button";
    this.roomLookResetBtn.addEventListener("click", () => {
      if (!window.confirm(DESK.confirmRoomLookStandard)) return;
      this.tables[0].send({ action: "room_look_reset" });
    });
    footer.append(this.roomLookResetBtn);
    panel.append(footer);
    this.roomLookModal.append(panel);
    return this.roomLookModal;
  }

  _openRoomLook() {
    this.roomLookModal.hidden = false;
    this._updateRoomLook();
  }

  _closeRoomLook() {
    this.roomLookModal.hidden = true;
  }

  // Called every update() tick (cheap: 15 fields, plain property reads) -- skips any
  // input the operator currently has focus on, so a live reconciliation (this same
  // operator's own change coming back over the socket, or a SECOND open desk's change)
  // never fights an in-progress drag.
  _updateRoomLook() {
    const live = (this.tables[0] && this.tables[0].desk && this.tables[0].desk.room_look) || {};
    for (const [field, input] of Object.entries(this.roomLookInputs)) {
      if (document.activeElement === input) continue;
      const v = live[field];
      const show = (v === null || v === undefined) ? this.roomLookDefaults[field] : v;
      const text = String(show);
      if (input.value !== text) input.value = text;
      const out = this.roomLookOuts[field];
      if (out) setText(out, text);
    }
    const live2 = !!this.tables[0] && this.tables[0].live;
    this.roomLookResetBtn.disabled = !live2;
  }

  // room modes -- "Transition: <phase>" sets every phone + the wall to a
  // full-colour screen with one word; "Go" ends it. Room-wide, over `this.tables[0]`.
  // no standalone "Start" here -- "find role" starts
  // ONLY via the cue-list Go on Q1 (CUE_ENTRY["1"]).
  _buildRoomMode() {
    const group = el("span", "op-room");
    this.roomTransitionBtns = ROOM_TRANSITION_TARGETS.map((phase) => {
      const btn = el("button", "op-btn op-room-transition", DESK.roomTransition.replace("{phase}", roomTransitionWord(phase)));
      btn.type = "button";
      btn.addEventListener("click", () => {
        if (!window.confirm(DESK.confirmRoomTransition.replace("{phase}", roomTransitionWord(phase)))) return;
        this.tables[0].send({ action: "room_transition", target: phase });
      });
      group.append(btn);
      return btn;
    });
    this.roomGoBtn = el("button", "op-btn op-room-go", DESK.roomGo);
    this.roomGoBtn.type = "button";
    this.roomGoBtn.addEventListener("click", () => this.tables[0].send({ action: "room_go" }));
    // The swatch is no button -- attached only while a transition runs (tests
    // count it as present/absent, not hidden).
    this.roomSwatch = el("span", "op-room-swatch", DESK.roomModeOn);
    this.roomGroup = group;
    group.append(this.roomGoBtn);
    return group;
  }

  _updateRoomMode() {
    const roomMode = this.tables[0] && this.tables[0].roomMode;
    const inTransition = !!(roomMode && roomMode.mode === "transition");
    const live = !!this.tables[0] && this.tables[0].live;
    this.roomTransitionBtns.forEach((b) => { b.disabled = !live; });
    this.roomGoBtn.disabled = !live || !inTransition;
    this.roomGoBtn.classList.toggle("due", inTransition);
    if (inTransition && !this.roomSwatch.isConnected) this.roomGroup.append(this.roomSwatch);
    if (!inTransition && this.roomSwatch.isConnected) this.roomSwatch.remove();
    const bg = inTransition ? (roomMode.colour || "#000") : "";
    if (this.roomSwatch.style.background !== bg) this.roomSwatch.style.background = bg;
  }

  // Per-seat hover tooltip, wired ONCE on the persistent map (it used to be re-wired on
  // every rebuilt map). Tap a tile -> STT-live filter is wired in _buildCard().
  _wireTileHover() {
    const map = this.map;
    const tip = this.mapTip;
    map.addEventListener("mousemove", (e) => {
      const t = e.target.closest && e.target.closest("[data-tip]");
      if (!t) { tip.hidden = true; return; }
      tip.innerHTML = t.getAttribute("data-tip");
      tip.hidden = false;
      const mr = map.getBoundingClientRect();
      let x = e.clientX - mr.left + 14, y = e.clientY - mr.top + 14;
      if (x + tip.offsetWidth > mr.width) x = e.clientX - mr.left - tip.offsetWidth - 14;
      tip.style.left = `${Math.max(0, x)}px`;
      tip.style.top = `${y}px`;
    });
    map.addEventListener("mouseleave", () => { tip.hidden = true; });
  }
}
function main() {
  const root = document.getElementById("tables");
  const parsed = parseTables(location.hash);
  if (!parsed.length) {
    root.append(el("p", "empty", DESK.noTables));
    return;
  }
  const tables = parsed.map(([nn, tok], i) => new GodTable(nn, tok, i));
  const desk = new GodDesk(root, tables);
  window.__gpDesk = { tables, desk };   // test hook (read-only use)
}

if (typeof document !== "undefined") main();
