// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
export const MOTION_MS = {
  tap: 120,         // Don workshop.css: button/.speak-queue-action press (transform)
  state: 200,       // Don workshop.css: ring colour, prologue-word opacity, scroll-cue fade
  appear: 450,      // Don v0.5 proposal value -- no exact current call site (kept as the
                    // canonical default for new/future appear() callers, e.g. W1-W8)
  reveal: 1100,     // Don v0.5 proposal value -- likewise no exact current call site yet
  glide: 2500,      // main wall-config.js GLIDE_MS: node-position glide, ease-in-out-sine
  room: 8000,       // main wall.js: grid-fade-out/content-fade-in at room start (grid_fade_s)
  tapMeter: 150,
                    // its own value, kept distinct rather than snapped to tap/state)
  breathe: 1600,    // Don workshop.css: speak-queue-breathe (matches the inventory's "dsRec 1.6s")
  pulse: 1000,      // Don workshop.css: ring-pulse + closer-blink (same cycle, one token)
  poster: 2000,     // main wall-config.js POSTER_FADE_MS: poster fade in/out
  termAppear: 1200, // main wall-config.js FADE_IN_MS: a new wall term's opacity fade-in
  clusterTransition: 12000,
  wShimmer: 2400,   // .busy .w span { animation: shimmer 2.4s ... } + the confirm/reject flash (mark 2.4s)
  wArrive: 2000,    // li.new { animation: arrive 2s ... }
  wSettle: 1800,    // li span { transition: color 1.8s, text-decoration-color 1.8s }
  wClose: 1600,     // li.gone { animation: gone 1.6s ... forwards }
  reorder: 600,
  askArrive: 2000,
  toast: 700,
};

export const EASE_OUT = "ease-out";
// Cytoscape's own named easing vocabulary (cy.animate()'s easing option), not a standard
// CSS transition-timing-function keyword -- wall.js's node-position glide (the only current
// consumer) is cytoscape's own .animate(), so this stays the literal cytoscape keyword rather
// than a cubic-bezier approximation that would quietly change the curve's shape.
export const EASE_INOUT_SINE = "ease-in-out-sine";
