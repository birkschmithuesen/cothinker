// CoThinker — table phone: writing scene (renderMake/buildReady, ported 1:1).
// The skin rules ("no spinner", transitions <= 300 ms) are lifted for exactly this one
// scene, see skin.R6_EXEMPT_IDS. Pure functions + DOM helpers
// that take their elements and clock explicitly, no globals -- testable through node like
// prologue-words.js, no browser needed.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.

// The writing scene plays at least this long before the prologue appears, then fades out over
// LEAVE_MS (a 480 ms buffer over the 450 ms CSS transition) before table.js reveals the
// text. Both are table.js's own clock constants too -- nothing here ever reads a real timer.
export const WRITE_MS = 9500;
export const LEAVE_MS = 480;

const STEP_START_MS = 400, STEP_MS = 1700, STEP_RUN_MS = 1500;
const LINE_START_MS = 900, LINE_STAGGER_MS = 1400, LINE_COUNT = 5;

// The conversation's own material: answered setting-check rows (table-state.js
// checklistRows()), then up to 2 bullets per person, capped at 8 chips total
// (renderMake) -- no new wire fields, this only reads what the phone already has.
export function writingMaterial(checklistRows, peopleBullets) {
  const items = checklistRows.filter((r) => r.state === "answered" && r.answer).map((r) => r.answer);
  for (const bullets of peopleBullets) items.push(...bullets.slice(0, 2));
  return items.slice(0, 8);
}

// The writing scene's lifecycle as a pure reducer -- table.js polls this on a plain interval
// (like renderAnswerRing/renderTimerRing already do, 250 ms) and only ever applies whatever
// phase comes back; every bit of clock maths for the 9.5 s floor and the fade window lives in
// this one place, testable with no browser and no real timers (`now` is a plain number).
//
// `mem` is the previous call's own return value (or null to start fresh -- once per page
// load/reload, same as table.js's other module state). The FIRST call a page ever makes
// decides the reconnect guard: if the very first scene_state it sees is already "ready" (no
// "waiting"/"late" observed first in THIS page life), `since` never gets set and the phase
// goes straight to "ready" -- the writing scene is skipped outright, so a reconnect/reload
// after the prologue already landed never replays it.
export function advanceMakeScene(mem, sceneState, now) {
  const prevPhase = mem ? mem.phase : "hidden";
  if (sceneState === "waiting" || sceneState === "late") {
    // "late" continues the very same clock as "waiting" (`at()`); anything else
    // (a fresh page, or a brand new cycle after a previous one finished) starts it now.
    const since = prevPhase === "writing" ? mem.since : now;
    return { phase: "writing", since, leaveAt: null };
  }
  if (sceneState !== "ready") return { phase: "hidden", since: null, leaveAt: null };
  if (prevPhase === "hidden") return { phase: "ready", since: null, leaveAt: null };
  if (prevPhase === "ready") return mem;
  const since = mem.since;
  if (prevPhase === "leave") return now >= mem.leaveAt ? { phase: "ready", since, leaveAt: null } : mem;
  // prevPhase === "writing": hold until the floor, then start the fade.
  if (now < since + WRITE_MS) return { phase: "writing", since, leaveAt: null };
  return { phase: "leave", since, leaveAt: now + LEAVE_MS };
}

// (live): "the writing animation runs once and then stands
// still" -- buildWritingBody()'s own choreography finishes well under WRITE_MS and then sits
// frozen in its "done" state for as long as the model keeps taking. table.js's own poll
// (renderWritingScene(), 250ms) reads this pure clock to decide when to rebuild the SAME
// scene from scratch again: lap 0 for the whole first WRITE_MS, lap 1 for the next, and so
// on -- a lap change is the rebuild trigger, so the choreography keeps looping instead of
// ever freezing before the text arrives ("runs at least ~9.5s, otherwise continues
// until done").
export function writingLap(sinceMs, nowMs) {
  return Math.floor(Math.max(0, nowMs - sinceMs) / WRITE_MS);
}

// Builds the five-step list + growing lines once and schedules every tick
// against `elapsedMs` (now - the moment THIS writing cycle started, `t0`) so a scene
// already mid-"late" continues its own clock rather than restarting. Reduced motion skips
// every timer, landing every element in its finished state right away (exception: the
// motion itself is lifted for this scene, but reduced-motion readers still get a static
// result, never a spinner).
//
// The writing screen shows NEITHER wall terms
// NOR material chips -- only steps + the growing lines. `items`/`cycle` are still
// accepted (old call sites) and ignored; the returned `chips`/`terms` are always empty.
export function buildWritingBody(box, stepLabels, _items, elapsedMs, reducedMotion, schedule = setTimeout, _cycle = null) {
  const doc = box.ownerDocument;
  const steps = doc.createElement("ol");
  steps.className = "m-steps";
  const li = stepLabels.map((text) => {
    const el = doc.createElement("li");
    el.textContent = text;
    steps.appendChild(el);
    return el;
  });
  const lines = doc.createElement("div");
  lines.className = "m-lines";
  const lineEls = Array.from({ length: LINE_COUNT }, () => {
    const el = doc.createElement("i");
    lines.appendChild(el);
    return el;
  });
  box.replaceChildren(steps, lines);
  const at = (ms, fn) => { if (reducedMotion) fn(); else schedule(fn, Math.max(0, ms - elapsedMs)); };
  li.forEach((el, i) => {
    at(STEP_START_MS + i * STEP_MS, () => el.classList.add("run"));
    at(STEP_START_MS + i * STEP_MS + STEP_RUN_MS, () => { el.classList.remove("run"); el.classList.add("done"); });
  });
  lineEls.forEach((el, i) => at(LINE_START_MS + i * LINE_STAGGER_MS, () => el.classList.add("grow")));
  return { steps: li, chips: [], lines: lineEls, terms: [] };
}
