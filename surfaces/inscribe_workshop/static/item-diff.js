// CoThinker — one reusable item-diff animation module.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
//
// Standalone, DOM-only, no business logic of its own: `renderItemDiff(container,
// items)` diffs a flat `[{key, text, state}]` list by `key` against whatever is
// already in `container`, touching only the keys that changed -- never a
// `container.replaceChildren` full rebuild. A node for an unchanged
// {key, text, state} tuple is left completely alone, so callers (and their own
// event listeners, scroll position, etc.) can rely on node identity surviving
// a re-render. Used directly on the phone (W-answers, table.js) and for the
// interview notes (table.js's setBulletList) -- the desk
// imports this same module for its own W line.
//
// Every timing comes from motion-values.js (no millisecond literal of this
// module's own):
// new       -> MOTION_MS.wArrive (arrive/appear animation)
// confirmed -> MOTION_MS.wShimmer (brief mark/pulse flash on top of the
// permanent bold styling, CSS:.item-diff-confirmed)
// rejected  -> no timer at all -- struck through + muted is a permanent
// look (CSS only), W-13: a rejection stays visible forever
// replaced  -> MOTION_MS.wArrive pause, then MOTION_MS.wClose fade, then the
// node is actually removed from the DOM (today's bug: a
// replaced entry never had this removal wired up at all)
//
// The arrive/appear animation plays on EVERY freshly-created node, regardless
// of its state -- a plain caller (setBulletList) that only ever uses state
// "new" sees exactly the "new" row of the table above; a caller with real
// confirmed/rejected/replaced semantics from the start (the phone's W-answers)
// still gets the same arrive animation the first time a given key appears,
// on top of its own permanent state styling.
//
// "replaced" carries the item's OWN new text, not the superseded one -- this
// module remembers each key's previous {text, state} itself (that's what the
// diff-by-key store is for), so when a key's state flips to "replaced" it
// already has the old text sitting in the existing node and only needs to:
// 1. strike that existing node in place (its text is left exactly as it was)
// 2. create a second, fresh node carrying the NEW text, inserted right
// after the struck one (state "new" -- its own arrive animation; a
// caller that wants it bold/confirmed re-affirms that key, this is pure
// rendering, no business logic of its own, see module summary above)
// 3. retire (fade, then remove) the struck node, staggered behind step 2
// From then on this key's node, for diffing purposes, IS the fresh one --
// the struck original is an orphan on its way out, no longer reachable by
// key at all.
import { MOTION_MS } from "./motion-values.js";

const STORE = Symbol("itemDiffStore");
const STATE_CLASSES = ["new", "confirmed", "rejected", "replaced"];

function applyStateClass(el, state) {
  for (const s of STATE_CLASSES) el.classList.remove(`item-diff-${s}`);
  el.classList.add(`item-diff-${state}`);
}

function makeNode(container, item) {
  const doc = container.ownerDocument || document;
  const el = doc.createElement("li");
  el.classList.add("item-diff");
  el.dataset.key = item.key;
  el.textContent = item.text;
  applyStateClass(el, item.state);
  return el;
}

// Plays once on every freshly-created node, independent of its state (see
// module comment above) -- the transient class is removed once the
// animation's own duration has elapsed; CSS keyframes never loop here, so
// leaving the class in place would have looked identical, but clearing it
// keeps a later re-trigger (a node that somehow reappears) honest.
function arrive(el) {
  el.classList.add("item-diff-arriving");
  setTimeout(() => el.classList.remove("item-diff-arriving"), MOTION_MS.wArrive);
}

function mark(el) {
  el.classList.add("item-diff-mark");
  setTimeout(() => el.classList.remove("item-diff-mark"), MOTION_MS.wShimmer);
}

// The staggered retirement of a struck, superseded node: a pause
// (MOTION_MS.wArrive, giving the fresh replacement node time to arrive),
// then a fade (MOTION_MS.wClose) ending in actual removal from the DOM. The
// node is an orphan by this point (no longer reachable through the store by
// key), so this needs no store bookkeeping of its own.
function scheduleOrphanRetire(container, el) {
  setTimeout(() => {
    el.classList.add("item-diff-fading");
    setTimeout(() => {
      if (el.parentNode === container) container.removeChild(el);
    }, MOTION_MS.wClose);
  }, MOTION_MS.wArrive);
}

// Keeps `el` directly after `prevEl` (or first, if `prevEl` is null) -- the DOM-order
// half of the diff: a caller's array order is a real guarantee, not just its keyed
// content, so a mid-list caller (setBulletList's interview notes, any position can be
// edited, never just the tail) never ends up with edited entries jumping to the end.
function reconcileOrder(container, el, prevEl) {
  const want = prevEl ? prevEl.nextSibling : (container.children[0] || null);
  if (want !== el) container.insertBefore(el, want);
}

export function renderItemDiff(container, items) {
  const store = container[STORE] || (container[STORE] = new Map());
  const seen = new Set();
  let prevEl = null;

  for (const item of items) {
    const { key, text, state } = item;
    seen.add(key);
    const entry = store.get(key);
    let targetEl;

    if (!entry) {
      targetEl = makeNode(container, item);
      store.set(key, { text, state, el: targetEl });
      arrive(targetEl);
      if (state === "confirmed") mark(targetEl);
      if (state === "replaced") scheduleOrphanRetire(container, targetEl);
      reconcileOrder(container, targetEl, prevEl);
    } else if (entry.text === text && entry.state === state) {
      targetEl = entry.el;                                     // untouched, incl. its position
      reconcileOrder(container, targetEl, prevEl);
    } else if (state === "replaced") {
      const oldEl = entry.el;
      applyStateClass(oldEl, "replaced");          // strike in place, text untouched
      scheduleOrphanRetire(container, oldEl);

      targetEl = makeNode(container, { key, text, state: "new" });
      // "the new entry appears below it" -- fixed relative to the struck
      // node specifically, not the generic prevEl slot (oldEl is an orphan on its
      // way out, absent from `items`, so the generic reconciliation below knows
      // nothing about it).
      container.insertBefore(targetEl, oldEl.nextSibling);
      arrive(targetEl);
      store.set(key, { text, state: "new", el: targetEl });
    } else {
      targetEl = entry.el;
      targetEl.textContent = text;
      applyStateClass(targetEl, state);
      entry.text = text;
      entry.state = state;
      if (state === "confirmed") mark(targetEl);
      reconcileOrder(container, targetEl, prevEl);
    }

    prevEl = targetEl;
  }

  for (const [key, entry] of [...store]) {
    if (!seen.has(key)) {
      if (entry.el.parentNode === container) container.removeChild(entry.el);
      store.delete(key);
    }
  }
}
