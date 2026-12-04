// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
export const ROOM_LOOK_FIELDS = [
  "CHAIR_R_M", "MARKER_R_M", "QR_CM",
  "LIGHT_RADIUS_M", "LIGHT_BRIGHTNESS",
  "RING_ALPHA", "RING_WIDTH_PX",
  "CHAIR_MARK_WIDTH_CM", "CHAIR_MARK_HEIGHT_CM", "CHAIR_MARK_BRIGHTNESS", "CHAIR_MARK_FEATHER_CM",
  "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M", "SKY_COLOR",
  "GRID_BRIGHTNESS", "GRID_LINE_WIDTH_PX", "GRID_PITCH_M",
  "TERM_FONT_FACTOR", "THEME_FONT_FACTOR", "TERM_GROWTH_FACTOR",
  "EDGE_PERSON_WIDTH_FACTOR", "EDGE_PERSON_OPACITY_FACTOR",
  "EDGE_THEME_WIDTH_FACTOR", "EDGE_THEME_OPACITY_FACTOR",
  "RING_MARGIN_FACTOR", "LABEL_GAP_FACTOR", "CLOUD_WIDTH_FACTOR", "PERSON_SYMBOL_FACTOR",
  "GRID_TRANSITION_ENABLED", "GRID_TRANSITION_DURATION_S", "GRID_TRANSITION_SPEED",
  "GRID_TRANSITION_DIRECTION_DEG", "GRID_TRANSITION_FADE_IN_S", "GRID_TRANSITION_FADE_OUT_S",
  "GRID_TRANSITION_BRIGHTNESS", "GRID_TRANSITION_EASING",
  "BIG_RING_A_M", "BIG_RING_B_M", "BIG_RING_BAND_WIDTH_M", "BIG_RING_FEATHER_M",
  "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR",
  "BIG_RING_INNER_FILL_FACTOR_Q8", "BIG_RING_FADE_IN_S",
  "BIG_RING_CORE_COLOR", "BIG_RING_EDGE_COLOR",
  "POSTER_SIZE_FACTOR",
  "HINT_SIZE_FACTOR", "HINT_T_M", "GOODBYE_QR_START_S_M", "LEGEND_FRONT_S_M",
  "FEEDBACK_SPEAKER_DOT_PX", "FEEDBACK_SPEAKER_LINE_WIDTH_PX", "FEEDBACK_SPEAKER_LINE_OPACITY",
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

/** floor.js's own derived px sizes, as a pure function of the resolved cfg
 * -- the one place either the page's initial load OR a live `applyRoomLook()`
 * recomputes them, so the two paths can never drift apart. `pxPerM` is
 * floor-config.js's own PX_PER_M (the layout's px per metre), passed in rather than imported, so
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
    BIG_RING_A_PX: cfg.BIG_RING_A_M * pxPerM,
    BIG_RING_B_PX: cfg.BIG_RING_B_M * pxPerM,
    BIG_RING_BAND_WIDTH_PX: cfg.BIG_RING_BAND_WIDTH_M * pxPerM,
    BIG_RING_FEATHER_PX: cfg.BIG_RING_FEATHER_M * pxPerM,
  };
}
