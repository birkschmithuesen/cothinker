// CoThinker — phone page: one of five phones per table. Each phone joins with a view
// (mic, questions, timer, now, all); only the mic view captures audio: mic -> worklet
// (16 kHz PCM + VAD) -> hub socket (C1); hub events (C2) -> the view's panel.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Stage 0 is local: the page pulses on its own VAD and acks the painted change with
// `shown`, so the latency trace gets the browser-side time. No text goes into an ack.
import { STRINGS } from "./strings.js";
import { PERSONS, initialState, applyEvent, onVad, onTapName,
         interviewNextLabel, releaseButtonsVisible, releaseStatusVisible, speakerLabel,
         micLines, micButton, micStatusMode, doneTapFields, questionsLines, givenName, jobPart,
         talkShareRows, talkShareUnassignedWords, ownTalkShare, checklistRows,
         hintBanner, hintRingFrac, nowShowCurrent, nowLabel, answeredOthers, answeredOthersAccumulated,
         currentRoleLabel, nowDoing, makingVisible, recognitionHintActive, orderedForHint,
         askerCards, pickedText, askerHasPicked, answererPickedText, OWN_QUESTION_ID,
         boardRows, boardMicGate, controlState, statusLine, frameHead,
         acceptPendingPrologue,
         goBackToPreviousPrologue, listenTranscriptVisible, scrollCueVisible, posterReleaseKey, talkShareForSeat,
         feedbackMode, debounceSpeakTap, feedbackTalkShareRows,
         discussionEvalView, discussionEvalVisible, discussionCatalogueRows, discussionCatalogueVisible,
         loginBoardAtStartLock } from "./table-state.js";
import { revealPrologueOnce } from "./prologue-words.js";
import { advanceMakeScene, buildWritingBody, writingLap, WRITE_MS } from "./prologue-make.js";
import { VIEWS, panelFor, panelsFor, pickView, stepOf } from "./views.js";
import { TIMER_S, timerText, timerDisplay, ringDisplay } from "./timer.js";
import { answerTexts } from "./setting.js";
import { pcmDbfs, ringScale, micLevelFraction } from "./mic-level.js";
import { renderRing } from "./ring.js";
import { renderStatus as renderStatusRow } from "./status-row.js";
import { createSpeakQueueUI, isSpeaking } from "./speak-queue.js";   // speak queue
import { createYourTurnCue, createChimeUnlock, createYourTurnPulse, chimeFreqForTable } from "./your-turn.js";   // your-turn cue
import { MOTION_MS } from "./motion-values.js";   // the pulse's own ~1 s token
import { fitPhoneScale } from "./phone-fit.js";   // every phase fits one screen
import { textSwap } from "./motion-patterns.js";   // the lead-text switch
import { renderItemDiff } from "./item-diff.js";   // answers + interview notes
import { fitHintFontPx } from "./wall-hint-fit.js";   // room-mode word fit
import { ROLE_COLORS } from "./login-line.js";
import { GOODBYE_QR_ITEMS } from "./wall-config.js";   // phone links = the wall QR URLs (one source)
// the moving-grid room-transition ride, the
// phone's own counterpart to wall.js's #room-grid-transition -- same shared
// room-grid.js module, same mergeRoomLook() the wall already uses for this.
// table.js already reaches into wall-side pure modules (wall-hint-fit.js just
// above), so this is the same posture, not a new precedent. NOT motion-tokens.js's
// own prefersReducedMotion() -- that module's `MOTION` export calls
// getComputedStyle() at import time (its own header comment: "not the node
// harness"), and table.js IS imported directly by several node harnesses
// with no DOM at all -- importing it here would crash every one of them on load. table.js's
// own three existing `matchMedia` call sites below are the established
// pattern instead (read inline, never imported).
import { resolveGridTransitionParams, runGridTransition } from "./room-grid.js";
import { mergeRoomLook } from "./room-look-apply.js";

// frame_choice/write_scene/release/withdraw, like write_ourselves/edit, stay in hub.BUTTONS
// (wire) but are shown in no view any more:
// the hub still accepts them, only tests send them now (window.__sendControl).
const RETRY_S = [0.25, 0.5, 1, 2, 3];      // reconnect delays, capped at 3 s (3 s rule)
const BACKLOG_MAX = 250;                   // 250 x 40 ms = 10 s of PCM kept while offline
const SWIPE_PX = 60;
const HUB_PULSE_HOLD_MS = 1500;            // a hub pulse while the phone hears nothing
const ROLE_DETECTED_MS = 2000;             // "{role} detected" stays on screen this long
const ROLE_PROMPT_KEY = { sayYourRole: "say", roleDetected: "detected", roleNotRecognised: "notRecognised" };
// ("Vorstellen"): the profile's six fields, fixed
// order ("bullet points per role -- profile") -- each key doubles as
// its own STRINGS.vorstellen[key] label and the role's own profile[key] value.
const NEXT_LOCK_MS = 1000;                 // a bounce after the new round is on screen is no second Next
const RELEASE_LOCK_MS = 1000;              // No bounce across a released <-> withdrawn flip
const NEXT_CAUSE = /^next-\d+$/;
const VAD_PARAMS = { vad_on: "onDb", vad_off: "offDb", vad_attack: "attack", vad_hang: "hangMs",
  vad_floor_min: "floorMinDb" };
const CAL_PARAMS = { cal_speech_over_floor_db: "speechOverFloorDb", cal_speech_s: "speechS",
  cal_target_dbfs: "targetDbfs", cal_gain_min_db: "minGainDb", cal_gain_max_db: "maxGainDb" };

const now = () => performance.timeOrigin + performance.now();
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const TOKEN = params.get("t") || "";
const TABLE = (location.pathname.match(/\/table\/(\d{2})\//) || [])[1] || "00";
const VIEW_KEY = `cothinker-workshop-view-${TABLE}`;
const DEVICE_KEY = "cothinker-workshop-device";
const TIMER_MS = (() => {
  const v = Number(params.get("timer_s"));
  return (params.has("timer_s") && v > 0 ? v : TIMER_S) * 1000;
})();
// ~20s, overridable for tests like TIMER_MS above.
const HINT_AFTER_MS = (() => {
  const v = Number(params.get("hint_s"));
  return (params.has("hint_s") && v >= 0 ? v : 40) * 1000;   // 20 s came too early
})();
// The setting_hint banner is a one-line toast, not a
// persistent banner -- it clears itself after this long even if state.settingHint never
// changes again. Overridable for tests like TIMER_MS/HINT_AFTER_MS above.
const HINT_TOAST_MS = (() => {
  const v = Number(params.get("hint_toast_s"));
  return (params.has("hint_toast_s") && v >= 0 ? v : 6) * 1000;
})();
// The asker's own 10 s nudge, overridable like
// TIMER_MS/HINT_AFTER_MS/HINT_TOAST_MS above.
const ASK_HINT_AFTER_MS = (() => {
  const v = Number(params.get("ask_hint_s"));
  return (params.has("ask_hint_s") && v >= 0 ? v : 10) * 1000;
})();
// "disappears after ~7 s and after a tap" --
// info toast is never a persistent line, unlike the plain hint it replaces.
const ASK_HINT_VISIBLE_MS = 7000;
// A seat phone never names its own view -- the hub
// resolves seat -> panel and pushes it (table_views.py parse_hello/seat_panel).
const SEAT = (() => {
  const v = Number(params.get("seat"));
  return params.has("seat") && Number.isInteger(v) && v >= 1 ? v : null;
})();

const state = initialState();
const inputTimes = new Map();              // local input id -> page ms, for shown acks
const backlog = [];                        // PCM while the socket is down
const pendingText = [];                    // swipe / pick / button / intro / tap_name while down
const BUILT = new Set();                   // the panels this phone's view can reach
let ws = null, retry = 0, counter = 0, suppressClick = false;
let connText = STRINGS.conn.connecting, micText = "";
// This phone's job. null while an "auto" hello is still waiting for the hub's answer; the hub
// may also change it later (a promotion on another phone's disconnect).
// manualOverride pins it to an explicit wire view (the picker, long-press, or a stored/URL
// choice) instead of "auto" on every reconnect.
let VIEW = null;
let manualOverride = false;
let recorderBuilt = false;                 // buildRecorder() runs once, however VIEW got to "mic"
let audio = null;                          // {stream, ctx} while this phone records
let audioEverStarted = false;              // for the feedback round's track stop/restart
// start() is single-flight. `audio` is only set after several awaits, and the
// speak queue calls start() on every event naming this phone (2-3x within 50 ms) -- each
// call in that window opened its own stream + worklet and sent every PCM chunk twice.
let starting = null, startingGen = 0;      // the start() in flight, and the audioGen it began in
let audioGen = 0;                          // bumped by stopAudio(): a start in flight is stale
let micOpenGuard = null;                   // the in-flight gesture open's {reject, why, timer}
let micBlocked = false;                    // the last gesture open was refused -> "Mic blocked"
let micBusy = false;                       // timed out / NotReadableError / AbortError -> "Mic busy"
let micOpenErrName = "";                   // e.name of the last failed openMic()
// getUserMedia error names -> what the phone says. Refused by the browser vs.
// the device being busy/exhausted (e.g. ~40 mic tracks in one browser).
const MIC_ERR_BLOCKED = new Set(["NotAllowedError", "SecurityError"]);
const MIC_ERR_BUSY = new Set(["NotReadableError", "AbortError"]);
let roundId = null, roundStart = 0, interviewee = null, nextLockUntil = 0;
// The same instant-tap-feedback idiom as
// micPending, scoped to the debounce window nextLockUntil already times -- controlState("next", ...)
// reports "running" for it, nextLockUntil/dataset.locked still do the actual debounce.
let nextPending = false;
let releaseLockUntil = 0, prevReleaseState = null;
let pickerBuilt = false, longPressTimer = null;
const LONG_PRESS_MS = 600;                 // manual override: a long-press on the status line
let rolePromptTimer = null;
// the travelling phone's turn state.
let prevTurnState = null, answerStart = null;    // the answer countdown starts on `answering`
// The ~20s recognition-hint clock starts the moment
// listening/not_recognised is first entered, same shape as answerStart above.
let listeningSince = null;
// The asker's own 10 s nudge clock, same shape as listeningSince above --
// starts fresh the moment THIS round's own "ask" screen first shows (askHintRoundId tracks
// the round's own question_id, so a later round, or a reload mid-round, each get their own
// clock rather than inheriting a stale elapsed time).
let askHintRoundId = null, askHintSince = null, askHintDismissed = false;
let hintToastTimer = null;       // The setting_hint toast's own auto-hide
// same pattern as answerStart above -- the own ring counts down
// from the moment THIS phone is first seen speaking, a purely local timestamp, never the
// hub's `started_at` (reconnect-accuracy is accepted as a known gap here too, same as for answerStart above).
let wasVorstellenSpeaking = false, vorstellenOwnStart = null;
let vorstellenPending = false, vorstellenPendingTimer = null;
// The self-introduction round's own round-robin edge into
// "it's this seat's turn to tap Speak" (isCurrent, below), tracked locally the same way
// wasMic/prevStartLocked above track their own edges -- vorstellen has no speak_queue event
// for yourTurnCue.update() to read, so the edge has to be kept here instead.
let wasVorstellenMine = false;
// Immediate feedback ("people expect something to
// happen right after the tap"): the mic Start/Fertig button's own "running" flag, set the
// instant pressEnrollDone sends and cleared the moment the matching turn event lands --
// reacts the same tick, never after a round trip to the hub. The safety timer covers the
// hub never answering at all (a dropped socket message), so the button is never stuck.
let micPending = false;
let micPendingTimer = null;
const MIC_PENDING_TIMEOUT_MS = 3000;   // design update: "at most 3 s"
// #start (the mic-permission grant, buildRecorder() below) has no hub
// round trip of its own -- openMic() is local-only (getUserMedia/AudioWorklet) -- so its own
// busy flag/timer answers to that local promise settling instead of a wire event, same 3 s cap.
let startPending = false;
let startPendingTimer = null;
// the browser's own getUserMedia answer for THIS seat's greeting
// section -- shown at once, never waiting on the hub's `seats` echo.
// The per-seat board row that used to read that echo for every OTHER seat is
// gone). null while still pending.
let ownMicResult = null;
let loginMicPending = false;
const RECOGNITION_HINT_ENTRY = new Set(["listening", "not_recognised"]);
let micLevelScale = 1;                     // last PCM level, fed into the status row's mic icon
// client_log rate limiting (sendClientLog below),
// reconnect gap/reason (connect()) and "only log a panel change once" (showPanel()).
let clientLogSent = [];
let hubConnectedOnce = false, lastDisconnectAt = null, lastDisconnectReason = null;
let lastLoggedPanel = null;

function load(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
function store(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* private mode */ } }
// "remember the version, per phone" --
// sessionStorage, not localStorage, so a stale "already seen vN" never survives into a
// different day's run on a shared phone (unlike TABLE/TOKEN above, this is per-run state).
function sessionLoad(key) { try { return sessionStorage.getItem(key); } catch (e) { return null; } }
function sessionStore(key, value) { try { sessionStorage.setItem(key, value); } catch (e) { /* private mode */ } }
// (card d4fa9861's PROLOGUE_SEEN_KEY had no run id): a desk reset builds a
// fresh SceneHook (the server) whose snapshot version counter restarts at 1 -- with
// no run id in the key, the next group's own v1 read back the PREVIOUS group's "already
// seen v1" from the same browser tab's sessionStorage and never animated. `run` is the
// prologue's own started_at (the server SceneHook._start(), threaded through
// scene_state's payload): stable across a reconnect within the same run, different after
// a real reset.
const prologueSeenKey = (run) => `cothinker-workshop-prologue-seen-${TABLE}${run != null ? `-${run}` : ""}`;

// One id per browser: the same phone takes its mic slot back after a reload.
function deviceId() {
  let d = load(DEVICE_KEY);
  if (!d || !/^[0-9a-f]{16}$/.test(d)) {
    const b = new Uint8Array(8);
    crypto.getRandomValues(b);
    d = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
    store(DEVICE_KEY, d);
  }
  return d;
}
const DEVICE = deviceId();
// the recording guard follows the view (mic) OR the speak queue -- whichever
// seat the latest `speak_queue` event names as speaking, if it is this phone's own seat
// (state.pulse, the same identity speak-queue.js's own isSpeaking()/"You are speaking" use).
let speakQueueEvent = null;
// a seat phone's own person comes from the hub (view_state.person);
// state.pulse (VAD/tap) only ever named the interviewee, so no seat ever saw Speak.
let seatPerson = null;
// View_state.person is only
// ever derived from a role BINDING (the hub _person_for_seat reads self._names), which does
// not exist yet before the interview's first turn -- so during role_finding the hub
// always sends person: null, and seatPerson never gets set at all. The seat->placeholder
// mapping is fixed by convention (P{seat}: no voiceprint) and the phone
// already knows its own seat from the URL, so this falls back to that instead of staying
// unknown; an actual server-sent seatPerson (once a role IS bound) always wins.
const ownPerson = () => seatPerson || (SEAT !== null ? `P${SEAT}` : null) || state.pulse;
// which seat_taken wording to show -- set on every such view_state
// (onHubEvent), read by the "seat-taken" builder/renderSeatTaken below. "busy" (a
// different device really holds the seat) until told otherwise; additive field, so an
// older hub with no `reason` at all still shows the generic wording, never "undefined".
let seatTakenReason = "busy";
// The self-introduction round's own fixed-order Speak grants recording the same way the
// discussion's speak queue already does above -- one more OR-branch, not a parallel gate.
const canRecord = () => VIEW === "mic" || isSpeaking(speakQueueEvent, ownPerson()) || (!!state.vorstellen && state.vorstellen.speaking === ownPerson());
// Room-wide feedback screen:
// whether a `scope: "room"` speak_queue event has been seen since the last step change --
// table-state.js's feedbackMode() only classifies this, it never tracks it (see its comment).
let sawRoomScope = false;
const currentFeedbackMode = () => feedbackMode(state.step, state.stepFeedbackMode, sawRoomScope);

// one your-turn cue (short chime + vibration) reused by every phase --
// interview (mic seat granted, or the asker picks a question, below), discussion+feedback
// (the speak queue, in onHubEvent's speak_queue branch). `cue` is a client setting, same
// override-via-URL-param pattern as TIMER_MS/HINT_AFTER_MS above: default ON.
function cueEnabled() {
  const v = params.get("cue");
  return v !== "0" && v !== "off";
}
// iOS needs a real AudioContext resumed inside an actual user gesture -- never the mic's own
// recording context (openMic/stopAudio below), which does not exist at all while this phone
// isn't recording. One context, unlocked on the first tap anywhere on the page (seat login,
// Start, Speak -- whichever comes first); every later call just reuses it.
const chimeUnlock = createChimeUnlock(() => new AudioContext());
document.addEventListener("pointerdown", chimeUnlock.unlock, { once: true });
// Chime yes, vibration no: every fire logs navigator.vibrate's own answer
// plus what Chrome gates it on -- sticky user activation (`act`), page visibility (`vis`) --
// and whether the mic track is open (`mic`; it now stays open all session), so the
// cause is readable from client_log.jsonl instead of guessed.
const yourTurnCue = createYourTurnCue({ getCtx: chimeUnlock.get, nav: navigator, enabled: cueEnabled,
  freq: chimeFreqForTable(TABLE),
  onFire: ({ soft, vib, chime }) => {
    const ua = navigator.userActivation;
    const row = { soft, vib, chime,
      act: ua ? (ua.hasBeenActive ? 1 : 0) : "na",
      vis: document.visibilityState === "visible" ? 1 : 0,
      ctx: chimeUnlock.get() ? chimeUnlock.get().state || "" : "none",
      mic: audio ? 1 : 0 };
    // after the caller's own same-tick log (e.g. kind "pulse"): the 2/s limiter must never
    // drop that one in favour of this diagnostic row
    setTimeout(() => sendClientLog("cue", row), 0);
  } });
let prevStartLocked = false;  // last start_lock seen, for the release edge
let pickedCueKey = null;     // the picked question_id already cued this round (reconnect-safe)

// The legacy full-screen "Your turn" overlay
// is gone -- every pulse start uses the hint mode below (notice above Speak + pulsing button).

// The self-introduction round's own repeating "tap
// Speak" signal is a small, STATIC notice instead -- never the full-screen overlay above a
// second time, never a fixed-position floating element either, inserted as a real DOM sibling
// directly before whichever button yourTurnActionButton() resolves, so normal block flow puts
// it "above" without tracking the button's own moving bounding box. Icon + text, in its own
// message-bar shape (#mic-status-row's existing flex+icon row, reused here rather than a
// second one). The literal "Your turn" text matches the overlay's own established exception
// -- not threaded through strings.js.
const yourTurnNotice = document.createElement("p");
yourTurnNotice.className = "your-turn-notice";
yourTurnNotice.setAttribute("role", "status");
const yourTurnNoticeIcon = yourTurnNotice.appendChild(document.createElement("span"));
yourTurnNoticeIcon.className = "your-turn-notice-icon";
yourTurnNoticeIcon.setAttribute("aria-hidden", "true");
yourTurnNotice.appendChild(document.createElement("span")).textContent = STRINGS.yourTurn.pressSpeak;
yourTurnNotice.hidden = true;

// Whichever action button is actually on screen right now -- the interview's own #start (mic
// view), the self-introduction round's own #vorstellen-speak (the notice needs this one positioned too,
// not only read for the button-pulse case below), or the speak queue's own action button
// (discussion/feedback, speak-queue.js's actionButton) -- never a second button built for
// the notice.
function yourTurnActionButton() {
  if (VIEW === "mic" && BUILT.has("interview-mic")) {
    const b = micButton(state.turn, { seatMode: SEAT !== null });
    return b.mode === "speak" ? $("enroll-done") : $("start");   // Speak pulses
  }
  if (BUILT.has("vorstellen") && !$("vorstellen-speak").hidden) return $("vorstellen-speak");
  return (speakQueue && speakQueue.actionButton) || null;
}

// the notice's own visibility -- re-anchored to whichever button is on screen
// every time it is shown, since the asker/vorstellen Speak button can be swapped out between
// repeats (a new panel built, a different button instance).
function setYourTurnNotice(visible) {
  if (visible) {
    const btn = yourTurnActionButton();
    if (btn && btn.parentNode) btn.parentNode.insertBefore(yourTurnNotice, btn);
  }
  yourTurnNotice.hidden = !visible;
  if (visible) document.body.dataset.mustSpeak = "1"; else delete document.body.dataset.mustSpeak;
  if (visible) pulseOnce(yourTurnActionButton());   // the first chime's own pulse
  renderFrameHead();
}

// Web Animations API, not a CSS class' @keyframes rule: app.css is out of this file's
// scope. "ds-turn" (own naming convention, the design reference `.ring.pulse`)
// still marks the state on the element itself, for the skin/CSS card that follows this one.
// The band's own mic icon
// (#frame-who-mic) pulses on the exact same signal, via the exact same animation -- never a
// second animation primitive -- so the WAAPI call itself moved into this shared helper,
// keyed per element (a WeakMap, not the old single module-level anim var) since two
// elements can now run it at once.
const pulseAnims = new WeakMap();
function applyPulseAnim(el, pulsing) {
  if (!el) return;
  const prev = pulseAnims.get(el);
  if (prev) { prev.cancel(); pulseAnims.delete(el); }
  el.classList.toggle("ds-turn", pulsing);
  if (pulsing && el.animate) {
    pulseAnims.set(el, el.animate(
      [{ transform: "scale(1)" }, { transform: "scale(1.08)" }, { transform: "scale(1)" }],
      { duration: MOTION_MS.pulse, easing: "ease-in-out", iterations: 1 }));
  }
}
// The Speak button pulses exactly ONCE per chime/vibration, fired from
// the same callback as the signal itself -- in between it rests (no endless loop any more).
function pulseOnce(el) { applyPulseAnim(el, true); }
let yourTurnPulsing = false;
function setYourTurnButtonPulse(pulsing) {
  yourTurnPulsing = pulsing;
  applyPulseAnim(yourTurnActionButton(), pulsing);
}

// the repeat (every 5 s while Speak is required) re-fires the overlay above
// AND the chime/vibration together -- `onRepeatSignal` calls back into the same `fire()` every
// other edge in this file already uses, rather than duplicating the chime/vibrate call here.
const yourTurnPulse = createYourTurnPulse({
  onButtonPulseChange: setYourTurnButtonPulse,
  onRepeatSignal: () => { yourTurnCue.fire(false); pulseOnce(yourTurnActionButton()); },
  // the notice-mode presentation (used only by the notice-mode phases, opted in via start's own
  // `{ repeat: true }`) -- same chime/vibrate `fire()` the default mode's onRepeatSignal
  // above already uses, not a second implementation.
  onNoticeChange: setYourTurnNotice,
  onRepeat: () => { yourTurnCue.fire(false); pulseOnce(yourTurnActionButton()); },
});

// three pulse-start call sites (the view=mic edge below,
// cueAskedPerson(), renderVorstellen()) fired the your-turn pulse off their OWN event
// arriving, with no check against the CURRENT cue -- a late/stale event (state.vorstellen
// and state.questions are never cleared server-side on leaving their own step, the hub's own
// posture) could re-ignite a pulse for a turn that had already moved on. `stepOf(state)`
// (views.js, already used by showPanel()) is reliable even though the wire's raw
// `state.step` stays null for the whole interview span (time travel .. envision):
// it is the same derivation the panel router itself trusts. A room-wide transition overlay
// (state.roomMode.mode "transition") blocks every source regardless of step, since
// the hub never changes `step` for those -- only room_mode flips.
function cueAllowsPulse(step) {
  if (state.roomMode && state.roomMode.mode === "transition") return false;
  return stepOf(state) === step;
}

const nextId = (kind) => `${kind}-${++counter}`;
const isOpen = () => ws !== null && ws.readyState === WebSocket.OPEN;
const label = (p) => (state.people[p] && state.people[p].name)
  || (PERSONS.includes(p) ? STRINGS.roleFallback.replace("{n}", p.slice(1)) : "?");

// --- socket (C1 out, C2 in) ---
function sendNow(obj) { if (isOpen()) ws.send(JSON.stringify(obj)); }
// Connection guard (a hub loop stall left these buffered for up to 2-20s,
// then replayed as a burst once the loop caught up -- the flickering Done button): a
// speak_*/turn_start/turn_done tap must never survive a down socket. Every other control
// message still buffers and flushes on reconnect (unchanged) -- only these five are time-
// critical enough that a stale replay is worse than silently dropping the tap; the button
// itself already shows "Connecting ..." (table-state.js controlState's `connected` gate) so
// the drop is not silent to the person holding the phone.
const NEVER_BUFFERED_RE = /^(speak_|turn_)/;
function sendControl(obj) {
  if (isOpen()) { ws.send(JSON.stringify(obj)); return; }
  if (NEVER_BUFFERED_RE.test(obj.type)) return;
  pendingText.push(obj);
}
// test seam: sends a raw control message with no rendered button behind it any more
// (setup rows and action buttons -- the hub still accepts them).
window.__sendControl = sendControl;
// test seam: a role's current name, for tests that used to read #name-{p}
// on the "all" view's now-retired roster panel. Phone 5 shows the same
// screen as phone 3 now, which has no per-person name list
// of its own -- this reads the same table-state.js people map every panel renders from,
// without depending on which one happens to be visible.
window.__personName = (p) => (state.people[p] && state.people[p].name) || null;
// Client log: Start/Done/Speak/Take-over/question taps, panel
// changes, reconnects and mic start/stop are invisible once the meeting moves on -- this is
// the phone's only line into client_log.jsonl (the server), so a field-style
// reload/turn bug can be rebuilt afterwards (the design reference). Rate-limited
// client-side too (~2/s, oldest dropped first): a mashed disabled button must not flood the
// wire -- the hub's own limiter (the server) is the load-bearing one, this only
// keeps a stuck phone quiet.
const CLIENT_LOG_MAX_PER_S = 2;
// one outcome line per tap/press -- never swallowed by the limiter (an immediate
// getUserMedia error lands in the same ms as gesture_reopen + start, the 2/s budget is spent).
const CLIENT_LOG_ALWAYS = new Set(["gesture_reopen_fail", "login_mic_fail"]);
function sendClientLog(kind, fields) {
  const t = now();
  clientLogSent = clientLogSent.filter((x) => t - x < 1000);
  if (clientLogSent.length >= CLIENT_LOG_MAX_PER_S && !(fields && CLIENT_LOG_ALWAYS.has(fields.action))) return;
  clientLogSent.push(t);
  sendControl({ type: "client_log", kind, seat: SEAT, t, ...fields });
}
function sendPcm(buf) {
  if (isOpen()) { ws.send(buf); return; }
  backlog.push(buf);
  if (backlog.length > BACKLOG_MAX) backlog.shift();
}

// A refused (or demoted) mic page stays refused until it is reloaded:
// reconnects must not claim the slot again, so they join as a display and ignore view_state.
let micRefusedLatch = false;
let spokeOnce = false;                           // a speaking:true was produced on this page

// Auto-assigned jobs resend "auto" on every hello, so a reconnect re-enters the hub's
// assignment pool like a fresh join (a disconnect frees the job for others,
// and a reconnect looks like one to the hub). A manual override keeps naming its own view.
function helloMsg(view) {
  // a seat hello carries no view at all (table_views.py parse_hello
  // reads exactly that as "resolve my panel from my seat"), so this bypasses the
  // auto/manualOverride view entirely -- there is no job for this phone to declare.
  if (SEAT !== null) return { type: "hello", table: TABLE, client: "phone", clock: now(), seat: SEAT, device: DEVICE };
  return { type: "hello", table: TABLE, client: "phone", clock: now(), view, device: DEVICE };
}

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const sock = new WebSocket(`${proto}://${location.host}/table/${TABLE}/ws?t=${encodeURIComponent(TOKEN)}`);
  sock.binaryType = "arraybuffer";
  ws = sock;
  sock.onopen = () => {
    retry = 0;
    // the first-ever connect is not a reconnect -- only a connect after
    // at least one earlier open is, and its gap/reason come from the close that preceded it.
    if (hubConnectedOnce) {
      sendClientLog("reconnect", { reason: lastDisconnectReason || "unknown",
        gap_ms: lastDisconnectAt !== null ? Math.round(now() - lastDisconnectAt) : -1 });
    }
    hubConnectedOnce = true;
    sendNow(helloMsg(micRefusedLatch ? "all" : (manualOverride ? VIEW : "auto")));
    // a speaking:false sent while the socket was down is gone; tell the hub speech has ended
    if (spokeOnce && !state.speaking) sendNow({ type: "vad", speaking: false, t: now(), id: nextId("vad") });
    while (backlog.length) sock.send(backlog.shift());
    while (pendingText.length) sock.send(JSON.stringify(pendingText.shift()));
    connText = "";
    renderStatus();
    // the "Connecting ..." lock on Start/Fertig/Speak/Done/Take over
    // (table-state.js controlState's `connected` gate, speak-queue.js's `isConnected`) must
    // clear the instant the socket reopens, not on the next unrelated render.
    if (BUILT.has("interview-mic")) renderInterviewMic();
    speakQueue.refresh();
  };
  sock.onmessage = (m) => {
    if (typeof m.data !== "string") return;
    let ev;
    try { ev = JSON.parse(m.data); } catch (e) { return; }
    onHubEvent(ev);
  };
  sock.onclose = (closeEvent) => {
    if (ws === sock) ws = null;
    lastDisconnectAt = now();
    lastDisconnectReason = closeEvent && closeEvent.wasClean ? "clean" : "error";
    const s = RETRY_S[Math.min(retry, RETRY_S.length - 1)];
    retry += 1;
    connText = STRINGS.conn.closed.replace("{s}", String(s));
    renderStatus();
    // lock Start/Fertig/Speak/Done/Take over as "Connecting ..." the
    // instant the socket drops, not on the next unrelated render.
    if (BUILT.has("interview-mic")) renderInterviewMic();
    speakQueue.refresh();
    setTimeout(connect, s * 1000);
  };
}

// Ack after two animation frames: at least one frame with the change has been painted.
function ackShown(event, cause, tInput, seq) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const msg = { type: "shown", event, cause, t: now() };
    if (tInput != null) msg.t_input = tInput;
    if (Number.isInteger(seq)) msg.seq = seq;
    sendNow(msg);
  }));
}

// the room-wide feedback keyword list (hub `feedback_keywords`,
// newest first). Own small render, outside table-state.js: one list, no derived state.
let feedbackKeywords = [];
function renderFeedbackKeywords() {
  const ul = $("feedback-keywords");
  if (!ul) return;
  ul.hidden = state.step !== "feedback" || !feedbackKeywords.length;
  if (ul.hidden) return;
  ul.replaceChildren(...feedbackKeywords.map((term) => {
    const li = document.createElement("li");
    li.className = "feedback-keyword";
    li.textContent = term;
    li.style.cssText = "padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.12);font-size:1.05em";
    return li;
  }));
}

function onHubEvent(ev) {
  if (ev.type === "goodbye") { onGoodbye(!!ev.active); return; }
  if (ev.type === "feedback_keywords") {
    feedbackKeywords = Array.isArray(ev.items) ? ev.items.filter((x) => typeof x === "string") : [];
    renderFeedbackKeywords();
    return;
  }
  // Speak queue, own module, no table-state.js involvement.
  if (ev.type === "speak_queue") {
    speakQueue.onEvent(ev);
    speakQueueEvent = ev;
    setTimeout(() => { renderFrameHead(); updateScrollCue(); }, 0);
    renderStatusLine();   // "You are speaking" follows the same event, sort/setting
    // the server is the source of truth for who records -- a phone only ever
    // starts once the hub's own speak_queue event names its own seat the speaker (never
    // optimistically on the button press itself), or its PCM would be dropped as a
    // non-holder (the server MicSlot.accept_pcm). Losing the floor while VIEW is
    // "mic" is left alone: that phone's recorder runs independently of the speak queue.
    // the seat's own person (ownPerson, view_state.person) -- state.pulse
    // only ever named the interviewee, so "You are speaking" showed but the mic never opened.
    // For the discussion and feedback steps: the queue's own current-speaker identity, the
    // same isSpeaking() the queue UI reads -- no second identity check.
    // the former second argument (the quiet "you are next" soft
    // cue for whoever led the queue) is gone -- the cue only ever fires once Done really
    // promotes this seat, never a heads-up while still waiting.
    // the visible pulse starts/stops on the exact edge the chime/vibration
    // above already fires on -- becameMine/leftMine, read off update()'s own return value, not
    // a second "is this new" check. `alreadyActing` (isSpeaking already true, right here) means
    // the mic auto-opens the same tick below ("Done calm"): the overlay still announces
    // once, but the button never pulses and no reminder is ever scheduled for this edge.

    // Tapping Speak on an EMPTY queue makes you the speaker immediately,
    // by your own tap -- no chime/vibration (update()'s own `silent`) and no overlay for THIS
    // one edge. One-shot: consumed and cleared before the check.
    // the quiet "you are next" signal (isNext) is gone --
    // isSpeaking() is the only identity check, isNext is passed as false.
    const selfGrantedOnEmptyQueue = justSentSpeakRequest && isSpeaking(ev, ownPerson());
    justSentSpeakRequest = false;
    const yourTurnEdge = yourTurnCue.update(isSpeaking(ev, ownPerson()), false,
      { silent: selfGrantedOnEmptyQueue });
    if (yourTurnEdge.becameMine && !selfGrantedOnEmptyQueue) yourTurnPulse.start(isSpeaking(ev, ownPerson()), { repeat: true });
    if (yourTurnEdge.leftMine) yourTurnPulse.stop();
    if (isSpeaking(ev, ownPerson())) {
      // #start/#mic-refused are built lazily, on the view's first-ever speaking turn (not
      // unconditionally in adoptView(): a phone that never speaks must keep showing no
      // record control at all).
      if (!recorderBuilt) { buildRecorder(); recorderBuilt = true; }
      // only on the edge of becoming the speaker -- every later speak_queue event
      // (another seat's Speak/Done) used to re-run a failing resume on this phone. The
      // Speak tap itself already ran micGesture() in its own click handler.
      if (yourTurnEdge.becameMine || !audio) {
        if (!audio) start(); else resumeAudio("speak");   // resume, never reopen
      }
    } else if (VIEW !== "mic") pauseAudio();   // pause only, never stop -- must reopen it without a tap
    syncMicLevelIconVisibility();   // leaving the floor hides it at once
    // `speak_queue.scope === "room"` marks the room-wide feedback
    // round -- once seen, this step stays "live" even if a later echo of the same event
    // (e.g. the hub's own reply to a speak_request) omits the field again.
    if (ev.scope === "room") sawRoomScope = true;
    renderFeedbackLive();
    // The band word ("Discussion"/"● Microphone · you speak")
    // switches on this seat's own speak-queue state, same edge renderFeedbackLive() above
    // already re-renders on.
    renderFrameHeader(document.body.dataset.panel);
  }
  // Self-introduction round ("Vorstellen"):
  // the fixed seat-order sequencer, never speak_queue.js's tap-to-claim queue above, but the
  // SAME shared rule: the hub's own event is the only source of truth for who records, and
  // the your-turn cue fires the moment "Speak" appears on this phone, before it is tapped
  // (cue no. 15: "appears ... 'Speak' and their phone vibrates"), not once recording starts.
  if (ev.type === "vorstellen") {
    vorstellenPending = false;
    if (vorstellenPendingTimer !== null) { clearTimeout(vorstellenPendingTimer); vorstellenPendingTimer = null; }
    // same guard as renderVorstellen()'s own pulse below -- a `vorstellen` event
    // delayed past the step already leaving role_finding must not fire even this bare
    // chime/vibration (yourTurnPulse.start() is never reached here, but the becameMine
    // edge below still would chime on its own).
    yourTurnCue.update(ev.current === ownPerson() && cueAllowsPulse("role_finding"));
    if (ev.speaking === ownPerson()) {
      if (!recorderBuilt) { buildRecorder(); recorderBuilt = true; }
      // Field observation (live: no audio at all in the self-introduction round, 0 "mic" client logs): canRecord reads
      // state.vorstellen, which applyEvent() below only updates AFTER this block -- start()
      // ran against the previous event (speaking null) and openMic() returned at once.
      // Deferred to a microtask so it sees the applied state.
      queueMicrotask(() => { if (!audio) start(); else resumeAudio("vorstellen"); });
      // her own turn just ended -- pause only, never stop.
    } else if (VIEW !== "mic") pauseAudio();
  }
  if (ev.type === "view_state") {
    if (VIEW === "mic" && micRefusedLatch) return;   // dead end: every further view_state is ignored
    // The hub names the job: the first answer to an "auto" hello, or a later live
    // reassignment (another auto phone's disconnect freed a higher-priority job).
    if (SEAT !== null && typeof ev.person === "string" && ev.person !== seatPerson) {
      seatPerson = ev.person;
      setTimeout(() => speakQueue.refresh(), 0);
      renderOwnRoleLine();
    }
    // captured before adoptView() so the "seat-taken" builder's own
    // first-time renderSeatTaken() already sees the right reason; re-rendered below even
    // when the view does not change (e.g. a second refusal while already seat_taken).
    if (ev.view === "seat_taken") seatTakenReason = ev.reason === "reclaimed" ? "reclaimed" : "busy";
    if (ev.view !== VIEW) {
      const wasMic = VIEW === "mic";
      adoptView(ev.view);
      // Interview step: "mic seat changes to this phone" -- an actual change
      // into "mic", not every view_state (the guard above already skips an unchanged one, so
      // a hub replay on reconnect/hello never re-enters this block at all).
      // no your-turn cue while the desk's start lock holds --
      // --small-tables hands "mic" to the next seat already before Go, and every seat
      // churn re-entered this branch. The release edge below fires it exactly once instead.
      // no signal here at all once `audio` is already running -- that
      // is exactly the "mic opens automatically" turn hand-over
      // (maybeAutoStart()'s own guard), and cueAskedPerson() below already fires once the
      // question lands; this cue would just be a second, near-simultaneous tone for the same
      // turn. Still fires for a turn whose mic genuinely needs a fresh tap (audio null).
      // this edge must never survive a phase change on its own -- the intro round
      // (q-0) has no asker-picked question to gate on, so it shares this source with the interview step,
      // but the other cue steps and every transition cue never start a pulse from here.
      if (!wasMic && VIEW === "mic" && !state.startLocked && !audio
          && (cueAllowsPulse("interview") || cueAllowsPulse("intro"))) {
        yourTurnCue.fire(false); yourTurnPulse.start(false, { repeat: true });
        sendClientLog("pulse", { source: "adoptView", step: stepOf(state) });
      }
      if (SEAT !== null) setTimeout(maybeAutoStart, 0);
    }
    if (VIEW === "mic" && ev.mic === "refused") micRefusedLatch = true;
    if (ev.view === "seat_taken") renderSeatTaken();
    syncMicLevelIconVisibility();   // a view change away from "mic" hides it at once
  }
  // The start_lock release-edge cue lives in render()'s "startLocked" branch
  // (prevStartLocked) -- one edge, never a second cue from here.
  const before = state.pulse;
  const dirty = applyEvent(state, talkShareForSeat(ev, SEAT));
  if (!dirty.length) return;
  render(dirty);
  const cause = typeof ev.cause === "string" ? ev.cause : `seq-${ev.seq}`;
  if (ev.type === "pulse") {
    if (state.pulse !== before) ackShown("pulse", cause, null);
    if (!state.speaking) holdHubPulse(state.pulse);
  } else if (inputTimes.has(cause)) {
    ackShown(ev.type, cause, inputTimes.get(cause), ev.seq);
    inputTimes.delete(cause);
  } else if (ev.type === "questions" && NEXT_CAUSE.test(cause)) {
    ackShown("questions", cause, null, ev.seq);  // fan-out: another phone's Next reached this one
  }
}

let hubHoldTimer = null;
function holdHubPulse(p) {
  clearTimeout(hubHoldTimer);
  hubHoldTimer = setTimeout(() => {
    if (!state.speaking && state.pulse === p) { state.pulse = null; renderPulse(); }
  }, HUB_PULSE_HOLD_MS);
}

// --- audio (stage 0), mic view only ---
// Per-phone gain calibration: the worklet owns the GainCalibration
// instance; this phone only needs the gain for its own PCM-derived ring display
// (the gain is NOT applied to the PCM bytes sent on, so the ring must correct for it itself)
// and to report the result to the hub once.
let micGainDb = 0;

function onWorklet({ data }) {
  if (data.kind === "pcm") {
    // Field observation (274 min of PCM dropped at one table alone): a seat phone's track stays open
    // across its whole session (syncAudioGate() below only suspends the context) -- this is
    // the belt to that suspenders, so a chunk already in flight when the context suspends,
    // or any future caller of onWorklet, still never reaches the wire while not wanted.
    if (recordWanted()) sendPcm(data.buf);
    micPcmFrames += 1;
    if (micResumeFailed && micVerifyTimer === null && audio && audio.ctx.state === "running") {
      micResumeFailed = false;       // PCM is flowing again (e.g. a late resume): hint goes
      renderMicResume();
    }
    // the gain is never applied to the PCM bytes sent on, only
    // to the display-facing level here -- both the mic-level ring and the status
    // row's mic icon read this same gain-corrected value.
    const db = pcmDbfs(new Int16Array(data.buf)) + micGainDb;
    renderMicRing(db);
    renderMicLevel(db);
    renderMicLevelIcon(db);
    return;
  }
  if (data.kind === "cal") {
    micGainDb = data.gainDb;
    sendControl({ type: "gain_cal", gain_db: data.gainDb, p90_db: data.p90, floor_db: data.floor,
                 t: now(), id: nextId("cal") });
    return;
  }
  if (data.kind !== "vad") return;
  const t = now(), id = nextId("vad");
  const msg = { type: "vad", speaking: data.speaking, t, id };
  if (data.speaking) spokeOnce = true;
  if (data.speaking) msg.t_onset = t - data.onsetAgeMs;
  render(onVad(state, data.speaking));           // DOM first, the socket second
  if (data.speaking && state.pulse) ackShown("pulse", id, msg.t_onset);
  sendNow(msg);
}

// Calibration is armed once, on this device's first own recording.
// Not gated on stepOf(state) === "intro" any more: a seat's
// phone can be replaced mid-session (battery dead), and the replacement device's first
// own recording then starts well past the intro round. calArmed is page-local (a fresh
// page load is a fresh, unarmed GainCalibration with gain 0 -- never the old device's
// gain), so arming unconditionally here still arms exactly once per device, just no
// longer only during intro.
let calArmed = false;
function maybeArmCalibration() {
  if (calArmed || !audio || !audio.node) return;
  calArmed = true;
  audio.node.port.postMessage({ type: "arm_cal" });
}

function vadOptions() {
  const o = {};
  for (const [key, opt] of Object.entries(VAD_PARAMS)) {
    const v = Number(params.get(key));
    if (params.has(key) && Number.isFinite(v)) o[opt] = v;
  }
  return o;
}

function calOptions() {
  const o = {};
  for (const [key, opt] of Object.entries(CAL_PARAMS)) {
    const v = Number(params.get(key));
    if (params.has(key) && Number.isFinite(v)) o[opt] = v;
  }
  return o;
}

// The ring grows with the voice level (pure CSS transform, no hint logic --
// an earlier change removed the last "move closer" hint; this is a level display only).
function renderMicRing(db) {
  if (!canRecord()) return;
  const ring = $("mic-level-ring");
  if (ring) ring.style.transform = `scale(${ringScale(db).toFixed(2)})`;
}

// Mic-level icon: the icon inside #own-role-line, every
// speaking phase; plus its own second copy, #frame-who-mic
// inside #frame-band/#frame-who (micLevelIconEls() above). `canRecord()` already covers both
// (VIEW === "mic" for the interview, isSpeaking() for the discussion/feedback speak queue),
// the same gate renderMicRing() above already uses -- never a second "is my mic on" check.
// Only the LEVEL (the `--level` custom property, read by the icon's own CSS `scale(0.6 +
// 0.4 * var(--level))`) needs a fresh `db` from the worklet; VISIBILITY is re-synced
// separately below (syncMicLevelIconVisibility()) on every state change that could affect
// canRecord(), since the worklet stops ticking the instant this phone stops recording --
// an icon that only ever hid itself from inside this function would freeze on screen at its
// last level forever once the mic actually turns off.
// #frame-who-mic (the band's own mic-level icon,
// next to the role-coloured icon/name renderFrameBand() now also carries) is the SAME
// [data-mic="level"] machinery, a second element -- never a second level computation.
// Scoped to the "setting-check" panel only: the self-introduction round's own speaking turns must never
// un-hide this discussion-only icon, even though canRecord() is true for their own reasons too.
function micLevelIconEls() {
  const own = $("own-role-line") && $("own-role-line").querySelector('[data-mic="level"]');
  const frameMic = document.body.dataset.panel === "setting-check" ? $("frame-who-mic") : null;
  return [own, frameMic].filter(Boolean);
}

function renderMicLevelIcon(db) {
  if (!canRecord()) return;
  // mic-level.js ringScale() (-60..-10 dBFS -> 1..2.2, clamped) is the ONE level->size
  // mapping for every level icon: the head band's mic, #own-role-line's,
  // #frame-who-mic. CSS reads --mic-scale with a calm 150 ms ease-out, no blink.
  const scale = ringScale(db).toFixed(2);
  const hm = $("frame-header-mic");
  if (hm) hm.style.setProperty("--mic-scale", scale);
  for (const icon of micLevelIconEls()) {
    icon.hidden = false;
    icon.style.setProperty("--mic-scale", scale);
  }
}

function syncMicLevelIconVisibility() {
  if (canRecord()) return;
  for (const icon of micLevelIconEls()) { icon.hidden = true; icon.style.removeProperty("--mic-scale"); }
}

// "Goodbye" -- the hub's `goodbye` event (cue pointer on the last
// cue). While active the goodbye screen covers the page (header "Goodbye", newsletter link,
// no Speak) and the mic is PAUSED, never closed.
// TWO links, each in a new tab -- Newsletter and Results, the SAME
// URLs as the wall's two goodbye QR codes (wall-config.js GOODBYE_QR_ITEMS, one source).
let goodbyeActive = false;
const goodbyeUrl = (key) => (GOODBYE_QR_ITEMS.find((it) => it.key === key) || {}).url || "";
function onGoodbye(active) {
  goodbyeActive = active;
  document.body.dataset.goodbye = active ? "1" : "";
  $("goodbye-word").textContent = STRINGS.goodbye.header;
  for (const [id, key] of [["goodbye-newsletter", "newsletter"], ["goodbye-results", "results"]]) {
    const link = $(id);
    link.textContent = STRINGS.goodbye[key];
    link.href = goodbyeUrl(key);
  }
  if (active) pauseAudio();
  else syncAudioGate();
  renderFrameHeader(document.body.dataset.panel);
}

const micOpenAllowed = () => !goodbyeActive && canRecord() && !(VIEW === "mic" && state.mic !== "granted");
// The track opened at login stays open but SUSPENDED until
// this person actually has a turn -- Vorstellen speaker, running turn, speak
// queue. The pending interview seat already holds VIEW "mic" (granted) at login and between
// turns ("ready"/"pass_on"): no PCM may leave the phone then (room talk landed in the
// transcript). The hub drops such PCM too (the hub _pcm_turn_active), this is the phone half.
// True ONLY when the current cue allows speaking AND the
// hub says this phone holds the turn -- the Vorstellen speaker (role_finding), the
// running turn (step null), the speak queue's speaker (sort/setting/feedback). Every
// other step (prologue, release, a transition overlay) is never live, whatever a
// stale queue/vorstellen snapshot still says -- the old catch-all `return true` kept the
// red "you speak" header (and PCM) alive into the prologue.
function ownTurnLive() {
  if (state.roomMode && state.roomMode.mode === "transition") return false;
  const step = state.step || null;
  if (step === "sort" || step === "setting" || step === "feedback") return isSpeaking(speakQueueEvent, ownPerson());
  if (step === "role_finding") return !!state.vorstellen && state.vorstellen.speaking === ownPerson();
  if (step === null) return micStatusMode(state.turn) === "recording"
    && !(SEAT !== null && state.turn && state.turn.mic_open === false);   // Speak first
  return false;
}
const recordWanted = () => micOpenAllowed() && ownTurnLive();

// Field observation (274 min of PCM dropped at one table alone): a seat phone's
// recorder is reused across its whole session -- maybeAutoStart() (~1037) needs `audio`
// truthy to resume a turn with no new tap, and a seat phone hides #start entirely once the
// mic has ever run, so a real stopAudio() would leave no way back without a reload. Losing
// the mic therefore only suspends the AudioContext (the worklet produces no "pcm" message at
// all while suspended, onWorklet's own recordWanted() guard above is the belt to this
// suspenders); regaining it resumes the same context, same track, no getUserMedia prompt.
function syncAudioGate() {
  renderSpeakingHeader();          // every turn/queue/view edge passes here
  if (!audio) return;
  if (recordWanted()) {
    resumeAudio("gate");
  } else if (!micGestureHeld()) {
    pauseAudio();                  // never undo a Speak tap's own resume before the hub answers
  }
}

// losing a turn in ANY interview step
// only suspends the track this phone already has open, exactly like
// syncAudioGate()'s own suspend branch above -- never stopAudio() (track torn down,
// a fresh getUserMedia gesture needed to get it back). A no-op with no audio open yet.
function pauseAudio() {
  // a Speak tap's gesture-resumed context stays running until the hub's speak_queue
  // reply lands (MIC_GESTURE_HOLD_MS) -- a resume outside the gesture fails on these phones.
  // PCM still never leaves the phone meanwhile (onWorklet's recordWanted() guard + hub gate).
  if (micGestureHeld() && !goodbyeActive && document.body.dataset.micOff !== "1") return;
  if (audio && audio.ctx.state === "running") audio.ctx.suspend().catch(() => {});
}

// A turn start RESUMES the track
// opened at login -- never a fresh getUserMedia. A resume (or a gestureless start after a
// reload) is only reported as working once the context is "running" AND the worklet has
// delivered PCM within MIC_VERIFY_MS; otherwise the tap hint (#mic-resume) shows -- never a
// silent "started" with a dead mic (live `mic start` logged, audio file not growing).
const MIC_VERIFY_MS = 1000;
let micPcmFrames = 0;          // PCM frames seen since the last verify began (onWorklet)
let micVerifyTimer = null;
let micResumeFailed = false;   // the last resume/start delivered no PCM: show the tap hint

let micStale = false;          // the track died while the page was in the background

// a track that no resume() can bring back -- only a fresh getUserMedia on a tap can.
function micTrackDead() {
  if (!audio) return false;
  const st = audio.ctx.state;
  if (st === "closed" || st === "interrupted") return true;
  return audio.stream.getAudioTracks().some((tr) => tr.readyState === "ended");
}

// Every failure
// path shows the tap hint AT ONCE and logs it -- never only after the 1 s PCM verify.
function micResumeFail(reason, extra) {
  if (!audio) return;
  if (micVerifyTimer !== null) { clearTimeout(micVerifyTimer); micVerifyTimer = null; }
  sendClientLog("mic", Object.assign({ action: "resume_fail", state: audio.ctx.state,
    frames: micPcmFrames, reason: reason || "" }, extra || {}));
  micResumeFailed = true;
  renderMicResume();
}

function resumeAudio(reason) {
  if (!audio) return;
  if (micGestureTimer !== null || micGestureOpening) return;   // the gesture path judges
  if (audio.ctx.state === "running" && micVerifyTimer === null && !micResumeFailed) return;
  if (micStale || micTrackDead()) { micResumeFail(reason, { dead: 1 }); return; }
  if (audio.ctx.state !== "running") {
    const ctx = audio.ctx;
    ctx.resume().then(() => {
      if (audio && audio.ctx === ctx && ctx.state !== "running" && recordWanted()) {
        micResumeFail(reason, { after: "resume" });
      }
    }).catch(() => { if (audio && audio.ctx === ctx && recordWanted()) micResumeFail(reason, { after: "reject" }); });
  }
  verifyMicFlow("resume", reason);
}

function verifyMicFlow(action, reason) {
  if (!audio) return;
  if (micVerifyTimer !== null) clearTimeout(micVerifyTimer);
  micPcmFrames = 0;
  const ctx = audio.ctx;
  micVerifyTimer = setTimeout(() => {
    micVerifyTimer = null;
    if (!audio || audio.ctx !== ctx) return;
    if (!recordWanted()) return;            // the turn moved on meanwhile: nothing to judge
    const ok = ctx.state === "running" && micPcmFrames > 0;
    sendClientLog("mic", { action: `${action}_${ok ? "ok" : "fail"}`, state: ctx.state,
      frames: micPcmFrames, reason: reason || "" });
    micResumeFailed = !ok;
    renderMicResume();
  }, MIC_VERIFY_MS);
}

// Field observation (`resume_fail state running frames 0` even WITH the Speak
// tap): after a suspend the track itself is dead on these phones -- the context runs, the
// worklet delivers 0 frames, no resume() brings it back. Every real tap that should start
// the own mic (Speak in a turn-holding step, the #mic-resume hint) runs micGesture SYNCHRONOUSLY
// from its click handler: resume the login track inside the gesture; if that rejects, the
// context is not running or no PCM frame arrived after MIC_GESTURE_VERIFY_MS, stop the old
// track and re-open (getUserMedia + new AudioContext, both called before any await so the
// gesture counts). A track already known dead is re-opened at once, no resume attempt.
// Only if the re-open fails too does "Tap to turn the mic back on" show. Every branch logs.
const MIC_GESTURE_VERIFY_MS = 700;
const MIC_GESTURE_HOLD_MS = 4000;   // keep the gesture-resumed context running until the hub answers
let micGestureTimer = null;         // the resume verify of the last gesture
let micGestureOpening = false;      // a gesture re-open is in flight
let micGestureHoldUntil = 0, micGestureHoldTimer = null;
// A queued seat keeps its gesture-resumed context running until promoted: the
// promotion itself carries no gesture (PCM stays on the phone meanwhile, onWorklet guard).
const micGestureHeld = () => now() < micGestureHoldUntil
  || !!(speakQueueEvent && Array.isArray(speakQueueEvent.queue) && ownPerson()
        && speakQueueEvent.queue.includes(ownPerson()));

function micGestureRelease() {
  micGestureHoldUntil = 0;
  if (micGestureHoldTimer !== null) { clearTimeout(micGestureHoldTimer); micGestureHoldTimer = null; }
}

function micGesture(reason) {
  if (goodbyeActive) return;
  micGestureHoldUntil = now() + MIC_GESTURE_HOLD_MS;
  if (micGestureHoldTimer !== null) clearTimeout(micGestureHoldTimer);
  micGestureHoldTimer = setTimeout(() => { micGestureHoldTimer = null; syncAudioGate(); }, MIC_GESTURE_HOLD_MS + 50);
  if (micGestureTimer !== null) { clearTimeout(micGestureTimer); micGestureTimer = null; }
  if (micVerifyTimer !== null) { clearTimeout(micVerifyTimer); micVerifyTimer = null; }
  // a re-open still hanging (getUserMedia/addModule never settled) is aborted by
  // this new tap and re-tried inside ITS gesture -- never a second open stacked on the first.
  if (micGestureOpening) {
    sendClientLog("mic", { action: "gesture_abort", reason });
    return micGestureReopen(reason, "retry");
  }
  if (!audio) return micGestureReopen(reason, "no_track");
  const tracks = audio.stream.getAudioTracks();
  if (micStale || micTrackDead() || !tracks.length || tracks.some((tr) => tr.muted)) {
    return micGestureReopen(reason, "dead");
  }
  const ctx = audio.ctx;
  micPcmFrames = 0;
  micResumeFailed = false;
  renderMicResume();
  sendClientLog("mic", { action: "gesture_resume", reason, state: ctx.state });
  let rejected = false;
  try { ctx.resume().catch(() => { rejected = true; }); } catch (e) { rejected = true; }
  micGestureTimer = setTimeout(() => {
    micGestureTimer = null;
    if (!audio || audio.ctx !== ctx) return;
    if (!rejected && ctx.state === "running" && micPcmFrames > 0) {
      sendClientLog("mic", { action: "gesture_resume_ok", reason, state: ctx.state, frames: micPcmFrames });
      micResumeFailed = false;
      renderMicResume();
      return;
    }
    micGestureReopen(reason, rejected ? "reject" : ctx.state !== "running" ? `state_${ctx.state}` : "frames0");
  }, MIC_GESTURE_VERIFY_MS);
  return undefined;
}

let micGestureSeq = 0;              // only the newest re-open may judge its own outcome
function micGestureReopen(reason, why) {
  sendClientLog("mic", { action: "gesture_reopen", reason, why,
    state: audio ? audio.ctx.state : "none", frames: micPcmFrames });
  if (audio) stopAudio();
  // a gesture open never waits behind an open already in flight (a gestureless
  // login/turn start or an older tap) -- that one may hang forever; this tap opens afresh.
  abortMicOpen("aborted");
  micGestureOpening = true;
  micPcmFrames = 0;
  const seq = ++micGestureSeq;
  const p = start({ gesture: true });   // openMic() calls getUserMedia before its first await
  p.then((res) => {
    if (seq !== micGestureSeq) return;  // a newer tap aborted this attempt and owns the outcome
    micGestureOpening = false;
    if (!audio) { micGestureFail(reason, res === "timeout" ? "timeout" : "open_failed", micOpenErrName); return; }
    const ctx = audio.ctx;
    micGestureTimer = setTimeout(() => {
      micGestureTimer = null;
      if (!audio || audio.ctx !== ctx) return;
      if (ctx.state === "running" && micPcmFrames > 0) {
        sendClientLog("mic", { action: "gesture_reopen_ok", reason, state: ctx.state, frames: micPcmFrames });
        micResumeFailed = false;
        renderMicResume();
        if (!recordWanted() && !micGestureHeld()) pauseAudio();
        return;
      }
      micGestureFail(reason, ctx.state !== "running" ? `state_${ctx.state}` : "frames0");
    }, MIC_GESTURE_VERIFY_MS);
  }, () => { if (seq !== micGestureSeq) return; micGestureOpening = false; micGestureFail(reason, "open_reject"); });
  return p;
}

function micGestureFail(reason, why, name) {
  sendClientLog("mic", { action: "gesture_reopen_fail", reason, why, name: name || "",
    state: audio ? audio.ctx.state : "none", frames: micPcmFrames });
  // the banner says which one, no silent retry
  if (why === "timeout" || MIC_ERR_BUSY.has(name)) micBusy = true;
  else if (MIC_ERR_BLOCKED.has(name)) micBlocked = true;
  micResumeFailed = true;
  renderMicResume();
  if (!audio && VIEW === "mic") renderMicResume();
}

// The #mic-resume tap: a real user gesture -- the same gesture path as Speak.
function tapMicResume() {
  return micGesture("tap");
}

// a reload lands on this view with the hub's own `turn`
// already past "ready" (listening/detected/not_recognised/answering, table-state.js
// micStatusMode() == "recording") but `audio` null -- getUserMedia needs a fresh user
// gesture after a reload, so the page cannot just reopen it on its own. #mic-resume is
// that gesture; it never shows once this phone's mic view has no turn at all (ready/
// pass_on/no turn), those already show a live Start instead.
// a failed mic stays flagged even once this seat is no longer on
// turn -- the mic is meant to be open (paused) all session, so the warning only goes once
// PCM flows again (onWorklet/openMic), never with the turn edge.
const micResumeNeeded = () => (VIEW === "mic" && micStatusMode(state.turn) === "recording" && !audio)
  || (micResumeFailed && !goodbyeActive && (canRecord() || SEAT !== null));

function renderMicResume() {
  const el = $("mic-resume");
  el.hidden = !micResumeNeeded();
  el.textContent = micBusy ? STRINGS.turn.micBusy : micBlocked ? STRINGS.turn.micBlocked : STRINGS.turn.micResumeTap;
}

// A gesture re-open whose getUserMedia/addModule never
// settled left `start()` pending forever -- no _ok, no _fail, five taps stacked five opens.
// A gesture open now races every await against MIC_OPEN_TIMEOUT_MS and against the next
// tap's abortMicOpen(); either settles openMic() at once with "timeout"/"aborted".
const MIC_OPEN_TIMEOUT_MS = 4000;
function newOpenGuard(ms) {
  const g = { why: "", timer: null, reject: null };
  g.stop = new Promise((_, rej) => {
    g.reject = (why) => { if (g.why) return; g.why = why; rej(new Error(why)); };
  });
  g.stop.catch(() => {});
  g.timer = setTimeout(() => g.reject("timeout"), ms);
  return g;
}
function abortMicOpen(why) {
  if (micOpenGuard) { micOpenGuard.reject(why); micOpenGuard = null; }
  if (!starting) return;
  audioGen += 1;                    // the open in flight is stale: it must never set `audio` later
  starting = null;                  // ...and the next start() must not queue behind it
}

function start(opts) {
  // A start already in flight is reused, never doubled. One made stale by stopAudio() in
  // the meantime is awaited first, then this call starts afresh.
  if (starting) return startingGen === audioGen ? starting : starting.then(() => start(opts));
  startingGen = audioGen;
  const p = openMic(opts).finally(() => { if (starting === p) starting = null; });
  starting = p;
  return p;
}

// #start's own click handler (buildRecorder() below) -- busy from the tap
// until openMic() settles or 3 s pass, and a second tap in that window is a no-op (start()
// is already single-flight below it, but the busy flag stops this handler from even calling
// it again, so there is one place the "one tap, one request" guarantee lives for every
// action button, not two different mechanisms for this one).
function pressStart() {
  if (startPending) return;
  startPending = true;
  yourTurnPulse.tap();   // the real tap ends the pulse the same moment it opens the mic
  const btn = $("start");
  btn.dataset.busy = "";
  if (startPendingTimer !== null) clearTimeout(startPendingTimer);
  startPendingTimer = setTimeout(() => { startPending = false; delete btn.dataset.busy; },
    MIC_PENDING_TIMEOUT_MS);
  start().finally(() => {
    startPending = false;
    if (startPendingTimer !== null) { clearTimeout(startPendingTimer); startPendingTimer = null; }
    delete btn.dataset.busy;
  });
}

async function openMic(opts) {
  // the MicSlot grant (state.mic) only ever applies to the "mic" view (table_views.py
  // view_state()); a speak-queue-driven start on another view has no such grant to check.
  // opening is allowed before the own turn (login grant), sending is not.
  // a Speak tap opens before the hub has granted the turn (the gesture is only
  // valid now) -- PCM still only leaves once recordWanted() holds (onWorklet).
  const gesture = !!(opts && opts.gesture);
  const allowedNow = () => (gesture ? !goodbyeActive && !(VIEW === "mic" && state.mic === "refused") : micOpenAllowed());
  if (!allowedNow()) return;
  // a start() call while a mic is already running is a no-op below (the
  // `audio` guard) -- split out so that reuse is its own logged case, not silence.
  if (audio) { sendClientLog("mic", { action: "start", reused: 1 }); return; }
  sendClientLog("mic", { action: "start", reused: 0, gesture: gesture ? 1 : 0 });
  const gen = audioGen;
  // a Speak tap (or a login-time open) can reach here before #start was ever built;
  // $("start") was null then and the TypeError rejected the open -- dataset.audio stayed ''.
  if (!recorderBuilt) { buildRecorder(); recorderBuilt = true; }
  const btn = $("start");
  btn.disabled = true;
  let stream = null, ctx = null, node = null, gum = null;
  const guard = gesture ? newOpenGuard(MIC_OPEN_TIMEOUT_MS) : null;
  if (guard) micOpenGuard = guard;
  const race = (p) => (guard ? Promise.race([p, guard.stop]) : p);
  micOpenErrName = "";
  try {
    // getUserMedia AND the AudioContext (+ its resume) are created before the first
    // await, so a caller running inside a tap handler hands both the user gesture.
    gum = navigator.mediaDevices.getUserMedia({ audio: {
      channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    ctx = new AudioContext();
    ctx.resume().catch(() => {});
    gum.catch(() => {});
    stream = await race(gum);
    await race(ctx.audioWorklet.addModule("./audio-worklet.js"));
    node = new AudioWorkletNode(ctx, "table-capture",
      { numberOfInputs: 1, numberOfOutputs: 0,
        processorOptions: { vad: vadOptions(), cal: calOptions() } });
    node.port.onmessage = onWorklet;
    ctx.createMediaStreamSource(stream).connect(node);
    await race(ctx.resume());
  } catch (e) {
    micOpenErrName = (guard && guard.why) ? "" : String((e && e.name) || "Error");
    if (stream) stream.getTracks().forEach((tr) => tr.stop());   // do not leave the mic on
    // a getUserMedia that settles after the timeout/abort is stopped on arrival
    else if (gum && guard && guard.why) gum.then((s) => s.getTracks().forEach((tr) => tr.stop()), () => {});
    if (ctx) ctx.close().catch(() => {});
    if (guard && guard.why === "aborted") return "aborted";   // the newer tap owns the UI now
    btn.disabled = false;
    micText = STRINGS.noMic;
    renderStatus();
    return guard && guard.why ? guard.why : "error";
  } finally {
    if (guard) { clearTimeout(guard.timer); if (micOpenGuard === guard) micOpenGuard = null; }
  }
  // stopAudio() ran or the floor moved on during the awaits: do not leave a live mic behind.
  if (gen !== audioGen || audio || !allowedNow()) {
    stream.getTracks().forEach((tr) => tr.stop());
    ctx.close().catch(() => {});
    btn.disabled = false;
    return;
  }
  audio = { stream, ctx, node };
  window.__micStream = stream;     // test seam: readyState of the real getUserMedia tracks
  audioEverStarted = true;
  if (BUILT.has("interview-mic")) renderInterviewMic();   // Start hides again once audio runs
  micText = "";
  btn.hidden = true;
  document.body.dataset.audio = "on";
  renderStatus();
  micResumeFailed = false;
  micStale = false;
  micBlocked = false;             // a working open clears "Mic blocked"
  micBusy = false;                // ...and "Mic busy"
  renderMicResume();              // the mic is back -- the "tap to resume" banner goes
  if (gesture) {
    // the gesture path verifies itself (micGestureReopen); keep running meanwhile
    sendClientLog("mic", { action: "start_gesture", state: ctx.state, wanted: recordWanted() ? 1 : 0 });
  } else if (recordWanted()) {
    verifyMicFlow("start", "open"); // getUserMedia without a gesture may leave ctx suspended
  } else {
    // opened at login (or before the own turn) -- suspend at once, no PCM, no STT,
    // until the turn starts (syncAudioGate() resumes it then).
    if (typeof ctx.suspend === "function") ctx.suspend().catch(() => {});
    sendClientLog("mic", { action: "start_suspended", state: ctx.state });
  }
  keepAwake();
  maybeArmCalibration();          // already in the intro step by the time the mic starts (late grant)
}

// the greeting screen's own "Allow microphone" button -- a one-shot
// getUserMedia probe, not the real capture (openMic()/start() handle that later, once the
// turn actually opens). The probe's tracks are stopped at once either way; only the browser's
// grant/refusal is kept (ownMicResult), shown on the phone immediately and reported to the
// hub (mic_permission) so every other seat's board row and the desk learn it too.
async function pressLoginMicAllow() {
  if (loginMicPending) return;
  loginMicPending = true;
  renderBoard();
  let allowed = false, busy = false;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((tr) => tr.stop());
    allowed = true;
  } catch (e) {
    allowed = false;
    // A refusal (NotAllowedError) vs. a busy/exhausted device
    // (NotReadableError/AbortError) -- logged, and shown differently on the phone/desk.
    const name = String((e && e.name) || "Error");
    busy = MIC_ERR_BUSY.has(name);
    sendClientLog("mic", { action: "login_mic_fail", name });
  }
  ownMicResult = allowed ? "allowed" : busy ? "busy" : "blocked";
  loginMicPending = false;
  sendControl(busy ? { type: "mic_permission", allowed, busy } : { type: "mic_permission", allowed });
  renderBoard();
}

function stopAudio() {
  audioGen += 1;                     // a start() still in flight must not open the mic after this
  if (!audio) return;
  sendClientLog("mic", { action: "stop" });
  audio.stream.getTracks().forEach((tr) => tr.stop());
  audio.ctx.close().catch(() => {});
  audio = null;
  document.body.dataset.audio = "off";
  releaseWake();
  renderMicResume();              // the turn may still be running -- the banner may be back
}

// --- D/: this table is finished (prologue + poster, or the poster failed/timed out) ---
function onMicOff() {
  $("mic-off-title").textContent = STRINGS.micOff.title;
  $("mic-off-body").textContent = STRINGS.micOff.body;
  document.body.dataset.micOff = "1";
  // In live/room feedback mode, `mic_off`
  // is the hub's independent poster-done signal, not this round's own mic -- it must only
  // update the display text above, never stop this phone's own recording or close the gate
  // (micGateOpen below already keeps the gate open in live mode on its own).
  if (currentFeedbackMode() !== "live") pauseAudio();   // suspend, never close the track
  speakQueue.refresh();        // the Speak/Take-over/Done button hides too
}

// --- Room-wide feedback screen: the live/room screen's own render,
// driven by both a step change (feedback_mode rides the `step` event) and a speak_queue event
// (scope "room"/speaking_from). Runs on every step/pulse/speak_queue dirty signal --
// cheap (a handful of textContent writes, at most once per such event), same spirit as
// renderPulse() above.
function renderFeedbackLive() {
  const mode = currentFeedbackMode();
  document.body.dataset.feedbackMode = mode;
  const live = mode === "live";
  $("feedback-live").hidden = !live;
  // no live transcript/ticker on the phones -- the
  // transcript lives only on the God Mode desk screen. This screen shows the head/name row,
  // the Speak-now control and the talk-share bars only.
  // The reused Speak control relabels to "Jetzt sprechen"/"Speak now" in live mode only --
  // done here, not in speak-queue.js (out of scope there), by swapping the one string
  // key it reads its "free to speak" label from and asking it to re-render.
  STRINGS.speakQueue.speak = live ? STRINGS.feedback.speakNow : DEFAULT_SPEAK_LABEL;
  speakQueue.refresh();
  if (!live) return;
  // Matching the reference design: the reference design's phone
  // card never shows the prologue on this screen at all -- band + name
  // + speaking-time bars + Speak now only. Overrides the decision that stacked the
  // full narration/lines/ending here: it must not sit above the Speak-now control any more.
  $("feedback-live-prologue-label").hidden = true;
  $("feedback-live-prologue-text").hidden = true;
  // Cue-sheet reference: the tool's own ph-band/ph-who row for cue 8 --
  // "FEEDBACK" on every seat except whoever currently holds the room-wide mic (same
  // isSpeaking() check speak-queue.js's own Speak/Done control already reads), own name
  // underneath. Replaces the removed "Microphones are on ..." placeholder and the
  // "<name> is speaking" line, neither of which the tool's phone column shows.
  const speakingNow = isSpeaking(speakQueueEvent, ownPerson());
  $("feedback-live-band").hidden = false;
  $("feedback-live-band").textContent = speakingNow ? STRINGS.feedback.micBand : STRINGS.feedback.band;
  // the band's own colour follows the same speaking edge as its text --
  // the stylesheet switches #feedback-live-band[data-speaking="1"] to --job-mic (red).
  $("feedback-live-band").dataset.speaking = speakingNow ? "1" : "";
  $("feedback-live-who").hidden = false;
  // the who-row's object symbol, same icon source (state.seats.icons,
  // this seat's own object) the login board/band already use -- it had the name, not the
  // icon before.
  const feedbackIcon = (state.seats && Array.isArray(state.seats.icons) && state.seats.icons[SEAT - 1]) || "";
  const feedbackIconEl = $("feedback-live-who-icon");
  feedbackIconEl.hidden = !feedbackIcon;
  if (feedbackIcon) feedbackIconEl.dataset.icon = feedbackIcon; else delete feedbackIconEl.dataset.icon;
  $("feedback-live-who-name").textContent = label(ownPerson());
  // Own-vs-average two-bar self-check. The source exists now
  // (hub `feedback_talk_share`, holder time off the room queue); before anyone in the room
  // has spoken it is 0/0 and feedbackTalkShareRows() still returns null -> hidden, no fake bar.
  const fts = state.feedbackTalkShare || {};
  const share = feedbackTalkShareRows(fts.own_seconds || 0, fts.average_seconds || 0);
  $("feedback-live-talk-share").hidden = !share;
  // the same heading as in the discussion step (one string for every phase), visible with the bars.
  $("feedback-live-talk-share-title").hidden = !share;
  $("feedback-live-talk-share-title").textContent = STRINGS.talkShare.own.title;
  if (share) {
    $("feedback-live-talk-share-average-label").textContent = STRINGS.feedback.talkShareAverage;
    $("feedback-live-talk-share-own-label").textContent = STRINGS.feedback.talkShareYou;
    $("feedback-live-talk-share-average-bar").style.setProperty("--share", String(share.average));
    $("feedback-live-talk-share-own-bar").style.setProperty("--share", String(share.own));
  }
}

// ---: room modes -- full-screen colour + one phase word, nothing else,
// no buttons, mic off, while the moderator explains for as long as needed. Resumes exactly
// where onStepChange()'s own audioEverStarted/!audio resume already does, same shape. ---
function roomModeKey(labelKey) {
  return typeof labelKey === "string" ? labelKey.split(".")[1] : null;
}

function roomModeText(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key]) || "";
}

// the short sentence below the word -- strings.js/strings.en.js's own
// "<key>Sentence" suffix convention off the same label_key, same as wall.js's own
// roomModeSentence(), no new wire field. Supersedes the
// roomModeBodyText()/"<key>Text" convention (same purpose, real wording).
function roomModeSentence(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key + "Sentence"]) || "";
}

// The icon above the word follows the
// same "<key>Icon" convention as roomModeSentence() above, no new wire field.
function roomModeIconId(labelKey) {
  const key = roomModeKey(labelKey);
  return (key && STRINGS.room[key + "Icon"]) || null;
}

// Path data for own icons (the design reference LUCIDE map),
// copied verbatim -- same three ids as wall.js's own ROOM_MODE_ICON_PATHS (duplicated,
// not imported: table.js and wall.js are independent page scripts, same posture as
// floor.js's own hexToRgba() duplicate).
const ROOM_MODE_ICON_PATHS = {
  motion: '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 '
    + '1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 '
    + '0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 '
    + '0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/>',
  all: '<path d="M18 21a8 8 0 0 0-16 0"/><circle cx="10" cy="8" r="5"/><path d="M22 20c0-3.37'
    + '-2-6.5-4-8a5 5 0 0 0-.45-8.3"/>',
  reset: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
};

function roomModeIconSvg(iconId) {
  const d = ROOM_MODE_ICON_PATHS[iconId];
  if (!d) return "";
  return '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" '
    + 'stroke-linecap="round" stroke-linejoin="round">' + d + "</svg>";
}

// Long step words must not break inside the word or be forced onto two lines: the same scale-then-clamp idea the wall already uses for
// its own hint line (wall.js updateHint(), fitHintFontPx/wall-hint-fit.js), never a second
// mechanism. table.html's own CSS (overflow-wrap: normal, word-break: keep-all, hyphens:
// none) already forbids breaking INSIDE a word; a phrase too wide even at the floor size
// still wraps BETWEEN words (max-width keeps that possible -- the long four-word
// "feedback" room-mode phrase stays two lines), this only ever shrinks the font so a short phrase/word fits one line
// instead of being torn apart or forced to wrap when it does not need to.
function roomModeWordNominalPx() {
  return Math.min(72, Math.max(32, 0.14 * window.innerWidth));
}

function measureRoomModeWordWidth(text, fontPx, fontFamily) {
  const span = document.createElement("span");
  span.style.position = "absolute";
  span.style.visibility = "hidden";
  span.style.whiteSpace = "nowrap";
  span.style.fontFamily = fontFamily;
  span.style.fontWeight = "800";
  span.style.textTransform = "uppercase";
  span.style.fontSize = fontPx + "px";
  span.textContent = text;
  document.body.appendChild(span);
  const w = span.getBoundingClientRect().width;
  span.remove();
  return w;
}

function fitRoomModeWordFont(text) {
  const el = $("room-mode-word");
  if (!text) { el.style.fontSize = ""; return; }
  const nominal = roomModeWordNominalPx();
  const measured = measureRoomModeWordWidth(text, nominal, getComputedStyle(el).fontFamily);
  el.style.fontSize = fitHintFontPx(measured, nominal, 32, window.innerWidth * 0.9) + "px";
}

// the phone's own counterpart to wall.js's moving-grid room-
// transition ride. Unlike the wall's permanent room-start grid (a one-way latch,
// faded exactly once), the phone's #room-mode-overlay toggles on and off on EVERY
// room_mode event -- so this starts/stops the ride every time too, never latched.
// `roomLook` is the hub's own set_room_mode() snapshot, riding along on this SAME
// event (table.js has no /wall/room-look.json-style poll of its own) -- merged
// through the SAME mergeRoomLook() wall.js/floor.js already use, onto a small cfg
// carrying only the fields this phone surface actually has, same "a page never
// gains a field it didn't already carry" contract mergeRoomLook() enforces.
const PHONE_GRID_TRANSITION_CFG = {
  GRID_TRANSITION_ENABLED: null, GRID_TRANSITION_DURATION_S: null, GRID_TRANSITION_SPEED: null,
  GRID_TRANSITION_DIRECTION_DEG: null, GRID_TRANSITION_FADE_IN_S: null, GRID_TRANSITION_FADE_OUT_S: null,
  GRID_TRANSITION_BRIGHTNESS: null, GRID_TRANSITION_EASING: null,
};
let roomModeGridRide = null;
function stopRoomModeGridRide() {
  if (roomModeGridRide) { roomModeGridRide.stop(); roomModeGridRide = null; }
  const canvas = $("room-mode-grid-transition");
  canvas.style.display = "none";
}

function maybeStartRoomModeGridRide(labelKey, roomLook) {
  stopRoomModeGridRide();
  // Same exact trigger as wall.js's fadeGridOnTimeTravel: only the
  // "room.timeTravel" phase runs the ride, never later transitions.
  if (roomModeKey(labelKey) !== "timeTravel") return;
  const cfg = mergeRoomLook(PHONE_GRID_TRANSITION_CFG, roomLook);
  const params = resolveGridTransitionParams(cfg);
  // Same posture every other motion feature in this repo already takes
  // (prologue-words.js's own `reducedMotion` argument): skip the moving animation
  // under prefers-reduced-motion regardless of the toggle's own state. Read inline,
  // same as table.js's own three other matchMedia() call sites -- not
  // motion-tokens.js's prefersReducedMotion() (see this file's own import comment
  // above for why).
  if (!(params.GRID_TRANSITION_ENABLED > 0.5)
      || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const canvas = $("room-mode-grid-transition");
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
  canvas.style.display = "block";
  roomModeGridRide = runGridTransition(canvas, params, undefined, {
    onDone: () => { canvas.style.display = "none"; roomModeGridRide = null; },
  });
}

function onRoomMode() {
  const transition = !!(state.roomMode && state.roomMode.mode === "transition");
  document.body.dataset.roomMode = transition ? "transition" : "";
  if (transition) {
    maybeStartRoomModeGridRide(state.roomMode.labelKey, state.roomMode.roomLook);
    const word = roomModeText(state.roomMode.labelKey);
    $("room-mode-word").textContent = word;
    fitRoomModeWordFont(word);
    $("room-mode-sentence").textContent = roomModeSentence(state.roomMode.labelKey);
    $("room-mode-overlay").style.background = state.roomMode.colour || "#000";
    const iconId = roomModeIconId(state.roomMode.labelKey);
    const iconEl = $("room-mode-icon");
    iconEl.innerHTML = roomModeIconSvg(iconId);
    if (iconId) iconEl.setAttribute("data-room-mode-icon", iconId);
    else iconEl.removeAttribute("data-room-mode-icon");
    // "time_travel" is the introduction-to-interview gate, mid-interview -- a
    // real stopAudio() here is exactly the root cause of an earlier bug (every phone's track torn
    // down right before the interview, with no further tap to reopen it). Pause only; the real
    // stop for a step that is actually done (e.g. "feedback") still runs separately,
    // via onStepChange() below.
    pauseAudio();
    renderSpeakingHeader();   // ownTurnLive() is false under a transition -> head neutral
    // every cue entry (forward or back) runs
    // through this transition overlay -- stop any your-turn loop still counting down from
    // the PREVIOUS cue before the new one's own phase-start state decides who runs next.
    // Cause seen in the field: a stale interview answerer view bled into the discussion step and re-fired the loop
    // (table.js's own mic-seat edge, ~505) in a phase nobody had tapped anything in.
    yourTurnPulse.stop();
    yourTurnCue.update(false);
    return;
  }
  stopRoomModeGridRide();
  syncAudioGate();   // leaving a transition re-evaluates the turn (head + mic) at once
  // Back to work: resume exactly where onStepChange()'s own gate already does -- never
  // re-open the mic for a step/seat that keeps it off for its own reason (feedback, or a
  // quiet seat outside its speak-queue turn in sort/setting).
  const quietSeat = SEAT !== null && (state.step === "sort" || state.step === "setting")
    && !isSpeaking(speakQueueEvent, ownPerson());
  if (state.step !== "feedback" && !quietSeat && audioEverStarted && !audio) {
    start();                         // ASSUMPTION A4: getUserMedia again needs no new user gesture here
  }
}

// --- feedback round: the closing step switches the mic off, visibly ---
function onStepChange() {
  // every scene change pauses the mic at once (even inside a Speak tap's gesture
  // hold) and drops the old step's speaker -- the hub's fresh speak_queue follows the
  // `step` event and re-grants only a turn the new cue really allows.
  micGestureRelease();
  speakQueueEvent = null;
  pauseAudio();
  renderSpeakingHeader();
  // "Your turn" kept beeping into the next transition after the interview
  // ended mid-turn -- every cue change stops the pulse (overlay + button-pulse) and clears
  // the shared cue's own edge-tracking, so a stale "mine"/"next" from the phase just left
  // can never carry a signal (or suppress the next phase's own first one) across the change.
  yourTurnPulse.stop();
  yourTurnCue.reset();
  yourTurnCue.update(false);   // same reset as onRoomMode()'s overlay branch
  showPanel();                       // a step with its own panels (prologue) switches them
  document.body.dataset.step = state.step || "";
  renderDiscussionCatalogue();       // visible for the whole "sort" step
  renderDiscussionEval();            // must disappear the instant "sort" ends, not just on a hub reset
  renderPrologue();
  renderRoleFinding();                // a step push alone (no fresh card yet) too
  // The live-transcript
  // ticker/renderTranscriptVisibility() was removed from every phone -- do not call it here.
  renderFeedbackLive();              // step.feedback_mode rides the same event
  renderFeedbackKeywords();          // the keyword list shows/hides with the step
  // Live finding at table 11: in the open discussion a seat phone records only while
  // the speak queue names it the speaker -- never just because its last turn had the mic.
  const quietSeat = SEAT !== null && (state.step === "sort" || state.step === "setting")
    && !isSpeaking(speakQueueEvent, ownPerson());
  // The track opened at login is NEVER closed between steps --
  // feedback/role_finding/a quiet seat only suspend it; stopAudio() is reserved for logout,
  // a refused mic (newer tab) and the page going away.
  if (state.step === "feedback" || state.step === "role_finding" || quietSeat) {
    pauseAudio();
  } else if (audioEverStarted && !audio) {
    start();                         // only after a lost track (refused/newer tab); verified below
  } else if (audio) {
    syncAudioGate();                 // a turn-holding step resumes the login track
  }
  speakQueue.refresh();        // entering/leaving "feedback" shows/hides the action button
  renderStatusLine();          // a step change picks a different branch of statusLine()
}

// --- screen stays on (every view; a locked screen silently ended recordings) ---
// Held across every turn/step change of the mic phone (interview/sort/feedback panels all
// switch without touching this); released only when the mic itself goes off (stopAudio()).
// The "Screen stays on .../tap here" text (and the
// #wake-state element that showed it) is gone outright, even while the lock has failed and
// dataset.wake is "none" -- the lock mechanism itself (this function, keepAwake(),
// releaseWake()) is untouched, only ever surfaced as the body's data-wake attribute now.
let videoWake = false;
let wakeLockSentinel = null;
function setWake(w) {
  document.body.dataset.wake = w;
}

function releaseWake() {
  if (wakeLockSentinel) { wakeLockSentinel.release().catch(() => {}); wakeLockSentinel = null; }
}

async function keepAwake() {
  try {
    if ("wakeLock" in navigator) {
      wakeLockSentinel = await navigator.wakeLock.request("screen");
      setWake("lock");
      return;
    }
  } catch (e) { /* fall through to the video */ }
  if (videoWake) { if (document.body.dataset.wake === "none") setWake("none"); return; }
  videoWake = true;
  const c = document.createElement("canvas");
  c.width = c.height = 2;
  const g = c.getContext("2d");
  let n = 0;
  setInterval(() => { g.fillStyle = (n++ % 2) ? "#000" : "#010101"; g.fillRect(0, 0, 2, 2); }, 1000);
  const v = $("wake-video");
  v.muted = true;
  v.srcObject = c.captureStream(1);
  v.play().then(() => setWake("video"), () => { videoWake = false; setWake("none"); });
}

// --- inputs ---
function choose(qid, card) {                    // swipe: the fallback advance
  const id = nextId("swipe"), t = now();
  inputTimes.set(id, t);
  card.dataset.chosen = "1";                     // local reaction at once
  sendControl({ type: "swipe", question_id: qid, t, id });
}

// Tap marks which question for all five
// phones -- the hub's own pick/mark_asked wiring (next_target, the server) retires
// exactly that change on the following Next, never the other one, and never advances by
// itself. `optionId` is either a real card id or OWN_QUESTION_ID; the hub stays tolerant
// either way (table_views.valid_pick).
function pick(optionId, card) {
  if (!state.questions) return;
  const id = nextId("pick"), t = now();
  inputTimes.set(id, t);
  card.dataset.picked = "1";                     // local reaction at once
  sendControl({ type: "pick", question_id: state.questions.question_id, option_id: optionId, t, id });
}

function pressNext() {                          // the one touch of the interview (brief hard rule 1)
  const el = $("next"), t = now();
  sendClientLog("tap", { control: "next", enabled: (t < nextLockUntil || !state.questions) ? 0 : 1 });
  if (t < nextLockUntil || !state.questions) return;
  nextLockUntil = t + NEXT_LOCK_MS;
  el.dataset.locked = "1";
  nextPending = true;
  renderNext();
  setTimeout(() => { delete el.dataset.locked; nextPending = false; renderNext(); }, NEXT_LOCK_MS);
  el.dataset.pressed = String(Number(el.dataset.pressed || 0) + 1);
  const id = nextId("next");
  inputTimes.set(id, t);
  // the round id: advances with no card retired; a stale id (double tap) never advances twice
  sendControl({ type: "swipe", question_id: state.questions.question_id, t, id });
}

function installSwipe(el) {
  let x0 = null, card = null;
  el.addEventListener("pointerdown", (e) => { x0 = e.clientX; card = e.target.closest(".card"); });
  el.addEventListener("pointerup", (e) => {
    if (x0 === null) return;
    const dx = e.clientX - x0;
    x0 = null;
    if (card && Math.abs(dx) >= SWIPE_PX) {
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 0);  // a click of this gesture fires before this
      choose(card.dataset.qid, card);
    }
  });
  el.addEventListener("click", (e) => {          // a swipe that ends on a button is not also a tap
    if (suppressClick) { suppressClick = false; e.stopPropagation(); e.preventDefault(); }
  }, true);
}

function pressButton(name, el) {
  const id = nextId("button"), t = now();
  inputTimes.set(id, t);
  el.dataset.pressed = String(Number(el.dataset.pressed || 0) + 1);
  sendControl({ type: "button", name, payload: {}, t, id });
}

function pressRelease(name, el) {               // Ignore a tap within the bounce lock
  if (now() < releaseLockUntil) return;
  pressButton(name, el);
}

function tapName(p) {
  const id = nextId("tap"), t = now();
  render(onTapName(state, p));
  ackShown("pulse", id, t);
  sendControl({ type: "tap_name", person: p, t, id });
}

// Accepting/undoing the prologue new-version offer is a purely
// local, client-side choice -- the hub does not need to know which version this one phone
// happens to be looking at, so neither of these sends anything (unlike every other input
// above).
function acceptNewPrologueVersion() { render(acceptPendingPrologue(state)); }
function showPreviousPrologueVersion() { render(goBackToPreviousPrologue(state)); }

// --- view ---
function render(dirty) {
  for (const d of dirty) {
    // the own-state card reads state.pulse too (getPerson) -- without
    // this it stayed stale until the next unrelated speak_queue broadcast ever happened to
    // re-render it.
    // ownTalkShare reads ownPerson, the same identity getPerson
    // above reads -- without this re-render the shared discussion screen's own bars stay
    // at whatever they showed when the panel was built until the next unrelated
    // talk_share/settingCheck event happens to land.
    if (d === "pulse") { renderPulse(); speakQueue.refresh(); renderFeedbackLive(); renderTalkShare(); }
    else if (d === "questions") onRound();
    else if (d === "picked") { renderPicked(); renderInterviewMic(); cueAskedPerson(); renderQuestions(); }
    // the instant the pick is confirmed, swap the asker's own card
    // list for the "only one question per round" line (renderQuestions() itself decides
    // which, via askerHasPicked()) -- not only the generic `.picked` line every phone shows.
    else if (d === "names") { renderQuestions(); renderNow(); renderOwnRoleLine(); renderFrameBand(); }
    else if (d === "mic") renderMic();
    else if (d === "rolePrompt") renderRolePrompt();
    // Any person's bullets/words can move phone 4's "already answered" roster, not
    // just the current interviewee's -- renderNow() always re-checks both.
    else if (d.startsWith("person:")) { renderPerson(d.slice(7)); renderNow(); }
    else if (d === "scene") {
      $("scene-state").textContent = STRINGS.sceneState[state.scene.state] || "";
      renderPrologue();
      renderStatusLine();   // "The assistant is writing the story" while scene_state is waiting/late
    }
    // the setting round's full snapshot still feeds the prologue's own recap (renderPrologue,
    // renderSetting) -- its old discuss/query/done panels (setting-ask/-card/-timer) are
    // retired, replaced by the Sort+Setting block's one shared setting-check screen below.
    else if (d === "setting") renderPrologue();
    else if (d === "release") renderRelease();
    // "sort" still arrives (the backend's own data path)
    // but no longer renders anything -- contrast pairs are gone from this screen outright.
    else if (d === "discussionEval") renderDiscussionEval();
    else if (d === "talkShare") renderTalkShare();
    else if (d === "feedbackTalkShare") renderFeedbackLive();
    // "settingCheck" dirty no longer renders anything on the
    // phone -- the six-question #setting-check-list it used to redraw is gone outright.
    else if (d === "settingHint") { renderSettingHintBanner(); renderMicBlockRing(); }
    else if (d === "terms") renderList("terms", state.terms);
    else if (d === "status") renderStatus();
    else if (d === "step") onStepChange();
    // the poster's own title rides the same `mic_off` event the
    // mic-off banner does -- re-render the prologue panel too so a title arriving after
    // the "ready" heading already showed STRINGS.sceneState.ready gets picked up.
    else if (d === "micOff") { onMicOff(); renderPrologue(); }
    else if (d === "roomMode") onRoomMode();
    else if (d === "roleFindingCard") renderRoleFinding();
    else if (d === "turn") onTurnChange();
    // a late/early roster change while already waiting re-renders the board
    // in place; showPanel() only matters here if the very first `seats` event arrives before
    // the seat's own first `turn` event does (both land on connect, order not guaranteed).
    else if (d === "seats") { if (SEAT !== null) showPanel(); renderBoard(); renderOwnRoleLine(); }
    // (start-from-desk mode): the desk's room-wide Go releases the lock with
    // no other event riding along -- renderBoard()/renderInterviewMic() both read
    // state.startLocked directly (not through a `turn`/`seats` snapshot), so this is the
    // only case that repaints the Start control once the lock flips.
    else if (d === "startLocked") {
      renderBoard(); renderInterviewMic();
      // the desk's Go is the real start -- the seat that
      // already holds the mic view gets its one your-turn cue now, not before.
      if (!state.startLocked && prevStartLocked && VIEW === "mic") { yourTurnCue.fire(false); yourTurnPulse.start(false, { repeat: true }); }
      prevStartLocked = state.startLocked;
    }
    // The fixed-seat sequencer's snapshot and the
    // role's key points both feed the one self-introduction render function. The
    // self-introduction is a sub-phase of role_finding, not its own step -- a fresh `vorstellen` snapshot is the
    // only signal that the panel should switch from the role card to the self-introduction screen
    // (showPanel() reads state.vorstellen directly, bypassing views.js's step map for it).
    else if (d === "vorstellen") { showPanel(); renderVorstellen(); }
    else if (d === "vorstellenPoints") renderVorstellen();
  }
  fitPanelToScreen();
}

// Every phase
// fits one screen height without scrolling -- #page-scroll is the one container that
// actually scrolls (html/body are a locked 100% shell), so ITS scrollHeight vs clientHeight is what "fits"
// means here, not document.scrollingElement (which never overflows by construction, the
// same invariant that change's own test already pins). Resets to the nominal --scale before
// every measurement -- a phase that used to overflow and no longer does must never stay
// stuck small; every sized element on the page already reads off this one custom property
// (the stylesheet: `font: calc(20px * var(--scale))...` throughout), so one override here
// shrinks the whole visible phase together, not just one line.
//
// The type scale (body >= 20 px) already sits close to the floor of
// the nominal --scale (1.15) -- there is not much headroom to shrink the TEXT without
// landing well below it, so the floor below is a deliberate, documented deviation for the
// genuinely-overflowing case only (worst case ~14 px body text), never the default. `--gap`
// (the spacing token almost every margin/padding in this file's own panels is already
// expressed in, the stylesheet) carries none of the type scale's floors at all -- it shrinks together with
// --scale, proportionally, for the rest of the saving: a phase with several list rows (the
// seven W-questions) is dominated by the SPACING between them, not by any one row's own
// font size.
const PHONE_FIT_MIN_SCALE = 0.68;
const PHONE_FIT_GAP_PX = 14;      // the stylesheet:root --gap's own nominal value
// The pinned action area's own reserve (the stylesheet --action-bar-reserve): env safe-area
// + a breathing-room allowance + the button's own 54 px min-height + 2x --gap. Only the
// allowance shrinks with the fit below -- the 54 px is the button's own tap target
// (tap targets >= 44 px), never touched.
// 56 -> 40 -- the last ~11 px of iPhone SE's overflow, the
// narrowest-by-height of the 7 devices, lived in this allowance alone (56 * 0.68 floor
// scale = 38.08 px vs 40 * 0.68 = 27.2 px); checked against
// a ">40 px" floor on the reserve itself
// (pixel7/iphone14, a pinned action button on screen) -- still comfortably above it even
// at the 0.68 floor (40 * 0.68 + 54 + gap*2 well over 40 on its own).
const PHONE_FIT_ACTION_BAR_MARGIN_PX = 40;
function fitPanelToScreen() {
  // Feature-detected, same reason as the resize listener below: the node harnesses this
  // file's own test suite runs under stub a minimal `document` with no real layout engine
  // behind it at all -- getComputedStyle/clientHeight/scrollHeight only mean something in
  // an actual browser.
  if (typeof getComputedStyle !== "function") return;
  const root = document.documentElement, scroller = $("page-scroll");
  if (!scroller) return;
  root.style.setProperty("--scale", "");
  root.style.setProperty("--gap", "");
  root.style.setProperty("--action-bar-reserve", "");
  const nominalScale = parseFloat(getComputedStyle(root).getPropertyValue("--scale")) || 1;
  let scale = nominalScale;
  // A few passes, not one shot: shrinking the font also reflows wrapped text into fewer
  // lines, a non-linear saving fitPhoneScale's own one-shot linear estimate cannot predict
  // from the nominal measurement alone -- re-measuring at the newly applied scale and
  // correcting again converges onto a real fit within a handful of passes.
  for (let i = 0; i < 10; i++) {
    const next = fitPhoneScale(scroller.scrollHeight, scale, PHONE_FIT_MIN_SCALE, scroller.clientHeight);
    if (next >= scale) break;
    scale = next;
  }
  // always write the three properties from the FINAL scale,
  // even when the loop above never shrank (broke on its very first check) -- leaving them
  // cleared in that case let them fall back to the stylesheet's own nominal values
  // (root's --gap: 16px, and --action-bar-reserve's 56px allowance computed against THAT
  // --gap), which do not match this function's own constants (PHONE_FIT_GAP_PX = 14,
  // PHONE_FIT_ACTION_BAR_MARGIN_PX's ratio below) -- measured leaving #page-scroll's bottom
  // padding (the fixed action bar's reserve) a few dozen px taller than the scale this
  // function just measured against actually calls for, re-opening a gap this same
  // function's own job is to close.
  const ratio = scale / nominalScale;
  root.style.setProperty("--scale", String(scale));
  root.style.setProperty("--gap", `${PHONE_FIT_GAP_PX * ratio}px`);
  root.style.setProperty("--action-bar-reserve",
    `calc(env(safe-area-inset-bottom, 0px) + ${PHONE_FIT_ACTION_BAR_MARGIN_PX * ratio}px + `
    + `54px + var(--gap) * 2)`);
}
// Feature-detected: node test harnesses that load this file
// stub `window` as `globalThis`, which carries no
// `addEventListener` at all -- a real browser always does.
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("resize", fitPanelToScreen);
}

// Waiting board: every seat phone shows the five-object board instead
// of its assigned panel until the very first turn starts
// (every phone shows the five objects ... Start only on seat 1). `turn.state ===
// "ready"` is exactly that window -- the hub never sets it again once lap 1's first Start
// fires (the between-turn wait is "pass_on" instead), so this never reopens the board later.
// Gated on real per-seat objects (not just SEAT !== null) so a hub run with no roles
// configured at all falls back to today's behaviour unchanged (a seat-only
// setup with no role data loaded must keep showing its assigned panel).
function waitingBoard() {
  // cue 0b: locked by the desk, no turn yet -- the login greeting, not the mic wait screen.
  if (VIEW !== "seat_taken" && loginBoardAtStartLock(state, SEAT)) return true;
  // a refused/demoted seat (VIEW "seat_taken") has no place at this table
  // right now -- the board (built from state.seats, every OTHER seat's object) is exactly
  // the wrong message for it, and would otherwise win here unconditionally before the
  // first turn starts.
  // turn.state stays "ready" all through role_finding too (no turn has started yet), so
  // without this exclusion the board masked both sub-phases outright on any table that
  // was not yet full -- exactly the case the operator may start a
  // group with 3 or 4. Those sub-phases are their own explicit screens, never gated on occupancy.
  // the hub enter_step() resets turn.state to "ready"
  // whenever role_finding (a MIC_OFF_STEPS member) is entered, so the board would otherwise
  // win over the role-finding panel on the desk's Go -- role_finding has its own panel and
  // never shows this board.
  // (/151): the same reset happens for "prologue" --
  // another MIC_OFF_STEPS member (the server MIC_OFF_STEPS) -- on the desk's Go into
  // the prologue AND on the SceneHook's own hub-restart resume (the server _resume ->
  // _enter -> enter_step("prologue")), so without this exclusion the login board with its
  // active Start button won over the prologue writing-scene/poster panel in both cases.
  // Go -> (the hub _leave_role_finding, the
  // room-wide Go after the time-travel transition) sets the raw step to null -- the SAME
  // value pure login has, before role_finding ever starts -- and never touches turn.state,
  // which stays "ready" until the interviewee's own first Start tap. The raw-step exclusions
  // above cannot tell login apart from "Go just opened the interview's own q-0 round" --
  // nothing derived from state.step/state.questions can, either: the hub Table.serve_socket()
  // broadcasts "questions" (question_id "q-0") to every connected phone the moment the FIRST
  // socket of any kind connects to a fresh table (confirmed live), long before role_finding ever starts -- an
  // earlier version of this exclusion read stepOf(state) === "intro" and broke the pure-login
  // board outright (it already carries question_id "q-0" too). state.turn.pastRoleFinding is
  // the hub's own one-way latch instead (_past_role_finding, true only once Go has actually
  // ended role_finding for this table, carried on "turn" so a reload gets the live truth too).
  return VIEW !== "seat_taken" && SEAT !== null && !!state.turn && state.turn.state === "ready"
    && !!state.seats && state.seats.objects.some(Boolean)
    && state.step !== "role_finding" && state.step !== "prologue" && !state.turn.pastRoleFinding
    // a lap-2+ turn (the hub _turn_lap() is >= 2 once Go left role_finding) is the
    // interview itself -- never the login board, whatever else a stale snapshot says.
    && !(Number.isInteger(state.turn.lap) && state.turn.lap >= 2);
}

// the greeting + mic-permission section at the top of #panel-board:
// "Hello {name}, you are logged in." once the hub has sent a name for this seat, then
// the Allow-microphone flow. The checkmark text's own "{n} of {total} connected" line
// (board-head, right below this section in the markup) is never duplicated here.
function renderLoginMic() {
  const band = $("login-band"), who = $("login-who"), whoIcon = $("login-who-icon"), whoName = $("login-who-name"),
    greeting = $("login-greeting"), intro = $("login-mic-intro"), allowBtn = $("login-mic-allow"),
    allowedP = $("login-mic-allowed"), allowedHintP = $("login-mic-allowed-hint"), blockedP = $("login-mic-blocked");
  const gate = boardMicGate(state.seats, state.seatsLogin, SEAT);
  if (!gate || !state.seatsLogin || !state.seatsLogin.supported) {
    band.hidden = who.hidden = greeting.hidden = intro.hidden = allowBtn.hidden = allowedP.hidden
      = allowedHintP.hidden = blockedP.hidden = true;
    return;
  }
  // the header band and the symbol+role-name row ride along with the
  // greeting -- same "do we know this seat's name yet" gate, no separate condition to drift.
  band.hidden = !gate.ownName;
  if (gate.ownName) band.textContent = STRINGS.login.band;
  who.hidden = !gate.ownName;
  if (gate.ownName) {
    const icon = (state.seats && Array.isArray(state.seats.icons) && state.seats.icons[SEAT - 1]) || "";
    whoIcon.hidden = !icon;
    if (icon) whoIcon.dataset.icon = icon;
    // this seat's own object icon in its own ROLE colour --
    // the same ROLE_COLORS[seat - 1] lookup wall.js's personRoleColor() already uses, never
    // a second colour mapping. SEAT is always 1-based here (gate.ownName requires it).
    whoIcon.style.backgroundColor = (SEAT !== null && ROLE_COLORS[SEAT - 1]) || "";
    whoName.textContent = gate.ownName;
  }
  greeting.hidden = !gate.ownName;
  // no more "· seat {seat}" here --
  // the own seat number is gone from STRINGS.login.hello, so only {name} is filled in now.
  if (gate.ownName) {
    greeting.textContent = STRINGS.login.hello.replace("{name}", gate.ownName);
  }
  // The browser's own answer (ownMicResult) wins at once; the hub's echo (gate.ownMic)
  // is only the fallback before any tap has happened on this device at all.
  const status = ownMicResult || gate.ownMic;
  allowedP.hidden = status !== "allowed";
  if (status === "allowed") allowedP.textContent = STRINGS.login.allowed;
  // the hint line rides along with the
  // confirmation, same visibility -- never shown on its own.
  allowedHintP.hidden = status !== "allowed";
  if (status === "allowed") allowedHintP.textContent = STRINGS.login.allowedHint;
  blockedP.hidden = status !== "blocked" && status !== "busy";
  if (status === "blocked") blockedP.textContent = STRINGS.login.blocked;
  if (status === "busy") blockedP.textContent = STRINGS.turn.micBusy;
  intro.hidden = status === "allowed";
  if (status !== "allowed") intro.textContent = STRINGS.login.micIntro;
  allowBtn.hidden = status === "allowed";
  allowBtn.textContent = STRINGS.login.allow;
  allowBtn.disabled = loginMicPending;
  allowBtn.dataset.controlState = loginMicPending ? "running" : "ready";
}

// (waiting board): #panel-board's content, rebuilt on every `seats`/`turn`
// change. Does nothing off a seat phone (SEAT === null): the legacy travelling-phone flow
// never reaches #panel-board at all (waitingBoard() above is false for it).
// The old 5-seats-with-
// checkmarks board, "Everyone is here, you can start"/wait-all toast and the Start/Wait/
// other-seat-starts buttons are gone -- --start-from-desk is the hub's own default now, the
// desk's cue-list Go auto-starts the first interview turn on its own
// (_leave_role_finding -> _maybe_auto_start_next_turn), no phone action needed. Only the
// "n of 5 connected" line (from boardRows(), still the one source of the connected count)
// is left here.
function renderBoard() {
  if (SEAT === null) return;
  const rows = boardRows(state.seats, SEAT);
  const connected = rows.filter((r) => r.on).length;
  $("board-head").textContent = STRINGS.board.connectedOfTotal
    .replace("{n}", String(connected)).replace("{total}", String(rows.length));
  $("board-mic-hint").textContent = STRINGS.board.micHint;
  renderLoginMic();
}

function showPanel() {
  const step = stepOf(state);
  // "Vorstellen" is role_finding's own sub-phase (state.vorstellen
  // truthy), never its own step -- panelFor()/VIEW_MAP only know step names, so the
  // "vorstellen" panel is picked directly here, ahead of the generic lookup.
  const panel = waitingBoard() ? "board"
    : (step === "role_finding" && state.vorstellen) ? "vorstellen" : panelFor(step, VIEW);
  document.body.dataset.step = step;
  document.body.dataset.panel = panel;
  // the panel just settled above decides whether the panel's own
  // header icon shows -- recomputed on every panel switch this function makes,
  // "Vorstellen" (panel "vorstellen") included, so the icon never survives past itself.
  renderFrameHeaderIcon();
  renderFrameHeader(panel);
  renderFrameBand();   // Recomputed on every panel switch too
  for (const sec of document.querySelectorAll(".panel")) sec.hidden = sec.id !== `panel-${panel}`;
  renderFrameHead();
  setTimeout(updateScrollCue, 0);
  // Narrowed scope (now that contrast pairs are gone): phone 1
  // (mic) keeps its own recording ring AND shows the shared W-questions/talk-share screen
  // alongside it, same look as every other phone in the discussion -- "every seat phone",
  // no seat exempted.
  if ((step === "sort" || step === "setting") && panel === "mic") {
    const sec = document.getElementById("panel-setting-check");
    if (sec && BUILT.has("setting-check")) sec.hidden = false;
  }
  // logged once per actual panel change, not once per showPanel() call --
  // this fires far more often than the panel itself changes (every turn/seats update).
  if (panel !== lastLoggedPanel) {
    lastLoggedPanel = panel;
    const doneBtn = $("enroll-done");
    sendClientLog("panel", { panel, step, turn_state: (state.turn && state.turn.state) || "none",
      seat: SEAT, done_visible: doneBtn.hidden ? 0 : 1, done_enabled: doneBtn.disabled ? 0 : 1 });
  }
}

// Review follow-up ("every control has a visible state"):
// controlState("next", ...) drives #next the same way renderInterviewMic() already drives
// the mic button (data-control-state/.disabled/the controlReason hint) -- the old
// nextLockUntil/dataset.locked debounce above still runs, it just no longer renders anything
// on its own.
function renderNext() {
  const el = $("next"), cs = controlState("next", { questions: state.questions, pending: nextPending });
  el.disabled = cs.state !== "ready";
  el.dataset.controlState = cs.state;
  if (nextPending) el.dataset.busy = ""; else delete el.dataset.busy;
  const reasonEl = $("next-reason");
  const showReason = cs.state === "locked" && !!cs.reason;
  reasonEl.hidden = !showReason;
  reasonEl.textContent = showReason ? STRINGS.controlReason[cs.reason] : "";
}

// Interview step: "the asked person when the asker has picked the question" --
// the mic was already granted earlier (the view_state cue above); this is the separate moment
// the interviewee actually needs to answer. Deduped per question_id, not a boolean edge (the
// interviewee's "mine" state doesn't change here, only a new round does) -- a reconnect/hello
// resending the same `picked` event for the same round never refires it.
//
// The interview answerer's mic hands itself over
// automatically -- `{ once: true }`, never the default mode's 5 s repeat, and no signal at all
// (not even the one-shot chime) once `audio` is already running for this turn.
function cueAskedPerson() {
  const q = state.questions, picked = state.picked;
  if (!q || !picked || picked.question_id !== q.question_id || picked.question_id === pickedCueKey) return;
  pickedCueKey = picked.question_id;
  // no your-turn cue here -- the interviewee's mic is already open,
  // the picked question only shows as text on its screen.
}

function onRound() {
  const q = state.questions;
  document.body.dataset.round = q.question_id || "";
  if (q.question_id !== roundId) { roundId = q.question_id; roundStart = now(); renderTimer(); }
  maybeArmCalibration();
  showPanel();
  renderQuestions();
  renderPicked();
  if (BUILT.has("timer")) {
    const el = $("interview-last-turn");
    el.hidden = !q.last;
    el.textContent = q.last ? STRINGS.interview.lastTurn : "";
    $("next").textContent = interviewNextLabel(STRINGS, q);
    renderNext();
  }
  const who = PERSONS.includes(q.interviewee) ? q.interviewee : null;
  if (who !== interviewee) { interviewee = who; renderNow(); scrollToInterviewee(); }
  renderPulse();
}

function renderPulse() {
  for (const p of PERSONS) { const el = $(`name-${p}`); if (el) el.classList.toggle("pulse", state.pulse === p); }
  $("listening").classList.toggle("pulse", state.pulse !== null);
  $("now-name").classList.toggle("pulse", interviewee !== null && state.pulse === interviewee);
  $("combined-now-name").classList.toggle("pulse", interviewee !== null && state.pulse === interviewee);
  // The mic phone names who is speaking right now,
  // through the one minimal, reusable lookup (table-state.js speakerLabel) the later
  // mic+timer+role-card merge can reuse as-is. "Anonymous N" labels land
  // with role detection; until then this is the stage-0 pulse person's
  // name if one was ever set, or nothing.
  $("mic-speaker").textContent = speakerLabel(state.people, state.pulse);
}

function renderMic() {
  document.body.dataset.mic = state.mic || "none";
  // fires on every view_state, in both directions -- seat ring rotation
  // moving the mic away suspends, moving it back resumes (before the canRecord() early
  // return below, since losing the mic is exactly the case canRecord() is false for).
  syncAudioGate();
  if (!canRecord()) return;
  if (state.mic === "refused") stopAudio();      // reclaimed by this phone's newer tab
  // Field observation (live): Go -- the room_mode "work" edge (onRoomMode's start)
  // lands BEFORE the hub's view_state "mic", so openMic() bailed (recordWanted() false) and
  // the first interviewee's mic never opened (no tap expected there). The granted mic view
  // itself opens it now; a still-paused track is resumed by syncAudioGate() above instead.
  if (SEAT !== null && VIEW === "mic" && state.mic === "granted" && !audio && !micRefusedLatch) start();
  // A seat phone's own Start (#enroll-done/pressEnrollDone)
  // already switches the mic on itself -- the separate "Mic on" button here would be a
  // second, redundant action for the same gesture, so it never shows on a seat phone.
  $("start").hidden = SEAT !== null || state.mic !== "granted" || audio !== null;
  $("mic-refused").hidden = state.mic !== "refused";
}

// From lap 2 on, every headline on a
// seat phone names whoever is CURRENTLY being interviewed -- the seat's own character
// never appeared anywhere once its own lap-1 turn ended, so a listener read a stranger's
// name as their own. #own-role-line sits outside every panel (always visible, same
// pattern as #frame-header) and stays in sync with ownPerson(), the hub's own
// view_state.person -- never a locally re-derived guess.
// This IS the universal
// "who" row (object SYMBOL + person NAME) below #frame-header's band -- the "You are {name}
// [· {object}]" sentence (STRINGS.ownRole) is gone, same icon source (state.seats.icons,
// this seat's own object) the login board/band already use.
function renderOwnRoleLine() {
  const el = $("own-role-line");
  if (!el) return;
  if (SEAT === null || !PERSONS.includes(ownPerson()) || !state.people[ownPerson()].name) {
    el.hidden = true;
    return;
  }
  const icon = (state.seats && Array.isArray(state.seats.icons) && state.seats.icons[SEAT - 1]) || "";
  const iconEl = $("own-role-icon");
  iconEl.hidden = !icon;
  if (icon) iconEl.dataset.icon = icon; else delete iconEl.dataset.icon;
  $("own-role-name").textContent = label(ownPerson());
  el.hidden = false;
}

// #frame-header's band word follows the
// PANEL (showPanel's own result), never the step -- "vorstellen" and "mic"/
// "setting-check" are the two panels where this seat's own speaking/waiting role also
// decides which of two words applies (frameHead()'s own ctx.speaking).
function renderFrameHeader(panel) {
  const vorstellenSpeaking = !!state.vorstellen && state.vorstellen.speaking === ownPerson();
  const queueSpeaking = isSpeaking(speakQueueEvent, ownPerson());
  const speaking = (panel === "mic" || panel === "setting-check") ? queueSpeaking : vorstellenSpeaking;
  const word = goodbyeActive ? STRINGS.goodbye.header
    : state.step === "feedback" ? STRINGS.feedback.band
    : frameHead(STRINGS, panel, { speaking });
  // There is no static event title in the band -- the static frameHeader
  // fallback is dropped; an unmapped panel shows the band with no word.
  $("frame-header").textContent = word === STRINGS.frameHeader ? "" : word;
  renderSpeakingHeader();
}

// While THIS person speaks (own live turn
// in) the ONE header line turns --overtime red and reads
// "● Microphone · you speak", with a pulsing mic icon sized by the level -- no extra band.
function speakingNowHere() {
  return SEAT !== null && !goodbyeActive && canRecord() && ownTurnLive()
    && !(VIEW === "mic" && state.mic !== "granted");
}
function renderSpeakingHeader() {
  const on = speakingNowHere();
  const was = document.body.dataset.speakingNow === "1";
  if (on) {
    document.body.dataset.speakingNow = "1";
    $("frame-header").textContent = STRINGS.frameHead.microphoneYouSpeak;
  } else if (was) {
    delete document.body.dataset.speakingNow;
    const m = $("frame-header-mic");
    if (m) m.style.removeProperty("--mic-scale");
    renderFrameHeader(document.body.dataset.panel);
  }
  renderFrameHead();
}

// Phone frame standard: the ONE head band's function colour,
// derived from this phone's state only -- never the interview role or panel.
// mikro = this phone records; fragen = asker; zeit = setting with nobody on the floor;
// zuhoeren = someone else speaks right now; prompt = must press Speak (same colour as neutral
// for now, its own token); neutral = everything else (waiting, login, prologue).
function headFunction() {
  if (document.body.dataset.speakingNow === "1") return "mikro";
  if (goodbyeActive) return "neutral";
  if (document.body.dataset.mustSpeak === "1") return "prompt";
  const panel = document.body.dataset.panel, step = state.step || "";
  const me = ownPerson();
  const queueSpeaker = speakQueueEvent && speakQueueEvent.speaking;
  const otherSpeaks = !!queueSpeaker && queueSpeaker !== me;
  if (panel === "interview-questions") return "fragen";
  if (panel === "vorstellen") {
    const v = state.vorstellen;
    return v && v.speaking && v.speaking !== me ? "zuhoeren" : "neutral";
  }
  if (step === "sort" || step === "setting") return otherSpeaks ? "zuhoeren" : "zeit";
  if (step === "feedback") return otherSpeaks ? "zuhoeren" : "neutral";
  if (panel === "combined" || panel === "timer" || panel === "now" || panel === "all") {
    return micStatusMode(state.turn) === "recording" ? "zuhoeren" : "neutral";
  }
  return "neutral";
}
function renderFrameHead() {
  document.body.dataset.head = headFunction();
}

function renderRolePrompt() {
  if (rolePromptTimer !== null) { clearTimeout(rolePromptTimer); rolePromptTimer = null; }
  const rp = state.rolePrompt, key = rp && ROLE_PROMPT_KEY[rp.key];
  const el = $("role-prompt");
  if (!key) { el.textContent = ""; return; }
  el.textContent = STRINGS.rolePrompt[key].replace("{role}", rp.role || "");
  if (rp.key === "roleDetected") rolePromptTimer = setTimeout(() => { el.textContent = ""; }, ROLE_DETECTED_MS);
}

// the board panel keeps this row silent -- its
// own #frame-header already reads "Login" and the reference mockup
// shows the band carrying only that word, never a connection/mic/STT aside next to it.
function renderStatus() {
  const text = document.body.dataset.panel === "board" ? ""
    : [connText, micText, STRINGS.stt[state.stt]].filter(Boolean).join(" · ");
  $("status").textContent = text;
}

// The one status
// line at the top of every screen, same wording regardless of which panel is showing --
// statusLine() itself never sees the DOM, this is its only renderer (status-row.js, the same
// component #mic-status-row already uses). `role` mirrors micLines'/questionsLines' own
// resolution of the current/next turn's role label -- this file never looks it up twice.
function renderStatusLine() {
  const turn = state.turn;
  const role = (turn && turn.card && turn.card.label) || (turn && turn.expectedLabel) || "";
  const sl = statusLine(STRINGS, { step: stepOf(state), turn, queue: speakQueueEvent,
    person: ownPerson(), role, sceneState: state.scene && state.scene.state });
  renderStatusRow($("status-line"), { mode: sl.icon, label: sl.text });
}

// --- travelling phone: phone 1 Mic + phone 2 Questions ---
// no "Recording" row/circle -- recording only starts after Speak, and
// the growing mic already shows it; that state renders the row empty (data-mode "", hidden
// by CSS). Paused/Not yet keep their row.
const TURN_STATUS_LABEL = { paused: "statusPaused", not_yet: "statusNotYet" };

function renderMicStatusRow() {
  if (!BUILT.has("interview-mic")) return;
  const raw = micStatusMode(state.turn);
  const mode = raw === "recording" ? "" : raw;
  const key = TURN_STATUS_LABEL[mode];
  renderStatusRow($("mic-status-row"), { mode, label: key ? STRINGS.turn[key] : "", level: micLevelScale });
}

function renderMicLevel(db) {
  if (!canRecord() || !BUILT.has("interview-mic")) return;
  micLevelScale = ringScale(db);
  renderMicStatusRow();
}

// #answer-ring itself (phone 1's OWN ring,
// inside its own interview-mic panel) stays retired -- answers the
// "no timer in the interview" question differently, with the shared #turn-timer-bar below instead
// (every phone of the table, not just this one's own ring). `answerStart`/TIMER_MS stay:
// micLines()'s own overtime calc and renderTurnTimerBar() both still need them.
function renderAnswerRing() {
  if (!BUILT.has("interview-mic")) return;
  $("answer-ring").hidden = true;
}

// Self-introduction round ("Vorstellen"): key points + Speak/Done. Fixed seat
// order -- never speak-queue.js's tap queue -- but
// override 5's own display rule is reused as-is: the own queue position lives on the
// Speak button, never a separate speaker-list block.
// no "Who are you? Tell the others." heading -- not in the
// reference design's own scene, dropped with no replacement (#frame-band/#vorstellen-icon/
// -name already carry the "who" above the points list).
function renderVorstellen() {
  if (!BUILT.has("vorstellen")) return;
  const v = state.vorstellen, me = ownPerson();
  const mine = state.vorstellenPoints && state.vorstellenPoints[me];
  const icon = $("vorstellen-icon");
  if (mine && mine.icon) icon.dataset.icon = mine.icon; else delete icon.dataset.icon;
  $("vorstellen-name").textContent = (mine && mine.given) || "";
  renderFrameBand();   // A fresh vorstellen_points with no panel switch
  // a plain bullet list, no field headings --
  // retires the six-field Steckbrief dt/dl above.
  const points = (mine && mine.points) || [];
  $("vorstellen-points").replaceChildren(...points.map((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  }));
  const btn = $("vorstellen-speak");
  if (!v || !me) {
    btn.hidden = true;
    // leaving the self-introduction round altogether (round over / reconnect elsewhere) ends
    // a still-running reminder the same way leaving any other "your turn" edge does below.
    if (wasVorstellenMine) { yourTurnPulse.stop(); wasVorstellenMine = false; }
    return;
  }
  btn.hidden = false;
  const amSpeaking = v.speaking === me;
  const isCurrent = v.current === me && !amSpeaking;
  // operator extension: EVERY seat's own turn in the
  // round, not only the first, gets the repeating "tap Speak" overlay/sound/vibration -- the
  // same edge-triggered start()/stop() the speak_queue branch below already does via
  // yourTurnCue.update()'s becameMine/leftMine, just detected locally (see wasVorstellenMine's
  // own comment above) since there is no speak_queue event here to read the edge off.
  // `amSpeaking` as the `alreadyActing` flag covers the one edge case where this phone reaches
  // the edge already speaking (a reconnect mid-turn) -- same meaning as isSpeaking(ev, ...)
  // passed to yourTurnPulse.start() below.
  const isMine = amSpeaking || isCurrent;
  // `state.vorstellen` is never cleared on leaving role_finding (the hub's own
  // posture) -- a stale snapshot naming this seat `current` must not re-ignite the pulse
  // once the following cue (and any later one) has started. `pulseIsMine`, not `isMine` itself, drives the edge below, so the
  // button text/state further down (still real vorstellen data, which only ever shows this
  // panel anyway) is untouched.
  const pulseIsMine = isMine && cueAllowsPulse("role_finding");
  if (pulseIsMine && !wasVorstellenMine) {
    yourTurnCue.fire(false); yourTurnPulse.start(amSpeaking, { repeat: true });
    sendClientLog("pulse", { source: "vorstellen", step: stepOf(state) });
  } else if (!pulseIsMine && wasVorstellenMine) { yourTurnPulse.stop(); }
  wasVorstellenMine = pulseIsMine;
  const isDone = v.done.includes(me);
  if (amSpeaking) {
    btn.disabled = false;
    btn.textContent = STRINGS.speakQueue.done;
  } else if (isCurrent) {
    btn.disabled = false;
    btn.textContent = STRINGS.speakQueue.speak;
  } else if (isDone) {
    btn.disabled = true;
    btn.textContent = STRINGS.vorstellen.alreadyDone;
  } else {
    // The fixed order minus whoever is already through or currently holding the mic gives
    // this seat's own place in line (speak-queue.js's speakQueueStatus() is gone,
    // so the position is rendered here) -- the standing phone rule is to
    // check on every cue: the same "You are next"/"You are in
    // line · N" wording the open discussion's speak queue uses, never "On the list".
    const queue = v.order.filter((p) => p !== v.speaking && !v.done.includes(p));
    const pos = queue.indexOf(me);
    btn.textContent = pos === 0 ? STRINGS.speakQueue.youAreNext
      : pos > 0 ? STRINGS.speakQueue.inLine.replace("{n}", String(pos + 1))
      : STRINGS.speakQueue.speak;
    btn.disabled = true;
  }
  btn.dataset.controlState = vorstellenPending ? "running" : btn.disabled ? "locked" : "ready";
  // busy spinner, held until the hub's own `vorstellen` reply (3 s cap, pressVorstellen)
  if (vorstellenPending) btn.dataset.busy = ""; else delete btn.dataset.busy;
  renderFrameHead();
  renderVorstellenRing();
}

// Pattern (same as renderAnswerRing above): a 250 ms tick, separate from the full
// renderVorstellen() rebuild, so the ring's own countdown does not wait for a wire event.
function renderVorstellenRing() {
  if (!BUILT.has("vorstellen")) return;
  const v = state.vorstellen, me = ownPerson();
  const amSpeaking = !!v && v.speaking === me;
  if (amSpeaking && !wasVorstellenSpeaking) vorstellenOwnStart = now();
  wasVorstellenSpeaking = amSpeaking;
  $("vorstellen-ring").hidden = !amSpeaking;
  if (!amSpeaking || vorstellenOwnStart === null || !v.perPersonS) return;
  renderRing($("vorstellen-ring"),
            ringDisplay(vorstellenOwnStart + v.perPersonS * 1000 - now(), v.perPersonS * 1000));
}

function pressVorstellen() {
  const v = state.vorstellen, me = ownPerson();
  if (!v || !me) return;
  const amSpeaking = v.speaking === me;
  const isCurrent = v.current === me && !amSpeaking;
  if (!amSpeaking && !isCurrent) return;   // not this phone's turn -- the button is disabled anyway
  if (!amSpeaking) micGesture("vorstellen");   // mic on inside this tap's own gesture
  else micGestureRelease();
  vorstellenPending = true;
  renderVorstellen();
  if (vorstellenPendingTimer !== null) clearTimeout(vorstellenPendingTimer);
  vorstellenPendingTimer = setTimeout(() => { vorstellenPending = false; renderVorstellen(); }, MIC_PENDING_TIMEOUT_MS);
  yourTurnPulse.tap();   // ends the repeating reminder the moment Speak/Done is actually tapped
  sendControl({ type: amSpeaking ? "vorstellen_done" : "vorstellen_speak", person: me,
               t: now(), id: nextId("vorstellen") });
}

// Following the reference design ("turn" mockup): a red "Microphone" band +
// icon-and-first-name row (never the role title), the one fixed place next to the NAME this
// phone's own recording turn shows -- same #login-band/#login-who pattern already uses,
// shown whenever this phone's own view actually IS "mic" (VIEW routes here only while this
// seat holds the turn, table_views.py seat_panel()), hidden the rest of the time.
const MIC_BAND_TEXT = "● Microphone";   // literal, English regardless of UI language, same
                                        // posture as ASK_HINT_TEXT/the "Your turn" overlay above
function renderMicWho() {
  const band = $("mic-band"), who = $("mic-who"), whoIcon = $("mic-who-icon"), whoName = $("mic-who-name");
  const show = VIEW === "mic";
  band.hidden = who.hidden = !show;
  if (!show) return;
  band.textContent = MIC_BAND_TEXT;
  const icon = (state.seats && Array.isArray(state.seats.icons) && SEAT !== null && state.seats.icons[SEAT - 1]) || "";
  whoIcon.hidden = !icon;
  if (icon) whoIcon.dataset.icon = icon;
  whoName.textContent = givenName(label(ownPerson()));
}

function renderInterviewMic() {
  if (!BUILT.has("interview-mic")) return;
  renderFrameBand();   // A fresh turn (card/person) with no panel switch
  renderMicWho();
  const turn = state.turn, st = turn && turn.state;
  // "Answer {name}'s question" names the asker (the questions
  // phone's person for this round), a given name only -- never her job title.
  const asker = state.questions && PERSONS.includes(state.questions.asker) ? state.questions.asker : null;
  // has the asker already picked a card for THIS round, or is she still
  // choosing -- pickedText() already carries exactly that round match (null otherwise).
  const picked = pickedText(STRINGS, state.picked, state.questions) !== null;
  // overtime is the answerer's own hint now (never the
  // asker's) -- the same answerStart/TIMER_MS clock questionsLines() used to read it from.
  const overtime = answerStart !== null && now() - answerStart >= TIMER_MS;
  const lines = micLines(STRINGS, turn, asker ? givenName(label(asker)) : "", SEAT !== null, picked, overtime);
  const taskEl = $("mic-task");
  taskEl.textContent = lines.task;
  if (lines.tone) taskEl.dataset.tone = lines.tone; else delete taskEl.dataset.tone;
  // ~20s into listening/not_recognised with no
  // recognition yet, the plain listening hint gives way to a short nudge to say who you are.
  const elapsed = listeningSince !== null ? now() - listeningSince : 0;
  const hint = recognitionHintActive(turn, elapsed, HINT_AFTER_MS) ? STRINGS.turn.recognitionHint : lines.hint;
  const hintEl = $("enroll-line");
  hintEl.hidden = !hint;
  hintEl.textContent = hint || "";
  // `card` rides along on lap 1 only -- lap 2+ has nothing new to show here, the
  // role is already known from its own lap-1 turn.
  // "listening" no longer opens the card -- it spoiled
  // the very role the person is about to introduce herself with, in the one window where
  // she is still reading it out loud. "detected"/"not_recognised" are unaffected.
  const showCard = Boolean(turn && turn.card) && (st === "detected" || st === "not_recognised");
  $("role-card").hidden = !showCard;
  if (showCard) {
    // Restructured: the identity band/who-row
    // (object symbol + person name) is now the ONE shared #own-role-line/#frame-header
    // pair outside every panel (renderOwnRoleLine()/renderFrameHeader()) -- #role-card
    // stays the role's own reading material (object word + role title, bio/story), never
    // a second, competing identity row of its own.
    $("role-object").textContent = turn.card.object || "";
    $("role-name").textContent = turn.card.label || "";
    const bio = turn.card.bio || "";
    $("role-bio").textContent = bio;
    $("role-bio").hidden = !bio;
    const story = turn.card.story || "";
    $("role-read-aloud").textContent = story ? STRINGS.turn.readAloud : "";
    $("role-read-aloud").hidden = !story;
    $("role-story").textContent = story;
    $("role-story").hidden = !story;
    $("role-story-end").textContent = story ? STRINGS.turn.storyEnd : "";
    $("role-story-end").hidden = !story;
  }
  // One of the four controlState() states drives
  // the button -- `locked` shows it disabled with its reason next to it (the same #enroll-line
  // the listening/not_recognised hint above already uses, never overwritten when that hint is
  // already showing something) instead of hiding it outright (Start must never be
  // simply absent while it is not yet allowed -- blank reads the same as "nothing to do here").
  // `running` is the instant local tap feedback (micPending), read before the hub answers.
  const b = micButton(turn, { seatMode: SEAT !== null }), btn = $("enroll-done");
  const kind = b.mode === "start" ? "start" : "finish";
  const cs = controlState(kind, { step: stepOf(state), turn, pending: micPending,
    connected: isOpen(), startLocked: state.startLocked, seatMode: SEAT !== null });
  // the stylesheet reads this (alongside data-control-state, set below) to
  // tell the travelling phone's two pinned buttons apart when both are un-hidden at once
  // (#start, the browser mic-permission gesture, is only ever visible while audio is still
  // null) -- a `finish` tap would end a turn nobody locally recorded yet, while a `start`
  // tap never does anything #enroll-done itself would not, so only `finish` (any state) and
  // a locked `start` need to cede the pinned slot back to #start.
  btn.dataset.kind = kind;
  // discussion starts by speaking, not by a tap -- the "Start" mode
  // never renders a control once audio is already running (the page sends turn_start itself,
  // onTurnChange's auto-send); outside that, Start stays visible, never hidden.
  btn.hidden = kind === "start" && !!audio;   // no mic yet: Start is the gesture that opens it
  // while disconnected the button says so itself, instead of the
  // normal Start/Fertig label -- a tap on it is dropped (sendControl), never buffered.
  btn.textContent = cs.state === "locked" && cs.reason === "connecting" ? STRINGS.turn.connecting
    : b.mode === "speak" ? STRINGS.speakQueue.speak   // Speak, same word as in the other steps
    : b.mode === "start" ? STRINGS.turn.start : STRINGS.turn.done;
  btn.disabled = cs.state !== "ready";
  btn.dataset.controlState = cs.state;
  if (micPending) btn.dataset.busy = ""; else delete btn.dataset.busy;
  if (cs.state === "locked" && cs.reason && cs.reason !== "connecting" && !hint) {
    hintEl.hidden = false;
    hintEl.textContent = STRINGS.controlReason[cs.reason] || "";
  }
  renderAnswerRing();
}

// The interviewee's given name (never her job title) and the
// same client-side answer clock phone 1's own ring overruns on (answerStart/TIMER_MS)
// pick the choose-and-ask heading or, once time runs out, the time's-up one.
// The exact wording is fixed and kept out of
// strings.js the same way the "Your turn" overlay text is (that one's own comment, above) --
// a literal, language-independent phrase the card itself pins, not a translated UI string.
const ASK_HINT_TEXT = "Tap the question that you want to choose.";

function renderInterviewQuestions() {
  if (!BUILT.has("interview-questions")) return;
  const name = givenName((state.turn && state.turn.expectedLabel) || "");
  // no more overtime text on the asker's screen -- she tapped
  // her question already (or sees "Ask {label}" with none picked yet) and does nothing on
  // overtime; the question itself stays visible either way, nothing to swap it out for.
  const lines = questionsLines(STRINGS, state.turn, name, SEAT !== null);
  $("questions-announce").textContent = lines.task;
  const asking = lines.mode === "ask";
  const picked = pickedText(STRINGS, state.picked, state.questions) !== null;
  // A fresh clock for THIS round's own question_id -- never ticking at
  // all outside "ask" mode, and gone the instant a pick lands (no second disappearing path
  // needed: askHintShown below already reads `picked`). The same
  // fresh-round reset also clears a previous round's early tap-dismiss.
  const qid = state.questions && state.questions.question_id;
  if (asking && qid !== askHintRoundId) { askHintRoundId = qid; askHintSince = now(); askHintDismissed = false; }
  if (!asking) { askHintRoundId = null; askHintSince = null; askHintDismissed = false; }
  const askHintElapsed = askHintSince !== null ? now() - askHintSince : -1;
  const askHintShown = asking && !picked && !askHintDismissed
    && askHintElapsed >= ASK_HINT_AFTER_MS && askHintElapsed < ASK_HINT_AFTER_MS + ASK_HINT_VISIBLE_MS;
  const hintEl = $("questions-announce-hint");
  // own info toast (#ds-toast.k-info, the same
  // component the reference design's ask screen uses) replaces the earlier plain muted
  // line -- the 0.7 s fade-in itself is a CSS animation keyed off [hidden] (the stylesheet),
  // not a JS-driven opacity transition any more, so showing it is a plain unhide here. The
  // object hand-over hint below (pass_on, `lines.hint`) reuses this same element but stays
  // the plain line it always was -- only the ask-round nudge gets the toast look.
  hintEl.classList.toggle("ds-toast", askHintShown);
  hintEl.classList.toggle("k-info", askHintShown);
  if (askHintShown) {
    hintEl.hidden = false;
    hintEl.textContent = ASK_HINT_TEXT;
  } else {
    hintEl.hidden = !lines.hint;
    hintEl.textContent = lines.hint || "";
  }
  $("questions").hidden = !asking;
  document.querySelector("#panel-interview-questions .picked").hidden = !asking;
}

// tapping the ask-hint toast dismisses it at once,
// the second of its two "disappears" paths (the first is ASK_HINT_VISIBLE_MS on its own).
// A no-op once already dismissed or outside the toast's own round -- re-rendering then would
// just re-hide an already-hidden element.
function dismissAskHint() {
  if (askHintDismissed) return;
  askHintDismissed = true;
  renderInterviewQuestions();
}

// Auto-start while the speak queue auto-advances, gated: only the phone that
// is the mic right now, only with its own audio already running (a fresh phone shows Start,
// the user gesture getUserMedia needs), once per waiting turn.
let autoStartKey = null;
let q3SpeakPromptKey = null;   // the turn whose Speak prompt already fired
function maybeAutoStart() {
  const turn = state.turn, st = turn && turn.state;
  if (!BUILT.has("interview-mic") || VIEW !== "mic" || !audio) return;
  // the hub opens every seat-mode interview turn itself (Go / previous Done,
  // _maybe_auto_start_next_turn); the phone never auto-starts one any more.
  if (SEAT !== null) return;
  // (start-from-desk mode): no phone auto-starts the intro
  // round before the desk's Go, room-wide.
  if (state.startLocked) return;
  if (st !== "ready" && st !== "pass_on") return;
  const key = `${st}|${turn.lap}|${turn.object}|${turn.next_object}`;
  if (key === autoStartKey) return;
  autoStartKey = key;
  const id = nextId("turn"), t = now();
  inputTimes.set(id, t);
  sendControl({ type: "turn_start", t, id });
}

function onTurnChange() {
  const st = state.turn && state.turn.state;
  // a server turn event is the hub's own answer to the tap that is
  // "running" -- clear the local flag the instant one lands, same as any other wire ack.
  micPending = false;
  if (micPendingTimer !== null) { clearTimeout(micPendingTimer); micPendingTimer = null; }
  if (st === "answering" && prevTurnState !== "answering") answerStart = now();
  if (st !== "answering") answerStart = null;
  // Started on first entry, cleared the moment the
  // turn leaves listening/not_recognised -- a role confirmed on the next lap gets its own
  // fresh clock, never the previous lap's leftover elapsed time.
  if (RECOGNITION_HINT_ENTRY.has(st) && !RECOGNITION_HINT_ENTRY.has(prevTurnState)) listeningSince = now();
  if (!RECOGNITION_HINT_ENTRY.has(st)) listeningSince = null;
  // the speak queue auto-advances on its own -- the mic phone sends
  // turn_start the moment a turn newly enters "start" mode (ready, or pass_on handing the
  // phone to whoever is next), with no operator action between the Done press and this.
  // A phone whose mic never started (no tap yet -- mobile
  // browsers only open getUserMedia from a user gesture) must not auto-start the turn; it
  // shows Start instead, and that tap opens the mic and sends turn_start (pressEnrollDone).
  if (st !== prevTurnState && (st === "ready" || st === "pass_on")) {
    // in seat mode the hub sends `turn` (pass_on) BEFORE the
    // view_state that moves the mic to the next seat -- the old seat, still VIEW "mic" with
    // audio on, auto-started the next person's turn on a phone whose mic was never opened.
    // Seat phones decide after the view switch has landed; the travelling phone at once.
    if (SEAT === null) maybeAutoStart(); else setTimeout(maybeAutoStart, 400);
  }
  prevTurnState = st;
  // the interviewee gets sound + vibration + "Press Speak" (pulsing Speak, repeated
  // in the notice rhythm) once per turn while the hub holds the mic closed for this seat.
  const t297 = state.turn;
  const speakKey = t297 ? `${t297.lap}|${t297.person}|${t297.object}` : null;
  if (SEAT !== null && VIEW === "mic" && t297 && t297.mic_open === false
      && micStatusMode(t297) === "recording" && !state.startLocked) {
    if (speakKey !== q3SpeakPromptKey) {
      q3SpeakPromptKey = speakKey;
      yourTurnCue.fire(false); yourTurnPulse.start(false, { repeat: true });
      sendClientLog("pulse", { source: "q3_speak", step: stepOf(state) });
    }
  } else if (q3SpeakPromptKey !== null && !(t297 && t297.mic_open === false && micStatusMode(t297) === "recording")) {
    if (t297 && t297.mic_open === true) yourTurnPulse.tap(); else yourTurnPulse.stop();
    q3SpeakPromptKey = null;
  }
  // the hub auto-opens the first turn (answering) on Go; when this seat already
  // held the "mic" view from no fresh view_state arrives, so nothing resumed the paused
  // track or opened a closed one -- the running turn itself does it now, no tap.
  if (SEAT !== null && VIEW === "mic" && micStatusMode(state.turn) === "recording" && recordWanted()) {
    if (audio) syncAudioGate(); else if (!micRefusedLatch) start();
  } else if (audio) {
    syncAudioGate();                 // the turn is not (or no longer) live -- suspend
  }
  if (SEAT !== null) { showPanel(); renderBoard(); }   // the board leaves as soon as `ready` does
  // Phone 4 Now: the turn contract's own interviewee, kept alongside the old round
  // model's `interviewee` (set by onRound() from state.questions) -- whichever source is
  // actually live drives renderNow(); nowShowCurrent() gates the turn-driven one on the
  // actual answering phase, the round model has no such sub-phase to gate on.
  const who = state.turn && PERSONS.includes(state.turn.person) ? state.turn.person : null;
  if (who !== null) interviewee = who;
  renderInterviewMic();
  renderMicStatusRow();
  renderInterviewQuestions();
  renderNow();
  renderTimerRing();
  renderTurnTimerBar();   // an immediate show/hide, not just the 250 ms tick
  renderStatusLine();
  renderMicResume();     // a `turn` landing on a reload with no audio yet
}

function renderMicPending() {
  renderInterviewMic();
  if (SEAT !== null) renderBoard();
}

async function pressEnrollDone() {
  const b = micButton(state.turn, { seatMode: SEAT !== null });
  sendClientLog("tap", doneTapFields(state.turn));   // logged even when disabled -- that is the point
  // micButton()'s own `disabled` is a pure function of the server's turn
  // state, which has not moved yet the instant this tap lands -- `micPending` is the one
  // flag that actually covers the window up to the hub's reply, so a second/third tap in
  // that window needs its own check here, not just b.disabled.
  if (b.disabled || micPending) return;
  // Immediate feedback ("people expect something to happen right after the
  // tap"): show running at once, before start()'s own await or the hub's reply -- cleared
  // again on every early return below, so a refused mic never leaves the control stuck.
  micPending = true;
  renderMicPending();
  // Live test finding: pressStart() above
  // ends the pulse the instant its own tap lands -- this button's Start/Done tap never did,
  // so yourTurnPulse stayed `active` (its button-pulse class never cleared) past a Done that
  // should have ended it just as completely as a Start does. Since then, the
  // button-pulse state also carries a live 5 s repeat timer -- without this same real tap()
  // every other action button gets, the repeat would keep firing past a Done that already
  // ended the turn.
  yourTurnPulse.tap();
  if (micPendingTimer !== null) clearTimeout(micPendingTimer);
  micPendingTimer = setTimeout(() => { micPending = false; renderMicPending(); }, MIC_PENDING_TIMEOUT_MS);
  // Start was pressable with the mic still off (separate
  // "Mic on" button) -- the turn then recorded nothing. This button now switches the mic
  // on first (same user gesture, so the browser permission prompt is allowed) and only
  // acts on the turn once audio actually runs. This is generalised from
  // Start alone to Done too: a reload lands straight into a live Done (mode "done", the
  // turn already past "ready"), same dead mic, same fix.
  if (b.mode === "speak") {
    // Speak = the user gesture -> mic on (path), then the hub flips the
    // turn to mic_open and this button becomes Done.
    micGesture("q3speak");
    const sid = nextId("turn"), st = now();
    inputTimes.set(sid, st);
    sendControl({ type: "turn_speak", t: st, id: sid });
    return;
  }
  if (b.mode === "done") {
    // Done is pressable in every speaking state, also with no audio --
    // it closes the turn first; a dead mic never holds the turn open.
    micGestureRelease();
  } else if (VIEW === "mic" && !audio) {
    await start();
    if (!audio) { micPending = false; renderMicPending(); return; }   // refused/no mic: start() already shows why
  }
  const id = nextId("turn"), t = now();
  inputTimes.set(id, t);
  sendControl({ type: b.mode === "start" ? "turn_start" : "turn_done", t, id });
}

function renderTimer() {
  const el = $("timer");
  if (!BUILT.has("timer")) return;
  const r = timerDisplay(STRINGS, Boolean(state.questions), stepOf(state), roundStart + TIMER_MS - now());
  if (el.textContent !== r.text) el.textContent = r.text;
  if (r.overrun) el.dataset.overrun = "1"; else delete el.dataset.overrun;
}

// Phone 3/5: "ring (no digits) at the top" -- the same per-turn answering
// countdown phone 1's own #answer-ring shows (answerStart/TIMER_MS), just on this panel
// too, hidden whenever nobody is currently answering. The passive-view
// combined) shows the identical ring at #combined-ring -- same data, a second target id,
// never a second computation.
// ditto -- no visible ring on phone 3/5 during the interview either.
function renderTimerRing() {
  if (!BUILT.has("timer") && !BUILT.has("combined")) return;
  if (BUILT.has("timer")) $("timer-ring").hidden = true;
  if (BUILT.has("combined")) $("combined-ring").hidden = true;
}

// A fixed PERSONS.length row list, built once by BUILDERS.timer/combined/setting-check
// (phone 3/5, passive-view combined, and setting-check):
// talk share on every phone now, not only phone 3/5).
function buildTalkShareRows(listId) {
  const ol = $(listId);
  for (const p of PERSONS) {
    const li = document.createElement("li");
    li.className = "talk-share-row";
    li.dataset.person = p;
    li.appendChild(document.createElement("span")).className = "talk-share-name";
    li.appendChild(document.createElement("span")).className = "talk-share-bar";
    li.appendChild(document.createElement("span")).className = "talk-share-pct";
    ol.appendChild(li);
  }
}

// Phone 3 (timer) spec: "a person appears only once detected... others are
// empty dot placeholders; share counts from detection." Always PERSONS.length rows (built
// once in buildTalkShareRows()), so detection never reshuffles the layout. The shared
// discussion screen's own panel dropped this
// five-row list in favour of just the caller's own two bars -- rendered separately below,
// same source data, no second computation.
function renderTalkShare() {
  if (!BUILT.has("timer") && !BUILT.has("setting-check")) return;
  const rows = talkShareRows(state.talkShare, state.people);
  // the combined (listener) panel no longer carries a talk-share
  // list at all -- only #panel-timer's own (phone 3/5, outside the listener view).
  for (const [listId, panel] of [["talk-share-list", "timer"]]) {
    if (!BUILT.has(panel)) continue;
    const ol = $(listId);
    rows.forEach((r, i) => {
      const li = ol.children[i];
      if (r.detected) li.dataset.detected = "1"; else delete li.dataset.detected;
      // A row for a person appears only
      // once she is recognised -- no nameless 0% row sitting there looking like an error.
      // The row itself keeps its fixed seat slot (ol.children[i] above), so detection still
      // never reshuffles the list; it only stops being hidden.
      li.hidden = !r.detected;
      li.querySelector(".talk-share-name").textContent = r.detected ? r.label : "";
      li.querySelector(".talk-share-bar").style.setProperty("--share", String(r.share));
      li.querySelector(".talk-share-pct").textContent = r.detected ? `${Math.round(r.share * 100)}%` : "";
    });
  }
  // the words spoken by a speaker this panel shows no bar for
  // (unmapped/Anonymous) -- a small grey note next to the bars (the combined panel has no
  // counterpart element yet).
  const unassigned = talkShareUnassignedWords(state.talkShare);
  const note = $("talk-share-unassigned");
  if (note) {
    note.hidden = unassigned <= 0;
    if (unassigned > 0) note.textContent = STRINGS.talkShare.unassigned.replace("{words}", String(unassigned));
  }
  // The shared discussion screen's own panel shows just the caller's own share and the
  // group's fair-split average, no list of the other four, no minutes, no percent. Both
  // bars sit at 0 before any talk_share event, or for a seat whose own person is not yet
  // known (ownTalkShare() returns null for either).
  if (BUILT.has("setting-check")) {
    // The fair-split average is 1/N over the PRESENT seats
    // (ringSize, the same count boardRows()/boardStart() already show "N of ringSize"
    // from), not a fixed 1/PERSONS.length -- ownTalkShare() itself falls back to that
    // old baseline when seats isn't known yet.
    const presentCount = state.seats && state.seats.ringSize;
    const own = ownTalkShare(state.talkShare, state.people, ownPerson(), presentCount);
    $("setting-check-talk-share-average-bar").style.setProperty("--share", String(own ? own.average : 0));
    $("setting-check-talk-share-you-bar").style.setProperty("--share", String(own ? own.own : 0));
  }
}

// Phones 1 and 3 show a ring instead of any 'Block ends in'/mm:ss text.
// No block-countdown event exists -- hintRingFrac() derives a
// drained fraction from the staged setting_hint level (table-state.js), full before the
// first hint arrives. #panel-mic is only ever reached during sort/setting now (views.js),
// so this is safe to call unconditionally once that panel is built.
function renderMicBlockRing() {
  if (!BUILT.has("mic")) return;
  const frac = hintRingFrac(state.settingHint);
  renderRing($("mic-block-ring"), { frac, overtime: false, nearEnd: frac <= 0.25 });
}

// the seat-taken panel's own text, re-run on every seat_taken view_state
// (onHubEvent), not only the first time the panel is built -- a tab can see "busy" and
// later "reclaimed" (or vice-versa) without ever leaving this view.
function renderSeatTaken() {
  if (!BUILT.has("seat-taken")) return;
  $("seat-taken-title").textContent = STRINGS.seatTaken.title.replace("{n}", String(SEAT));
  $("seat-taken-body").textContent = seatTakenReason === "reclaimed"
    ? STRINGS.seatTaken.reclaimedBody : STRINGS.seatTaken.busyBody;
}

// "Try again" re-sends this seat's hello on the open socket -- the same
// message connect()'s onopen already sends, so a resolved conflict (the other tab/browser
// closed, or the desk released the seat) is granted exactly like a fresh page load would be.
function retrySeatHello() {
  sendControl(helloMsg("auto"));
}

// Phone 4 Now, introduction: "nothing about the person while
// she introduces herself... from the first answer: current person on top with her live
// bullets". Under the turn contract that is gated by nowShowCurrent(); the old round model
// (no `turn` events at all) has no such introducing/answering split, so it keeps showing its
// interviewee unconditionally.
function renderNow() {
  if (!BUILT.has("now") && !BUILT.has("combined")) return;
  const showCurrent = state.turn ? nowShowCurrent(state.turn) : Boolean(interviewee);
  const current = showCurrent ? interviewee : null;
  const st = current ? state.people[current] : null;
  const displayName = current ? nowLabel(STRINGS, current, state.people, state.turn) : STRINGS.introNow;
  // No live transcript anywhere on a
  // seat phone any more -- the old "current words" line (st.interim || st.words)
  // is dropped with it, not replaced. What stays, and now actually grows during the answer
  // instead of only at its end: the bullets, confirmed ones plus the live interim
  // preview, concatenated -- never reordered, never dropped mid-answer.
  // the live preview source is bullets_live's interimBullets (the complete
  // current note, replacing in place), not bullet_interim's st.interim array any more --
  // the server stopped sending bullet_interim, so that array always
  // stayed empty and live bullets never appeared while speaking. setBulletList() itself
  // needs no change (its own comment anticipated exactly this swap).
  const bulletItems = st ? [...st.bullets, ...st.interimBullets] : [];
  if (BUILT.has("now")) {
    $("now-name").textContent = displayName;
    setBulletList($("now-bullets"), current, bulletItems);
    renderNowOthers($("now-others"), current);
  }
  // The combined panel's who-speaks-now header names the
  // turn's person as soon as the hub names one -- "is next"/"introduces themselves" show
  // with no bullets yet, unlike #panel-now's displayName above, which stays the plain
  // STRINGS.introNow placeholder through the whole introduction (unchanged rule
  // for the rotating "now" phone). Only the bullets below stay gated by showCurrent.
  if (BUILT.has("combined")) {
    const roleLabel = interviewee ? currentRoleLabel(state.turn, state.people, interviewee) : "";
    // "Speaking now" labels this headline as the person
    // CURRENTLY being interviewed -- never shown while nobody is (STRINGS.introNow already
    // reads as a phase name, not a person, so no qualifier belongs next to it).
    $("combined-now-label").textContent = interviewee ? STRINGS.speakingNow : "";
    $("combined-now-name").textContent = interviewee ? givenName(roleLabel) : STRINGS.introNow;
    $("combined-now-job").textContent = interviewee ? jobPart(roleLabel) : "";
    $("combined-now-doing").textContent = interviewee ? nowDoing(STRINGS, state.turn) : "";
    setRoleIcon($("combined-now-icon"), interviewee);
    setBulletList($("combined-now-bullets"), current, bulletItems);
    renderNowOthersOneLine($("combined-now-others"), interviewee);
  }
}

// the same five icon-object-N.svg marks the board/speak-queue
// already mask in by person slot (table-state.js boardRows()/speak-queue.js
// speakQueueDotIcon()) -- reused here rather than inventing a second per-role icon system.
// `person` outside PERSONS (including null/no current interviewee) clears the icon.
function setRoleIcon(el, person) {
  const i = PERSONS.indexOf(person);
  if (i < 0) { delete el.dataset.icon; return; }
  el.dataset.icon = `object-${i}`;
}

// classic FLIP (First/Last/Invert/
// Play) for `container`'s direct children -- `update()` does the normal DOM rebuild
// (reorder/add/remove rows), then every row still present afterwards glides from its old
// position to its new one instead of jumping; a brand-new row (nothing to FLIP from) glides
// in from a fixed small offset above instead, the same direction "Already spoke" already
// sits in below "Speaking now". Skipped under prefers-reduced-motion -- "no animation",
// not merely a CSS override of one (the file-wide reduced-motion rule in the stylesheet would
// neutralize the transition anyway, but this skips the whole measurement/inline-style step).
const FLIP_ENTER_PX = 12;
function flipRows(container, update) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) { update(); return; }
  const before = new Map([...container.children].map((el) => [el, el.getBoundingClientRect().top]));
  update();
  for (const el of container.children) {
    const prevTop = before.get(el);
    if (prevTop !== undefined) {
      const dy = prevTop - el.getBoundingClientRect().top;
      if (!dy) continue;                      // unmoved: leave any still-running glide alone
      el.classList.remove("combined-row-flip");
      el.style.transform = `translateY(${dy}px)`;
    } else {
      el.classList.remove("combined-row-flip");
      el.style.opacity = "0";
      el.style.transform = `translateY(-${FLIP_ENTER_PX}px)`;
    }
    requestAnimationFrame(() => {
      el.classList.add("combined-row-flip");
      el.style.transform = "";
      el.style.opacity = "";
    });
  }
}

// "below small cards of the persons who already answered (2-3 top bullets each)".
function renderNowOthers(box, current) {
  const rows = answeredOthers(state.people, current);
  for (const row of rows) {
    let sec = box.querySelector(`[data-person="${row.person}"]`);
    if (!sec) {
      sec = document.createElement("section");
      sec.className = "now-other";
      sec.dataset.person = row.person;
      sec.appendChild(document.createElement("h4"));
      sec.appendChild(document.createElement("ul"));
      box.appendChild(sec);
    }
    sec.querySelector("h4").textContent = row.label || label(row.person);
    const ul = sec.querySelector("ul");
    ul.replaceChildren();                           // capped at 2-3 bullets, never grows past that
    for (const b of row.bullets) ul.appendChild(document.createElement("li")).textContent = b;
  }
  for (const sec of [...box.children]) {             // e.g. someone who just became "current" again
    if (!rows.some((r) => r.person === sec.dataset.person)) sec.remove();
  }
}

// / (2/5/6): the combined panel's own "Already spoke"
// block -- one row per person, icon + name on top, her own bullets below. Ordered by most
// recent answer first (answeredOthersAccumulated(), never seat/PERSONS order) and carrying
// EVERY round's notes, newest round first (contract cap enforced inside that function, not
// re-sliced here) -- #now-others/renderNowOthers() above, #panel-now's own card grid, keeps
// answeredOthers()'s older PERSONS-order/flat-cap behaviour untouched; this is the one
// caller of the new function. flipRows() glides a row to its new position whenever the
// order above changes, instead of jumping.
function renderNowOthersOneLine(ul, current) {
  const rows = answeredOthersAccumulated(state.people, current, 2);
  $("combined-others-label").hidden = rows.length === 0;
  flipRows(ul, () => {
    for (const row of rows) {
      let li = ul.querySelector(`[data-person="${row.person}"]`);
      if (!li) {
        li = document.createElement("li"); li.dataset.person = row.person;
        const head = li.appendChild(document.createElement("div"));
        head.className = "combined-row";
        head.appendChild(document.createElement("i")).className = "combined-role-icon";
        head.appendChild(document.createElement("strong")).className = "combined-other-name";
        li.appendChild(document.createElement("ul")).className = "combined-other-bullets";
      }
      setRoleIcon(li.querySelector(".combined-role-icon"), row.person);
      li.querySelector(".combined-other-name").textContent = row.label || label(row.person);
      const inner = li.querySelector(".combined-other-bullets");
      inner.replaceChildren();
      for (const b of row.bullets) inner.appendChild(document.createElement("li")).textContent = b;
      ul.appendChild(li);        // (re)place at the end -- rows iterate in final, newest-first order
    }
    for (const li of [...ul.children]) {               // e.g. someone who just became "current" again
      if (!rows.some((r) => r.person === li.dataset.person)) li.remove();
    }
  });
}

function scrollToInterviewee() {
  if (!BUILT.has("all")) return;
  for (const sec of document.querySelectorAll("#panel-all [data-person]")) {
    if (sec.dataset.person === interviewee) sec.dataset.current = "1"; else delete sec.dataset.current;
  }
  const sec = interviewee && document.querySelector(`#panel-all [data-person="${interviewee}"]`);
  if (sec && document.body.dataset.panel === "all") sec.scrollIntoView({ behavior: "smooth", block: "start" });
}

// The picked question's text is
// shown on every phone's own `.picked` line (the interviewee's, and the other listeners',
// smaller) -- pickedText() resolves the own-question control to its fixed label, never a
// card's text. A reload re-sends the same `picked` event from the hub's connect snapshot
// (the server), so this needs no state of its own beyond `state.picked`.
// The ANSWERER's own line (#mic-picked) is the one exception --
// answererPickedText() shows nothing for an own-question pick instead of that fixed label,
// so it is set separately from the generic loop below, which now skips it.
// (reverses an earlier reduction): the picked question shows on ALL
// five phones -- the listeners (#combined-picked under "Listening", and the timer/now/all
// panels' own.picked lines) get the answerer's resolution (card text, or the recognised
// own_question_text, nothing before it is recognised), smaller (the stylesheet.picked).
function renderPicked() {
  const text = pickedText(STRINGS, state.picked, state.questions);
  const matchesRound = state.picked && state.questions && state.picked.question_id === state.questions.question_id;
  document.body.dataset.picked = matchesRound ? state.picked.option_id : "";
  // no "Chosen question:" label any more -- the question text
  // itself is the line (own question-card look; STRINGS.picked, the old label, retired).
  const newText = text !== null ? text : "";
  const micText = answererPickedText(STRINGS, state.picked, state.questions);
  const micLine = micText !== null ? micText : "";
  // the asker's line and the answerer's own #mic-picked (which
  // answererPickedText() blanks for an own-question pick) are set separately.
  const targets = [[document.querySelector("#panel-interview-questions .picked"), newText],
                   [$("mic-picked"), micLine]];
  for (const el of document.querySelectorAll(
    "#combined-picked, #panel-timer .picked, #panel-now .picked, #panel-all .picked")) {
    targets.push([el, micLine]);
  }
  for (const [el, t] of targets) {
    if (!el) continue;
    // The question "arrives" (@keyframes arrive) the moment a
    // line that was empty first shows text -- never replayed on a later re-render that
    // still names the same pick.
    const arriving = t && !el.textContent;
    el.textContent = t;
    if (arriving) {
      el.classList.remove("arrive-in");
      void el.offsetWidth;    // force reflow so re-adding the class restarts the animation
      el.classList.add("arrive-in");
    }
  }
  // Once the round's own pick is confirmed, every OTHER
  // suggestion fades out and collapses -- only the chosen card stays. pick()'s own
  // optimistic card.dataset.picked="1" (set on tap, before the hub answers) is superseded
  // here by the server-confirmed state, the same canonical-wins posture as everywhere else.
  const box = $("questions");
  if (box) {
    for (const card of box.querySelectorAll(".card")) {
      if (matchesRound) card.dataset.picked = card.dataset.qid === state.picked.option_id ? "1" : "0";
      else delete card.dataset.picked;
    }
  }
}

// --- prologue: staged wait with the group's setting, never a spinner ---
function renderSetting(show) {
  const qs = state.setting && Array.isArray(state.setting.questions) ? state.setting.questions : [];
  $("prologue-setting").hidden = !show || qs.length === 0;
  $("prologue-setting-title").textContent = STRINGS.prologue.settingTitle;
  const ol = $("prologue-setting-list");
  ol.replaceChildren();
  for (const q of qs) {
    const li = document.createElement("li");
    const qText = document.createElement("span");
    qText.className = "setting-q-text";
    qText.textContent = q.text;
    const area = document.createElement("span");
    area.className = "setting-answer-area";
    answerTexts(STRINGS.prologue, q).forEach((item, i, all) => {
      const span = document.createElement("span");
      span.className = "setting-answer";
      span.textContent = item.text;
      if (item.empty) span.dataset.empty = "1";
      if (i < all.length - 1) span.dataset.revised = "old";
      area.appendChild(span);
    });
    li.append(qText, area);
    ol.appendChild(li);
  }
}

// the table's poster above the prologue. The hub answers
// /table/NN/poster only once the poster record is ok, so the phone retries every 5 s
// while the prologue step runs and keeps the image hidden until it loads (never broken).
// `posterShownKey` (table-state.js's posterReleaseKey)
// replaces the old one-shot `posterShown` boolean -- a later release (a new version, e.g.
// after a withdraw+edit) changes the key, so tryPoster() re-probes instead of staying
// stuck on the first image it ever loaded. renderPrologue() alone decides whether the
// loaded image is actually shown, together with the prologue text.
let posterTimer = null, posterShownKey = null;
// `posterFailStart` is this phone's own first-failure timestamp
// for the CURRENT key, reset on a fresh key (a new release) and on success -- see
// posterFailed() below. onerror never calls renderPrologue() itself (the comment on the
// "prologue"() BUILT entry below is explicit: tryPoster() is not idempotent against being
// called outside its own retry chain) -- it only refreshes the placeholder's own
// [data-poster] in place, same minimal touch renderPosterSlot() does.
let posterFailStart = null, posterProbeKey = null;
function wantPoster() {
  const step = stepOf(state);
  return step === "prologue" || step === "release" || step === "feedback";
}
// no `status failed`/timeout signal reaches phones today -- the hub mic_off
// event carries only the poster's own title status (mic_off.py _payload()), never the
// image's own generation status, and the /poster endpoint 404s identically whether the
// image is still pending or has failed for good (the hub _poster_response). ASSUMPTION: a
// fixed span of continuous probe failures for the same release is this phone's own stand-in
// "reasonable terminal failure state" -- the retry loop itself keeps running regardless (a
// late poster still cross-fades in normally the moment a probe finally succeeds).
const POSTER_FAIL_MS = 2 * 60 * 1000;
function posterFailed() {
  return posterFailStart !== null && now() - posterFailStart >= POSTER_FAIL_MS;
}
function tryPoster() {
  const key = posterReleaseKey(state.release);
  if (key === null || key === posterShownKey || !wantPoster() || !document.getElementById("prologue-poster")) return;
  if (key !== posterProbeKey) { posterProbeKey = key; posterFailStart = null; }
  const img = $("prologue-poster");
  const probe = new Image();
  probe.onload = () => {
    // size the slot from the poster's own proportions (the generator's poster is not 5:9), so
    // the card shows the whole image; the 5:9 placeholder holds only until the size is known
    const slot = document.getElementById("prologue-poster-slot");
    if (slot && probe.naturalWidth > 0 && probe.naturalHeight > 0) {
      slot.style.setProperty("--poster-ratio", `${probe.naturalWidth} / ${probe.naturalHeight}`);
    }
    img.src = probe.src; posterShownKey = key; posterFailStart = null; renderPrologue(); };
  probe.onerror = () => {
    if (posterFailStart === null) posterFailStart = now();
    if (!posterTimer) posterTimer = setTimeout(() => { posterTimer = null; tryPoster(); }, 5000);
    const slot = document.getElementById("prologue-poster-slot");
    if (slot && !slot.hidden) slot.dataset.poster = posterFailed() ? "failed" : "loading";
  };
  probe.src = `poster?t=${encodeURIComponent(TOKEN)}&r=${Date.now()}`;
}
// the slot shows once the prologue text itself is ready AND a
// poster is actually expected (a release happened, posterReleaseKey() non-null) -- same
// posture as the old `!(p && posterShownKey !== null)` gate this replaces, just widened to
// also show the placeholder while the image has not loaded (or has failed) yet, instead of
// nothing at all. [data-poster] drives the look (the stylesheet): "ready" cross-fades in the
// real image, "failed" fades the placeholder out with the slot's own height still reserved
// (the text never moves up to fill the gap), anything else (no attribute at all
// yet) is the shimmer.
function renderPosterSlot(p) {
  const slot = document.getElementById("prologue-poster-slot");
  if (!slot) return;
  const show = !!p && posterReleaseKey(state.release) !== null;
  slot.hidden = !show;
  if (show) slot.dataset.poster = posterShownKey !== null ? "ready" : posterFailed() ? "failed" : "loading";
}
// The "new version" offer/back-link, shared by renderPrologue's
// two BUILT.has blocks below -- `prefix` picks the panel's own elements (buildVersionOffer
// built them under the same prefix).
function renderVersionOffer(prefix) {
  $(`${prefix}-new-version`).hidden = !state.prologuePending;
  const changed = state.prologuePending && state.prologuePending.whatChanged;
  const wc = $(`${prefix}-what-changed`);
  wc.hidden = !changed;
  wc.textContent = changed ? STRINGS.prologue.whatChanged.replace("{a}", changed) : "";
  $(`${prefix}-show-previous`).hidden = !state.prologuePrevious;
}

// Writing scene (exempt from the usual skin rules; retires the static list). `makeMem` is
// prologue-make.js's own lifecycle record (null until this page's first relevant render);
// `makeBuiltSince` is the `since` the ds-make body was last built for, so a cycle's own
// steps/chips/lines are built exactly once, never rebuilt on every poll. Both reset to their
// initial values on a page reload -- the reconnect-no-replay guard lives entirely in
// advanceMakeScene() itself (prologue-make.js), nothing new here.
let makeMem = null, makeBuiltSince = null, makeBuiltLap = null;
function renderWritingScene() {
  const st = state.scene ? state.scene.state : "";
  const now = Date.now();
  makeMem = advanceMakeScene(makeMem, st, now);
  const visible = makeMem.phase === "writing" || makeMem.phase === "leave";
  $("prologue-steps").hidden = !visible;
  $("ds-make").classList.toggle("leave", makeMem.phase === "leave");
  if (visible) {
    $("ds-make-heading").textContent = STRINGS.prologue.writingHeading;
    $("ds-make-sub").textContent = st === "late" ? STRINGS.prologue.writingLate : STRINGS.prologue.writingSub;
    // The choreography below finishes well under WRITE_MS and must
    // keep looping for as long as the model keeps taking, never freeze in its finished
    // state -- `lap` (one per WRITE_MS) rebuilds the SAME scene from scratch on every new
    // lap, held fixed during "leave" (makeBuiltLap stays whatever it last was, same spirit
    // as makeBuiltSince) so the brief fade-out is never interrupted by a fresh rebuild.
    const lap = makeMem.phase === "writing" ? writingLap(makeMem.since, now) : makeBuiltLap;
    if (makeBuiltSince !== makeMem.since || makeBuiltLap !== lap) {
      makeBuiltSince = makeMem.since;
      makeBuiltLap = lap;
      const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
      // No wall terms, no bullet chips -- steps + lines only.
      buildWritingBody($("ds-make-body"), STRINGS.prologue.making, [], now - makeMem.since - lap * WRITE_MS, reduced);
    }
  }
  return makeMem.phase;
}

// ("Rolle finden"): the own role card, reusing the {label,object,bio,
// story} shape _turn_payload()'s own card already carries (the hub) -- gated on the
// panel actually being built (BUILT.has), same guard as every other panel renderer here.
// Header text: the greeting above the
// role text uses the person's `given` (the person's first name) -- `label` (the role's
// "given · short" job title) is #frame-who's own job, via renderFrameBand() above,
// never a second line repeating it inside the panel.
function renderRoleFinding() {
  renderFrameHeaderIcon();
  renderFrameBand();   // A fresh role_finding_card with no panel switch
  if (!BUILT.has("role-finding")) return;
  const card = state.roleFindingCard;
  if (card && roleFindingStart === null) roleFindingStart = now();   // the panel's own drain-bar t0
  $("role-finding-greeting").textContent =
    STRINGS.rolle.greeting.replace("{name}", (card && card.given) || "");
  const bio = (card && card.bio) || "";
  $("role-finding-bio").textContent = bio;
  $("role-finding-bio").hidden = !bio;
  const story = (card && card.story) || "";
  $("role-finding-story").textContent = story;
  $("role-finding-story").hidden = !story;
  renderRoleFindingProgress();
}

// (reference design's own "act" slot): a draining bar with no
// digits, same --ring-frac/[data-overtime].drain-bar contract #vorstellen-ring/
// #turn-timer-bar already use, over the phase's own planned length -- wall.js's
// masterTimerMinutes().role_finding (3 min), the one duration this phase is already
// planned around, not a second number invented here. `roleFindingStart` is this phone's
// own first-render timestamp (set once in renderRoleFinding() above, never reset by a
// reconnect replay of the same card) since the hub sends phones no phase_started_at_ms at
// all today (wall.py/the layout data-only) -- a local t0 is the minimal, correct fix for a phone-
// only progress bar, same posture as #vorstellen-ring's own vorstellenOwnStart.
const ROLE_FINDING_MS = 3 * 60 * 1000;
let roleFindingStart = null;
function renderRoleFindingProgress() {
  const el = $("role-finding-progress");
  if (!el) return;
  el.hidden = roleFindingStart === null;
  if (roleFindingStart === null) return;
  renderRing(el, ringDisplay(roleFindingStart + ROLE_FINDING_MS - now(), ROLE_FINDING_MS));
}

// the object's own symbol
// (the hub role_finding_card.icon, icon_for_object() -- same object_icons.json mapping the
// waiting board/ "Vorstellen" already use) sits beside #frame-header instead of a text
// line on #panel-role-finding. #frame-header lives outside every.panel, set once -- this is the one thing that DOES change with the panel switch,
// gated on the panel actually showing being "role-finding" (itself, never any
// other step): called from showPanel (every panel/step switch, the "vorstellen"
// event included) and from renderRoleFinding() (a fresh role_finding_card with no panel
// switch riding along).
function renderFrameHeaderIcon() {
  const icon = $("frame-header-icon");
  const card = state.roleFindingCard;
  const show = document.body.dataset.panel === "role-finding" && card && card.icon;
  if (show) icon.dataset.icon = card.icon; else delete icon.dataset.icon;
}

// The step-independent band (#frame-band/#frame-who)
// generalizes #login-band/#login-who and #feedback-live-band/-who's own "phase word +
// symbol + name" shape onto the four phases that had no band at all -- role-finding,
// vorstellen, interview-mic (lap 1's own answerer phone) and setting-check.
// Called from showPanel() (every panel switch), from each of those four panels' own render
// function (a data change with no panel switch riding along) and -- only -- from the
// speak_queue handler (onHubEvent(), the band word/icon/mic there depend on who currently
// holds the floor). The band now carries the SAME role-coloured
// icon + name every other panel here already does (ROLE_COLORS[SEAT-1], login-line.js --
// matching the reference design's own iconHTML(p, sz, ROLES[p][1]), never the shared --accent
// every other .login-who-icon on this page uses), plus the live mic level (#frame-who-mic,
// the SAME [data-mic="level"] machinery #own-role-line's own icon uses, micLevelIconEls()
// above) once isSpeaking() names this seat -- replacing the old pulsing placeholder a prior
// card put here before the discussion band had an object/name of its own to show.
function renderFrameBand() {
  // Phone frame standard: the phase-word band is gone (the head band
  // carries the word, once); what stays is ONE who row under the head on EVERY panel --
  // object icon in the seat's role colour + first name, never "Name · Role".
  const panel = document.body.dataset.panel;
  const band = $("frame-band"), who = $("frame-who"), icon = $("frame-who-icon"),
    name = $("frame-who-name"), mic = $("frame-who-mic");
  const seatIcon = (state.seats && Array.isArray(state.seats.icons) && SEAT !== null
    && state.seats.icons[SEAT - 1]) || "";
  let iconId = seatIcon, nameText = "";
  if (panel === "role-finding") {
    const card = state.roleFindingCard;
    iconId = (card && card.icon) || seatIcon;
    nameText = (card && card.given) || "";
  } else if (panel === "vorstellen") {
    const mine = state.vorstellenPoints && state.vorstellenPoints[ownPerson()];
    iconId = (mine && mine.icon) || seatIcon;
    nameText = (mine && mine.given) || "";
  } else if (panel === "board") {
    const gate = boardMicGate(state.seats, state.seatsLogin, SEAT);
    nameText = (gate && gate.ownName) || "";
  }
  if (!nameText && SEAT !== null && PERSONS.includes(ownPerson()) && state.people[ownPerson()]
      && state.people[ownPerson()].name) nameText = label(ownPerson());
  // the hub's role_names carry the bare role short ("Visitor"), so
  // every panel on this fallback (prologue, discussion, feedback, ...) showed symbol + role with no name.
  // The seat's own given name (seats.names, the same roles.*.json source the board's
  // "Hello <name>" reads) joins it in the "given · short" shape the header already shows.
  const ownGiven = (SEAT !== null && state.seatsLogin && Array.isArray(state.seatsLogin.names)
    && state.seatsLogin.names[SEAT - 1]) || "";
  if (nameText && ownGiven && !nameText.includes(" · ") && nameText !== ownGiven
      && panel !== "role-finding" && panel !== "vorstellen" && panel !== "board") {
    nameText = `${ownGiven} · ${nameText}`;
  }
  band.hidden = true;
  band.textContent = "";
  who.hidden = SEAT === null || !nameText;
  icon.hidden = !iconId;
  if (iconId) icon.dataset.icon = iconId; else delete icon.dataset.icon;
  icon.style.backgroundColor = (SEAT !== null && ROLE_COLORS[SEAT - 1]) || "";
  name.hidden = !nameText;
  name.textContent = nameText;
  mic.hidden = true;
}

function renderPrologue() {
  tryPoster();
  const st = state.scene ? state.scene.state : "";
  document.body.dataset.sceneState = st || "";
  if (BUILT.has("prologue")) {
    const makePhase = renderWritingScene();
    // Writing scene: while the scene itself is still playing
    // (or fading out), it is the ONLY thing on the panel -- the status line, the late/failed
    // hint and the setting recap must not leak in underneath it. "failed" never reaches
    // "writing"/"leave" (advanceMakeScene only reacts to waiting/late), so today's failed
    // behaviour (setting list + hint) is untouched by this.
    const sceneVisible = makePhase === "writing" || makePhase === "leave";
    $("prologue-state").hidden = sceneVisible;
    // once ready, the heading shows the poster's own title
    // (the server's title() call, carried here via the `mic_off` event) in place
    // of the generic "Your prologue" -- but only once that call itself reports "ok";
    // absent, empty, or any other title_status falls back to STRINGS.sceneState unchanged.
    $("prologue-state").textContent = (st === "ready" && state.posterTitleStatus === "ok" && state.posterTitle) || STRINGS.sceneState[st] || "";
    // The writing scene's own 9.5s floor + fade can still be running after scene_state has
    // already flipped to "ready" -- the text only ever appears once advanceMakeScene() agrees
    // (makePhase === "ready"), never straight off the wire state.
    const p = makePhase === "ready" ? state.prologue : null;
    $("prologue-text").hidden = !p;
    // the poster slot shows only together with the prologue text,
    // never before it -- a placeholder while the image itself has not loaded yet (tryPoster()
    // above may well have finished earlier, thanks to the early gewinner.json trigger), the
    // real image once it has (renderPosterSlot() above).
    renderPosterSlot(p);
    if (p) {
      // (Transitions <= 300 ms, no filter:blur): word-by-word reveal is a plain
      // data-in toggle, never inline style -- see prologue-words.js. Reduced motion is
      // read once here and gates the stagger itself, not only the CSS. `seenVersion` is this phone's own sessionStorage record, read once
      // before any element renders, so every element of THIS version's render agrees on
      // whether it has already been shown.
      const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
      const version = state.prologueVersion;
      const seenKey = prologueSeenKey(state.scene && state.scene.startedAt);
      const seenVersion = sessionLoad(seenKey);
      revealPrologueOnce($("prologue-narration"), p.narration || "", version, seenVersion, reduced);
      const box = $("prologue-lines");
      box.replaceChildren();
      // one uniform shape per dialogue line -- NAME in capitals
      // (CSS text-transform, never a rewritten word), the role in parentheses small + thin,
      // then the spoken text at the narration's own size; no bold anywhere. The speaker
      // label is "given · short" (prologue_input.role_label) or the bare short: split once
      // here, the bare short stays the name with no parenthesis.
      for (const l of p.lines || []) {
        const el = document.createElement("div");
        el.className = "prologue-line";
        el.dataset.role = l.role || "";
        const given = givenName(l.role || ""), job = jobPart(l.role || "");
        const name = document.createElement("p");
        name.className = "prologue-line-name";
        const who = document.createElement("span");
        who.className = "prologue-line-who";
        who.textContent = given || l.role || "";
        name.append(who);
        if (given && job) {
          const role = document.createElement("span");
          role.className = "prologue-line-role";
          role.textContent = `(${job})`;
          name.append(" ", role);
        }
        const text = document.createElement("p");
        text.className = "prologue-line-text";
        el.append(name, text);
        box.appendChild(el);
        // l.verbatim (prologue_check.render()): a list of [start, end) character ranges
        // into l.text for each verified »...« span, absent on older payloads -- never a
        // boolean (the original premise that it is a boolean was wrong here).
        revealPrologueOnce(text, l.text || "", version, seenVersion, reduced, undefined, l.verbatim || []);
      }
      if (version != null) sessionStore(seenKey, String(version));
      // p.ending is "…" when the table agent closed the text with that mark (see render()
      // in prologue_check.py), never truncated content -- the release quote below shows the same
      // words with no mark at all. A bare "…" (its own paragraph, then glued onto the last line)
      // both read as cut-off text to an independent viewer; a written-out caption states the intent instead, and stays off the quoted
      // dialogue so the two renderings of the same line match word for word.
      $("prologue-ending").textContent = p.ending ? STRINGS.prologue.endsHere : "";
    }
    $("prologue-hint").hidden = sceneVisible;
    $("prologue-hint").textContent = st === "late" ? STRINGS.prologue.late : st === "failed" ? STRINGS.prologue.failed : "";
    renderSetting(!sceneVisible && (st === "waiting" || st === "late" || st === "failed"));
    renderVersionOffer("prologue");
  }
  if (BUILT.has("prologue-timer")) {
    // "failed": the heading "Your beginning" next to "Try again" read as contradictory (as if
    // the prologue were ready) with no text explaining what happened -- phone 3 has no hint
    // paragraph the way panel-prologue does. One explanatory sentence replaces the heading
    // instead: "The prologue did not arrive this time.
    // Your setting is your beginning." -- one message, one button, no juxtaposition.
    $("prologue-timer-state").textContent = st === "failed" ? STRINGS.prologue.failed : (STRINGS.sceneState[st] || "");
    // #prologue-timer-hint (85c7053): phone 3 also gets the late/failed explanation that phones
    // 2/4/5 show via #prologue-hint -- independent sibling feature, kept alongside the
    // -timer-state wording change above (both touch the same BUILT.has("prologue-timer") block).
    $("prologue-timer-hint").textContent = st === "late" ? STRINGS.prologue.late
      : st === "failed" ? STRINGS.prologue.failed : "";
    $("prologue-retry").hidden = st !== "failed";
    renderVersionOffer("prologue-timer");
  }
}

// --- release: phone 3 `timer` holds the control, phones 2/4/5 the status line ---
function quoteLine(quote) {
  return `${STRINGS.release.onWall} ${STRINGS.prologue.quote.replace("{a}", quote)}`;
}

function renderReleaseStatus(st, r) {            // phones 2, 4, 5 (panel "prologue")
  if (!BUILT.has("prologue")) return;
  const status = $("release-status"), quote = $("release-quote");
  const hasQuote = st === "released" && r && r.quote;
  status.hidden = !releaseStatusVisible(r);      // auto mode: no status block 
  status.textContent = st === "released" ? STRINGS.release.done
    : st === "withdrawn" ? STRINGS.release.withdrawn : "";
  quote.hidden = !hasQuote;
  quote.textContent = hasQuote ? quoteLine(r.quote) : "";
}

function renderReleaseTimer(st, r) {             // phone 3 (panel "prologue-timer")
  if (!BUILT.has("prologue-timer")) return;
  const status = $("release-timer-status"), quote = $("release-timer-quote");
  const hasQuote = st === "released" && r && r.quote;
  $("release-button").hidden = st !== "available";
  status.hidden = st === "none";
  status.textContent = st === "available" ? STRINGS.release.ask
    : st === "released" ? STRINGS.release.done
    : st === "withdrawn" ? STRINGS.release.withdrawn : "";
  quote.hidden = !hasQuote;
  quote.textContent = hasQuote ? quoteLine(r.quote) : "";
}

function renderRelease() {
  const r = state.release, st = r ? r.state : "none";
  if (prevReleaseState !== null && st !== prevReleaseState
      && (prevReleaseState === "released" || prevReleaseState === "withdrawn")
      && (st === "released" || st === "withdrawn")) {
    releaseLockUntil = now() + RELEASE_LOCK_MS;
  }
  prevReleaseState = st;
  document.body.dataset.release = st;
  document.body.dataset.releaseMode = (r && r.mode) || "";
  renderReleaseStatus(st, r);
  renderReleaseTimer(st, r);
}

function appendItems(ul, items) {                // add, never rebuild
  for (let i = ul.children.length; i < items.length; i++) {
    const li = document.createElement("li");
    li.textContent = items[i];
    ul.appendChild(li);
  }
}

// Revised scope (overriding the append-only scope
// below it): a growing-bullets panel shows a person's CURRENT full note, replaced in place
// on every update, diffed BY POSITION -- a bullet unchanged at its position is left alone
// (no re-animation: the arrive animation only plays on a freshly inserted node), a changed
// position gets a fresh node (so it fades in like any newly appended bullet), and a
// position past the new length is dropped. The old renderGrowingBullets only ever grew
// (appendItems) or, on shrink, rebuilt everything -- so a same-count update (a finalized
// answer revising wording without changing the bullet count) silently left stale text on
// screen; this fixes that too.
// the server's `bullets_live {person, answer_id, bullets, final}`
// now carries exactly this shape -- the speaker's complete current note, replacing in place.
// The source feeding this is renderNow()'s own bulletItems = confirmed bullets (st.bullets)
// concatenated with the live preview (st.interimBullets, table-state.js's bullets_live case),
// exactly the one-line swap this comment anticipated -- this function itself needs no change.
// the diffing itself now goes through item-diff.js's renderItemDiff()
// instead of a one-off position-diff loop -- same "diffed by position" look (the key folds
// the position INTO itself, `${i}:${text}`, so an unchanged position+text is untouched and a
// changed one gets a fresh node, same as before), now safe against a full rebuild and with
// item-diff.js's own order reconciliation keeping a mid-list edit in place rather than
// jumping to the end. A plain growing-notes list has no confirmed/rejected/replaced
// semantics of its own, so every bullet is simply state "new" ("if setBulletList
// currently only ever appends, that's fine").
function setBulletList(ul, person, items) {
  if (ul.dataset.person !== (person || "")) { ul.replaceChildren(); ul.dataset.person = person || ""; }
  renderItemDiff(ul, items.map((text, i) => ({ key: `${i}:${text}`, text, state: "new" })));
}

function renderList(id, items) {
  appendItems($(id).querySelector("ul"), items);
  if (items && items.length) $(id).hidden = false;    // never a heading with nothing under it
}

// --- Sort+Setting discussion screen (supersedes the old
// contrast-pairs/setting-check split; one block, no
// Next in between): every phone shares one screen now -- the W-questions as a calm list,
// never ticked, never reordered, plus the staged hint banner and the talk-share list. Both
// the "sort" and "setting" steps route here (views.js SORT_SETTING) -- there is no Next
// between them any more, so unlike the retired per-phase panels these render functions
// never need a phase/caption of their own.

// Reason:, evaluation: ticks caused frustration ("we said that, why
// isn't it ticked?") -- never implement an answered/ticked state on this screen again.

// Scope correction (overriding the old
// catalogue/evaluator split): the catalogue and the continuous evaluator are now ONE screen -- every row's own
// answers render directly under its own question (item-diff.js's renderItemDiff(), diffed
// by key, never a rebuild), never a separate "summary" block. A row with nothing confirmed
// yet just pulses (.needs-answer below); that pulse is the ONLY "not yet answered" cue --
// never a text marker (evaluation: ticks/markers caused frustration,
// "we said that, why isn't it ticked?" -- carried forward into this merge). The lead text
// itself switches, once, from the question-intro to the "From what I heard, you answered
// ..." as soon as the FIRST answer is confirmed -- not the hub old minute-12 view.prompt
// gate, which this merge retires along with the separate block it used to gate.
let _discIntroSwapped = false;

// (prologue-words.js's own precedent): no `style.filter`/`style.transition` of its
// own in table.js -- a plain data attribute only, the stylesheet owns the opacity/transition
// (#discussion-catalogue-intro's own rule already uses the SAME --motion-appear token on
// both halves, out and in, same as textSwap()'s own shared default timing).
// the swapped-in text (summaryLabel) is a different length
// than the one it replaces, so this delayed textContent change is itself a late layout
// change dispatch()'s own fitPanelToScreen() call never sees (it already ran and returned
// long before this timeout fires) -- measured leaving a stale --scale sized for the OLD
// text, ~20-30 px taller than the real settled state on several devices. Re-fit right here,
// the one place that actually knows the height just changed.
function swapDiscussionIntro(el, text) {
  const { out } = textSwap();
  el.dataset.textSwap = "out";
  setTimeout(() => {
    el.textContent = text;
    delete el.dataset.textSwap;
    fitPanelToScreen();
  }, out.durationMs);
}

function renderDiscussionEval() {
  // step-gated read on top of table-state's own reset on
  // leaving "sort" -- the list never shows discussion material outside that step.
  const view = discussionEvalVisible(state.step, state.discussionEval);
  const list = $("discussion-catalogue-list");
  list.classList.toggle("busy", !!(view && view.busy));    // shimmer while an eval is in flight
  if (!view) return;                                         // nothing to show at all yet

  let anyConfirmed = false;
  for (const row of view.rows) {
    // There is no confirmation step any more --
    // an open candidate (op "new") counts as an answer at once, same as a (legacy) confirmed one.
    const answered = row.bold.length + row.open.length > 0;
    if (answered) anyConfirmed = true;
    const li = list.querySelector(`[data-w="${row.w}"]`);
    if (!li) continue;                           // defensive: the catalogue always builds first
    // The open marker the pulse hangs on. The pulse class itself
    // (.needs-answer) is renderDiscussionPulse()'s alone (cue clock, minute 12).
    li.toggleAttribute("data-w-open", !answered);
    // confirmed (bold) + rejected (struck, W-13: stays visible forever) + a replace op's
    // superseded answer (its own look, never folded into "rejected") --
    // every open candidate too, since there is no confirmation step (an answer shows the
    // moment the evaluator recognises it; the pulse above stays the only "not yet" cue).
    const items = [
      ...row.bold.map((t) => ({ key: `${row.w}:confirmed:${t}`, text: t, state: "confirmed" })),
      // every recognised answer shows immediately behind its W-question.
      ...row.open.map((t) => ({ key: `${row.w}:open:${t}`, text: t, state: "new" })),
      ...row.struck.map((t) => ({ key: `${row.w}:rejected:${t}`, text: t, state: "rejected" })),
      ...row.replaced.map((r) => ({
        key: `${row.w}:replaced:${r.text}`,
        text: `${r.text} (${STRINGS.discussion.replacedMarker})`,
        state: "replaced",
      })),
    ];
    renderItemDiff(li.querySelector(".w-catalogue-answers"), items);
  }

  renderDiscussionPulse();
  if (anyConfirmed && !_discIntroSwapped) {
    _discIntroSwapped = true;
    swapDiscussionIntro($("discussion-catalogue-intro"), STRINGS.discussion.summaryLabel);
  }
}

// The seven-question catalogue (merged with the evaluator),
// visible for the whole "sort" step -- built once (static
// content, never ticked/reordered), then only hidden/shown on a step change. Each row
// gets its own empty answers list up front (renderDiscussionEval() fills it) and starts
// out needing an answer (pulsing) -- the natural "nothing confirmed yet" state, true even
// before the first discussion_eval event has ever arrived.
function renderDiscussionCatalogue() {
  const section = $("discussion-catalogue");
  section.hidden = !discussionCatalogueVisible(state.step);
  if (section.dataset.built) return;
  section.dataset.built = "1";
  $("discussion-catalogue-intro").textContent = STRINGS.discussion.intro;
  const list = $("discussion-catalogue-list");
  // ONE line per question, the "– explanation" clause directly behind the bold
  // question text, not its own smaller second line any more
  // -- "**Who is in the scene?** – The characters and their
  // quirks" as a single paragraph, approved wording still verbatim in
  // strings.js/strings.en.js, split here only so the W-word itself can be <b>.
  const EXPLAIN_SEP = " – ";
  for (const row of discussionCatalogueRows(STRINGS)) {
    const li = document.createElement("li");
    li.dataset.w = row.w;
    li.toggleAttribute("data-w-open", true);   // no pulse class before minute 12
    const sepAt = row.text.indexOf(EXPLAIN_SEP);
    const lead = sepAt < 0 ? row.text : row.text.slice(0, sepAt);
    const explain = sepAt < 0 ? "" : row.text.slice(sepAt + EXPLAIN_SEP.length);
    const leadRest = lead.startsWith(row.label) ? lead.slice(row.label.length) : ` ${lead}`;
    const main = li.appendChild(document.createElement("p"));
    main.className = "w-catalogue-text";
    const word = main.appendChild(document.createElement("b"));
    word.className = "w-catalogue-word";
    word.textContent = row.label;
    main.appendChild(document.createTextNode(leadRest));
    // ONE line per question, the
    // explanation right behind it ("**Who** is in the scene? – The characters ..."), same
    // " – " the wording uses -- an inline span, never its own row.
    if (explain) {
      const sub = main.appendChild(document.createElement("span"));
      sub.className = "w-catalogue-explain";
      sub.textContent = EXPLAIN_SEP + explain;
    }
    li.appendChild(document.createElement("ul")).className = "w-catalogue-answers";
    list.appendChild(li);
  }
}

// No pulse at all in
// the discussion's first 12 minutes; from minute 12, only a W-question with no answer
// pulses (one with an answer, never). The deadline is state.discMin12AtMs, the hub's own
// cue-clock value (actual_start_ms of the cue, the SAME clock the desk countdown
// reads) -- never the `discussion_eval.prompt` flag, which only tracks
// whether an evaluation has actually RUN, not where the cue clock stands. A tick, same
// cheap-poll pattern as updateScrollCue() below: the deadline must flip the moment it
// passes even with no other wire event around it (nobody may be speaking right at minute
// 12), so this cannot wait for a dirty-view re-render the way every other row here does.
function renderDiscussionPulse() {
  const list = $("discussion-catalogue-list");
  if (!list || !list.children.length) return;
  const past = typeof state.discMin12AtMs === "number" && now() >= state.discMin12AtMs;
  const rows = (state.discussionEval && Array.isArray(state.discussionEval.rows)) ? state.discussionEval.rows : [];
  const answered = new Set(rows.filter((row) => (row.bold && row.bold.length) || (row.open && row.open.length))
                               .map((row) => row.w));
  for (const li of list.children) {
    li.classList.toggle("needs-answer", past && !answered.has(li.dataset.w));
  }
}
setInterval(renderDiscussionPulse, 1000);

function renderSettingCheckRing() {
  if (!BUILT.has("setting-check")) return;
  const frac = hintRingFrac(state.settingHint);
  renderRing($("setting-check-ring"), { frac, overtime: false, nearEnd: frac <= 0.25 });
}

function renderSettingHintBanner() {
  if (!BUILT.has("setting-check")) return;
  const banner = hintBanner(state.settingHint);
  const el = $("setting-check-hint");
  // A one-line toast, not a persistent banner -- it
  // hides itself after HINT_TOAST_MS even if state.settingHint never changes again (the
  // backend only sends a fresh event at the next staged level, minutes later).
  clearTimeout(hintToastTimer);
  el.hidden = !banner;
  if (banner) {
    el.textContent = banner.text;
    el.dataset.level = String(banner.level);
    hintToastTimer = setTimeout(() => { el.hidden = true; }, HINT_TOAST_MS);
  } else {
    delete el.dataset.level;
  }
}

function renderPerson(p) {
  if (!BUILT.has("all")) return;
  const st = state.people[p];
  if (!st) return;
  $(`name-${p}`).textContent = label(p);
  // #panel-all is the operator's own all-roles overview, not a seat phone in seat mode --
  // out of the "no live transcript on a seat phone" rule (see the table.html doc comment),
  // so its words line stays. bullet_interim stopped being
  // sent (by the server), so st.interim (its legacy array) is always empty
  // now -- the words line degrades to st.words, same fallback shape as before, just never
  // fed by interim any more. Bullets use the same replace-in-place preview as renderNow()
  // (setBulletList, confirmed + live bullets_live note), not the grow-only appendItems: an
  // append-only list here would leave a stale live bullet on screen after bullets_live
  // replaces it, the same fix, just for the "all" panel too.
  $(`words-${p}`).textContent = st.interim.length ? st.interim.join(" ") : st.words;
  setBulletList($(`bullets-${p}`), p, [...st.bullets, ...st.interimBullets]);
}

// /2 (reversing points 1/2 after the dress
// Questions were repeated across sets, the asker never saw the text before asking,
// listeners sometimes could not hear it): 2 proposed cards + the "Own question" control,
// askerCards() caps the real cards at 2 even though the deck still deals 3. A tap sends
// the existing `pick` control (pick(), the hub/table_views.valid_pick already handle both
// a real card id and the own-question sentinel) -- the following Next still does the
// actual advance either way (nobody taps, Next still works unchanged).
function renderQuestions() {
  const q = state.questions, box = $("questions");
  if (!BUILT.has("interview-questions") || !q) return;
  box.dataset.qid = q.question_id || "";
  box.replaceChildren();
  // once the asker has picked (a real card or "own question") for
  // THIS round, the other options disappear -- "Only one question per round" replaces the
  // whole card list, never a second tap target next to it.
  if (askerHasPicked(state.picked, q)) {
    const p = document.createElement("p");
    p.id = "questions-one-per-round";
    p.textContent = STRINGS.questionsPhone.onePerRound;
    box.appendChild(p);
    return;
  }
  for (const c of askerCards(q)) {
    const card = document.createElement("article");
    card.className = "card";
    card.dataset.qid = c.id;
    if (c.own) card.dataset.own = "1";
    const txt = document.createElement("p");
    txt.textContent = c.own ? STRINGS.ownQuestion : c.text;
    card.append(txt);
    card.addEventListener("click", () => pick(c.id, card));
    box.appendChild(card);
  }
}

function button(id, text, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  if (id) b.id = id;
  b.textContent = text;
  b.addEventListener("click", onClick);
  return b;
}

function heading(text) {
  const h = document.createElement("h3");
  h.textContent = text;
  return h;
}

// The "new version" offer, built once per panel like
// #prologue-retry above, never present in table.html. `prefix` scopes the three elements
// to this panel ("prologue" for phones 2/4/5, "prologue-timer" for phone 3); renderPrologue()
// toggles them from state.prologuePending/state.prologuePrevious.
function buildVersionOffer(prefix, panelId) {
  const nv = button(`${prefix}-new-version`, STRINGS.prologue.newVersion, acceptNewPrologueVersion);
  nv.hidden = true;
  const wc = document.createElement("p");
  wc.id = `${prefix}-what-changed`;
  wc.hidden = true;
  const back = button(`${prefix}-show-previous`, STRINGS.prologue.backToPrevious, showPreviousPrologueVersion);
  back.hidden = true;
  $(panelId).append(nv, wc, back);
}

// --- build: only the panels this view can reach ---
const BUILDERS = {
  // This panel is now only ever reached during sort/setting (views.js SORT_SETTING) --
  // intro/interview use "interview-mic" below, prologue/release/feedback use "prologue".
  // this (speaking) seat builds no ticker any more -- its own copy
  // (blockTranscript/#mic-block-transcript-strip) was removed from table.html.
  mic() {
    $("listening").textContent = STRINGS.listening;
    renderMicBlockRing();
  },
  // intro/interview's own travelling mic panel -- distinct
  // from the generic "mic" panel above, which only sort/setting reach now.
  // No live transcript on this seat either, so no
  // strip is built here any more -- #transcript-strip/#transcript-label were
  // removed from table.html. This (speaking) seat builds
  // no ticker any more -- its own copy (micTranscript/#transcript-strip) was removed from
  // table.html.
  "interview-mic"() {
    $("enroll-done").addEventListener("click", pressEnrollDone);
    setInterval(renderAnswerRing, 250);
    // No event fires when the ~20s elapses, so the
    // hint needs its own tick, same pattern as renderAnswerRing's above.
    setInterval(renderInterviewMic, 250);
    renderInterviewMic();
    renderMicStatusRow();
  },
  // intro/interview's own Questions panel, gating when the
  // three question cards (#questions) show at all. There is no tap-to-pick any more, plain text cards only; a 250 ms tick
  // (mirroring renderAnswerRing()) catches the client-side timeout with no new wire event.
  "interview-questions"() {
    installSwipe($("questions"));
    setInterval(renderInterviewQuestions, 250);
    // the cards themselves too -- the round's `questions` event usually lands BEFORE
    // the view_state that builds this panel (Go broadcasts it first; a reload gets it on
    // connect, ahead of the seat hello's view_state), and renderQuestions() was a no-op then.
    renderQuestions();
    renderInterviewQuestions();
  },
  // Phone 3/5: ring + talk-share list, added ahead of the pre-existing
  // #timer/#next/.picked block (operator-advance control, kept as-is --
  // "the operator can advance from outside").
  timer() {
    // A short bold heading -- this phone has no task of its own
    // during the interview, the operator's Next below is an outside control, not hers.
    $("timer-task").textContent = STRINGS.phoneTask.timer;
    $("panel-timer").insertBefore(button("next", STRINGS.interview.nextQuestion, pressNext),
                                   $("panel-timer").querySelector(".picked"));
    $("talk-share-title").textContent = STRINGS.talkShare.title;
    $("talk-share-label").textContent = STRINGS.talkShare.label;
    for (const p of PERSONS) {
      const li = document.createElement("li");
      li.className = "talk-share-row";
      li.dataset.person = p;
      li.appendChild(document.createElement("span")).className = "talk-share-name";
      li.appendChild(document.createElement("span")).className = "talk-share-bar";
      li.appendChild(document.createElement("span")).className = "talk-share-pct";
      $("talk-share-list").appendChild(li);
    }
    setInterval(renderTimer, 250);
    setInterval(renderTimerRing, 250);
    renderTimer();
    renderTimerRing();
    renderTalkShare();
  },
  now() {
    // Same reasoning as the timer phone -- nothing to do here.
    $("now-task").textContent = STRINGS.phoneTask.now;
    renderNow();
  },
  // Passive-view combined mode: one merged view for the three
  // passive seats, replacing the timer/now/all rotation -- ring+talk-share
  // (BUILDERS.timer above) and the who-speaks-now block (BUILDERS.now) side by side on
  // #combined-*, kept live by the same render functions (renderTimerRing/renderTalkShare/
  // renderNow), never a second data path. The transcript
  // strip this panel used to build here is gone -- the listening seats show no live transcript
  // any more, and neither does the
  // recording seat (#panel-interview-mic's own strip was removed too) -- no live
  // transcript on any seat phone at all now.
  combined() {
    // this panel is only ever reached by one of the passive
    // seats (views.js panelFor(), "combined" never routes to the asker/answerer) -- the
    // band reads "Listening" unconditionally, set once here, same as timer()/now()'s own
    // static phoneTask heading above.
    // no "Talk share" on a listener's own panel any more -- her
    // notes list (#combined-now-bullets/#combined-now-others, already built above) is the
    // last element now, "notes instead" of the five-row talk-share bars.
    $("combined-task").textContent = STRINGS.combinedTask;
    $("combined-others-label").textContent = STRINGS.alreadySpoke;
    setInterval(renderTimerRing, 250);
    renderTimerRing();
    renderTalkShare();
    renderNow();
  },
  // a seat QR card scanned while the seat is already held (view_state
  // view="seat_taken") -- own panel, reached via views.js panelFor like "combined" above,
  // never the picker. Seat number is fixed for the whole page (SEAT); the body text
  // depends on `seatTakenReason`, updated on every such view_state (even if this panel
  // was already showing, onHubEvent below).
  "seat-taken"() {
    $("seat-taken-retry").textContent = STRINGS.seatTaken.tryAgain;
    $("seat-taken-retry").addEventListener("click", retrySeatHello);
    renderSeatTaken();
  },
  all() {
    $("terms").prepend(heading(STRINGS.termsTitle));
    $("terms").hidden = true;            // renderList() reveals the heading once the first item arrives
    for (const p of PERSONS) {
      const sec = document.createElement("section");
      sec.className = "person";
      sec.dataset.person = p;
      const name = button(`name-${p}`, label(p), () => tapName(p));
      name.className = "name";
      const words = document.createElement("p");
      words.id = `words-${p}`;
      words.className = "words";
      const ul = document.createElement("ul");
      ul.id = `bullets-${p}`;
      sec.append(name, words, ul);
      $("people").appendChild(sec);
    }
  },
  // Role-finding panel ("Rolle finden"): static markup already in table.html, nothing to
  // wire -- just render whatever card already arrived (role_finding_card can beat
  // adoptView()'s own builder call, order not guaranteed, same posture as every other
  // panel here). The progress bar's own 250 ms tick, same
  // pattern as "interview-mic"/"vorstellen"'s renderAnswerRing/renderVorstellenRing above.
  "role-finding"() {
    renderRoleFinding();
    setInterval(renderRoleFindingProgress, 250);
  },
  prologue() {
    buildVersionOffer("prologue", "panel-prologue");
    renderPrologue();
    renderRelease();
    // The writing scene's 9.5s floor + fade keep running on their own
    // clock even with no new wire event (scene_state can flip to "ready" once and nothing
    // else arrives for seconds) -- a plain poll, same idiom as renderAnswerRing/
    // renderTimerRing elsewhere in this file. Edge-triggered: renderPrologue() itself (poster,
    // text reveal, hint, version offer) only runs again when the phase actually changed, never
    // on every tick -- tryPoster() is not idempotent against being called every 250ms.
    setInterval(() => {
      const before = makeMem ? makeMem.phase : null;
      renderWritingScene();
      if (makeMem.phase !== before) renderPrologue();
    }, 250);
  },
  "prologue-timer"() {
    const b = button("prologue-retry", STRINGS.prologue.retry, () => pressButton("write_scene", b));
    b.dataset.prologueRetry = "1";
    b.hidden = true;                               // only after `failed` (no dead control)
    $("panel-prologue-timer").appendChild(b);
    buildVersionOffer("prologue-timer", "panel-prologue-timer");
    // Spec section "Prologue / Release / Feedback": no withdraw path on the
    // phones, unconditionally -- not only in --release-mode auto. No "release-withdraw"
    // / "release-again" control exists here any more.
    const rb = button("release-button", STRINGS.release.button, () => pressRelease("release", rb));
    rb.classList.add("next");                   // the one primary action on this panel
    rb.hidden = true;
    rb.dataset.releaseControl = "1";
    $("panel-prologue-timer").append(rb);
    renderRelease();
  },
  // Sort+Setting, phone 3: ring + staged hint banner (the W-checklist that used to
  // build here is gone -- the seven-W catalogue, built separately by
  // renderDiscussionCatalogue(), replaces it). Talk share on every
  // phone now, not only phone 3/5 -- same title/label/row wiring timer() does, otherwise
  // renderTalkShare() finds an empty list with no row to index into.
  "setting-check"() {
    setInterval(renderSettingCheckRing, 250);
    renderSettingCheckRing();
    renderSettingHintBanner();
    // Own two-bar talk share, no five-row list.
    $("setting-check-talk-share-title").textContent = STRINGS.talkShare.own.title;
    $("setting-check-talk-share-average-label").textContent = STRINGS.talkShare.own.average;
    $("setting-check-talk-share-you-label").textContent = STRINGS.talkShare.own.you;
    renderTalkShare();
  },
  // Self-introduction panel ("Vorstellen"): Speak/Done + the own ring's 250 ms tick, same
  // pattern as "interview-mic"'s renderAnswerRing above.
  "vorstellen"() {
    $("vorstellen-speak").addEventListener("click", pressVorstellen);
    setInterval(renderVorstellenRing, 250);
    renderVorstellen();
  },
};

function buildRecorder() {                       // exists only on the mic view (recording guard)
  const s = button("start", STRINGS.start, pressStart);   // busy + tap guard
  s.hidden = true;                               // shown once the hub grants the mic
  const r = document.createElement("p");
  r.id = "mic-refused";
  r.textContent = STRINGS.micRefused;
  r.hidden = true;
  // outside any one panel -- intro/interview no longer show panel-mic,
  // so mic-permission grant/refusal needs a seam every step reaches (this still
  // applies regardless of which panel happens to be current).
  $("mic-grant").append(s, r);
}

// Builds every panel this view can reach, once, however it got here (an explicit
// view at join, the hub's answer to "auto", or a later push). Idempotent:
// safe to call again on a live reassignment without duplicating built DOM.
function adoptView(view) {
  const changed = view !== VIEW;
  VIEW = view;
  document.body.dataset.view = view;
  const reach = panelsFor(view);
  // Narrowed scope: "mic" is only ever reached during
  // sort/setting (views.js SORT_SETTING) -- that one phone also builds the shared
  // "setting-check" discussion screen, shown alongside its own ring (showPanel()), never
  // instead of it. Every other view already reaches "setting-check" directly (SORT_SETTING),
  // so this never builds the recording panel on a phone that is not the mic view.
  if (reach.includes("mic")) reach.push("setting-check");
  for (const p of reach) {
    if (!BUILT.has(p)) { BUILT.add(p); BUILDERS[p](); }
  }
  if (canRecord() && !recorderBuilt) { buildRecorder(); recorderBuilt = true; }
  showPanel();
  renderMic();
  if (BUILT.has("interview-mic")) renderMicWho();
  renderStatus();
  renderStatusLine();   // a fresh view needs the status line before any hub event lands
  renderMicResume();    // the view_state naming "mic" can itself be the reload's own
                          // reconnect, ahead of (or instead of) any fresh `turn` event
  return changed;
}

function startAs(view) {                         // an explicit view: the picker, long-press, or a stored/URL choice
  manualOverride = true;
  store(VIEW_KEY, view);
  adoptView(view);
  keepAwake();
  connect();                                     // never a hello without a view
}

function startAuto() {                           // no stored/URL view: let the hub assign the job
  document.body.dataset.view = "auto";
  renderStatus();
  keepAwake();
  connect();
}

function overrideView(view) {                    // manual override, reachable only via the long-press menu
  manualOverride = true;
  store(VIEW_KEY, view);
  sendControl(helloMsg(view));                    // the hub's reply reaches adoptView() via onHubEvent
}

function buildPicker() {
  if (pickerBuilt) return;
  pickerBuilt = true;
  const box = $("panel-pick");
  const h = document.createElement("p");
  h.textContent = STRINGS.pickTitle;
  box.appendChild(h);
  for (const v of VIEWS) {
    const b = button(`choose-view-${v}`, STRINGS.views[v], () => { overrideView(v); closePicker(); });
    b.dataset.view = v;
    box.appendChild(b);
  }
}

function openPicker() {                          // long-press on #status: never shown in the normal flow
  buildPicker();
  for (const sec of document.querySelectorAll(".panel")) sec.hidden = true;
  $("panel-pick").hidden = false;
  document.body.dataset.panel = "pick";
}

function closePicker() {
  showPanel();                                   // restores the current step/view panel, hides panel-pick too
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && VIEW) keepAwake();
  // Back in the foreground,
  // pre-check the login track. A dead one (ended track / closed or interrupted context) is
  // pre-armed: the turn start then shows the tap hint at once instead of a silent resume.
  if (document.visibilityState === "visible" && audio) {
    if (micTrackDead()) {
      if (!micStale) {
        micStale = true;
        sendClientLog("mic", { action: "stale_on_visible", state: audio.ctx.state });
      }
      if (recordWanted()) micResumeFail("visible", { dead: 1 });
    } else if (recordWanted() && audio.ctx.state !== "running") {
      resumeAudio("visible");
    }
  }
});

const status = $("status");
status.addEventListener("pointerdown", () => { longPressTimer = setTimeout(openPicker, LONG_PRESS_MS); });
for (const evName of ["pointerup", "pointerleave", "pointercancel"]) {
  status.addEventListener(evName, () => clearTimeout(longPressTimer));
}

document.documentElement.lang = STRINGS.lang;
document.title = STRINGS.title;
// The frame, set once -- #frame-header sits
// outside every .panel in table.html, so it survives every step/view switch untouched.
$("frame-header").textContent = "";   // set per state by renderFrameHeader()
$("feedback-link").textContent = STRINGS.feedback.link;
$("feedback-domain").textContent = STRINGS.feedback.domain;
// "off": a closing card only, no link at all (table.html's #feedback-off).
$("feedback-off-title").textContent = STRINGS.feedback.offTitle;
$("feedback-off-body").textContent = STRINGS.feedback.offBody;
// speak-queue.js's own "free to speak" label, captured once before
// renderFeedbackLive() ever swaps it to STRINGS.feedback.speakNow for live mode.
const DEFAULT_SPEAK_LABEL = STRINGS.speakQueue.speak;
// A second, independent link to the
// separate feedback_rec.py service -- same t/table/seat this phone already carries, so the
// recording page knows who it is without a second round of setup.
// SEAT falls back to 1 for a phone whose own URL carries no seat (no seat param):
// every real phone is a seat phone, so this only matters for
// the handful of non-seat links/tests the hub still answers.
// This
// text used to be a hard-coded English literal here instead of a strings.js/strings.en.js key.
$("feedback-record-link").textContent = STRINGS.feedback.recordLink;
$("feedback-record-link").href =
  `/feedback/?t=${encodeURIComponent(TOKEN)}&table=${TABLE}&seat=${SEAT || 1}`;
// tapping the ask-hint toast dismisses it early (its other
// disappearing path, ASK_HINT_VISIBLE_MS, is in renderInterviewQuestions() above). Permanent
// listener on the one shared element -- harmless outside the toast's own round, since
// dismissAskHint() only ever sets a flag renderInterviewQuestions() reads while asking.
$("questions-announce-hint").addEventListener("click", dismissAskHint);
// the one gesture getUserMedia allows after a reload -- opens the mic,
// nothing else (Done, not this, is what ends a turn).
renderMicResume();
$("mic-resume").addEventListener("click", tapMicResume);
$("login-mic-allow").addEventListener("click", pressLoginMicAllow);
const chosen = pickView(location.search, load(VIEW_KEY));
if (chosen.view) startAs(chosen.view); else startAuto();

// Speak queue, own container, built here (table.html stays untouched).
// getPerson stands in for "who is using this phone right now" via the existing C1 tap_name/
// pulse identity until the own-phone seat binding lands -- swap this one
// closure for the real per-phone seat then.
const speakQueueEl = document.createElement("div");
speakQueueEl.id = "speak-queue";
// a class, not the id, so the skin (linted against ids literally on
// the page) can style this container -- #speak-queue itself is only ever reached via
// `el.id = ...` here, never `id="..."` in table.html, so the linter would flag a bare #speak-queue rule.
speakQueueEl.className = "speak-queue";
// #page-scroll, not document.body -- body itself no longer scrolls
// (the pinned action area lives outside it, position: fixed), so anything meant to scroll
// with the rest of the page's content has to land inside the one wrapper that does.
$("page-scroll").appendChild(speakQueueEl);
// Debounce a double-tap on the
// Speak/Done/Take-over button here, around speak-queue.js's own send() -- that module
// stays a dumb wire sender, table-state.js's debounceSpeakTap makes the call.
let lastSpeakTap = null;
// Set the instant a real speak_request actually sends, read back (and
// cleared) by the very next speak_queue event -- "did THIS phone's own tap just put it on an
// empty queue" is only knowable here, at the send, never from the wire event alone (the hub's
// reply looks identical either way: {speaking: ownSeat, queue: [...]}).
let justSentSpeakRequest = false;
const sendSpeakQueue = (msg) => {
  const r = debounceSpeakTap(lastSpeakTap, msg.type, msg.person, now());
  lastSpeakTap = r.lastTap;
  if (r.send) {
    yourTurnPulse.tap();   // a no-op unless pulsing
    if (msg.type === "speak_request") justSentSpeakRequest = true;
    sendControl(msg);
  }
};
const speakQueue = createSpeakQueueUI(speakQueueEl,
  { send: sendSpeakQueue, getPerson: ownPerson, strings: STRINGS.speakQueue,
    // Speak/Take-over/Done on this button are logged the same way as the
    // mic view's own Start/Done (pressEnrollDone) -- one client_log kind ("tap"), not two.
    logTap: (fields) => sendClientLog("tap", fields),
    // Speak's own click handler, synchronously -- the mic re-acquires in the gesture.
    onSpeakTap: () => micGesture("speak"),
    onDoneTap: () => micGestureRelease(),
    // the own-state card's "after X"/"next: Y" sub-lines name a real
    // person -- the SAME roster state.people every other panel already reads, no second
    // lookup invented. Override of an earlier design: the five-
    // circle talk-share strip (persons/getTalkShare) is retired -- speak-queue.js is now a
    // single status line + action button, no second talk-share source of its own.
    getPeople: () => state.people,
    // Speak/Take-over/Done stays the ONLY mic gate -- once mic-off has fired
    // or the table is in the "feedback" step, the button must not reopen it.
    // since seat phones know their own person the button showed in
    // every phase -- it belongs to the open discussion only (sort/setting). Live/room feedback mode is the one exception -- the
    // "Jetzt sprechen" control IS this round's mic gate, so it must stay open through the
    // step and through a `mic_off` that only ever meant "poster done", not "feedback over".
    // An earlier version
    // kept Speak visible-but-inert through the prologue step too; that is reverted -- the
    // prologue step is like any other step this gate does not open, button simply absent.
    micGateOpen: () => currentFeedbackMode() === "live"
      || (document.body.dataset.micOff !== "1" && (state.step === "sort" || state.step === "setting")),
    // while the socket is down, Speak/Done/Take over shows
    // "Connecting ..." instead, disabled, and a tap sends nothing (never buffered).
    isConnected: isOpen });

// The one group of pinned, position: fixed action buttons
// (the stylesheet) that reserve --action-bar-reserve at the bottom of the viewport -- every
// OTHER control (e.g. #vorstellen-speak) scrolls with the content and reserves nothing, so
// the scroll-stripe below must not assume one is always there. Kept in sync with
// the stylesheet's own selector list (the CSS comment above it names this one as the source).
const ACTION_BUTTON_SELECTOR = "#next, #start, #enroll-done, [data-prologue-retry], .next, "
  + "#login-mic-allow, .speak-queue-action, #vorstellen-speak";
function hasVisibleActionButton() {
  for (const el of document.querySelectorAll(ACTION_BUTTON_SELECTOR)) {
    if (!el.hidden && el.getClientRects().length > 0) return true;
  }
  return false;
}

// a cheap poll, same pattern as the per-panel ring/timer intervals above, toggles a body
// attribute the skin turns into a bottom edge fade (no spinner, no JS animation loop --
// this only ever flips a data attribute, the fade itself is a static CSS gradient).
// Phone frame standard: the fixed bottom action zone (surface, line on top, 16 px
// padding + safe area) is drawn only while a button is on screen; a message (notice /
// queue status) above the button grows it by one strip, so it never covers content.
function renderActionZone() {
  const on = !goodbyeActive && hasVisibleActionButton();
  if (on) document.body.dataset.zone = "1"; else delete document.body.dataset.zone;
  const st = document.querySelector(".speak-queue-own-status");
  const msg = on && (!yourTurnNotice.hidden
    || (st && st.textContent && st.getClientRects().length > 0));
  if (msg) document.body.dataset.zoneMsg = "1"; else delete document.body.dataset.zoneMsg;
}
function updateScrollCue() {
  // #page-scroll is the one scrolling element now (html/body no longer
  // scroll at all), so it is also the one element whose own scrollHeight/clientHeight can
  // tell "is there more below" -- document.documentElement/window.innerHeight would always
  // read as non-scrollable now, the exact opposite of this cue's whole purpose.
  const el = $("page-scroll");
  const visible = el ? scrollCueVisible(el.scrollHeight, el.clientHeight) : false;
  if (visible) document.body.dataset.scrollMore = "1"; else delete document.body.dataset.scrollMore;
  // On a panel with no pinned action button (e.g.
  // #vorstellen-speak, which scrolls with the content), the stripe must not float at
  // --action-bar-reserve -- there is no button there reserving that space, so it would sit
  // mid-text instead of at the true bottom. The stylesheet reads this to drop to `bottom: 0`.
  if (hasVisibleActionButton()) delete document.body.dataset.noActionBar;
  else document.body.dataset.noActionBar = "1";
  renderActionZone();
}
setInterval(updateScrollCue, 400);

// The interview turn timer, a draining bar with no digits,
// on every phone of the table -- not only the one currently answering. Outside every .panel
// (table.html, next to #status-line) so it runs regardless of which panel this phone built;
// same --ring-frac/[data-overtime] contract ring.js's renderRing already writes for the
// own #vorstellen-ring.drain-bar, just read off the interview's answerStart/TIMER_MS
// instead of vorstellenOwnStart/perPersonS. This replaces the earlier "no timer"
// rule of the reference design.
// A red bar without text must not linger: the turn timer belongs to the
// interview ONLY -- it disappears the moment the interview ends (any step past, or a
// room transition), even if a stale `turn.state` "answering" never got reset; otherwise
// it sat there fully drained = all red through the discussion.
function renderTurnTimerBar() {
  const el = $("turn-timer-bar");
  const interviewLive = !state.step && !(state.roomMode && state.roomMode.mode === "transition");
  const answering = interviewLive && state.turn && state.turn.state === "answering" && answerStart !== null;
  el.hidden = !answering;
  if (!answering) return;
  renderRing(el, ringDisplay(answerStart + TIMER_MS - now(), TIMER_MS));
}
setInterval(renderTurnTimerBar, 250);
