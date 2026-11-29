// CoThinker — your-turn cue: one module for every phase (interview: mic seat granted to
// this phone, or the asker has picked a question for this phone's own interviewee; discussion
// + feedback: the speak queue names this phone the current speaker, or softer, "next"). A
// short, generated chime (WebAudio oscillator, nothing external -- skin rule) plus a short
// vibration where the browser supports it (Android navigator.vibrate; iOS Safari has none).
// Pure functions + one small stateful cue, no DOM -- node tests it the same way speak-queue.js
// does.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.

import { MOTION_MS } from "./motion-values.js";

// Each table has its own chime pitch -- the 8 tables are one
// octave of E phrygian, rising counter-clockwise through the room (G1 head wall, G2-4 right,
// G5 door, G6-8 left), equal temperament A4 = 440 Hz. ONE table so the scale/root can be swapped
// live; a table outside it (test tables 11-13, "00") keeps the old 880 Hz.
export const TABLE_CHIME_HZ = {
  "01": 659.26,   // E5
  "02": 698.46,   // F5
  "03": 783.99,   // G5
  "04": 880.0,    // A5
  "05": 987.77,   // B5
  "06": 1046.5,   // C6
  "07": 1174.66,   // D6
  "08": 1318.51,  // E6
};
const CHIME_FREQ_HZ = 880;
export function chimeFreqForTable(table) {
  const key = String(table == null ? "" : table).padStart(2, "0");
  return TABLE_CHIME_HZ[key] || CHIME_FREQ_HZ;
}
const CHIME_DURATION_S = 0.18;
const CHIME_GAIN = 0.2;
const SOFT_GAIN = 0.1;
const VIBRATE_MINE_MS = [120];
const VIBRATE_NEXT_MS = [30];

// The overlay's own ~1 s auto-hide reuses the project's existing
// pulse token (motion-tokens.css --motion-pulse / motion-values.js MOTION_MS.pulse) rather than
// a second, independently-guessed number for the same "about one second" -- it ties the two
// files together exactly the way intended.
const OVERLAY_MS = MOTION_MS.pulse;

// Wherever Speak is still required -- a button pulsing, waiting for a
// tap -- the overlay/chime/vibration repeat every 5 s, indefinitely, until tapped. Only the
// auto-mic edge (`alreadyActing`, "Done calm" -- no button left to wait for) stays the
// single one-shot signal already made it. The Start button keeps exactly this default
// mode, unaffected by below.
const REPEAT_MS = 5000;

// The "tap Speak" wait of the self-introduction round gets a different presentation -- no full-screen overlay, no
// button pulse (this reverses the earlier "grows/pulses" wording for these
// steps only), a small, static notice directly above the Speak button instead, with the chime/
// vibration repeating every NOTICE_REPEAT_MS until tapped -- 10 s, not the 8 s of an earlier draft.
// Opt-in via `start(alreadyActing, { repeat: true })`; the Start
// call sites pass no second argument at all and keep REPEAT_MS/the overlay above.
const NOTICE_REPEAT_MS = 10000;

// A short, soft chime, generated with a WebAudio oscillator.
export function playChime(ctx, { gain = CHIME_GAIN, freq = CHIME_FREQ_HZ } = {}) {
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const g = ctx.createGain();
  osc.frequency.value = freq;
  osc.type = "sine";
  g.gain.setValueAtTime(gain, ctx.currentTime);
  g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + CHIME_DURATION_S);
  osc.connect(g);
  g.connect(ctx.destination);
  osc.start();
  osc.stop(ctx.currentTime + CHIME_DURATION_S);
}

// Feature-detected (iOS Safari has no Vibration API at all -- `nav.vibrate` is then undefined)
// and never throws: it returns what the browser answered -- true/false from
// navigator.vibrate (Chrome answers false when it blocks the call, e.g. no tap on the page
// since load), "na" with no API (iOS), "err" on a throw -- so the cue log can show it.
export function vibrate(nav, pattern) {
  try {
    if (!nav || typeof nav.vibrate !== "function") return "na";
    return nav.vibrate(pattern) !== false;
  } catch (e) { return "err"; }   // never block the cue on this
}

// iOS needs a real AudioContext resumed inside a user gesture before it will ever play sound.
// The mic's own recording AudioContext (table.js openMic/stopAudio) is no substitute: it does
// not exist at all while this phone isn't recording, and is close()d the moment recording
// stops -- so the chime gets its OWN context, created and resumed on the first tap only, every
// later call reusing it. `makeCtx` is injected (table.js passes
// `() => new AudioContext()`) so this file never touches the global constructor, keeping
// `unlock`/`get` testable with a plain mock in node.
export function createChimeUnlock(makeCtx) {
  let ctx = null;
  function unlock() {
    if (!ctx) {
      ctx = makeCtx();
      if (ctx && ctx.resume) ctx.resume().catch(() => {});
    }
    return ctx;
  }
  return { unlock, get: () => ctx };
}

// Edge-triggered: fires only on the transition into "it's mine", or (softer) into "I'm next" --
// called again with the SAME state (a hub resending the same view_state/speak_queue on
// reconnect/hello, or just another render of an unchanged event) reports no edge and stays
// silent. `getCtx`/`nav`/`enabled` are injected, same house style as
// speak-queue.js's `send`/`getPerson`.
//
// `freq` is this phone's table pitch (chimeFreqForTable); the soft "next" cue uses the
// same pitch at half the gain (SOFT_GAIN), timbre/envelope unchanged.
// The vibration runs FIRST (a throwing chime -- e.g. a
// closed/odd AudioContext -- must never swallow it), and `onFire({soft, vib})` reports
// navigator.vibrate's own answer for the client log (kind "cue").
export function createYourTurnCue({ getCtx, nav, enabled, freq = CHIME_FREQ_HZ, onFire } = {}) {
  let wasMine = false, wasNext = false;
  function fire(soft) {
    if (enabled && !enabled()) return;
    const vib = vibrate(nav, soft ? VIBRATE_NEXT_MS : VIBRATE_MINE_MS);
    let chime = true;
    try { playChime(getCtx ? getCtx() : null, { gain: soft ? SOFT_GAIN : CHIME_GAIN, freq }); }
    catch (e) { chime = false; }
    if (onFire) { try { onFire({ soft: !!soft, vib, chime }); } catch (e) { /* log only */ } }
  }
  // Also RETURNS the edge it already computed -- becameMine/leftMine, exactly
  // the transitions fire(false) above reacts to -- so a caller driving the visible pulse (the
  // createYourTurnPulse below) reads it off this one check instead of building a
  // second "is this new" guard next to it.

  // `silent` (default false, every existing caller unaffected) skips ONLY
  // the becameMine fire() -- the edge tracking (wasMine/wasNext) and the returned edge itself
  // are identical either way, so a caller that suppressed one specific transition's signal
  // still gets correct detection on every later one. The one caller that needs this: tapping
  // Speak on an EMPTY speak queue makes you the speaker immediately, by your own action -- "no
  // signal needed beyond the mic icon" (by design), unlike becoming speaker via an
  // auto-promotion you did not just tap for yourself, which still gets the normal chime/
  // vibration/overlay in full.
  function update(isMine, isNext = false, { silent = false } = {}) {
    const mine = !!isMine, next = !mine && !!isNext;
    const becameMine = mine && !wasMine;
    const leftMine = !mine && wasMine;
    if (becameMine) { if (!silent) fire(false); }
    else if (!mine && next && !wasNext) fire(true);
    wasMine = mine;
    wasNext = next;
    return { becameMine, leftMine };
  }
  // A cue change (or any other step/phase change)
  // clears both edges back to "not mine, not next" -- without this, a turn still open when
  // the cue changed (wasMine left true) would suppress the very next phase's own first
  // becameMine edge (every turn-holding step shares this one instance), and the stale edge could
  // never legitimately re-fire on its own.
  function reset() { wasMine = false; wasNext = false; }
  return { fire, update, reset };
}

// Standard speaking behaviour, all phases:
// on becoming "mine", a full-screen "Your turn" overlay shows together with the sound/
// vibration and disappears by itself after ~1 s (it is NOT a button, nothing to tap), then the
// own action button pulses until tapped. No DOM: `onOverlayChange(visible)`/
// `onButtonPulseChange(active)`/`onRepeatSignal()` are the caller's render hooks (table.js owns
// the actual overlay element, button class and the chime/vibration call) -- same injection
// style as `getCtx`/`nav`/`enabled` above, so fake timers drive the sequence in tests without
// touching globals (`setTimeoutFn`/`clearTimeoutFn` default to the real ones for production
// use).
//
// An earlier 10 s reminder was dropped outright;
// the rule now is: wherever Speak is still required -- a button pulsing,
// waiting for a tap -- the overlay/chime/vibration repeat every REPEAT_MS, indefinitely, until
// `tap()`/`stop()`. Only the auto-mic edge (`alreadyActing` below, "Done calm" -- no button
// left to wait for at all, auto-start opens the next turn on its own) stays the single
// one-shot signal with no repeat.
//
// Deliberately has no "is this new" edge-detection of its own -- the caller only ever calls
// `start()` at an edge it has already identified (the same one that fires the sound/vibration),
// so a second guard here would just duplicate that one.
export function createYourTurnPulse({ onOverlayChange, onButtonPulseChange, onRepeatSignal,
                                       onNoticeChange, onRepeat,
                                       setTimeoutFn = setTimeout, clearTimeoutFn = clearTimeout } = {}) {
  let active = false;
  let repeatMode = false;   // which of the two presentations start()'s own call opted into
  let onceMode = false;     // the answerer's own signal -- never a repeat, ever
  let overlayTimer = null;
  let repeatTimer = null;

  function setOverlay(visible) { if (onOverlayChange) onOverlayChange(visible); }
  function setButtonPulse(pulsing) { if (onButtonPulseChange) onButtonPulseChange(pulsing); }
  function setNotice(visible) { if (onNoticeChange) onNoticeChange(visible); }

  function showOverlay() {
    setOverlay(true);
    clearTimeoutFn(overlayTimer);
    overlayTimer = setTimeoutFn(() => { overlayTimer = null; setOverlay(false); }, OVERLAY_MS);
  }

  function clearRepeat() {
    if (repeatTimer !== null) { clearTimeoutFn(repeatTimer); repeatTimer = null; }
  }

  // Re-fires the overlay together with the chime/vibration (`onRepeatSignal`) every REPEAT_MS,
  // re-arming itself each time -- only ever started from the default-mode "Speak required"
  // branch of start() below, and cleared by tap()/stop() the same way overlayTimer is.
  function armRepeat() {
    repeatTimer = setTimeoutFn(() => {
      repeatTimer = null;
      if (onRepeatSignal) onRepeatSignal();
      showOverlay();
      armRepeat();
    }, REPEAT_MS);
  }

  // the notice-mode repeat -- `onRepeat` (chime/vibration only, no overlay, no
  // button pulse) every NOTICE_REPEAT_MS; the notice itself was already shown once by start()
  // below and stays up with no auto-hide of its own until tap()/stop().
  function armNoticeRepeat() {
    repeatTimer = setTimeoutFn(() => {
      repeatTimer = null;
      if (onRepeat) onRepeat();
      armNoticeRepeat();
    }, NOTICE_REPEAT_MS);
  }

  // `alreadyActing` ("Done calm"): the edge where the mic already opened the same tick
  // (isSpeaking already true) -- there is nothing left to tap, so neither mode shows or
  // schedules anything for this edge (the default mode's overlay still fires once elsewhere in
  // this file's callers via `fire()`, never through this function).

  // `repeat` (default false -- the Start call sites pass no second argument
  // at all, unaffected): the Speak tap only, swaps the default mode's full-screen
  // overlay + button pulse + 5 s repeat for the static notice + 10 s repeat above.

  // `once`: the interview answerer's own cue -- the mic hands
  // itself over automatically, so there is no button to pulse and no "still waiting for a tap"
  // state to repeat for, ever; `alreadyActing` here means "no signal at all" rather than the
  // default mode's "overlay once, no pulse" (at most a single tone, never a repeat).
  function start(alreadyActing = false, { repeat = false, once = false } = {}) {
    active = true;
    repeatMode = repeat;
    onceMode = once;
    clearRepeat();
    if (once) {
      if (!alreadyActing) showOverlay();
    } else if (repeat) {
      if (!alreadyActing) { setNotice(true); armNoticeRepeat(); }
    } else {
      showOverlay();
      if (!alreadyActing) { setButtonPulse(true); armRepeat(); }
    }
  }

  // The own action button's existing tap (Start/Speak) -- ends whichever mode's signal is
  // running at the exact moment that tap already does its real action (tapping it ends
  // the pulse). The overlay (default mode only) is not a button and keeps its own independent
  // auto-hide timer. `once` mode never pulsed a button in the first place, so there is nothing
  // to turn back off here -- the overlay still auto-hides on its own.
  function tap() {
    if (!active) return;
    active = false;
    clearRepeat();
    if (repeatMode) setNotice(false);
    else if (!onceMode) setButtonPulse(false);
  }

  // Leaving "mine" without a tap (the turn moved on by itself) -- the same cleanup as tap(),
  // plus the overlay (default mode and `once` mode): a "Your turn" banner has no reason to keep
  // counting down a turn that is already over.
  function stop() {
    if (!active) return;
    active = false;
    clearTimeoutFn(overlayTimer);
    overlayTimer = null;
    clearRepeat();
    if (repeatMode) setNotice(false);
    else if (onceMode) setOverlay(false);
    else { setButtonPulse(false); setOverlay(false); }
  }

  return { start, tap, stop };
}
