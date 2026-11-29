// CoThinker — motion token values.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
//
// Pure data, no DOM -- the ONE place every duration/curve literal lives, so
// motion-tokens.css's :root (the CSS side) can be edited without touching JS,
// same split as wall-theme.css/js) and motion-patterns.js (the pure pattern
// functions, node-testable) both stay free of
// literals and this file's numbers are the only ones kept in sync by hand.
//
// MOTION_MS.tap/state/appear/reveal/glide/room are the
// six required tokens, with values taken from the design reference
// and wall-config.js.
//
// The rest (tapMeter/breathe/pulse/poster/termAppear) are NOT in that six --
// no design-reference number exists for them. Each is the current code's own real
// value, extracted verbatim (never re-guessed) from the call site named in
// its comment, because there must be no hard ms values in feature files, which
// leaves no literal anywhere to extract them to BUT a token, and inventing a new
// number for an already-shipped animation would be a design
// decision nobody should guess at. Where this
// differs from the design reference's number (phone appear 450 ms, wall
// values that need their own token like glide already did at 2500 ms), the
// current code wins and is not silently changed here.
export const MOTION_MS = {
  tap: 120,         // the stylesheet: button/.speak-queue-action press (transform)
  state: 200,       // the stylesheet: ring colour, prologue-word opacity, scroll-cue fade
  appear: 450,      // Design-reference value -- no exact current call site (kept as the
                    // canonical default for new/future appear callers)
  reveal: 1100,     // Design-reference value -- likewise no exact current call site yet
  glide: 2500,      // wall-config.js GLIDE_MS: node-position glide, ease-in-out-sine
  room: 8000,       // wall.js: grid-fade-out/content-fade-in at room start (grid_fade_s)
  tapMeter: 150,    // the stylesheet: mic-level ring/question-card feedback (NOT 120/200 --
                    // its own value, kept distinct rather than snapped to tap/state)
  breathe: 1600,    // the stylesheet: speak-queue-breathe (matches the inventory's "dsRec 1.6s")
  pulse: 1000,      // the stylesheet: ring-pulse + closer-blink (same cycle, one token)
  poster: 2000,     // wall-config.js POSTER_FADE_MS: poster fade in/out
  termAppear: 1200, // wall-config.js FADE_IN_MS: a new wall term's opacity fade-in
  // The discussion-step cluster-layout reveal -- the
  // cue's own wording is "~10-15 s", default 12 s.
  // Same glide FAMILY (position, ease-in-out-sine) as `glide` above, just its own,
  // much longer duration for this one specific transition -- not folded into `glide`
  // itself, which every ordinary term-position update still uses.
  clusterTransition: 12000,
  // the continuous evaluator's W-word answers. Values verbatim
  // from the reference proposal, not
  // re-guessed -- except.ok's font-weight there (800), corrected to 600 (halbfett) per
  // the discussion concept's own assumptions (too loud next to the chips at 375px).
  wShimmer: 2400,   // .busy.w span { animation: shimmer 2.4s ... } + the confirm/reject flash (mark 2.4s)
  wArrive: 2000,    // li.new { animation: arrive 2s ... }
  wSettle: 1800,    // li span { transition: color 1.8s, text-decoration-color 1.8s }
  wClose: 1600,     // li.gone { animation: gone 1.6s ... forwards }
  // The combined
  // panel's own row-reorder glide -- "~0.6s ease-in-out", no earlier
  // reference number for this one.
  reorder: 600,
  // The asker-pick fade / answerer-arrive pair, own "~2 s,
  // ease-in-out" motion default -- its own token (the stylesheet mirrors it as
  // --motion-ask-arrive), kept apart from wArrive above, which is the W-word
  // evaluator's own value even though the two happen to match.
  askArrive: 2000,
  // info toast (#ds-toast.k-info) fade-in --
  // the stylesheet mirrors it as --motion-toast.
  toast: 700,
};

export const EASE_OUT = "ease-out";
// Cytoscape's own named easing vocabulary (cy.animate()'s easing option), not a standard
// CSS transition-timing-function keyword -- wall.js's node-position glide (the only current
// consumer) is cytoscape's own .animate(), so this stays the literal cytoscape keyword rather
// than a cubic-bezier approximation that would quietly change the curve's shape.
export const EASE_INOUT_SINE = "ease-in-out-sine";
