// CoThinker — the instance's phone page: every word the page shows (English).
// Draft wording; an instance overrides it through its own strings override.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export const STRINGS = {
  lang: "en",
  title: "Table",
  // This line names the frame on every step, outside any panel. Generic
  // default; an instance sets its own title through the strings override.
  frameHeader: "Workshop",
  // The reference design's own per-cue head BAND word, verbatim -- replaces
  // frameHeader above on exactly the panels table-state.js frameHead() names; every other
  // panel (prologue-in-feedback, ...) keeps the static frameHeader title untouched. The
  // bullet on "microphone"/"microphoneYouSpeak" is the tool's own "●" text, not CSS.
  frameHead: {
    login: "Login",
    yourRole: "Your role",
    introduce: "Introduce",
    microphone: "● Microphone",
    questions: "Questions",
    listening: "Listening",
    discussion: "Discussion",
    microphoneYouSpeak: "● Microphone · you speak",
    prologue: "Prologue",
  },
  start: "Mic on",
  listening: "The table is listening",
  namePlaceholder: "Role at this seat",
  intro: "Introduce yourself",
  frameTitle: "Observations",
  termsTitle: "Shared terms",
  noMic: "No microphone – please allow access",
  pickTitle: "What job does this phone have?",
  views: {
    mic: "Mic",
    questions: "Questions",
    timer: "Timer",
    now: "Now speaking",
    all: "All roles",
  },
  micRefused: "Another phone at this table is already recording. This phone is not recording.",
  // The own panel for a seat QR card scanned a second time, see strings.js.
  seatTaken: {
    title: "Seat {n} is already taken",
    busyBody: "Is this your seat? Then this page is probably open in another tab or browser "
             + "on your phone — close the other one and tap “Try again”. Otherwise "
             + "scan the card of a free seat.",
    reclaimedBody: "This seat is now open in another tab.",
    tryAgain: "Try again",
  },
  timerIdle: "–",
  // the asker's third tap option, next to the 2 proposed questions --
  // a control, never a deck card, so it carries no question text of its own.
  ownQuestion: "Own question",
  introNow: "Introduction round",
  // Replaces the old bare "Now" --
  // the combined panel's own two block labels (literal wording per the reference design's
  // own mockup text), plus the panel-wide "Listening" band
  // every seat reaching this panel gets unconditionally (views.js routes view "combined"
  // here only for the passive seats, never the asker/answerer).
  combinedTask: "Listening",
  speakingNow: "Speaking now",
  alreadySpoke: "Already spoke",
  // The timer/now phones have no task of their
  // own during the interview -- this short heading says so, instead of showing nothing.
  phoneTask: {
    timer: "Timer -- nothing to do.",
    now: "Now -- nothing to do.",
  },
  roleFallback: "Role {n}",
  // Phone 4 Now: never a bare "Role {n}" placeholder -- a known
  // role's bold task/purpose heading, else the seat's assigned object, else this.
  now: {
    heading: "Now: what {name} is saying",
    personAtObject: "Person at {object}",
    waiting: "Waiting for the first answer",
    isNext: "is next",
    introducesSelf: "introduces themselves",
    answers: "answers",
  },
  // Automatic role detection, replacing the tap-to-introduce round.
  rolePrompt: {
    say: "Say your role and introduce yourself.",
    detected: "{role} detected",
    notRecognised: "Not recognised – please say your role again",
  },
  buttons: {
    frame_choice: "Choose a focus",
    write_scene: "Write the prologue",
    write_ourselves: "We write it ourselves",
    release: "Release",
    edit: "Edit",
    withdraw: "Withdraw",
  },
  sceneState: {
    waiting: "Your prologue is being written",
    late: "Your prologue needs a moment longer",
    ready: "Your prologue",
    failed: "Your beginning",
    editing: "You are editing the scene",
    released: "Released",
  },
  prologue: {
    settingTitle: "Your setting",
    late: "Here is your setting once more.",
    failed: "The prologue did not arrive this time. Your setting is your beginning.",
    retry: "Try again",
    quote: "“{a}”",
    open: "not answered yet",
    endsHere: "Your prologue ends here on purpose. It continues on the wall.",
    // A newer version never replaces the text under a reader --
    // it offers itself instead, with a way back and an optional one-line "what changed".
    newVersion: "New version – show",
    backToPrevious: "Back to the previous version",
    whatChanged: "What changed: {a}",
    making: ["Reading the setting", "Choosing figures", "Building the scene", "Writing dialogue",
             "Designing the poster"],
    writingHeading: "The assistant is writing your prologue",
    writingSub: "From everything you said.",
    writingLate: "Taking a little longer. Almost there.",
  },
  sort: {
    title: "Sort",
    ask: "Is this right?",
    askHint: "What is missing? What do you see differently? Just say it – the microphone keeps listening.",
    proposal: "Proposed grouping – is this right?",
    common: "In common",
    contrast: "Contrast",
    material: "Your material",
    shared: "Mentioned more than once",
    empty: "Tell each other once more what struck you in the interview.",
    next: "Done sorting? On to the setting.",
    soon: "The setting round starts soon",
    echo: "Your additions",
    pending: "CoThinker is grouping your material.",
  },
  interview: {
    lastTurn: "Last question – then CoThinker sorts your material",
    nextQuestion: "Next question",
    toSorting: "On to sorting",
  },
  turn: {
    // The step-independent band's own phase word
    // for (#frame-band) -- same word both languages, like login.band's "Login".
    band: "Interview",
    start: "Start",
    done: "Done",
    connecting: "Connecting …",
    statusRecording: "Recording",
    statusPaused: "Paused",
    statusNotYet: "Not recording yet",
    // The bold heading for "before start" --
    // leads the ready/pass_on task text, which still names the hand-over object.
    pressStart: "Press Start when you are ready.",
    readyObject: "Pass the phone to the person with {object} in front of her.",
    readyNoObject: "Pass the phone to the next person.",
    readyHint: "Press Start, then say your role and introduce yourself.",
    // "introduce yourself: read your text aloud" (the intro turn,
    // detected by the role-card logic already in micLines()/showCard).
    listening: "Introduce yourself: read your text aloud.",
    listeningHint: "Done unlocks once the assistant has recognised you.",
    readAloud: "Read this aloud to introduce yourself.",
    storyEnd: "End",
    detected: "{role} detected ✓",
    notRecognised: "Not recognised – say your role name once more",
    answering: "Answer the question",
    // "Answer {name}'s question" once the caller resolves the
    // asker's given name; `answering` above stays the fallback with no name.
    answeringNamed: "Answer {name}'s question.",
    // While the asker is still choosing a question,
    // not yet asking one.
    answeringPicking: "{name} is picking a question …",
    // overtime is the ANSWERER's own hint now, never the
    // asker's -- replaces questionsPhone.timeUp ("ask {name} the next question"), a leftover
    // from the time multiple questions shared one turn. The asker does nothing on overtime.
    timeUp: "Time is up – please finish.",
    passOnTitle: "Pass the phone on",
    passOnObject: "to the person with {object} in front of her.",
    passOnNoObject: "to the next person.",
    seatReady: "Your turn – press Start.",              // Variant C seat phone: no hand-over
    // Shown once listening/not_recognised has run
    // for ~20s with no recognition yet -- a short hint, not an error (the desk can still
    // assign the role by hand if it never resolves).
    recognitionHint: "Say briefly who you are.",
    // a reload mid-turn needs a fresh tap (getUserMedia's user gesture) --
    // #mic-resume's own textContent, so the whole banner is the tap target.
    micResumeTap: "Tap to turn the mic back on",
    // the gesture re-open hung > 4 s (getUserMedia/addModule never settled)
    micBlocked: "Mic blocked – reload the page",
    // getUserMedia NotReadableError/AbortError or a hung open -- the device is
    // busy, not refused
    micBusy: "Mic busy – reload the page",
  },
  questionsPhone: {
    beforeStartObject: "Pass the phone to the person with {object} in front of her.",
    beforeStartNoObject: "Pass the phone to the next person.",
    // The same wording as now.introducesSelf --
    // one sentence for the same state, on every phone that shows it.
    introducing: "{label} introduces themselves",
    ask: "Ask {label}",
    // Questions were repeated across sets, so: tap one of the 2 proposed cards, or "Own question",
    // instead of freely reading one of three aloud.
    chooseHeading: "Tap the question you ask {name}.",
    // once the asker has tapped a question (or "own question"),
    // the other options disappear and this line shows instead.
    onePerRound: "Only one question per round.",
    passOnTitle: "Pass the phone on",
    passOnObject: "to the person with {object} in front of her.",
    passOnNoObject: "to the next person.",
    seatWaitingNamed: "{name} is next. Wait until she presses Start.",  // Variant C seat phone
    seatWaiting: "Wait until the next person presses Start.",
  },
  // the reason text next to a
  // locked control (table-state.js controlState()) -- never the turn/queue field names, three
  // short, reusable phrases.
  controlReason: {
    turn: "Waiting for your turn",
    recognition: "Waiting for the assistant to recognise you",
    queueWait: "Waiting for your turn to speak",
    // Start-from-desk mode: the one reason a locked Start
    // button shows before the desk's Go, room-wide.
    startLocked: "Wait -- the moderation starts all tables together",
  },
  // the status line at the top of every screen, in words and an
  // icon (table-state.js statusLine()).
  statusLine: {
    listening: "The assistant is listening",
    youAreSpeaking: "You are speaking",
    youAreNext: "You are next",
    youAreInLine: "You are in line · {n}.",
    questionTo: "Question to {role}",
    waitingFor: "Waiting for {role}",
    writingStory: "The assistant is writing the story",
  },
  setting: {
    title: "Setting",
    discussHint: "Speak freely about all five questions. Afterwards CoThinker asks each one on its own.",
    soon: "CoThinker asks in a moment",
    asks: "CoThinker asks",
    ofN: "Question {n} of {total}",
    nextDiscuss: "Are you ready? Then CoThinker asks now.",
    nextQuery: "Have you agreed? On to the next question.",
    nextButtonDiscuss: "CoThinker asks now",
    nextButtonQuery: "Next question",
    open: "not answered yet",
    done: "Your setting is final",
    quote: "“{a}”",
    hint1: "Think about your setting.",
    hint2: "Still open: {questions}",
    hint3: "Still open: {questions}",
  },
  // Phone 3/5: the talk-share list.
  talkShare: {
    title: "Talk share",
    label: "Share of words spoken so far",
    unassigned: "{words} words not yet assigned to a role",
    // A placeholder's row before CoThinker has
    // recognised that person, not a blank name.
    unknown: "Unknown",
    // The
    // instance's discussion screen shows only the own share, two bars on one scale.
    own: {
      title: "Your speaking time",
      average: "Average",
      you: "You",
    },
  },
  // Sort + Setting (one block, no Next in between): the shared
  // contrast-pairs screen, phones 2/4/5.
  contrastPairs: {
    disagree: "Where you disagree",
    proposed: "Proposed – talk about it",
    fromIntroductions: "From the introductions",
    additions: "Your additions",
    pending: "CoThinker is sorting your material.",
  },
  // Phone 3's W-checklist + staged hint banner.
  settingCheck: {
    questions: {
      wo: "Where does it take place?",
      haus: "What does the house look like?",
      wer: "Who is involved?",
      zeit: "What time of day?",
      beginn: "How does it begin?",
      warum: "Why does it happen? What is at stake?",
    },
    finalQuery: "Last open question",
  },
  release: {
    ask: "Your prologue can go to the wall and the conference app. Do you want to release it?",
    button: "Release",
    done: "Released",
    onWall: "On the wall:",
    // No "withdraw"/"again": no withdraw path on the phones.
    // `withdrawn` only renders as a status line.
    withdrawn: "Withdrawn – none of it is on the wall or in the app any more.",
  },
  conn: {
    connecting: "Connecting to the table",
    closed: "Connection lost – trying again in {s} s",
  },
  stt: {
    ok: "",
    degraded: "Speech recognition delayed",
    fallback: "Speech recognition failed – tap your name when you speak",
  },
  // Closing card of the feedback round, no heading any more (logo/poster/link/
  // domain, see strings.js).
  feedback: {
    link: "Your prologue and poster →",
    domain: "example.org",
    prologueLabel: "Your prologue",
    speakNow: "Speak now",
    // The reference design's own ph-band text for the feedback cue
    // (band:"Feedback") -- same word in both
    // languages, same precedent as login.band ("Login", strings.*.js) in both files. The
    // tool's CSS renders its band uppercase (.ph-band{text-transform:uppercase}); this string
    // is already the literal uppercase text instead of relying on a CSS transform.
    band: "FEEDBACK",
    // The tool's band text on whichever seat currently holds the room-wide mic (same cue,
    // band:"● Microphone · you speak") -- no exact tool wording to pin for the German side,
    // so translated like every other UI sentence (naming convention), not kept
    // literal like `band` above.
    micBand: "● Microphone · you speak",
    offTitle: "Feedback closed",
    offBody: "Thanks for joining in.",
    recordLink: "Record your feedback",
    // the feedback round's own-vs-average two-bar self-check -- row labels
    // only, no digits/minutes anywhere near them (scope correction).
    talkShareAverage: "Average",
    talkShareYou: "You",
  },
  // Placeholder wording, to
  // finalize. "group", never "table" (naming rule).
  // Seven
  // approved W-questions replace five single W-words -- wLabels/catalogue keep
  // this exact key order (who/what/where/when/why/what_for/how) everywhere they are
  // read (schema enum, display rows, prologue input, wLabels, catalogue).
  discussion: {
    // This is the ONE lead line
    // above the catalogue -- it switches, once, to summaryLabel below as soon as the first
    // answer is confirmed (table.js's own swapDiscussionIntro()), replacing the old,
    // separate "Now sum up ..." prompt + summary block retired outright.
    // The step-independent #frame-band's own word,
    // same word desk.phaseLabel.sort already uses.
    band: "Discussion",
    summaryLabel: "From what I heard, you answered …",
    // a replace op's superseded answer gets this marker next to its
    // struck-through text -- visibly distinct from a plain rejection (the
    // rejected-vs-replaced distinction, carried into the phone UI).
    replacedMarker: "replaced",
    wLabels: { who: "Who", what: "What", where: "Where", when: "When", why: "Why",
              what_for: "What for", how: "How" },
    // The always-visible catalogue above the speak button: lead sentence
    // + seven questions with short explanation -- never ticked/reordered,
    // distinct from summaryLabel's evaluation bullets nested under each question now.
    intro: "Do these questions still matter in the future? Maybe they help you develop your idea:",
    catalogue: {
      who: "Who is in the scene? – The characters and their quirks",
      what: "What happens? – What it is about",
      where: "Where does it take place? – The place",
      when: "When? – The time",
      why: "Why? – The motivation",
      what_for: "What for? – The intention",
      how: "How? – The means",
    },
    // Placeholder pending final text ("Who? — still open").
    stillOpen: "— still open",
    // The reference design's own ph-band text
    // for the discussion cue (band:"Discussion") -- same
    // precedent as feedback.band ("FEEDBACK"): the literal uppercase text, not a CSS
    // text-transform. micBand is the tool's own speaking-band text for this cue too
    // (band:"● Microphone · you speak"), identical wording to feedback.micBand -- written
    // out here rather than cross-referenced, same as feedback.band/micBand's own split.
    band: "DISCUSSION",
    micBand: "● Microphone · you speak",
  },
  micOff: {
    title: "Microphone off",
    body: "The prologue and the poster are both done. Look at the wall.",
  },
  wall: {
    group: "Table {n}",
    phaseOverrun: "(time exceeded)",
    // literal replacement for the old
    // self-introduction wording already made obsolete (the interview phase no
    // longer opens with an introduction round). Shown on the wall for workshop_step 0.
    interviewHint: "Interview each other.",
    // The legend row for the anonymous speaker dots (wall-legend.js
    // "speaker"); placeholder wording.
    legendSpeaker: "someone who spoke",
  },
  // The speak queue in the open discussion, speak-queue.js:
  // speakBtn wording.
  speakQueue: {
    speak: "Speak",
    done: "● Done",
    nextLabel: "next: {name}",
    // Standing phone rule (check on every cue): a
    // queued seat shows only its place in line, never a (fake-looking) tappable control --
    // "On the list · {n}."/"after {name}" are retired, the hub promotes the head of the
    // queue to speaker on its own the moment the current speaker taps Done.
    youAreNext: "You are next",
    inLine: "You are in line · {n}",
    // shown instead of speak/done, disabled, while the socket is
    // down -- the tap is dropped, never buffered (speak-queue.js's `isConnected`).
    connecting: "Connecting …",
  },
  // Waiting board: the five-object board before the first turn starts,
  // table.js's #panel-board. Object names themselves come from
  // roles.*.json (the hub's `seats` event), not from here -- this is only the board's own
  // chrome text (board()).
  board: {
    // "connected" names the signal this
    // count actually reports (the hub's own `seats.connected`), "here" read as if the
    // board could see who is physically present at the table.
    connectedOfTotal: "{n} of {total} connected",
    you: "You",
    micHint: "Mic only records in your turn.",
    start: "Start",
    // The button itself always says the plain word
    // "Start" -- locked or not, full or not. Only with exactly one seat still missing does
    // it name who, by their object (boardStart()'s `missingObject`, the only "who" the wire
    // gives for a seat that has not connected yet); every other count is left to the toast
    // above (board.waitAll/allHere), never the button's own text.
    startWithout: "Start without {object}",
    waitAMoment: "Wait a moment",
    otherStarts: "The person with {object} starts.",
    waitAll: "Wait until everyone is connected ({n} of {total})",
    allHere: "Everyone is here, you can start",
    // Start-from-desk mode: the waiting-board toast while
    // the desk has not pressed Go yet, same wording as controlReason.startLocked.
    startLocked: "Wait -- the moderation starts all tables together",
  },
  // room modes -- the full-colour, one-word announcement on every
  // phone AND the wall while the moderator explains (no time limit). One key per
  // phase the hub ROOM_MODE_PHASES can transition into; colour lives there, not
  // here (one source of truth for phones and wall alike). Placeholders until
  // wording.
  room: {
    // Placeholder wording; the real word is delivered later.
    welcome: "Welcome",
    // word + colour (the hub ROOM_MODE_PHASES) + short sentence + icon id,
    // one place -- the "<key>Sentence"/"<key>Icon" suffix convention lets wall.js/table.js
    // derive both from the transition's own label_key without a new wire field.
    timeTravel: "Time travel",
    timeTravelSentence: "We are travelling into the future. Much has changed, "
                        + "and so have you. How does your future self answer "
                        + "the following questions?",
    timeTravelIcon: "motion",
    // one short sentence or two under the word,
    // same phase keys, same single place to change (drafts).
    // Placeholders until the final
    // wording is delivered; empty string = no second line at all.
    envision: "Envision",
    // Short companion text, superseded by the
    // "<key>Sentence" convention below (same purpose, real wording replaces the
    // placeholder, keeps the empty-string-hides-element rule via wallHint instead).
    envisionSentence: "Your visions are the material for the future.",
    envisionIcon: "all",
    backPresent: "BACK IN THE PRESENT",
    // The word above
    // already says "BACK IN THE PRESENT" -- the subtitle repeated it, removed here.
    backPresentSentence: "Feedback round.",
    backPresentIcon: "reset",
  },
  login: {
    // The reference design's own ph-band text (band:"Login") -- the header band above the greeting, same word in both languages.
    band: "Login",
    // The seat number used to ride along
    // here -- dropped now, the reference design's
    // mockup reads "Hello {name}, you are logged in." without it.
    hello: "Hello {name}, you are logged in.",
    micIntro: "To take part, your browser needs permission to use the microphone on "
      + "this page. Tap the button and choose Allow.",
    allow: "Connect microphone",
    allowed: "✓ Microphone connected",
    // The hint line right under the
    // confirmation, so the mic-permission flow doesn't quietly rely on nobody's browser
    // asking a second time. No literal
    // asterisks -- allowedHintP renders this via textContent, never innerHTML, so `*…*`
    // would show up as two literal stars, not emphasis.
    allowedHint: "Keep this page open. If your phone asks again, choose Allow.",
    blocked: "Your browser blocks the microphone. Please open this page in Chrome or "
      + "Safari.",
  },
  // one hint line per WORK phase on the wall -- see strings.js's own
  // comment on this key. The wall-hint keys
  // cover the early cues too; the interview line must NOT
  // reuse "interview" (wall.js's table_wall_hint keeps its own transition untouched --
  // this key list only grows, the dispatch logic is separate scope if needed).
  wallHint: {
    roleFinding: "We introduce each other.",
    introduce: "Who are you? Tell the others.",
    interview: "Interview each other. One at a time.",
    // The seven W-questions as the wall's short form --
    // no longer an ASSUMPTION.
    sort: "Discuss: Who? · What? · Where? · When? · Why? · What for? · How?",
    prologue: "Once upon a future … Read your story out loud to each other.",
    // The reference design's own exact wording for
    // the feedback cue -- supersedes the earlier ASSUMPTION placeholder
    // ("Tap Speak when you want to talk").
    feedback: "Tell us how it was. Tap Speak to talk.",
    // The old
    // "arrive" key is GONE on purpose, not left empty -- shows only the grid +
    // sky, no hint text at all, same "no entry -> STRINGS.wallHint[key]
    // || '' -> no text" posture updateHint() already has for any other unknown key.
    login: "Scan the QR code and connect your microphone.",

    // "Goodbye" -- the hint line replaces "Feedback".
    goodbye: "Goodbye",
  },
  // The phone's goodbye screen -- header + newsletter link button.
  // The notice above the Speak button is an instruction, not "Your
  // turn" -- names the button's own word (speakQueue.speak).
  yourTurn: {
    pressSpeak: "Press Speak",
  },
  goodbye: {
    header: "Goodbye",
    newsletter: "Newsletter",
    results: "Results",
  },
  // The newsletter QR overlay's heading (in place of the Wi-Fi QR's "Wi-Fi").
  wallNewsletter: {
    heading: "Newsletter",
  },
  wallResults: {
    heading: "Results",
  },
  // Role finding: the header ahead of the role text.
  rolle: {
    // The step-independent #frame-band's own word,
    // same word desk.phaseLabel.rolle already uses.
    band: "Find your role",
    greeting: "You are {name}. Take your time to read your role description.",
  },
  // Self-introduction round ("Vorstellen"). Final EN wording.
  vorstellen: {
    // The step-independent #frame-band's own word,
    // same word desk.phaseLabel.vorstellen already uses.
    band: "Introductions",
    alreadyDone: "✓ Introduced",
  },
  // English mirror of strings.js's own desk section --
  // same keys, same {placeholder} tokens (key/placeholder parity).
  desk: {
    phaseLabel: { welcome: "Welcome", sort: "Discussion", prologue: "Prologue", release: "Release",
                 feedback: "Feedback", setting: "Setting", rolle: "Find your role", vorstellen: "Introductions",
                 role_finding: "Find your role" },
    turnState: { ready: "about to tap Start", listening: "introducing themselves",
                not_recognised: "role not recognised", detected: "role recognised",
                answering: "answering", pass_on: "done, handing over" },
    connected: "connected", off: "reconnecting …",
    allPlan: "all on plan", empty: "empty", notApplicable: "n/a",
    noneConnected: "nobody connected",
    live: "Live",
    skip: "Skip role detection", passTurn: "Pass the turn", vorstellenSkip: "Next person", next: "Next phase",
    nextStart: "Start {phase}",
    reset: "Reset", fullDesk: "Full desk", allTables: "All tables",
    // The desk's own un-stick for a poster that used up POSTER_ATTEMPTS
    // failures (the desk page retryPosterVisible() shows this only while status is "failed").
    retryPoster: "Retry poster",
    confirmRetryPoster: "Table {nn}: retry the poster? Status and attempts are reset.",
    nextAll: "Next phase (all)",
    format: "Format", portrait: "Portrait", wide: "Wide", telefon: "Phone",
    confirmJump: "Table {nn}: end the interview now and go to the discussion?",
    confirmPassTurn: "Table {nn}: really pass the turn now? The open answer will be closed.",
    confirmReset: "Reset table {nn}? A fresh run folder -- the old data stays.",
    confirmAll: "Move every table to the next phase? Empty tables are skipped.",
    roomTransition: "Transition: {phase}",
    confirmRoomTransition: "Set every phone and the wall to \"{phase}\"? The moderator explains for "
      + "as long as needed -- only \"Go\" brings the room back.",
    roomGo: "Go",
    roomModeOn: "Transition running",
    waitingForSpeak: " · waiting for Speak",
    legendTitle: "Legend", feedTitle: "Alerts", noFeed: "Nothing to report.",
    cueListTitle: "Cue list", cueLabelHeader: "Cue", cueGo: "Go",
    cueNextLabel: "Next cue: {nr} – {name}",
    cueLastReached: "Last cue reached",
    // Two-step Go -- 1st Go starts the arrival timer, 2nd Go goes to the next cue.
    cueQ0Ready: "Ready – Go starts arrival", cueGoQ0Start: "Go → Start arrival",
    cueLegendCurrent: "Yellow = current cue", cueLegendNext: "Blue = next cue",
    cueBack: "◀ Cue back",
    confirmCueBack: "The cue pointer will then show \"{pointerStep}\", but the tables stay at \"{tableStep}\" -- that does not change here. Go back anyway?",
    // The cue pointer AND every table
    // now go back together (sort/prologue/feedback) -- unlike confirmCueBack above, which
    // still describes the remaining, unchanged case (role_finding/the interview).
    confirmCueBackTakesTablesAlong: "The cue pointer goes back to \"{pointerStep}\" -- every table goes back with it. Go back anyway?",
    cueReset: "Restart everything",
    confirmCueReset: "Restart everything: back to Q0 Arrival, all timers fresh?",
    cueResetScene: "Restart this scene",
    confirmCueResetScene: "Restart scene Q{nr} (including its timer)?",
    cueTitleHeader: "Title", cueModHeader: "Moderation",
    cueDurationHeader: "Duration", cueDurationText: "{min} min",
    cuePlanHeader: "Plan · Actual",
    cuePlanPending: "planned +{min} min · actual –",
    cueJumpHint: "Jump to …: click a row · jump (test) — limited while live",
    // red bar while the desk's hub socket is closed (auto-reconnect).
    offlineReconnecting: "Offline – reconnecting",
    modeShow: "Show", modeProbe: "Probe",
    modeSwitchLabel: "Show/Probe",
    confirmModeProbe: "Switch to Probe? Empty tables get demo material when brought "
      + "forward, clearly marked \"Demo\".",
    confirmModeShow: "Switch back to Show? Empty tables stay empty when brought forward, "
      + "never demo material again.",
    demoBadge: "Demo",
    qrGateOpen: "QR gate: open", qrGateClosed: "QR gate: closed",
    confirmQrGateClose: "Close the seat QR code for the whole room now?",
    confirmQrGateOpen: "Open the seat QR code for the whole room now?",
    // The desk's 'Room look' popup (room_look.RoomLookStore).
    roomLook: "Room look",
    roomLookFloor: "Floor", roomLookWall: "Wall",
    roomLookGrid: "Grid (floor + wall)",
    roomLookGridBrightness: "Grid brightness",
    roomLookGridWidth: "Grid line width (px)",
    roomLookGridPitch: "Grid pitch (m)",
    roomLookWallGraph: "Wall graph",
    roomLookChairR: "Chair circle radius (m)",
    roomLookMarkerR: "QR/object distance (m)",
    roomLookQrCm: "QR size (cm)",
    roomLookLightRadius: "Light pool radius (m)",
    roomLookLightBrightness: "Light pool brightness",
    roomLookRingAlpha: "Chair circle line alpha",
    roomLookRingWidth: "Chair circle line width (px)",
    roomLookMarkWidth: "Seat mark width (cm)",
    roomLookMarkHeight: "Seat mark height (cm)",
    roomLookMarkBrightness: "Seat mark brightness",
    roomLookMarkFeather: "Seat mark feather (cm)",
    // The big ring (big_ring, the wall layout file).
    roomLookBigRingA: "Big ring – long half-axis (m)",
    roomLookBigRingB: "Big ring – short half-axis (m)",
    roomLookBigRingBand: "Big ring – band width (m)",
    roomLookBigRingFeather: "Big ring – feather (m)",
    roomLookBigRingBrightness: "Big ring – brightness",
    roomLookBigRingInnerFill: "Big ring – inner fill (fraction)",
    roomLookBigRingInnerFillQ8: "Big ring – inner fill, second variant (fraction)",
    roomLookBigRingFadeIn: "Big ring – fade-in (s)",
    roomLookBigRingCoreColor: "Big ring – core colour",
    roomLookBigRingEdgeColor: "Big ring – edge colour",
    roomLookSkyBrightness: "Sky brightness",
    roomLookSkyFullHeight: "Sky full height (m)",
    roomLookSkyFadeHeight: "Sky fade height (m)",
    roomLookSkyColor: "Sky colour",
    roomLookTermFont: "Term font (factor)",
    roomLookThemeFont: "Theme font (factor)",
    roomLookTermGrowth: "Growth per mention (factor)",
    roomLookEdgePersonWidth: "Person->term line width (factor)",
    roomLookEdgePersonOpacity: "Person->term line opacity (factor)",
    roomLookEdgeThemeWidth: "Theme->term line width (factor)",
    roomLookEdgeThemeOpacity: "Theme->term line opacity (factor)",
    roomLookRingMargin: "Distance from chair circle (factor)",
    roomLookLabelGap: "Minimum label gap (factor)",
    roomLookCloudWidth: "Term cloud width (factor)",
    roomLookPersonSymbol: "Person symbol size (factor)",
    // The moving-grid room-transition ride.
    roomLookTransition: "Grid transition ride (wall + phone)",
    roomLookGridTransitionEnabled: "Transition ride on",
    roomLookGridTransitionDuration: "Transition ride duration (s)",
    roomLookGridTransitionSpeed: "Transition ride speed",
    roomLookGridTransitionDirection: "Transition ride direction (deg)",
    roomLookGridTransitionFadeIn: "Transition ride fade in (s)",
    roomLookGridTransitionFadeOut: "Transition ride fade out (s)",
    roomLookGridTransitionBrightness: "Transition ride brightness",
    roomLookGridTransitionEasing: "Transition ride curve",
    roomLookPosterSize: "Poster size (factor)",
    roomLookHintSize: "Task line size (factor)",
    roomLookHintT: "Task line t (m from top)",
    roomLookGoodbyeQrS: "Goodbye QR start s (m)",
    roomLookLegendFrontS: "Front legend s (m)",
    roomLookPosterTitleStroke: "Poster title outline (em)",
    // Anonymous speaker dots + lines.
    roomLookQ8Feedback: "Feedback",
    roomLookSpeakerDot: "Speaker dot size (px)",
    roomLookSpeakerLineWidth: "Speaker line width (px)",
    roomLookSpeakerLineOpacity: "Speaker line opacity",
    roomLookFeedbackGridOn: "Grid on (1) / off (0)",
    roomLookFeedbackLightFactor: "Floor light factor",
    roomLookStandard: "Standard",
    confirmRoomLookStandard: "Reset every room look value to the accepted standard?",
    roomLookClose: "Close",
    confirmCueBackLeavesRoleFinding: "The cue pointer goes back to \"{pointerStep}\" -- every phone leaves "
      + "\"Find your role\" and shows the login again. Go back anyway?",
    wqSummary: "Setting questions {done}/{total}",
    micLocked: "Mic locked", micLockedNA: "n/a (no signal from the phone)",
    discussionFilter: "Discussion filter",
    micGate: "Mic permission", micGateOk: "OK",
    // The permission alert vs. the running turn's mic line.
    micMissing: "Mic missing · seat {seats}",
    micSpeaking: "Mic: seat {seat} · speaking",
    micGateBlocked: "missing: {seats}",
    micGateOverrideActive: "Override active",
    forceStart: "Start anyway (override)",
    confirmForceStart: "Start table {nn} despite missing mic permission ({seats})? This is an "
      + "override -- not yet confirmed, but shown as one here.",
    seatTxt: "Seat {seat}",
    notRegistered: "{seats}: phone not connected yet",
    notRegisteredAct: "Go to table {nn}: have the QR code scanned, check battery and screen.",
    roleUnrecognised: "Role not recognised",
    roleUnrecognisedWhy: "Voice not yet recognised as a role",
    roleUnrecognisedAct: "Wait; if it persists, have them say their name clearly.",
    seatsEmptyInfo: "{n} of {ring} seats occupied, {empty} empty",
    seatsEmptyAct: "Watch; be ready for an empty seat's turn.",
    releaseSeat: "Release seat",
    roomMapFar: "Back wall · door · far away", roomMapSideLeft: "Left wall",
    roomMapSideRight: "Right wall", roomMapNear: "▲ you · operator table + monitor · centre front wall",
    roomMapSource: "Layout as seen from the operator table, centre of the front wall",
    tileGroupLabel: "G{g}",
    tileNotConnectedStatus: "not connected", tileIdleMsg: "no table registered at this position",
    resetTable: "Reset table",
    sttLiveRoomTitle: "Room · all groups", sttLiveBack: "← Room",
    sttLiveEmpty: "— no speech in this phase (mics off) —",
    sttLiveTableTitle: "Table {nn} — live conversation", sttLiveSeatTitle: "Table {nn} · {person} — live conversation",
    msgTitle: "Alerts", msgNone: "no alerts",
    queueTitle: "Speak queue", queueListEmpty: "list empty",
    driftNone: "±0 min", driftLate: "+{min} min behind", driftAhead: "−{min} min ahead",
    endPending: "–",
    endLine: "Projected end {end} (plan {plan})",
    phaseQLabel: "Phase · Q{nr}",
    interviewLabel: "Interview",
    notRegisteredTitle: "Not registered",
    seatsNotConnected: "Seats {seats} not connected",
    seatsEmptyTitle: "Empty seats",
    notConnectedError: "not connected",
    tableLabel: "Table {nn}",
    legend: {
      normal: "Normal", problem: "Problem",
      seatConnected: "present, phone connected (colour = seat)",
      seatEmpty: "seat empty (disabled)",
      currentTurn: "currently their turn (bright ring, holds the mic)",
      seatProblem: "problem at this seat (cross, bottom right)",
      warning: "warning (at the seat or table)",
      error: "error at the seat, go there",
    },
    badgeError: "Error", badgeWarning: "Warning", badgeOk: "OK",
    roomPlanAria: "Room plan with issues",
    phoneConnectedTip: "Phone connected", seatEmptyTip: "Seat empty", micOnTip: "their turn",
    seatCount: "{connected}/{ring} present",
    beginsWith: " · starts with {role} · {seatCount}",
    roundLabel: " · round {lap}",
    hintPart: " · hint {pct} %",
    speakingPart: " · speaking: {person}",
    waitingPart: ", waiting: {names}",
    queueEmpty: " · speak queue empty",
    sceneLabel: { waiting: "Prologue being written", late: "Prologue taking longer",
                 ready: "Prologue ready", failed: "Prologue failed", poster: "Poster ready" },
    stageLabel: { writing: "writing", done: "done", poster: "Poster" },
    sceneLateAlertWhy: "The prologue's writing AI is taking longer than planned.",
    sceneLateAlertAct: "The moderator bridges the gap; nothing to do at the table.",
    feedbackStatus: "Feedback · poster and prologue on the phones",
    workshopMinute: "Workshop minute {min} of {total}",
    phonesConnected: "phones connected", tablesRed: "tables red", tablesAmber: "tables amber",
    interviewOver: "Interview over → Go Sort",
    resultError: "Error – {error}", resultUnknown: "unknown", resultOk: "ok",
    noTables: "No tables: open the URL with #01=<token>&02=<token>…",
    discEvaluating: "evaluating …", discEvaluatingFor: "evaluating … ({s}s)",
    discEvaluateNow: "Evaluate now",
    // desk_state.asker_without_phone (an interview turn whose asker seat has no phone)
    askerNoPhoneTitle: "Table {nn}: asker without phone",
    askerNoPhone: "The asking seat has no phone logged in: no question cards visible. Log that seat in or Pass the turn on.",
    // poster record `refused` (image service moderated the motif, also the softened retry)
    posterRefusedTitle: "Table {nn}: poster refused",
    posterRefused: "The image service moderated the motif, also after the softened retry.",
    posterRefusedAct: "→ \"Retry poster\"",
    textfileInvalidTitle: "Text file invalid",
    textfileInvalid: "Text file {name} invalid, previous version active",
    ops: {
      audio_doubled: { title: "Audio doubled", why: "Phone sends audio at {ratio}× real time",
                       act: "Reload the page at the seat." },
      speech_discarded: { title: "A lot discarded", why: "{pct}% of the words discarded as an unknown voice",
                          act: "Check voiceprint/speaker recognition; stop by the table briefly." },
      stt_lag: { title: "Transcript lags", why: "Delay {median}s (median)",
                act: "Check WiFi/server load; usually resolves itself." },
      turn_stuck: { title: "Table stuck",
                   why: "Seat {seat} has held the mic for over {minutes} minutes with no Start/Done",
                   act: "Reload the phone at seat {seat}, then press \"{passTurn}\"." },
      turn_no_ack: { title: "Turn without acknowledgement",
                    why: "Seat {seat}: no Start/Done from the phone in {secs}s",
                    act: "Reload the phone at seat {seat}, then press \"{passTurn}\"." },
      reconnects: { title: "Many reconnects", why: "Seat {seat}: {count} disconnects in 10 minutes",
                   act: "Check WiFi/battery at the seat." },
      tap_bursts: { title: "Button bouncing", why: "{person}: {count} repeat taps in 5 minutes",
                   act: "Usually a WiFi hiccup; only intervene if the display stays stuck." },
      voiceprint_short: { title: "Voiceprint short",
                         why: "{person}: voice sample only {secs}s (minimum {min}s)",
                         act: "Watch recognition over time, assign the role manually if needed." },
      nonmic_pcm: { title: "Wrong microphone",
                   why: "{count} audio packets discarded from a phone without the mic role",
                   act: "Check whether the wrong phone is recording (battery/WiFi load)." },
      model_calls: { titleSlow: "Model call slow", titleTimeout: "Model call aborted",
                    why: "{module}: {detail}",
                    act: "Wait briefly; on a timeout the unrevised version went out." },
      poster_title: { title: "Poster title", why: "{note}",
                      act: "Check the title on the poster; retry the poster if needed." },
      seat_conflict: { title: "Seat conflict", why: "Seat {seat}: a second phone scans the same seat",
                       act: "Check who is actually sitting there; release the seat if needed." },
    },
  },
  // English mirror of strings.js's own deskTest section --
  // same keys, same {placeholder} tokens (key/placeholder parity).
  deskTest: {
    logOut: "Log out", logIn: "Log in",
    seatLabel: "Seat {n}", tableLabel: "Table {nn}",
    phaseLabel: { null: "Interview", sort: "Discussion (sort + setting)", prologue: "Prologue",
                 feedback: "Feedback" },
    nextLabel: { sort: "Start discussion", prologue: "Start prologue", feedback: "Start feedback" },
    readyPrefix: "ready: {phase}",
    nextPhaseFallback: "Next phase", nextStepFallback: "Next step",
    controlFailed: "desk control failed: {error}", unknownError: "unknown",
    confirmReset: "Reset table: start a fresh run subfolder? The old data is kept, never deleted.",
    forceLive: "Force live", forceFallback: "Force fallback",
    manualSuffix: " · manual", autoSuffix: " · auto",
    // Review fix: English mirror of strings.js's
    // own additions just above -- same keys, no placeholders to mirror here.
    reloadAll: "Reload all", jump: "Jump",
    resetTable: "Reset table", demoMaterial: "demo material",
    assignRole: "Assign current turn to role", skipRoles: "Skip role detection",
    soloHint: "Solo test: my voice is whoever the flow expects",
    nextQuestion: "Next question",
    jumpTarget: { interview_turn: "Interview (turn k)", sort: "Sort + setting block",
                 prologue: "Prologue", release: "Release", feedback: "Poster / feedback",
                 interview_start: "Back to interview start" },
  },
};
