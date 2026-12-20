// CoThinker — phone page: pure table state. C2 events and local inputs go in,
// the names of the dirty view parts come out. No DOM here, so node can test it.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.

export const PERSONS = ["P1", "P2", "P3", "P4", "P5"];   // 8 tables of 5; the one JS constant

export function initialState() {
  const people = {};
  // `bulletRounds` groups the flat, ever-growing `bullets` array by
  // answer (one array per finalized `bullets_live`), so the combined panel's "Already spoke"
  // block can show every round's notes instead of a single flat cap that only ever reaches
  // round 1 (bullets.slice(0, max) on a flat array never sees round 2's items once round 1
  // alone already fills the cap). `lastAnsweredSeq` (s.answerSeq below, copied onto the person
  // at the moment her round finalizes) is the recency order those rows sort by -- never seat/
  // PERSONS order. `interimTerms`/`bulletTerms`
  // keep the index-aligned wall word per note, interim and finalized.
  for (const p of PERSONS) people[p] = { name: "", words: "", interim: [], interimBullets: [], bullets: [],
                                          bulletRounds: [], lastAnsweredSeq: 0,
                                          interimTerms: [], bulletTerms: [] };
  return { people, questions: null, pulse: null, speaking: false, scene: null, prologue: null, setting: null,
           answerSeq: 0,
           sort: null, frame: [], terms: [], stt: "ok", lastSeq: 0, step: null, stepFeedbackMode: null,
           mic: null, picked: null,
           release: null, rolePrompt: null, micOff: false, turn: null,
           // the poster's own title, carried on the `mic_off` event
           // (the server), null until that event arrives or the title call itself
           // never produced one (title_status != "ok").
           posterTitle: null, posterTitleStatus: null,
           talkShare: null, settingCheck: null, settingHint: null, seats: null, seatsLogin: null, roomMode: null,
           // {own_seconds, average_seconds} for the feedback round's own-vs-
           // average two-bar self-check -- null until a real source exists (no wire event
           // carries per-person speaking time for the room-wide feedback round yet, a
           // separate piece of work); renderFeedbackLive() reads 0/0 from this while it
           // stays null, which feedbackTalkShareRows() itself already turns into "hidden".
           feedbackTalkShare: null,
           // (start-from-desk mode): false until the hub ever
           // says otherwise -- the flag off default (today's behaviour, any phone may start).
           startLocked: false,
           // The version of `prologue` currently shown, a ready
           // version that arrived while a different one was on screen (an offer, never swapped
           // in), and the version an accepted offer replaced (the "way back").
           prologueVersion: null, prologuePending: null, prologuePrevious: null,
           // the sequencer's own snapshot -- order, who speaks now,
           // when they started, their own per-person time, who is already through. Non-null only during the
           // self-introduction sub-phase of role_finding (there is no separate
           // "vorstellen" step any more).
           vorstellen: null,
           // Every seat's own placeholder key-point
           // bullets, sent once on entering the sub-phase.
           vorstellenPoints: null,
           // Role finding: this phone's own role card, sent once per
           // socket on entering/hello-during role_finding (the hub), same {label,object,bio,
           // story} shape as turn.card. This replaces the old "roleText"
           // broadcast-to-everyone shape -- one card per socket instead.
           roleFindingCard: null,
           // the continuous discussion evaluator's full snapshot
           // (busy/prompt/rows), null until the hub's own first "discussion_eval" event at
           // minute 12 (0-12 min: no evaluation, no shimmer) is this staying null.
           discussionEval: null,
           // The W-question pulse's own
           // deadline (epoch ms, same clock basis as roundStart/now() in table.js), sent on
           // its own "discussion_eval_clock" event right at entry -- independent of
           // `discussionEval` above, which stays null (hidden) for the whole first 12
           // minutes. null before that event, or when the hub had no recorded cue start yet.
           discMin12AtMs: null };
}

// Flow knowledge for stage 0: whoever the last question was put to.
function pulseTarget(s) {
  const who = s.questions && s.questions.interviewee;
  return PERSONS.includes(who) ? who : "listening";
}

// The mic phone names whoever is
// speaking right now -- kept to this one minimal, reusable lookup (no mic-only layout)
// so a combined mic+timer+role-card view can reuse it as-is. A pulse person with
// no name yet, the "listening" sentinel, or no pulse at all are all "nothing" today;
// "Anonymous N" lands with role detection, not here.
export function speakerLabel(people, person) {
  if (!PERSONS.includes(person)) return "";
  const p = people[person];
  return (p && p.name) || "";
}

// The interview's Next button says what pressing it does:
// the interview's last turn hands off to sorting, every other turn just advances.
// A per-person "last turn" ("Next person") needs flow knowledge the wire does not
// carry yet, so that case falls back to the plain "Next question" caption.
export function interviewNextLabel(strings, q) {
  return q && q.last ? strings.interview.toSorting : strings.interview.nextQuestion;
}

// The table's poster image belongs to exactly one
// release moment -- same version AND released_at, the one rule poster.record_matches()
// already enforces server-side (a reset restarts version counting at 1, so version alone
// is not enough). table.js's tryPoster() re-probes whenever this key changes instead of
// latching "shown" forever, so a later release is never stuck on a stale image. `null`
// before anything is released at all (nothing to probe for yet -- the server has no
// matching record either, see poster.record_matches()/is_public()).
export function posterReleaseKey(release) {
  if (!release || release.released_at == null) return null;
  return `${release.version}:${release.released_at}`;
}

// The room's feedback talk time arrives per table as {seats: {"<seat>": seconds}, ...};
// each phone takes its own seat's value as `own_seconds` (0 when it has not spoken).
// Any other event passes through unchanged.
export function talkShareForSeat(ev, seat) {
  if (!ev || ev.type !== "feedback_talk_share" || !ev.seats || typeof ev.seats !== "object") return ev;
  const own = seat === null || seat === undefined ? 0 : Number(ev.seats[String(seat)] ?? 0);
  return { ...ev, own_seconds: Number.isFinite(own) ? own : 0 };
}

// Release controls/status: auto mode offers
// no tap control and no released/withdrawn status line, only the "on the wall" quote
// (rendered separately) -- tap mode keeps today's per-state visibility.
export function releaseButtonsVisible(r) {
  const st = r ? r.state : "none", auto = !!(r && r.mode === "auto");
  return { ask: !auto && st === "available", withdraw: !auto && st === "released",
           again: !auto && st === "withdrawn" };
}

export function releaseStatusVisible(r) {
  const st = r ? r.state : "none", auto = !!(r && r.mode === "auto");
  return !auto && (st === "released" || st === "withdrawn");
}

// Phone 1 Mic (introduction): the travelling
// interview phone's two-line task text per turn.state. Pure -- table.js only ever sets
// textContent/attributes from this. `card` rides along on lap 1 only; once it is null
// (lap 2+) the object-naming line falls back to a lap-independent phrase, never "undefined".
function turnObject(turn) {
  const obj = turn && turn.card && typeof turn.card.object === "string" ? turn.card.object : "";
  return obj || null;
}

// Role labels are "<given> · <short>" (prologue_input.py role_label()), or just "<short>"
// while the given name is still unknown. A phone heading
// names a person, never a bare job title -- so an unresolved given name degrades to "",
// never the job title half of the label.
export function givenName(label) {
  const i = label.indexOf(" · ");
  return i === -1 ? "" : label.slice(0, i);
}

// givenName's counterpart (name, job below): the job half of the
// same "<given> · <job>" label, or "" while it is still unresolved -- same degrade rule.
export function jobPart(label) {
  const i = label.indexOf(" · ");
  return i === -1 ? "" : label.slice(i + 3);
}

// Every phone names its task as a heading, in
// plain words. `askerName`, when the caller resolves one, is already a given name (never
// the job title) -- answering falls back to the plain, unnamed text without it.
// `picked` (ask-pick screen): while the asker is still choosing, this
// screen names the asker and says so (answeringPicking), rather than the already-asked
// wording (answeringNamed) -- a caller that has not resolved the pick state at all (the
// pre-existing callers, none of which know about the asker's pick yet) defaults to `true`,
// the prior, single behaviour.
// `overtime`: the answer time ran out -- this phone's own task
// becomes "please finish", overriding the named/picking text above it. Moved here from
// questionsLines() (the asker's own screen): the asker does nothing on overtime any more,
// only the answerer sees it. Defaults to `false`, the prior, single behaviour.
export function micLines(strings, turn, askerName, seat, picked = true, overtime = false) {
  const t = strings.turn, state = turn && turn.state;
  const obj = turnObject(turn);
  const role = (turn && turn.card && turn.card.label) || (turn && turn.expectedLabel) || "";
  // Variant C: a seat phone never travels, so ready/pass_on is "your turn",
  // never a hand-over instruction.
  if (seat && (state === "ready" || state === "pass_on")) {
    return { task: t.seatReady, hint: turn.card ? t.readyHint : "", tone: "" };
  }
  if (state === "ready") {
    const handover = obj ? t.readyObject.replace("{object}", obj) : t.readyNoObject;
    return { task: `${t.pressStart} ${handover}`, hint: t.readyHint, tone: "" };
  }
  if (state === "listening") return { task: t.listening, hint: t.listeningHint, tone: "" };
  if (state === "detected") return { task: t.detected.replace("{role}", role), hint: "", tone: "detected" };
  if (state === "not_recognised") return { task: t.notRecognised, hint: "", tone: "rejected" };
  if (state === "answering") {
    const name = typeof askerName === "string" ? askerName : "";
    const task = overtime ? t.timeUp
      : !name ? t.answering : !picked ? t.answeringPicking.replace("{name}", name)
      : t.answeringNamed.replace("{name}", name);
    // no "Listen to the question, then answer." hint any more.
    return { task, hint: "", tone: "" };
  }
  if (state === "pass_on") {
    return { task: `${t.pressStart} ${t.passOnTitle}`,
             hint: obj ? t.passOnObject.replace("{object}", obj) : t.passOnNoObject, tone: "" };
  }
  return { task: "", hint: "", tone: "" };
}

// The one Start/Done button (never names what comes next): Start in ready/pass_on, Done
// disabled while listening/not_recognised (role not yet confirmed), enabled once detected
// or answering. Before any turn event ever arrives: a quiet dead Start, never a live Done.
export function micButton(turn, { seatMode = false } = {}) {
  const state = turn && turn.state;
  // (auto-start, standard speaking behaviour): on a seat phone
  // `pass_on` is now ALWAYS a hub-driven auto-advance -- the previous Done already opened
  // the next person's turn in the same tick, in every lap (including: no Speak button
  // to start talking). `ready` is untouched: it only ever means
  // turn_no 0, before anything has happened, which still needs its own Start, gated by the
  // desk's room-wide Go. `seatMode` is the caller's own SEAT !== null -- the older
  // travelling-phone mode (no seat sockets) keeps its real "press Start, pass the phone on"
  // hand-over, since the hub never auto-starts it (see the hub's own seat_sockets guard).
  if (state === "pass_on" && seatMode) return { mode: "done", disabled: true };
  // The procedure is always the same: a seat phone's interview turn opens
  // WITHOUT the mic -- the hub sends `mic_open: false` until the interviewee taps Speak
  // (the user gesture that opens the mic), then the same button is Done.
  if (seatMode && turn && turn.mic_open === false
      && (state === "listening" || state === "detected" || state === "not_recognised" || state === "answering")) {
    return { mode: "speak", disabled: false };
  }
  if (state === "ready" || state === "pass_on") return { mode: "start", disabled: false };
  // Done is pressable in every speaking state on a seat phone, also
  // before the role is confirmed or with no audio at all (the hub _on_turn_done closes it).
  if (state === "listening" || state === "not_recognised") return { mode: "done", disabled: !seatMode };
  if (state === "detected" || state === "answering") return { mode: "done", disabled: false };
  return { mode: "start", disabled: true };
}

// A hint after ~20s without recognition: no server
// timer exists for this -- the caller (table.js) keeps its own clock, started the moment
// `turn.state` first enters listening/not_recognised, and only passes the elapsed time in.
// Detected/answering/ready/no turn never hint, however long the caller's clock has run.
const RECOGNITION_HINT_STATES = new Set(["listening", "not_recognised"]);
export function recognitionHintActive(turn, elapsedMs, afterMs = 20000) {
  return Boolean(turn && RECOGNITION_HINT_STATES.has(turn.state)) && elapsedMs >= afterMs;
}

// the client_log "tap" fields for the one Start/Done
// button, built off the same micButton() rule above so the logged `enabled` flag can never
// disagree with what the button actually did -- including a tap on a disabled Done, which
// this still reports (table.js's pressEnrollDone calls this before its `if (b.disabled)
// return`, never after).
export function doneTapFields(turn) {
  const b = micButton(turn);
  return { control: b.mode, enabled: b.disabled ? 0 : 1, turn_state: (turn && turn.state) || "none" };
}

// Status row mode (ready/pass_on are "not recording yet"/"paused" until it is settled
// whether the mic actually pauses between turns; every other turn state is recording).
export function micStatusMode(turn) {
  const state = turn && turn.state;
  if (state === "ready") return "not_yet";
  if (state === "pass_on") return "paused";
  if (state === "listening" || state === "detected" || state === "not_recognised" || state === "answering") {
    return "recording";
  }
  return "off";
}

// the four states
// every participant control renders -- `locked` (disabled, with a reason the renderer shows
// next to it: `reason` names a strings.controlReason key), `ready` (tap allowed), `running`
// (tapped, the hub has not answered yet -- `ctx.pending` is the caller's own flag, set the
// instant it sends and cleared once the matching server event lands; this file never guesses
// it from server state alone, so the renderer reacts within the same tick, not after a round
// trip) and `done` (this control's own job is already finished). `kind` dispatches onto the
// five labelled buttons (Start, Done, Speak, Take over, Next) -- Done is one
// `kind` ("finish") covering both contexts it appears in (the interview mic button and the
// discussion's speak-queue action), switched on `ctx.step`, so a renderer never has to pick
// the right underlying model itself. The speak-queue predicates below mirror speak-queue.js's
// canSpeak/canTakeover/isSpeaking rather than importing them: many of this file's own node-test
// harnesses load table-state.js standalone, and a cross-file import
// would break every one of those without copying speak-queue.js alongside it.
export const CONTROL_STATES = ["locked", "ready", "running", "done"];

function queueIsSpeaking(queue, person) {
  return !!queue && !!person && queue.speaking === person;
}

function queueCanSpeak(queue, person) {
  if (!queue || !person) return false;
  return queue.speaking !== person && !(Array.isArray(queue.queue) && queue.queue.includes(person));
}

function queueCanTakeover(queue, person) {
  return !!queue && !!person && Array.isArray(queue.queue) && queue.queue[0] === person;
}

const DISCUSSION_STEPS = new Set(["sort", "setting"]);

export function controlState(kind, ctx) {
  const c = ctx || {};
  if (c.pending) return { state: "running", reason: null };
  // every one of these controls (Start/Fertig, Speak/Take over)
  // sends a speak_*/turn_start/turn_done message that must never buffer behind a down
  // socket -- while disconnected, every kind locks the same way, ahead of its own rule
  // below, so the renderer shows "Connecting ..." instead of guessing a reason that does
  // not apply (table.js maps this reason to its own button text, not controlReason).
  if (c.connected === false) return { state: "locked", reason: "connecting" };
  switch (kind) {
    case "start": {                                  // the mic button before a turn is taken
      // (start-from-desk mode): checked AHEAD of micButton's own
      // ready/pass_on state -- no phone may start the intro round before the desk's Go, even
      // on a turn that is otherwise ready.
      if (c.startLocked) return { state: "locked", reason: "startLocked" };
      const b = micButton(c.turn);
      if (b.mode !== "start") return { state: "done", reason: null };
      return b.disabled ? { state: "locked", reason: "turn" } : { state: "ready", reason: null };
    }
    case "finish": {                                 // "Fertig": the mic button once started,
      if (DISCUSSION_STEPS.has(c.step)) {             // or the discussion's own Done-while-speaking
        return queueIsSpeaking(c.queue, c.person)
          ? { state: "ready", reason: null } : { state: "locked", reason: "queueWait" };
      }
      const b = micButton(c.turn, { seatMode: !!c.seatMode });
      if (b.mode === "speak") return { state: "ready", reason: null };
      if (b.mode !== "done") return { state: "locked", reason: "turn" };
      return b.disabled ? { state: "locked", reason: "recognition" } : { state: "ready", reason: null };
    }
    case "speak": {
      if (queueIsSpeaking(c.queue, c.person)) return { state: "done", reason: null };
      return queueCanSpeak(c.queue, c.person)
        ? { state: "ready", reason: null } : { state: "locked", reason: "queueWait" };
    }
    case "takeover": {
      if (queueCanTakeover(c.queue, c.person)) return { state: "ready", reason: null };
      return queueIsSpeaking(c.queue, c.person)
        ? { state: "done", reason: null } : { state: "locked", reason: "queueWait" };
    }
    case "next":                                      // "Weiter", the interview's one touch
      return c.questions ? { state: "ready", reason: null } : { state: "locked", reason: "turn" };
    default:
      return { state: "locked", reason: null };
  }
}

// a status line in words + icon at the top of every
// screen, the same wording regardless of which panel reads it. `ctx.role`/`ctx.person` are
// already resolved by the caller (same house style as micLines'/questionsLines' `askerName`/
// `name`) -- this file never looks a role up itself. `ctx.sceneState` reuses makingVisible()
// below rather than a second notion of "the assistant is still writing".
export function statusLine(strings, ctx) {
  const c = ctx || {}, t = strings.statusLine;
  if (c.step === "prologue" && makingVisible(c.sceneState)) return { icon: "writing", text: t.writingStory };
  if (DISCUSSION_STEPS.has(c.step)) {
    // no "You are speaking" row -- the growing mic already shows it.
    if (queueIsSpeaking(c.queue, c.person)) return { icon: "", text: "" };
    // the viewer's OWN wait state --
    // head of the queue ("You are next") or further back ("You are in line · N") -- never
    // third-person wording about someone else's turn. Deliberately NOT on
    // .speak-queue-own-status (whose subtext stays empty at the head
    // of the queue, "pulsing Speak/takeover, no subtext") -- this is the separate, shared
    // #status-line every panel already reads.
    if (queueCanTakeover(c.queue, c.person)) return { icon: "waiting", text: t.youAreNext };
    const pos = c.queue && Array.isArray(c.queue.queue) ? c.queue.queue.indexOf(c.person) : -1;
    if (pos > 0) return { icon: "waiting", text: t.youAreInLine.replace("{n}", String(pos + 1)) };
    return { icon: "", text: "" };
  }
  const turn = c.turn, state = turn && turn.state;
  if (state === "listening" || state === "not_recognised") return { icon: "listening", text: t.listening };
  if (state === "answering") {
    if (turn.person && turn.person === c.person) return { icon: "", text: "" };
    // "Question to <role>" is gone from the interview step onward (step
    // "interview", DEFAULT_STEP), on every phone -- it only ever showed on the asker's and
    // listeners' own status line, never the answerer's (the branch above). Still shown
    // during the intro step ("intro"), same scoping as the ready/pass_on "Waiting for <role>" below.
    if (c.step !== "intro") return { icon: "", text: "" };
    const role = c.role || "";
    return { icon: "question", text: role ? t.questionTo.replace("{role}", role) : "" };
  }
  // "Waiting for <role>" belongs to the introduction round
  // (step "intro"); the real interview (step "interview", DEFAULT_STEP)
  // never shows it, so it never lingers as a stale hand-over line into the real interview.
  // "ready" is reserved for the pre-first-turn window
  // only -- the hub never sets turn_state back to "ready" once lap 1's first Start fires
  // (the between-turn wait is "pass_on" instead) -- so "ready" here is exactly the
  // waiting board, which already has its own "n of 5 connected" line and must not also
  // carry this one. Only "pass_on" (the real between-turn hand-over) still shows it.
  if (state === "pass_on" && c.step === "intro") {
    const role = c.role || "";
    return { icon: "waiting", text: role ? t.waitingFor.replace("{role}", role) : "" };
  }
  return { icon: "", text: "" };
}

// The reference design's own per-cue head BAND word replaces the static
// #frame-header title (strings.frameHeader) on exactly the panels this map names -- every
// other panel (role-finding's own sub-panels aside, prologue-in-feedback, ...) keeps that
// static title untouched. "vorstellen" and "mic"/"setting-check" are the two
// panels where the word also depends on whether THIS seat currently holds the mic/floor --
// passed in as `ctx.speaking` rather than re-derived here (this file never sees state).
// "mic"/"setting-check" are the discussion's own two simultaneous panels (phone 1 keeps #panel-mic
// alongside #panel-setting-check, views.js SORT_SETTING) -- both need the same word.
// "prologue"/"prologue-timer" are also reused by the feedback step (views.js VIEW_MAP.
// feedback), but #frame-header is CSS-hidden for the whole feedback step regardless
// (the stylesheet body[data-step="feedback"] #frame-header), so no step disambiguation is
// needed here: whatever this map returns for those two ids during feedback never paints.
const FRAME_HEAD_PANEL = {
  board: "login",
  "role-finding": "yourRole",
  "interview-mic": "microphone",
  "interview-questions": "questions",
  timer: "listening",
  now: "listening",
  combined: "listening",
  mic: "discussion",
  "setting-check": "discussion",
  prologue: "prologue",
  "prologue-timer": "prologue",
};
const FRAME_HEAD_SPEAKING_KEY = { introduce: "microphone", discussion: "microphoneYouSpeak" };
export function frameHead(strings, panel, ctx) {
  if (panel === "vorstellen") {
    return (ctx && ctx.speaking) ? strings.frameHead.microphone : strings.frameHead.introduce;
  }
  const key = FRAME_HEAD_PANEL[panel];
  if (!key) return strings.frameHeader;
  const speakingKey = ctx && ctx.speaking && FRAME_HEAD_SPEAKING_KEY[key];
  return strings.frameHead[speakingKey || key];
}

// Per step, only the elements that step needs are visible: the
// listeners' live-transcript ticker's per-step rule as one data table, not the two scattered
// conditionals (transcriptVisible/listenTickerVisible) table.js used to carry -- ported from
// one-screen.js ("shared screens never show the speaking seat's own words").
// `isRecording` is this phone's own canRecord() (interview: it is phone 1;
// sort/setting: it is the current speaker) -- the one flag every step below must respect, so
// a wrong row here is a single, testable line instead of a conditional buried in render code
// (mutation check: a step whose rule ignores `isRecording` would show the speaker her own
// live words, the exact regression this map exists to prevent).
const LISTEN_TICKER_STEP_RULES = {
  sort: (isRecording) => !isRecording,
  setting: (isRecording) => !isRecording,
  prologue: () => false,
  feedback: () => false,
};

export function listenTranscriptVisible(step, turn, isRecording) {
  const rule = LISTEN_TICKER_STEP_RULES[step];
  if (rule) return rule(isRecording);
  // interview (no step yet): only while phone 1 is actually recording, and never on its own
  // phone (isRecording here is the same "it is phone 1" identity as canRecord() during this step)
  return !isRecording && micStatusMode(turn) === "recording";
}

// a page taller than the viewport gets a visible scroll cue (table.js toggles it off a cheap
// poll, CSS renders it) instead of relying on people noticing on their own. The +8 px slack
// matches the reference design's action-zone check, so a 1-pixel rounding difference never flips
// the cue on for a page that in fact fits.
export function scrollCueVisible(scrollHeight, viewportHeight) {
  return scrollHeight > viewportHeight + 8;
}

// Phone 2 Questions: no question text before
// phone 1 reaches `answering` -- every earlier/later state is a plain hand-over announcement.
// There is no pick mechanic any more,
// just the task heading -- `name` (the interviewee's given name, when the caller resolves
// one) picks the right one of the choose/ask headings; with no resolved name this falls
// back to the plain, unnamed "ask" text (never the job title half of `label`).
// There is no `overtime` parameter any more -- "Time is up" moved to the
// answerer's own micLines() entirely; the asker keeps chooseHeading on overtime too (she
// does nothing when the clock runs out, same screen she already had).
// `interviewing` is the asker's own "you are interviewing
// the person on your left" line, shown only in "ask" mode (nothing to tell the asker
// before then) and never for lap 1's very first turn (`turn.first`) -- that round has no
// real asker yet (the hub `_asker_for` returns None for the ring's first position, before
// any seat order is established). Named once the caller resolves the interviewee's given
// name, same fallback rule as `task` above.
export function questionsLines(strings, turn, name, seat) {
  const t = strings.questionsPhone, state = turn && turn.state;
  const obj = turnObject(turn);
  const label = (turn && turn.expectedLabel) || "";
  if (seat && (state === "ready" || state === "pass_on")) {
    const n = typeof name === "string" ? name : "";
    return { mode: "announce", task: n ? t.seatWaitingNamed.replace("{name}", n) : t.seatWaiting, hint: "" };
  }
  if (state === "ready") {
    return { mode: "announce", task: obj ? t.beforeStartObject.replace("{object}", obj) : t.beforeStartNoObject,
             hint: "" };
  }
  if (state === "listening" || state === "detected" || state === "not_recognised") {
    return { mode: "announce", task: t.introducing.replace("{label}", label), hint: "" };
  }
  if (state === "answering") {
    const n = typeof name === "string" ? name : "";
    const task = !n ? t.ask.replace("{label}", label) : t.chooseHeading.replace("{name}", n);
    // Neither "You are interviewing the person on your
    // left" nor "You are asking {name}" show any more -- `task` above already
    // names the interviewee, once.
    return { mode: "ask", task, hint: "" };
  }
  if (state === "pass_on") {
    return { mode: "announce", task: t.passOnTitle,
             hint: obj ? t.passOnObject.replace("{object}", obj) : t.passOnNoObject };
  }
  return { mode: "announce", task: "", hint: "" };
}

// Questions
// were repeated across sets, the asker never saw the text before asking, listeners sometimes
// could not hear it): the asker taps one of 2 proposed cards or an "Own question" control,
// a plain sentinel id, never a deck card, so the hub's existing pick/mark_asked
// machinery never tries to retire it.
export const OWN_QUESTION_ID = "own";

// The asker's tap targets: at most the first 2 of the round's dealt cards (this caps the
// tap choice at 2 even though the deck still deals 3 -- the asker is never offered the third),
// plus the synthetic own-question control appended last, always present. No round yet is an
// empty list, never a crash.
export function askerCards(questions) {
  const opts = (questions && Array.isArray(questions.options)) ? questions.options.slice(0, 2) : [];
  if (!questions) return [];
  return [...opts.map((o) => ({ id: o.id, text: o.text, own: false })),
          { id: OWN_QUESTION_ID, text: null, own: true }];
}

// the picked question's text, for every phone's `.picked` line (the interviewee's,
// and the other listeners', smaller) -- a reload-safe lookup of `state.picked` against the
// current round's own cards, never a stale round's. The own-question control carries no
// text of its own until the hub recognises it: once
// `picked.own_question_text` exists it is shown, the fixed label only until then; an id matching neither a real card nor the own sentinel shows nothing, same as
// no pick at all (a stale client's pick for a card already retired;
// tolerance kept).
export function pickedText(strings, picked, questions) {
  if (!picked || !questions || picked.question_id !== questions.question_id) return null;
  if (picked.option_id === OWN_QUESTION_ID) return picked.own_question_text || strings.ownQuestion;
  const opt = (questions.options || []).find((o) => o.id === picked.option_id);
  return opt ? opt.text : null;
}

// Once the asker has picked (a real card or
// the own-question control) for the CURRENT round, the other tap options disappear --
// table.js's renderQuestions() reads this to swap askerCards()'s full list for the "only
// one question per round" line instead. Same staleness rule as pickedText() above: a pick
// for a round that has since moved on counts as no pick at all.
export function askerHasPicked(picked, questions) {
  return Boolean(picked && questions && picked.question_id === questions.question_id);
}

// The picked question also shows on the
// ANSWERER's own phone (table.js's #panel-interview-mic.picked), same round-matching rules
// as pickedText() above -- except the own-question control, which shows NOTHING here, never
// pickedText()'s fixed "Own question" label. An own question shows
// only "if the transcript recognised it with confidence" -- the hub never attaches any
// transcript or confidence to an own-question pick (the hub `kind == "pick"` branch stores
// only question_id/option_id in `self.picks`), so there is no signal to check here at all.
// "else nothing" is that
// rule's literal default for the unconfirmed case, not a threshold invented to fill the gap.
//
// This function provides only the SLOT for an own question's text. The actual transcript-
// confidence detection and text extraction is separate work, which merges AFTER
// this and is expected to attach `picked.own_question_text` once it recognises the
// question with confidence. No detection logic belongs here -- just reading that field if
// it is already present, so that field lands in a slot that already renders it.
export function answererPickedText(strings, picked, questions) {
  if (!picked || !questions || picked.question_id !== questions.question_id) return null;
  if (picked.option_id === OWN_QUESTION_ID) return picked.own_question_text || null;
  const opt = (questions.options || []).find((o) => o.id === picked.option_id);
  return opt ? opt.text : null;
}

// Live transcript strip / ring contract:
// a person appears only once detected (role label + share), everyone else is an empty
// placeholder slot -- always PERSONS.length rows, so the layout never jumps on detection.
//
// Bugfix: the wire event's `share` is each person's fraction of
// EVERY word, including an unmapped/Anonymous speaker this panel never shows a row for --
// so the visible bars summed to less than 100%. Renormalized here over the shown PERSONS
// only, so the visible bars always sum to 100% (talkShareUnassignedWords carries the rest).
// Waiting board: one row per seat 1..ringSize, in that fixed order --
// never only the connected ones, so an empty seat still has its place on the board
// (the five objects, each with a check mark
// when that seat is connected).
export function boardRows(seats, ownSeat) {
  const n = seats && Number.isInteger(seats.ringSize) ? seats.ringSize : 0;
  if (n <= 0) return [];
  const connected = new Set(Array.isArray(seats.connected) ? seats.connected : []);
  const objects = Array.isArray(seats.objects) ? seats.objects : [];
  const icons = Array.isArray(seats.icons) ? seats.icons : [];
  const rows = [];
  for (let seat = 1; seat <= n; seat++) {
    rows.push({ seat, object: objects[seat - 1] || "", icon: icons[seat - 1] || "",
                on: connected.has(seat), own: seat === ownSeat });
  }
  return rows;
}

// The Start control, seat 1 only -- null everywhere else, and null before the first `seats`
// event (nothing sane to show yet). `missing === 1` is the "Start with N of ringSize?" case
// (still enabled, one seat may simply be running late); more than one missing disables it --
// only the full/4-of-5 cases are named, so a half-empty table never gets its own wording.
// Start sits on the seat the hub names (`start_seat`: --start-seat rotation and
// small-table gaps), seat 1 only for an older hub; with --small-tables it is never locked.
// The wording ("Start with
// N of ringSize?") stays on the button text while locked too -- the board keeps the button
// at the plain word "Start" always (the toast above already counts who is missing) and names
// the ONE missing seat instead, by object (the wire never gives a seat's name before that
// person has connected and introduced herself -- `seats.objects` is this board's only stand-in
// for "who", same source `otherStarts`/the ring already read). `missingObject` is null unless
// exactly one seat is still empty.
export function boardStart(seats, ownSeat) {
  if (!seats || !Number.isInteger(seats.ringSize) || seats.ringSize <= 0) return null;
  const startSeat = Number.isInteger(seats.startSeat) ? seats.startSeat : 1;
  if (ownSeat !== startSeat) return null;
  const ringSize = seats.ringSize;
  const connectedSeats = Array.isArray(seats.connected) ? seats.connected : [];
  const connected = connectedSeats.length;
  const missing = Math.max(0, ringSize - connected);
  let missingObject = null;
  if (missing === 1) {
    for (let seat = 1; seat <= ringSize; seat++) {
      if (!connectedSeats.includes(seat)) { missingObject = (seats.objects || [])[seat - 1] || ""; break; }
    }
  }
  return { connected, ringSize, missing, disabled: missing > 1 && !seats.smallTables, missingObject };
}

// Cue 0b (login): the desk has not pressed Go (start_lock) and no step is running yet, so the
// hub has sent no `turn` -- the seat phone shows the login board (greeting, mic permission,
// "n of total connected") instead of the generic microphone wait screen. Pure state check;
// table.js waitingBoard() ORs it in.
export function loginBoardAtStartLock(s, ownSeat) {
  return !!s && s.startLocked === true && Number.isInteger(ownSeat) && !s.step
    && !!s.seats && Array.isArray(s.seats.objects) && s.seats.objects.some(Boolean)
    && !(s.turn && s.turn.pastRoleFinding);
}

// the board's own greeting ("Hello <name>") + mic-permission gate --
// own state slice (`seatsLogin`, set alongside `seats` on the same `seats` event, see
// applyEvent() below), kept OUT of boardRows()/boardStart()'s return shapes so their
// existing exact-equality tests are untouched. `blocked`: every CONNECTED seat that has
// not (yet) allowed its mic -- a seat that never connected is --small-tables' own job.
export function boardMicGate(seats, seatsLogin, ownSeat) {
  const n = seats && Number.isInteger(seats.ringSize) ? seats.ringSize : 0;
  if (n <= 0) return null;
  const connected = Array.isArray(seats.connected) ? seats.connected : [];
  const mic = seatsLogin && Array.isArray(seatsLogin.mic) ? seatsLogin.mic : [];
  const names = seatsLogin && Array.isArray(seatsLogin.names) ? seatsLogin.names : [];
  // An older hub that never sends `mic` on the `seats` event doesn't have the feature --
  // nothing to gate on, so every seat passes rather than showing as permanently blocked.
  const supported = !!(seatsLogin && seatsLogin.supported);
  const blocked = !supported ? []
    : connected.filter((seat) => mic[seat - 1] !== "allowed").sort((a, b) => a - b);
  return { ok: blocked.length === 0, blocked,
           ownName: (Number.isInteger(ownSeat) && names[ownSeat - 1]) || "",
           ownMic: (Number.isInteger(ownSeat) && mic[ownSeat - 1]) || null };
}

// the per-seat tick table.js draws onto each board-seat row
// (God Mode/wall want the same three-way state) -- "allowed"/"blocked"/"pending", or
// null when the hub never sent `mic` at all (nothing to draw, same as boardMicGate()'s
// own `supported` fallback).
export function boardMicStatus(seatsLogin, seat) {
  if (!seatsLogin || !seatsLogin.supported || !Number.isInteger(seat)) return null;
  const mic = Array.isArray(seatsLogin.mic) ? seatsLogin.mic : [];
  const m = mic[seat - 1];
  if (m === "busy") return "blocked";   // same tick colour as blocked
  return m === "allowed" || m === "blocked" ? m : "pending";
}

// the row's label is "<given> · <role>" when the share carries
// a `given` name (talk_share event, the server build_event -- never
// _names/personen.json, which stays the plain role short name the hub
// matching/ring logic reads), falling back to the plain role name otherwise.
export function talkShareRows(talkShare, people) {
  const shares = new Map((talkShare && talkShare.shares ? talkShare.shares : []).map((sh) => [sh.person, sh]));
  const shownWords = PERSONS.reduce((sum, p) => sum + (Number((shares.get(p) || {}).words) || 0), 0);
  return PERSONS.map((p) => {
    const sh = shares.get(p);
    if (!sh) return { person: p, detected: false, label: "", words: 0, share: 0 };
    const role = (people[p] && people[p].name) || "";
    const given = typeof sh.given === "string" ? sh.given : "";
    const words = Number(sh.words) || 0;
    return { person: p, detected: true, label: given && role ? `${given} · ${role}` : role,
             words, share: shownWords > 0 ? words / shownWords : 0 };
  });
}

// The
// feedback round's own-vs-average self-check, two bars on ONE scale -- no digits/minutes, no
// ranking, no red/green (the latest comment overrides the cue sheet's stale "Minuten
// daneben" text). `--share` keeps the same 0..1 convention talkShareRows() above already
// produces for the other talk-share panel; the LONGER of the two bars renders at the fixed
// FEEDBACK_TALK_SHARE_MAX_FRACTION of the track (matches the mockup's own proportions) and
// both bars share that one denominator, so they stay comparable on the same scale regardless
// of which side is longer. No data for EITHER side (both 0, nothing tracked yet) is the honest
// "nothing to show" case -- null, the caller's own hidden signal, never a fake positive number
// (0 min for only ONE side, e.g. own=0/average>0, is a real, renderable state, not this case).
const FEEDBACK_TALK_SHARE_MAX_FRACTION = 0.8;

export function feedbackTalkShareRows(ownSeconds, averageSeconds) {
  const own = Math.max(0, Number(ownSeconds) || 0);
  const average = Math.max(0, Number(averageSeconds) || 0);
  const max = Math.max(own, average);
  if (max <= 0) return null;
  const denom = max / FEEDBACK_TALK_SHARE_MAX_FRACTION;
  return { average: average / denom, own: own / denom };
}

// The discussion screen's own
// panel never shows the list of five -- just two fractions on the same
// 0..1 scale `talkShareRows`'s `share` already uses (renormalized over all of PERSONS, not
// only the detected ones): the caller's own share, and the group's fair-split average
// (1 / presentCount -- the PRESENT seat count, overriding this
// function's own prior fixed-1/PERSONS.length baseline: a 3-seat --small-tables group's fair
// split is 1/3, not 1/5). `presentCount` is the caller's job to supply (table.js passes
// state.seats.ringSize); a missing/non-positive value falls back to PERSONS.length, the old
// baseline -- never a divide-by-zero, and a table with no seat info yet still renders.
// `null` whenever there is nothing to show yet: no talk_share event, or an ownPerson outside
// PERSONS (unknown seat).
export function ownTalkShare(talkShare, people, ownPerson, presentCount) {
  if (!talkShare || !Array.isArray(talkShare.shares)) return null;
  if (!PERSONS.includes(ownPerson)) return null;
  const shares = new Map(talkShare.shares.map((sh) => [sh.person, sh]));
  const shownWords = PERSONS.reduce((sum, p) => sum + (Number((shares.get(p) || {}).words) || 0), 0);
  if (shownWords <= 0) return null;
  const ownWords = Number((shares.get(ownPerson) || {}).words) || 0;
  const n = Number.isInteger(presentCount) && presentCount > 0 ? presentCount : PERSONS.length;
  return { own: ownWords / shownWords, average: 1 / n };
}

// The words spoken by a speaker this panel shows no bar for (unmapped/Anonymous) -- shown
// as a small grey note next to the bars, never an extra bar row.
export function talkShareUnassignedWords(talkShare) {
  const total = Number(talkShare && talkShare.total_words) || 0;
  const shares = (talkShare && Array.isArray(talkShare.shares)) ? talkShare.shares : [];
  const shownWords = shares.filter((sh) => PERSONS.includes(sh.person))
    .reduce((sum, sh) => sum + (Number(sh.words) || 0), 0);
  return Math.max(0, total - shownWords);
}

// the continuous evaluator's view-model. `null` before
// the hub's first "discussion_eval" event ever arrives (0-12 min, nothing to show,
// not an empty/placeholder block) -- renderDiscussionEval() hides the whole thing on null.
// A row's `disagreement` flag is true only while NOTHING is confirmed yet and 2+
// unconfirmed candidates compete; a lone open candidate, or a confirmed one plus leftover
// open candidates, is not a disagreement (confirming one is what makes the line go away).
export function discussionEvalView(discussionEval) {
  if (!discussionEval) return null;
  const rows = (discussionEval.rows || []).map((r) => ({
    w: r.w,
    status: r.status,
    bold: Array.isArray(r.bold) ? r.bold.slice() : [],
    struck: Array.isArray(r.struck) ? r.struck.slice() : [],
    open: Array.isArray(r.open) ? r.open.slice() : [],
    // a replace op's superseded answer, kept OUT of `struck` (that
    // stays reserved for a plain reject) so renderDiscussionEval() can show the two
    // distinctly (the rejected-vs-replaced distinction).
    replaced: Array.isArray(r.replaced)
      ? r.replaced.map((x) => ({ text: x.text, replacedBy: x.replaced_by })) : [],
    disagreement: r.status === "disagreement",
  }));
  return { busy: !!discussionEval.busy, prompt: !!discussionEval.prompt, rows };
}

// seven W-questions catalogue, shown above the speak
// button for the whole "sort" step (unlike discussionEvalView() above, which stays hidden
// until the minute-12 evaluation) -- a calm, static list, built once, never ticked or
// reordered (same "add, never rebuild" posture the setting-check catalogue already uses).
// `strings.discussion.wLabels`'s own key order is the catalogue's fixed order.
export function discussionCatalogueRows(strings) {
  return Object.keys(strings.discussion.wLabels).map((w) => ({
    w,
    label: strings.discussion.wLabels[w],
    text: strings.discussion.catalogue[w],
  }));
}

export function discussionCatalogueVisible(step) {
  return step === "sort";
}

// `discussionEval` itself never resets on a step
// change (the hub simply stops sending new "discussion_eval" events once "sort" ends --
// the client's own copy of the last one stands), so discussionEvalView() alone stayed
// non-null long after the room had moved on to the prologue, and renderDiscussionEval()
// kept the W-question block ("Now sum up ..."/"From what I heard ...") showing underneath
// the writing scene/text. Same step gate discussionCatalogueVisible above already
// applies to its own sibling block -- renderDiscussionEval() reads this wrapper instead of
// discussionEvalView() directly.
export function discussionEvalVisible(step, discussionEval) {
  return step === "sort" ? discussionEvalView(discussionEval) : null;
}

// Sort pairs: the shared contrast screen's view-model.
// `material` reads the sort event's `material.persons` map ({personId: [bullets]}) -- shown
// as the collapsed "From the introductions" section, never "Material per role" (must not
// suggest the persons are the play's characters). `echo` ("Your additions") is already
// oldest-first/newest-last as the backend appends it -- never reordered here.
//
// Each echo entry may carry a `pair` index (the contrast pair
// it continues, assigned by the one echo model call, already validated server-side against
// this very pair list). Here that index is turned into each pair's own `additions` array
// (same order as `echo`); an entry whose `pair` names no real position in `pairs` (null, out
// of range, or the field missing on an old/switched-off entry) stays in the top-level `echo`
// list instead -- the general list this screen already had before.
export function pairsView(sortEv, people) {
  const pairs = (sortEv && Array.isArray(sortEv.pairs)) ? sortEv.pairs : [];
  const personsMap = (sortEv && sortEv.material && sortEv.material.persons) || {};
  const material = Object.keys(personsMap)
    .filter((p) => Array.isArray(personsMap[p]) && personsMap[p].length)
    .map((p) => ({ person: p, label: (people[p] && people[p].name) || "", bullets: personsMap[p] }));
  const allEcho = (sortEv && Array.isArray(sortEv.echo)) ? sortEv.echo : [];
  const hasPair = (e, i) => Number.isInteger(e.pair) && e.pair === i;
  const pairsWithAdditions = pairs.map((p, i) => ({ ...p, additions: allEcho.filter((e) => hasPair(e, i)) }));
  const echo = allEcho.filter((e) => !pairs.some((_, i) => hasPair(e, i)));
  return { pairs: pairsWithAdditions, material, echo };
}

// setting_check: open = hollow square, answered = green tick + answer. The
// wire event only ever carries a question `id`, never its text -- `labels` is the fixed
// id -> text lookup (the setting-question catalogue, mirrored in strings.js);
// an id outside that catalogue falls back to the bare id, never "undefined".
export function checklistRows(settingCheck, labels) {
  // Before the first setting_check event, every question in the known catalogue (its ids
  // come from `labels`, the wire event never carries the catalogue itself) is open -- a
  // calm, informative default, not an empty list.
  const items = (settingCheck && Array.isArray(settingCheck.items)) ? settingCheck.items
    : Object.keys(labels || {}).map((id) => ({ id, state: "open", answer: null }));
  return items.map((it) => ({
    id: it.id,
    label: (labels && labels[it.id]) || it.id,
    state: it.state === "answered" ? "answered" : "open",
    answer: it.state === "answered" && typeof it.answer === "string" ? it.answer : "",
  }));
}

// W-questions move up in the second half -- once
// the staged hint has fired at least once (level >= 1), open rows move above answered ones
// so the group sees what is left without hunting for it; before the first hint, the
// catalogue's own fixed order stands undisturbed. A separate step from checklistRows()
// itself, which other callers (finalOpenItem) still need in its original, stable order.
export function orderedForHint(rows, hintLevel) {
  if (!(hintLevel >= 1)) return rows;
  return [...rows.filter((r) => r.state === "open"), ...rows.filter((r) => r.state !== "open")];
}

// "Final query" (spec: once the checklist narrows to one open question, show it big with its
// own ring) -- derived from the checklist itself, not a wire flag of its own.
export function finalOpenItem(settingCheck, labels) {
  const open = checklistRows(settingCheck, labels).filter((r) => r.state === "open");
  return open.length === 1 ? open[0] : null;
}

// setting_hint: the staged 50/75/90% banner. The backend already composes the
// final sentence (including any "Still open: ..." chips) into `text` -- this file only turns
// the level into "how urgent", never reformats the sentence itself.
export function hintBanner(settingHint) {
  if (!settingHint || !settingHint.text) return null;
  return { level: settingHint.level, text: settingHint.text, urgent: settingHint.level >= 3 };
}

// No block-countdown field exists in the contracts (talk_share/sort-pairs/setting_check/
// setting_hint) -- the staged hint LEVEL is the only time signal phones 1/3 get for the
// Sort+Setting block's ambient ring, so this maps it onto a drained fraction. Before the
// first hint arrives the ring reads full (nothing drained yet), never an empty/blank ring.
const HINT_LEVEL_FRAC = { 1: 0.5, 2: 0.25, 3: 0.1 };
export function hintRingFrac(settingHint) {
  return (settingHint && HINT_LEVEL_FRAC[settingHint.level]) || 1;
}

// The five-step indicator shows only
// while the table agent is still writing. `scene_state` carries no per-step progress, only
// the two in-progress states, so this is a single visibility switch -- never five independent
// ones ticking on their own with no real signal behind them (no spinner).
export function makingVisible(sceneState) {
  return sceneState === "waiting" || sceneState === "late";
}

// Tapping "New version -- show" accepts the pending version.
// The one it replaces moves to `prologuePrevious` so there is a way back, never a silent
// discard.
export function acceptPendingPrologue(s) {
  if (!s.prologuePending) return [];
  s.prologuePrevious = { version: s.prologueVersion, prologue: s.prologue };
  s.prologue = s.prologuePending.prologue;
  s.prologueVersion = s.prologuePending.version;
  s.prologuePending = null;
  return ["scene"];
}

// "back to the previous version": the opposite swap, offering the newer one again rather
// than losing it.
export function goBackToPreviousPrologue(s) {
  if (!s.prologuePrevious) return [];
  const prev = s.prologuePrevious;
  s.prologuePending = { version: s.prologueVersion, prologue: s.prologue, whatChanged: null };
  s.prologue = prev.prologue;
  s.prologueVersion = prev.version;
  s.prologuePrevious = null;
  return ["scene"];
}

// Phone 4 Now (nothing about the person while she introduces herself; from the first
// answer: current person on top with her live bullets): gates the current interviewee's
// live text/bullets on having reached `answering` or `pass_on` -- introducing (listening/
// detected/not_recognised/ready) shows nothing yet, never a half-written name.
const NOW_VISIBLE_TURN_STATES = new Set(["answering", "pass_on"]);
export function nowShowCurrent(turn) {
  return Boolean(turn && NOW_VISIBLE_TURN_STATES.has(turn.state));
}

// Phone 4 Now: a bare "Role {n}" placeholder is meaningless on the
// floor while a seat's role is still unknown. Priority: the role once it is known (a bold
// "Now: what X is saying" heading, doubling as the task/purpose line above the live words/
// bullets); else the current turn's assigned object ("Person at <object>", variant C); else
// a plain "not yet" line -- `current` itself being null/not-PERSONS (nothing to show at all,
// e.g. before the first turn) is handled by the caller, never reaching here.
// Combined header: the same role-label source micLines/
// questionsLines() already read for the current turn's person -- turn.card.label (lap 1
// only), else turn.expectedLabel (every lap), else the role_names label this page already
// has for them (a reconnect after the turn event fired). `current` lets a stale `turn`
// (the previous person's, while the combined header still shows the tracked interviewee)
// fall straight to the people[] lookup instead of a mismatched label.
export function currentRoleLabel(turn, people, current) {
  if (turn && turn.person === current) {
    const label = (turn.card && turn.card.label) || turn.expectedLabel;
    if (label) return label;
  }
  return (people[current] && people[current].name) || "";
}

// Combined header ("is next / introduces themselves / answers"): derived from the same
// turn.state the mic/questions phones already branch on (micLines/questionsLines), not a
// new flow signal. `pass_on` reads the same as `answering` -- nowShowCurrent() keeps that
// person's bullets on screen through the hand-over, so her status line stays put too,
// rather than flipping to "is next" for someone the wire has not named yet.
const NOW_DOING_KEY = { ready: "isNext", listening: "introducesSelf", detected: "introducesSelf",
  not_recognised: "introducesSelf", answering: "answers", pass_on: "answers" };
export function nowDoing(strings, turn) {
  const key = turn && NOW_DOING_KEY[turn.state];
  return key ? strings.now[key] : "";
}

export function nowLabel(strings, current, people, turn) {
  const name = people[current] && people[current].name;
  if (name) return strings.now.heading.replace("{name}", name);
  const obj = turn && turn.person === current && turn.card && turn.card.object;
  if (obj) return strings.now.personAtObject.replace("{object}", obj);
  return strings.now.waiting;
}

// "below small cards of the persons who already answered (2-3 top bullets each)": anyone
// with at least one logged bullet, other than the current interviewee, in PERSONS order
// (stable -- never reshuffled as more people answer).
export function answeredOthers(people, current, max = 3) {
  return PERSONS.filter((p) => p !== current && people[p] && people[p].bullets.length > 0)
    .map((p) => ({ person: p, label: people[p].name || "", bullets: people[p].bullets.slice(0, max) }));
}

// The combined panel's own
// "Already spoke" block, replacing answeredOthers() above for that one caller only --
// #panel-now (the older card-grid view, deliberately left
// untouched: no second panel) keeps answeredOthers()'s own PERSONS-order/flat-cap behaviour
// untouched. Two differences the contract ("1-2 per answer") needs:
// - order by most recent answer first (lastAnsweredSeq desc), never seat order;
// - every round's notes stay on screen, newest round first, each round capped at
// `maxPerRound` (never the single flat slice that only ever reaches round 1).
export function answeredOthersAccumulated(people, current, maxPerRound = 2) {
  return PERSONS.filter((p) => p !== current && people[p] && people[p].bulletRounds.length > 0)
    .map((p) => ({ person: p, label: people[p].name || "", seq: people[p].lastAnsweredSeq,
                    bullets: people[p].bulletRounds.slice().reverse()
                      .flatMap((round) => round.slice(0, maxPerRound)) }))
    .sort((a, b) => b.seq - a.seq)
    .map(({ seq, ...row }) => row);
}

export function onVad(s, speaking) {
  s.speaking = !!speaking;
  s.pulse = s.speaking ? pulseTarget(s) : null;
  return ["pulse"];
}

export function onTapName(s, person) {
  if (!PERSONS.includes(person)) return [];
  s.pulse = person;
  return ["pulse"];
}

function addUnique(list, items) {
  for (const it of items || []) {
    const v = String(it);
    if (!list.includes(v)) list.push(v);   // add, never reorder
  }
}

// Whether this room mode starts the phone's grid ride: a transition the hub flagged
// `grid_fade` (the layout's grid milestone), whatever its label (instance content).
export function isGridRideMode(roomMode) {
  return !!(roomMode && roomMode.mode === "transition" && roomMode.gridFade === true);
}

export function applyEvent(s, ev) {
  if (!ev || typeof ev !== "object") return [];
  if (Number.isInteger(ev.seq) && ev.seq > s.lastSeq) s.lastSeq = ev.seq;
  const p = s.people[ev.person];
  switch (ev.type) {
    case "questions":
      s.questions = { question_id: ev.question_id, options: (ev.options || []).slice(0, 3),
                      asker: ev.asker, interviewee: ev.interviewee, last: !!ev.last };
      if (s.speaking) { s.pulse = pulseTarget(s); return ["questions", "pulse"]; }
      return ["questions"];
    case "pulse":
      if (!PERSONS.includes(ev.person)) return [];
      s.pulse = ev.person;
      return ["pulse"];
    case "words":
      if (!p) return [];
      p.words = String(ev.text || "");
      return ["person:" + ev.person];
    // A passive seat must show these
    // growing DURING the answer, not only once bullets_final lands at answer end -- so each
    // one is appended to the live preview list, never replaces it (table.js renders
    // bullets.concat(interim), "add, never rebuild").
    case "bullet_interim":
      if (!p) return [];
      p.interim.push(String(ev.text || ""));
      p.words = "";
      return ["person:" + ev.person];
    case "bullets_final":   // legacy no-op: the server no longer sends this type
      if (!p) return [];
      for (const b of ev.bullets || []) { p.bullets.push(String(b)); p.bulletTerms.push(null); }
      p.interim = [];
      return ["person:" + ev.person];
    // the server's rolling-note redesign: `bullets` is always the
    // COMPLETE current note for `answer_id` (<=3 items), never a delta -- so a non-final
    // event is a full-list REPLACE of the open answer's interim note (grows/changes, never
    // drops a bullet already shown), and a final event moves that complete note into the
    // person's permanent, accumulated bullets (same place bullets_final used to write to).
    case "bullets_live": {
      if (!p) return [];
      const bullets = (ev.bullets || []).map((b) => String(b));
      // one wall word per note, `terms[i].note` indexes
      // `bullets`; kept index-aligned (word or null) so phone and wall stay pairable.
      const words = bullets.map(() => null);
      for (const t of ev.terms || []) {
        if (t && Number.isInteger(t.note) && t.note >= 0 && t.note < words.length && words[t.note] === null) {
          words[t.note] = String(t.label);
        }
      }
      if (ev.final) {
        for (const b of bullets) p.bullets.push(b);
        // one more array in bulletRounds per finalized answer, plus
        // this person's new position in the room-wide answer order (s.answerSeq), so the
        // combined panel can show every round's notes, newest round and newest answerer first.
        p.bulletRounds.push(bullets);
        s.answerSeq += 1;
        p.lastAnsweredSeq = s.answerSeq;
        // the index-aligned wall word per note lands in
        // bulletTerms alongside bullets, same index, so phone and wall stay pairable.
        for (const w of words) p.bulletTerms.push(w);
        p.interimBullets = [];
        p.interimTerms = [];
      } else {
        p.interimBullets = bullets;
        p.interimTerms = words;
      }
      return ["person:" + ev.person];
    }
    case "terms":
      addUnique(s.terms, (ev.terms || [])
        .filter((t) => t && Array.isArray(t.persons) && t.persons.length >= 2).map((t) => t.term));
      return ["terms"];
    case "frame_observations":
      addUnique(s.frame, ev.items);
      return ["frame"];
    // A newer ready version
    // arriving while a DIFFERENT one is already on screen is never swapped in -- it becomes
    // an offer (`prologuePending`, accepted via acceptPendingPrologue()) instead, so a
    // reconnect resending the hub's current scene_state (the bug's "every reconnect" half)
    // cannot replace text under a reader either. The first ready version, or a resend of the
    // version already shown, still applies directly.
    case "scene_state": {
      // startedAt is scene.py SceneHook's own
      // started_at, stable within one run (including a reconnect) and different after a
      // real desk reset -- table.js's prologueSeenKey() needs it alongside `version` since
      // the version counter itself restarts at 1 on every reset.
      s.scene = { state: ev.state, version: ev.version, startedAt: ev.started_at ?? null };
      // the writing scene's wall terms (newest first) -- only while waiting/late;
      // a "ready" without the key keeps the last list.
      if (Array.isArray(ev.wall_terms)) s.wallTerms = ev.wall_terms.filter((t) => typeof t === "string");
      const p = ev.prologue && typeof ev.prologue === "object" ? ev.prologue : null;
      if (ev.state === "ready" && p && s.prologue && s.prologueVersion !== ev.version) {
        s.prologuePending = { version: ev.version, prologue: p,
                               whatChanged: typeof ev.change === "string" ? ev.change : null };
      } else {
        s.prologue = p;
        s.prologueVersion = p ? ev.version : null;
        s.prologuePending = null;
      }
      return ["scene"];
    }
    case "setting":                          // the setting round's full snapshot; the prologue panel reads it
      s.setting = ev;
      return ["setting"];
    case "release":                          // the one tap's release state, phone 3 and 2/4/5
      s.release = { state: ev.state, mode: ev.mode, version: ev.version, quote: ev.quote,
                    released_at: ev.released_at };
      return ["release"];
    case "sort":                             // the sort step's full snapshot
      s.sort = ev;
      return ["sort"];
    case "discussion_eval":                  // the continuous evaluator snapshot
      s.discussionEval = ev;
      return ["discussionEval"];
    // The W-question pulse's own cue-clock deadline, sent
    // once at entry, decoupled from "discussion_eval" above (which stays null/hidden
    // for the whole first 12 minutes) -- this event carries no rows at all).
    case "discussion_eval_clock":
      s.discMin12AtMs = typeof ev.min12_at_ms === "number" ? ev.min12_at_ms : null;
      return ["discMin12AtMs"];
    case "status":
      s.stt = ev.stt;
      return ["status"];
    case "step": {
      const prevStep = s.step;
      s.step = typeof ev.step === "string" ? ev.step : null;
      // The hub may ride an optional
      // `feedback_mode` ("off"|"live") along the same `step` event -- absent stays null,
      // read by feedbackMode() below as "today's audio default, unaffected".
      s.stepFeedbackMode = ev.feedback_mode === "off" || ev.feedback_mode === "live" ? ev.feedback_mode : null;
      const dirty = ["step"];
      // the step change OUT of the discussion step ("sort") must
      // clear the whole discussion-eval snapshot once, cleanly -- nothing else ever
      // resets `discussionEval`, and renderDiscussionEval() only re-runs on its OWN
      // dirty key, so a stale snapshot otherwise keeps showing (#discussion-eval,
      // "Now sum up...", "From what I heard...") straight through.
      if (prevStep === "sort" && s.step !== "sort" && s.discussionEval !== null) {
        s.discussionEval = null;
        dirty.push("discussionEval");
      }
      // Same cleanup, same reason, for the pulse's own clock -- a stale deadline from
      // a previous visit must not silently resume pulsing a re-entered "sort" some other way.
      if (prevStep === "sort" && s.step !== "sort" && s.discMin12AtMs !== null) {
        s.discMin12AtMs = null;
        dirty.push("discMin12AtMs");
      }
      return dirty;
    }
    case "mic_off": {                        // this table is finished, every phone shows it
      if (s.micOff) return [];
      s.micOff = true;
      // the poster's own title rides the SAME event, additively --
      // absent on an older/titleless payload, never a blank placeholder. table.js's "micOff"
      // dirty handler (onMicOff()) also re-renders the prologue panel so this is picked up.
      s.posterTitle = typeof ev.title === "string" && ev.title ? ev.title : null;
      s.posterTitleStatus = typeof ev.title_status === "string" ? ev.title_status : null;
      return ["micOff"];
    }
    case "view_state":                       // this socket's mic state: granted | refused | null
      s.mic = ev.mic === "granted" || ev.mic === "refused" ? ev.mic : null;
      return ["mic"];
    case "picked":                           // a question tapped on the questions phone, for all five
      if (typeof ev.question_id !== "string" || typeof ev.option_id !== "string") return [];
      s.picked = { question_id: ev.question_id, option_id: ev.option_id };
      // fb E2E: the hub's own-question pick carries the recognised text (the hub
      // set_own_question_text); answererPickedText() reads it from here.
      if (typeof ev.own_question_text === "string" && ev.own_question_text) {
        s.picked.own_question_text = ev.own_question_text;
      }
      return ["picked"];
    case "role_prompt":                      // automatic role detection: say/detected/notRecognised
      if (typeof ev.key !== "string") return [];
      s.rolePrompt = { key: ev.key, role: typeof ev.role === "string" ? ev.role : null };
      return ["rolePrompt"];
    // The travelling phone's turn state machine, one event per
    // change and on hello. `card` (the expected role's label/object/bio/story) rides along
    // only on lap 1. story is the role's own first-person text, read aloud for the intro;
    // bio is an optional short line, empty for all five roles today.
    case "turn": {
      if (typeof ev.state !== "string") return [];
      const card = ev.card && typeof ev.card === "object" ? {
        label: typeof ev.card.label === "string" ? ev.card.label : "",
        object: typeof ev.card.object === "string" ? ev.card.object : "",
        bio: typeof ev.card.bio === "string" ? ev.card.bio : "",
        story: typeof ev.card.story === "string" ? ev.card.story : "",
        // additive -- the object_icons.json id
        // (the hub icon_for_object), so the interview-mic head band can show the object
        // as a symbol instead of a bare word.
        icon: typeof ev.card.icon === "string" ? ev.card.icon : "",
      } : null;
      s.turn = { state: ev.state, lap: Number.isInteger(ev.lap) ? ev.lap : null, first: !!ev.first,
                 person: PERSONS.includes(ev.person) ? ev.person : null,
                 expectedLabel: typeof ev.expected_label === "string" ? ev.expected_label : "", card,
                 // additive -- false while a seat-mode turn waits for its Speak tap
                 mic_open: ev.mic_open === false ? false : true,
                 // additive, the hub's own one-way latch
                 // (true once Go has ended role_finding for this table, never false again) --
                 // waitingBoard() reads this to tell "nobody has connected/started yet" (the
                 // login wait, turn.state "ready" because the table is fresh) apart from
                 // "Go just opened the interview, turn.state is 'ready' again because lap 1's
                 // first turn hasn't started" -- both share the exact same raw step/turn.state.
                 pastRoleFinding: !!ev.past_role_finding };
      return ["turn"];
    }
    // Waiting board: which seats are connected right now, plus each
    // seat's static object (the hub `seats` event, additive next to view_state/turn) -- a
    // non-array `objects` or a missing `ring_size` is ignored outright (the board has nothing
    // sane to render); a non-string object inside it becomes "" rather than dropping the row,
    // so the board always has exactly ring_size seats, same spirit as talkShareRows above.
    case "seats": {
      if (!Number.isInteger(ev.ring_size) || !Array.isArray(ev.objects)) return [];
      s.seats = { connected: Array.isArray(ev.connected) ? ev.connected.filter((n) => Number.isInteger(n)) : [],
                  ringSize: ev.ring_size, objects: ev.objects.map((o) => typeof o === "string" ? o : ""),
                  icons: Array.isArray(ev.icons) ? ev.icons.map((i) => typeof i === "string" ? i : "") : [],
                  startSeat: Number.isInteger(ev.start_seat) ? ev.start_seat : null,
                  smallTables: ev.small_tables === true };
      // own slice, deliberately kept off `seats` above (its
      // exact-equality tests predate this slice and must not gain new keys).
      s.seatsLogin = { names: Array.isArray(ev.names) ? ev.names.map((n) => typeof n === "string" ? n : "") : [],
                       mic: Array.isArray(ev.mic) ? ev.mic.map((m) => (m === "allowed" || m === "blocked" || m === "busy") ? m : null) : [],
                       supported: Array.isArray(ev.mic) };
      return ["seats"];
    }
    // The fixed-seat sequencer's snapshot, resent in
    // full on every change (the server's own `payload()`) -- additive, ignored
    // by anything older, same contract as every other case here. Non-null only during the
    // self-introduction sub-phase of role_finding (no own "vorstellen" step any more).
    case "vorstellen": {
      if (!Array.isArray(ev.order)) return [];
      s.vorstellen = { order: ev.order.filter((p) => PERSONS.includes(p)),
                        current: PERSONS.includes(ev.current) ? ev.current : null,
                        speaking: PERSONS.includes(ev.speaking) ? ev.speaking : null,
                        startedAt: typeof ev.started_at === "number" ? ev.started_at : null,
                        perPersonS: typeof ev.per_person_s === "number" ? ev.per_person_s : null,
                        done: Array.isArray(ev.done) ? ev.done.filter((p) => PERSONS.includes(p)) : [] };
      return ["vorstellen"];
    }
    // One entry per seat, sent once on entering the
    // sub-phase -- same broadcast-to-everyone shape as role_names (every phone gets every
    // seat's points, table.js picks only its own). An object, not an array, so a missing/
    // malformed entry for one seat never drops every other seat's points too.
    case "vorstellen_points": {
      if (ev.persons === null || typeof ev.persons !== "object") return [];
      s.vorstellenPoints = ev.persons;
      return ["vorstellenPoints"];
    }
    // the hub's own per-seat speaking time for the room-wide feedback round
    // (the server, holder time off the room speak queue) -- own seconds and
    // the room average over everyone present, sent to THIS seat only.
    case "feedback_talk_share": {
      const own = Number(ev.own_seconds), avg = Number(ev.average_seconds);
      if (!Number.isFinite(own) || !Number.isFinite(avg)) return [];
      s.feedbackTalkShare = { own_seconds: Math.max(0, own), average_seconds: Math.max(0, avg) };
      return ["feedbackTalkShare"];
    }
    case "talk_share":                       // phone 3/5's talk-share list
      if (!Array.isArray(ev.shares)) return [];
      s.talkShare = { shares: ev.shares, total_words: Number(ev.total_words) || 0 };
      return ["talkShare"];
    case "setting_check":                    // the W-checklist's live state
      if (!Array.isArray(ev.items)) return [];
      s.settingCheck = { items: ev.items, source: typeof ev.source === "string" ? ev.source : "none" };
      return ["settingCheck"];
    case "setting_hint":                     // the staged 50/75/90% banner
      if (typeof ev.level !== "number") return [];
      s.settingHint = { level: ev.level, open: Array.isArray(ev.open) ? ev.open : null,
                         text: typeof ev.text === "string" ? ev.text : "" };
      return ["settingHint"];
    case "role_names": {                     // role text per placeholder, never a person's name
      const names = ev.names && typeof ev.names === "object" ? ev.names : {};
      const dirty = [];
      for (const q of PERSONS) {
        if (typeof names[q] === "string" && names[q] !== s.people[q].name) {
          s.people[q].name = names[q];
          dirty.push("person:" + q);
        }
      }
      return dirty.length ? [...dirty, "names"] : [];
    }
    // room modes -- full-screen colour + one phase word while the
    // moderator explains, nothing else, no buttons, mic off. Pushed on every change
    // AND on every hello (the hub), so a fresh connect during a transition shows it too.
    case "room_mode":
      if (ev.mode !== "work" && ev.mode !== "transition") return [];
      s.roomMode = { mode: ev.mode, labelKey: typeof ev.label_key === "string" ? ev.label_key : null,
                     colour: typeof ev.colour === "string" ? ev.colour : null,
                     // the transition at which the pages fade the grid (the phone's own
                     // grid ride keys on this, never on the label)
                     gridFade: ev.grid_fade === true,
                     // the hub's own set_room_mode()
                     // rides the current Room Look snapshot along on this SAME event (the
                     // phone has no /wall/room-look.json-style poll of its own) -- stored
                     // verbatim, null when absent/not an object, same "unset" posture every
                     // other Room Look consumer already has.
                     roomLook: (ev.room_look && typeof ev.room_look === "object") ? ev.room_look : null };
      return ["roomMode"];
    // (start-from-desk mode): pushed on every change AND on
    // every hello (the hub), same shape as room_mode above -- a fresh connect while the
    // table is still locked must show that at once, not only after the next change.
    case "start_lock":
      s.startLocked = !!ev.locked;
      return ["startLocked"];
    // Role finding: one per socket, on entering role_finding and on a
    // late/reconnecting seat hello during it (the hub) -- same card shape as turn.card.
    case "role_finding_card":
      s.roleFindingCard = (ev.card && typeof ev.card === "object") ? ev.card : null;
      return ["roleFindingCard"];
    default:
      return [];   // additive contract: a type this page does not know is ignored
  }
}

// Room-wide feedback screen:
// the `speak_queue` event itself still bypasses this file entirely (table.js's own comment
// above createSpeakQueueUI's import: "own module, no table-state.js involvement") -- these
// two helpers land here anyway because a new module is out of scope and they must
// stay plain/DOM-free/importable, same as every other derived-state function in this file.
// `sawRoomScope` is table.js's own bookkeeping (a `scope: "room"` speak_queue event seen
// since the last step change) -- this function only classifies it, it never tracks it.
//
// Three states, not two. Priority, highest first: an explicit
// `stepFeedbackMode: "off"` always wins (the hub closed the round on purpose, even if a stray
// scope:"room" event leaked through) -- "off" shows a closing card with no link at all; an
// explicit "live", or a scope:"room" event already seen for this step, is the live room
// screen; `stepFeedbackMode` absent (null, the field never sent) falls back to today's
// unaffected default -- audio, unless a scope:"room" event already flipped it live, exactly
// as before this refinement.
export function feedbackMode(step, stepFeedbackMode, sawRoomScope) {
  if (step !== "feedback") return "audio";
  if (stepFeedbackMode === "off") return "off";
  if (stepFeedbackMode === "live" || sawRoomScope) return "live";
  return "audio";
}

// A second tap on the same
// Speak/Done/Take-over button within 800ms is a double-tap, not two distinct requests -- the
// repeat must never reach the wire as a second speak_request/speak_done/speak_takeover. Pure
// decision only, keyed on (type, person): table.js owns the clock (`t`) and carries `lastTap`
// across calls, same split as feedbackMode()/sawRoomScope above.
export function debounceSpeakTap(lastTap, type, person, t, windowMs = 800) {
  if (lastTap && lastTap.type === type && lastTap.person === person && t - lastTap.t < windowMs) {
    return { send: false, lastTap };
  }
  return { send: true, lastTap: { type, person, t } };
}
