// CoThinker — merges a live 'Room look' override onto a
// resolved floor/wall config -- the one place either page's poll handler turns
// `/wall/room-look.json`'s payload into new CFG values. Pure, no DOM, shared by
// floor.js and wall.js so neither hand-rolls its own merge rule.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Field list mirrors the server's ROOM_LOOK_FIELDS/COLOR_FIELDS
// exactly (same numbers, two languages -- room_look.py's own module comment
// already accepts this duplication as unavoidable, same as every other
// *-config.js/HubConfig pair in this repo). GRID_BRIGHTNESS/GRID_LINE_WIDTH_PX/
// GRID_PITCH_M are the one exception that reaches
// BOTH floor.js and wall.js through this SAME shared list -- every other
// field here only exists as a key on one page's own CFG (mergeRoomLook()'s
// own "only a key the page's cfg already has" guard below silently skips it
// on the other). Still excludes the grid's own COLOUR -- see room_look.py's
// module comment for why (ops_state.py's ControlFile stays its sole owner).
export const ROOM_LOOK_FIELDS = [
  "CHAIR_R_M", "MARKER_R_M", "QR_CM",
  "LIGHT_RADIUS_M", "LIGHT_BRIGHTNESS",
  "RING_ALPHA", "RING_WIDTH_PX",
  "CHAIR_MARK_WIDTH_CM", "CHAIR_MARK_HEIGHT_CM", "CHAIR_MARK_BRIGHTNESS", "CHAIR_MARK_FEATHER_CM",
  "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M", "SKY_COLOR",
  "GRID_BRIGHTNESS", "GRID_LINE_WIDTH_PX", "GRID_PITCH_M",
  // the wall GRAPH's own relative
  // factors -- unlike every field above (an absolute value), these REPLACE
  // wall-config.js's own neutral 1.0 default, still through this exact same
  // generic merge rule (mergeRoomLook() itself needs no change: a factor
  // field is simply a `cfg` key whose accepted default happens to be 1.0).
  "TERM_FONT_FACTOR", "THEME_FONT_FACTOR", "TERM_GROWTH_FACTOR",
  "EDGE_PERSON_WIDTH_FACTOR", "EDGE_PERSON_OPACITY_FACTOR",
  "EDGE_THEME_WIDTH_FACTOR", "EDGE_THEME_OPACITY_FACTOR",
  "RING_MARGIN_FACTOR", "LABEL_GAP_FACTOR", "CLOUD_WIDTH_FACTOR", "PERSON_SYMBOL_FACTOR",
  // The moving-grid room-transition
  // ride -- shared by wall.js AND table.js's own resolved cfg, same "ONE shared field list reaches whichever cfg already carries
  // the key" convention the GRID_* trio just above already set.
  "GRID_TRANSITION_ENABLED", "GRID_TRANSITION_DURATION_S", "GRID_TRANSITION_SPEED",
  "GRID_TRANSITION_DIRECTION_DEG", "GRID_TRANSITION_FADE_IN_S", "GRID_TRANSITION_FADE_OUT_S",
  "GRID_TRANSITION_BRIGHTNESS", "GRID_TRANSITION_EASING",
  // The big_ring ellipse (floor-config.js's
  // own BIG_RING_* constants) -- absolute values (metres/0..1), same
  // convention as every field above the wall-graph factors.
  "BIG_RING_A_M", "BIG_RING_B_M", "BIG_RING_BAND_WIDTH_M", "BIG_RING_FEATHER_M",
  "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR",
  "BIG_RING_INNER_FILL_FACTOR_Q8", "BIG_RING_FADE_IN_S",
  "BIG_RING_CORE_COLOR", "BIG_RING_EDGE_COLOR",
  // The prologue poster's own rendered-size factor
  // (wall-config.js's POSTER_SIZE_FACTOR) -- same generic mergeRoomLook() rule,
  // a wall-only key (floor.js's cfg has none), silently ignored there.
  "POSTER_SIZE_FACTOR",
  // hint line size/position, QR start, front legend inset (wall only).
  "HINT_SIZE_FACTOR", "HINT_T_M", "GOODBYE_QR_START_S_M", "LEGEND_FRONT_S_M",
  // Anonymous speaker dots (wall-only keys).
  "FEEDBACK_SPEAKER_DOT_PX", "FEEDBACK_SPEAKER_LINE_WIDTH_PX", "FEEDBACK_SPEAKER_LINE_OPACITY",
  // poster title outline width (em, wall-only key).
  "POSTER_TITLE_STROKE_EM",
];

/** A NEW config object: `cfg` with every non-null `roomLook[key]` applied on
 * top, for every `key` the page's own `cfg` already has -- a page never
 * gains a field it didn't already carry (floor.js's CFG has no SKY_* keys,
 * wall.js's CFG has no CHAIR_R_M, each silently ignores the other's
 * fields). `roomLook` absent/null/not an object is the same as "nothing
 * set yet" -- `cfg` unchanged. */
export function mergeRoomLook(cfg, roomLook) {
  const out = { ...cfg };
  if (!roomLook || typeof roomLook !== "object") return out;
  for (const key of ROOM_LOOK_FIELDS) {
    const v = roomLook[key];
    if (v !== null && v !== undefined && key in out) out[key] = v;
  }
  return out;
}

/** floor.js's own derived px sizes, as a pure function of the resolved cfg:
 * the one place either the page's initial load OR a live `applyRoomLook()`
 * recomputes them, so the two paths can never drift apart. `pxPerM` is
 * floor-config.js's own PX_PER_M (233.3), passed in rather than imported, so
 * this module stays geometry-free (no floor-config.js/wall-config.js import
 * of its own). */
export function floorDerivedPx(cfg, pxPerM) {
  return {
    MARKER_CENTER_RADIUS_PX: cfg.MARKER_R_M * pxPerM,
    CHAIR_RADIUS_PX: cfg.CHAIR_R_M * pxPerM,
    QR_PLATE_PX: cfg.QR_CM * pxPerM / 100,
    LIGHT_RADIUS_PX: cfg.LIGHT_RADIUS_M * pxPerM,
    CHAIR_MARK_WIDTH_PX: cfg.CHAIR_MARK_WIDTH_CM * pxPerM / 100,
    CHAIR_MARK_HEIGHT_PX: cfg.CHAIR_MARK_HEIGHT_CM * pxPerM / 100,
    CHAIR_MARK_FEATHER_PX: cfg.CHAIR_MARK_FEATHER_CM * pxPerM / 100,
    // the big_ring ellipse's own metre fields -- the inner/
    // outer band edges are derived from these at the point of use (floor.js's
    // drawBigRing()), never a second hand-typed copy of the +/- half-band-width
    // arithmetic.
    BIG_RING_A_PX: cfg.BIG_RING_A_M * pxPerM,
    BIG_RING_B_PX: cfg.BIG_RING_B_M * pxPerM,
    BIG_RING_BAND_WIDTH_PX: cfg.BIG_RING_BAND_WIDTH_M * pxPerM,
    BIG_RING_FEATHER_PX: cfg.BIG_RING_FEATHER_M * pxPerM,
  };
}
