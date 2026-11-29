// CoThinker — variant C part 2: speak queue in the open discussion.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Own module, split out of the "own phones" core so the two parts can be
// developed in parallel without touching the same files. Server state in, through the C2
// `speak_queue` event ({speaking: seat|null, queue: [seat, ...]}); `speak_request`/
// `speak_done`/`speak_takeover` messages out. The pure helpers below never touch `document` --
// only the one container element the caller hands in, same house style as
// transcript-strip.js's createStrip -- so node could
// test them later with a hand-built mock element, no jsdom needed.
//
// No automatic end on silence anywhere in here: a contribution only ends when its own seat
// presses Done or the next in line presses Take over -- that decision stays with the room.

export function canSpeak(ev, person) {
  if (!ev || !person) return false;
  return ev.speaking !== person && !(Array.isArray(ev.queue) && ev.queue.includes(person));
}

export function isSpeaking(ev, person) {
  return !!ev && !!person && ev.speaking === person;
}

function normalize(wire) {
  return { speaking: typeof wire?.speaking === "string" ? wire.speaking : null,
           queue: Array.isArray(wire?.queue) ? wire.queue.filter((s) => typeof s === "string") : [] };
}

// `el`: the one real element this owns (created and attached by the caller, e.g. table.js --
// this file never calls `document.createElement` on the global document, only on
// `el.ownerDocument`, so a hand-built mock works the same way as the real DOM does). Every
// node below is appended directly to `el`, flat, never nested -- the
// five-circle talk-share strip and the separate leave-queue button
// that used to live here are retired; this file now owns exactly one status line + one action button.
// `send(msg)`: wire send. `getPerson()`: this phone's own seat, or null/undefined if unknown
// yet -- until the own-phone seat binding lands, table.js's hook passes
// in whatever stands in for "who is using this phone right now" (see the marked line there).
// `getLabel(seat)`/`getPeople()`: two names for the SAME roster-lookup need (the
// discussion's "after <name>"/"next: <name>" subtext) -- `getPeople` is the
// original shape (table.js wires it to `state.people`, a `{person: {name, ...}}` map);
// `getLabel(seat)` is a shorthand that resolves a seat id straight to its display name.
// Either is optional; omitting both falls back to the bare seat id for `getLabel`, or hides
// the sub-line entirely once no name is resolvable (`getPeople`, no roster entry yet, or no
// one actually ahead/next) -- never a placeholder.
// `micGateOpen()`: Speak/Take over/Done is the ONLY mic gate -- optional; while it reports closed (table.js
// wires it to document.body.dataset.micOff !== "1" && state.step !== "feedback") the action
// button hides and onAction is a no-op, independent of the hub's own mirror of this same gate
// (the server TableHub._on_speak_queue_msg) -- belt and suspenders, not a dependency on it.
// `logTap(fields)`: optional -- table.js wires it to
// `sendClientLog("tap", fields)`, so a field-style reload/turn bug can be rebuilt from
// client_log.jsonl afterwards; omitting it (e.g. a future caller/test) just skips the log.
// `isConnected()`:   -- optional; omitting it (existing callers/tests)
// behaves as always-connected. While it reports false, Speak/Done/Take over renders as
// "Connecting ..." (strings.connecting), disabled, and a tap sends nothing at all (never
// buffered for a later flush -- the hub-loop-stall-replay burst this change fixes).
export function createSpeakQueueUI(el, { send, getPerson, strings, micGateOpen, getLabel, getPeople, logTap,
                                          isConnected, onSpeakTap, onDoneTap }) {
  const doc = el.ownerDocument;
  const status = doc.createElement("div");
  status.className = "speak-queue-own-status";
  const action = doc.createElement("button");
  action.type = "button";
  action.className = "speak-queue-action";
  action.hidden = true;
  action.addEventListener("click", onAction);
  el.appendChild(status);
  el.appendChild(action);

  let ev = { speaking: null, queue: [] };
  // People expect something to happen right after the
  // tap: disabled the instant the tap lands, before the hub answers at all -- cleared again
  // on the next onEvent(), the hub's own reply, or after PENDING_TIMEOUT_MS at the latest
  // (every tap reacts at once, at most 3 s -- a dropped
  // wire message must not leave the button stuck forever).
  let pending = false, pendingTimer = null;
  const PENDING_TIMEOUT_MS = 3000;

  function gateOpen() {
    return !micGateOpen || micGateOpen();
  }

  function connected() {
    return !isConnected || isConnected();
  }

  function onAction() {
    if (pending) return;
    const person = getPerson();
    // logged before the gate check, same rule as
    // table.js's pressEnrollDone -- a tap while the gate is closed is logged as such, not
    // silently swallowed.
    // A queued seat (head of queue included)
    // keeps its action button visible but locked (disabled) -- canSpeak() is false while
    // queued, so `control` falls through to "none" here and a stray tap (or a test driving
    // the handler directly past the real `disabled` attribute) sends nothing. The hub
    // promotes the head of the queue to speaker on its own, the moment the current speaker
    // taps Done, so "takeover" has no control left to fire as either.
    const control = isSpeaking(ev, person) ? "done" : canSpeak(ev, person) ? "speak" : "none";
    if (logTap) logTap({ control, enabled: gateOpen() && connected() ? 1 : 0 });
    if (!gateOpen()) return;
    // never send speak_request/_done while disconnected -- table.js's
    // sendControl would drop it anyway, but not calling `send` at all also skips arming the
    // pending-timer below, which would otherwise disable the button for no reason.
    if (!connected()) return;
    if (!person) return;
    pending = true;
    renderOwn();
    if (pendingTimer !== null) clearTimeout(pendingTimer);
    pendingTimer = setTimeout(() => { pending = false; renderOwn(); }, PENDING_TIMEOUT_MS);
    // `onSpeakTap` runs inside this click handler, so the caller's getUserMedia /
    // AudioContext.resume() still count as user-gesture-initiated.
    if (control === "speak" && onSpeakTap) onSpeakTap();
    if (control === "done" && onDoneTap) onDoneTap();
    if (control === "done") send({ type: "speak_done", person });
    else if (control === "speak") send({ type: "speak_request", person });
  }

  // the one new piece of plumbing this change needs on the phone side -- an id
  // (a plain "P1".."P5" seat id, same identifiers `ev.speaking`/`ev.queue` already carry) to a
  // short display name, so the queued/speaking status can name a REAL person ("after Ada"/
  // "next: Ada") instead of a bare position number. `getLabel` and `getPeople` (the
  // original roster shape) are two callers for the same lookup; either resolves, neither is
  // required. Unresolvable (unknown id, no roster yet, or no name known for that seat) is "",
  // the caller's own "skip this sub-line" signal, never a placeholder.
  function nameOf(seat) {
    if (!seat) return "";
    if (getLabel) return getLabel(seat) || "";
    const roster = getPeople ? getPeople() : null;
    return (roster && roster[seat] && typeof roster[seat].name === "string" && roster[seat].name) || "";
  }

  // The own-state view: one action button covering
  // speaking ("● Done" + who is next) and free ("Speak", plain). A queued Speak
  // keeps its place (label only): the head
  // of the queue and queued seats (not the head) keep that SAME button on screen, locked
  // (disabled) -- only its LABEL changes to name the place ("You are next"/"You are in
  // line · N"), replacing the older standing rule (no button at all while queued,
  // status-line-only) that was originally shipped. `person` null (own identity not known
  // yet, speak-queue.js's own identity gap, see above) shows neither the button nor the
  // subtext. While disconnected, the
  // speaking/free states' own action word is replaced by "Connecting ...", disabled -- the
  // queued states are already locked either way, connected or not.
  function renderOwn() {
    const person = getPerson ? getPerson() : null;
    const pos = ev && Array.isArray(ev.queue) ? ev.queue.indexOf(person) : -1;
    const open = gateOpen();
    const online = connected();
    action.hidden = true;
    action.className = "speak-queue-action";
    status.textContent = "";
    if (isSpeaking(ev, person)) {
      action.textContent = online ? strings.done : strings.connecting;
      action.hidden = !open;
      const next = ev.queue[0];
      const nextName = nameOf(next);
      status.textContent = nextName ? strings.nextLabel.replace("{name}", nextName) : "";
    } else if (pos >= 0) {
      // the button stays in the same place and shape while queued --
      // only its LABEL says the place ("You are next" / "You are in line · N"), locked, so
      // nothing jumps; the wording itself is unchanged.
      action.textContent = pos === 0 ? strings.youAreNext : strings.inLine.replace("{n}", String(pos + 1));
      action.hidden = !open;
      action.disabled = true;
      action.dataset.controlState = "locked";
      delete action.dataset.busy;
      return;
    } else if (canSpeak(ev, person)) {
      action.textContent = online ? strings.speak : strings.connecting;
      action.hidden = !open;
    }
    if (!action.hidden) {
      // Disconnected locks the button the same way `pending` does --
      // "Connecting ..." above already says why, this just keeps the tap from doing anything.
      action.disabled = pending || !online;
      action.dataset.controlState = !online ? "locked" : pending ? "running" : "ready";
      // the busy ring (button[data-busy], the stylesheet) replaces the old
      // "running = pressed look" for this instant-tap-feedback window.
      if (pending) action.dataset.busy = ""; else delete action.dataset.busy;
    }
  }

  function render() {
    renderOwn();
  }

  function onEvent(wire) {
    ev = normalize(wire);
    // the hub's own reply to whichever tap was in flight
    pending = false;
    if (pendingTimer !== null) { clearTimeout(pendingTimer); pendingTimer = null; }
    render();
  }

  render();
  // Exposes the real action button element (explicitly carved out of this module's "do not touch" rule)
  // so table.js can add/remove its own button-pulse class on it without
  // this module growing a second button or a pulse concept of its own.
  return { onEvent, refresh: render, actionButton: action };
}
