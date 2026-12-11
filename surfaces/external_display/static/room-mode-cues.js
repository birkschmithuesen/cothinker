// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Which room mode starts the grid's fade: the transition the cue table marks with `grid_fade`
// (the layout's grid_hidden milestone), whatever its label (instance content).
export function isGridFadeMode(mode) {
  return !!(mode && mode.mode === "transition" && mode.grid_fade === true);
}
