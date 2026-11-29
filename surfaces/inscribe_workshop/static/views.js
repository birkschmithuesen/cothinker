// CoThinker — phone page: which panel a phone shows. Pure; node tests it.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// A phone's *view* is its job at the table, fixed at join; the *panel* is what it shows
// in the current step. Steps with their own panels: sort, setting, prologue.
// The recording guard follows the view, never the panel.

export const VIEWS = ["mic", "questions", "timer", "now", "all"];

// Intro and interview are one phase (turn-driven) with their
// own mic/questions panels, distinct from the generic recording/swipe panels prologue/setting/
// sort still reach through "mic"/"questions" below. The "all" phone is pixel-identical
// to the "timer" phone for this phase, so `all` is routed onto the same "timer" panel id, not its own.
const INTERVIEW = { mic: "interview-mic", questions: "interview-questions", timer: "timer", now: "now",
                     all: "timer" };
// Contrast pairs are
// removed from this screen outright, no flag, no view keeps them -- participants
// waited for ticks on answered W-questions that never came ("we said that, why isn't it
// ticked?"). Every phone now shows the same discussion screen (W-questions, never ticked, +
// speak queue + talk share), routed onto the existing "setting-check" panel id; phone 1 (mic)
// keeps its own recording ring, built and shown together with "setting-check" (table.js
// adoptView/showPanel), not instead of it. This is the one place that maps a phone's view to
// its panel -- do not duplicate this table elsewhere.
const SORT_SETTING = { mic: "mic", questions: "setting-check", timer: "setting-check",
                        now: "setting-check", all: "setting-check" };
// Role finding: one flat screen for every view -- this phase is about
// showing the own role card, not about recording/questions/timer distinctions.
// Vorstellen: the fixed-seat self-intro sequencer is a SUB-phase of this
// same step (state.vorstellen truthy), never its own step name -- showPanel() in table.js
// switches to the "vorstellen" panel directly off that, bypassing this map for the step
// itself. The VORSTELLEN entry below exists only so panelsFor() still discovers and builds
// the "vorstellen" panel id (no step is ever actually named "vorstellen" any more).
const ROLE_FINDING = { mic: "role-finding", questions: "role-finding", timer: "role-finding",
                        now: "role-finding", all: "role-finding" };
const VORSTELLEN = { mic: "vorstellen", questions: "vorstellen", timer: "vorstellen", now: "vorstellen",
                      all: "vorstellen" };
export const VIEW_MAP = {
  vorstellen: VORSTELLEN,
  intro: INTERVIEW,     // round q-0: who introduces is the interviewee, Next starts round 1
  interview: INTERVIEW,
  role_finding: ROLE_FINDING,
  // Prologue/Release/Feedback: all five
  // phones identical, no mic UI. Phone 3 keeps its own panel (the release control, tap mode only;
  // auto mode already shows nothing there); phone 1 no longer gets the
  // plain recording panel, it shows the same poster/prologue content as 2/4/5 (this was the
  // one phone still showing recording UI here).
  prologue: { mic: "prologue", questions: "prologue", timer: "prologue-timer", now: "prologue", all: "prologue" },
  // Feedback (closing step): the prologue text travels into the feedback screen instead of disappearing --
  // every view, including phone 3 (timer), now resolves to the plain "prologue" panel, which
  // still holds #prologue-text; phone 3's own retry-capable "prologue-timer" panel is no longer
  // relevant once feedback is reached.
  feedback: { mic: "prologue", questions: "prologue", timer: "prologue", now: "prologue", all: "prologue" },
  setting: SORT_SETTING,
  sort: SORT_SETTING,
};
export const DEFAULT_STEP = "interview";

// Passive-view combined mode: the hub only ever pushes "combined" to one
// of the three passive seats (table_views.py seat_panel), never a step change on
// top of it -- so this is the one view with no step-dependent panel at all, unlike an
// actually-unknown view (VIEW_MAP's own fallback to "all" below still covers that).
export function panelFor(step, view) {
  if (view === "combined") return "combined";
  // a seat hello the hub refused (occupied by a different device, or the
  // old tab of a same-device reclaim) pushes view "seat_taken" -- its own panel, step-
  // independent like "combined" above, never the generic unknown-view fallback to "all"
  // (which the old #panel-pick-reaching code path used to fall into).
  if (view === "seat_taken") return "seat-taken";
  const map = VIEW_MAP[step] || VIEW_MAP[DEFAULT_STEP];
  return map[view] || VIEW_MAP[DEFAULT_STEP][view] || "all";
}

// Every panel this view can reach in any step, so the page builds only those.
export function panelsFor(view) {
  const out = new Set(Object.keys(VIEW_MAP).map((step) => panelFor(step, view)));
  out.add(panelFor(null, view));
  return [...out];
}

export function stepOf(state) {
  const st = state && state.step;
  if (typeof st === "string" && VIEW_MAP[st]) return st;     // a step with its own panels (prologue, later setting)
  const q = state && state.questions;
  return q && q.question_id === "q-0" ? "intro" : DEFAULT_STEP;
}

export function pickView(search, stored) {
  const v = new URLSearchParams(search).get("view");
  if (VIEWS.includes(v)) return { view: v, source: "url" };
  if (VIEWS.includes(stored)) return { view: stored, source: "stored" };
  return { view: null, source: "none" };
}
