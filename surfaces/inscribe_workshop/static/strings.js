// CoThinker — the instance's phone page: every word the page shows.
// Workshop wording changes this file only. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export const STRINGS = {
  lang: "de",
  title: "Tisch",
  // This line names the frame on every step, outside any panel. Generic
  // default; an instance sets its own title through the strings override.
  frameHeader: "Workshop",
  // The reference design's word per cue, verbatim -- replaces frameHeader above
  // on exactly the panels table-state.js' frameHead() names; every other panel
  // (prologue in feedback, ...) keeps the static frameHeader title unchanged.
  frameHead: {
    login: "Login",
    yourRole: "Deine Rolle",
    introduce: "Vorstellen",
    microphone: "● Mikrofon",
    questions: "Fragen",
    listening: "Hört zu",
    discussion: "Diskussion",
    microphoneYouSpeak: "● Mikrofon · du sprichst",
    prologue: "Prolog",
  },
  start: "Mikrofon starten",
  listening: "Der Tisch hört zu",
  namePlaceholder: "Rolle an Platz",
  intro: "Vorstellen",
  frameTitle: "Beobachtungen",
  termsTitle: "Gemeinsame Begriffe",
  noMic: "Kein Mikrofon – bitte den Zugriff erlauben",
  pickTitle: "Welche Aufgabe hat dieses Telefon?",
  views: {
    mic: "Mikrofon",
    questions: "Fragen",
    timer: "Zeit und Weiter",
    now: "Wer gerade dran ist",
    all: "Alle Rollen",
  },
  micRefused: "An diesem Tisch nimmt schon ein anderes Telefon auf. Dieses Telefon nimmt nicht auf.",
  // The panel for a seat QR card scanned a second time (view_state view="seat_taken",
  // the hub _on_seat_hello) -- own panel, never the old picker. `reason` tells apart the two
  // causes additively: "busy" (a different device already holds the seat, acceptance
  // criterion 3) and "reclaimed" (this tab's own device just claimed the seat from another
  // tab/browser, criterion 2) get different body text.
  seatTaken: {
    title: "Platz {n} ist schon belegt",
    busyBody: "Ist das dein Platz? Dann ist diese Seite wahrscheinlich in einem anderen Tab "
             + "oder Browser auf deinem Telefon offen – schließe den anderen und tippe auf "
             + "„Noch einmal versuchen“. Sonst scanne die Karte eines freien Platzes.",
    reclaimedBody: "Dieser Platz ist jetzt in einem anderen Tab offen.",
    tryAgain: "Noch einmal versuchen",
  },
  timerIdle: "–",
  // the asker's third tap option, next to the 2 proposed questions --
  // a control, never a deck card, so it carries no question text of its own.
  ownQuestion: "Eigene Frage",
  introNow: "Vorstellungsrunde",
  // Replaces the old bare "Jetzt" --
  // the combined panel's own two block labels, plus the panel-wide "Listening" band every
  // seat reaching this panel gets unconditionally (views.js routes view "combined" here
  // only for the passive seats, never the asker/answerer).
  combinedTask: "Hört zu",
  speakingNow: "Spricht jetzt",
  alreadySpoke: "Hat schon gesprochen",
  // The timer/now phones have no task of their
  // own during the interview -- this short heading says so, instead of showing nothing.
  phoneTask: {
    timer: "Timer -- nichts zu tun.",
    now: "Jetzt -- nichts zu tun.",
  },
  roleFallback: "Rolle {n}",
  // Phone 4 Now: never a bare "Rolle {n}" placeholder -- a known
  // role's bold task/purpose heading, else the seat's assigned object, else this.
  now: {
    heading: "Jetzt: was {name} sagt",
    personAtObject: "Person an {object}",
    waiting: "Wartet auf die erste Antwort",
    // Combined header: the status word beside the name, one of these three.
    isNext: "ist gleich dran",
    introducesSelf: "stellt sich vor",
    answers: "antwortet",
  },
  // Automatische Rollenerkennung, ersetzt die Vorstellungsrunde per Tap.
  rolePrompt: {
    say: "Nenne deine Rolle und stell dich vor.",
    detected: "{role} erkannt",
    notRecognised: "Nicht erkannt – sag deine Rolle noch einmal",
  },
  buttons: {
    frame_choice: "Rahmen wählen",
    write_scene: "Prolog schreiben lassen",
    write_ourselves: "Wir schreiben selbst",
    release: "Freigeben",
    edit: "Bearbeiten",
    withdraw: "Zurückziehen",             // additive to hub.BUTTONS
  },
  sceneState: {
    waiting: "Euer Prolog entsteht",
    late: "Euer Prolog braucht noch einen Moment",
    ready: "Euer Prolog",
    failed: "Euer Anfang",                 // the setting card shown as „Euer Anfang“
    editing: "Ihr bearbeitet die Szene",   // in the contract, never emitted for this instance
    released: "Freigegeben",               // in the contract, never emitted for this instance
  },
  // The prologue panel (functional wording except "Euer Anfang").
  prologue: {
    settingTitle: "Euer Setting",
    late: "Hier ist noch einmal euer Setting.",
    failed: "Der Prolog ist diesmal nicht gekommen. Euer Setting ist euer Anfang.",
    retry: "Noch einmal versuchen",
    quote: "„{a}“",
    open: "offen",
    endsHere: "Euer Prolog hört hier bewusst auf. Er geht an der Wand weiter.",
    // A newer version never replaces the text under a reader --
    // it offers itself instead, with a way back and an optional one-line "what changed".
    newVersion: "Neue Version – anzeigen",
    backToPrevious: "Zurück zur vorherigen Version",
    whatChanged: "Was sich geändert hat: {a}",
    // (Originally a static list, now an actual writing scene, see prologue-make.js), shown while
    // scene_state is waiting/late. The wire sends no per-step progress -- the five steps tick
    // on their OWN clock (prologue-make.js), never from a real per-step signal.
    making: ["Setting lesen", "Figuren wählen", "Szene bauen", "Dialog schreiben", "Plakat entwerfen"],
    // Writing-scene heading/sub-line, 1:1 wording (renderMake()).
    writingHeading: "Der Assistent schreibt euren Prolog",
    writingSub: "Aus allem, was ihr gesagt habt.",
    writingLate: "Dauert etwas länger. Gleich ist er da.",
  },
  // SORT.
  sort: {
    title: "Sortieren",
    ask: "Stimmt das so?",
    askHint: "Was fehlt? Was seht ihr anders? Sagt es einfach – das Mikrofon hört weiter zu.",
    proposal: "Ein Vorschlag zum Ordnen – stimmt das so?",
    common: "Gemeinsam",
    contrast: "Gegensatz",
    material: "Euer Material",
    shared: "Mehrfach genannt",
    empty: "Erzählt euch noch einmal, was euch im Interview aufgefallen ist.",
    next: "Fertig sortiert? Weiter zum Setting.",
    soon: "Gleich geht es weiter zum Setting",
    echo: "Eure Ergänzungen",
    pending: "CoThinker ordnet euer Material.",
  },
  interview: {
    lastTurn: "Letzte Frage – danach sortiert CoThinker euer Material",
    nextQuestion: "Nächste Frage",            // the timer phone's Next button
    toSorting: "Weiter zum Sortieren",         // ... on the interview's last turn
  },
  // Phone 1 Mic (introduction): the travelling
  // interview phone's turn states. readyObject/passOnObject take {object}; readyNoObject/
  // passOnNoObject are the fallback once the wire gives no card any more (lap 2+, card
  // rides along on lap 1 only) -- never "undefined" on screen for a later lap.
  turn: {
    // The step-independent band's own phase word
    // for (#frame-band) -- same word both languages, like login.band's "Login".
    band: "Interview",
    start: "Start",
    done: "Fertig",
    // while the socket is down, Start/Fertig/Sprechen/Übernehmen/
    // Fertig must never buffer a tap behind the reconnect -- the button itself says so,
    // disabled, instead of quietly swallowing the tap or pretending the wire still works.
    connecting: "Verbinde …",
    statusRecording: "Nimmt auf",
    statusPaused: "Pausiert",
    statusNotYet: "Noch keine Aufnahme",
    // The bold heading for "before start" --
    // leads the ready/pass_on task text, which still names the hand-over object.
    pressStart: "Drücke Start, wenn du bereit bist.",
    readyObject: "Gib das Telefon an die Person mit {object} vor sich weiter.",
    readyNoObject: "Gib das Telefon an die nächste Person weiter.",
    readyHint: "Drücke Start, nenne dann deine Rolle und stell dich vor.",
    // "introduce yourself: read your text aloud" (the intro turn,
    // detected by the role-card logic already in micLines()/showCard).
    listening: "Stell dich vor: Lies deinen Text vor.",
    listeningHint: "Fertig geht, sobald der Assistent dich erkannt hat.",
    readAloud: "Lies das laut vor, um dich vorzustellen.",
    storyEnd: "Ende",                     // quiet end mark under the read-aloud text
    detected: "{role} erkannt ✓",
    notRecognised: "Nicht erkannt – sag deine Rolle noch einmal",
    answering: "Beantworte die Frage",
    // "Answer {name}'s question" once the caller resolves the
    // asker's given name; `answering` above stays the fallback with no name.
    answeringNamed: "Beantworte {name}s Frage.",
    // While the asker is still choosing a question,
    // not yet asking one.
    answeringPicking: "{name} wählt eine Frage …",
    // overtime is the ANSWERER's own hint now, never the
    // asker's -- replaces questionsPhone.timeUp ("ask {name} the next question"), a leftover
    // from the time multiple questions shared one turn. The asker does nothing on overtime.
    timeUp: "Die Zeit ist um – bitte zu Ende bringen.",
    passOnTitle: "Gib das Telefon weiter",
    passOnObject: "an die Person mit {object} vor sich.",
    passOnNoObject: "an die nächste Person.",
    seatReady: "Du bist dran – drücke Start.",              // seat phone: no hand-over
    // Shown once listening/not_recognised has run
    // for ~20s with no recognition yet -- a short hint, not an error (the desk can still
    // assign the role by hand if it never resolves).
    recognitionHint: "Sag kurz, wer du bist.",
    // a reload mid-turn needs a fresh tap (getUserMedia's user gesture) --
    // #mic-resume's own textContent, so the whole banner is the tap target.
    micResumeTap: "Tippe, um das Mikro wieder einzuschalten",
    // the gesture re-open hung > 4 s (getUserMedia/addModule never settled)
    micBlocked: "Mikro blockiert – Seite neu laden",
    // getUserMedia NotReadableError/AbortError or a hanging open -- the
    // device is in use, not blocked
    micBusy: "Mikro belegt – Seite neu laden",
  },
  // Phone 2 Questions (introduction): no question text before phone 1 reaches `answering` -- introducing/
  // beforeStart carry only the hand-over announcement, never a question card.
  questionsPhone: {
    beforeStartObject: "Gib das Telefon an die Person mit {object} vor sich weiter.",
    beforeStartNoObject: "Gib das Telefon an die nächste Person weiter.",
    introducing: "{label} stellt sich vor",
    ask: "Frag {label}",
    // Questions were repeated across sets, so: tap one of the 2 proposed cards, or "Eigene Frage",
    // instead of freely reading one of three aloud.
    chooseHeading: "Tippe die Frage an, die du {name} stellst.",
    // once the asker has tapped a question (or "own question"),
    // the other options disappear and this line shows instead -- placeholder; the final copy
    // is delivered later.
    onePerRound: "Nur eine Frage pro Runde.",
    passOnTitle: "Gib das Telefon weiter",
    passOnObject: "an die Person mit {object} vor sich.",
    passOnNoObject: "an die nächste Person.",
    seatWaitingNamed: "{name} ist dran. Warte, bis sie Start drückt.",  // seat phone
    seatWaiting: "Warte, bis die nächste Person Start drückt.",
  },
  // the reason text next to a
  // locked control (table-state.js controlState()) -- never the turn/queue field names, three
  // short, reusable phrases.
  controlReason: {
    turn: "Warte auf deine Runde",
    recognition: "Warte, bis der Assistent dich erkannt hat",
    queueWait: "Warte, bis du dran bist",
    // Start-from-desk mode: the one reason a locked Start
    // button shows before the desk's Go, room-wide.
    startLocked: "Warten -- die Moderation startet alle Tische gemeinsam",
  },
  // the status line at the top of every screen, in words and an
  // icon (table-state.js statusLine()).
  statusLine: {
    listening: "Der Assistent hört zu",
    youAreSpeaking: "Du sprichst",
    // the viewer's OWN wait state in
    // the discussion/feedback speak queue (never third-person wording about someone else).
    youAreNext: "Du bist dran",
    youAreInLine: "Du bist in der Reihe · {n}.",
    questionTo: "Frage an {role}",
    waitingFor: "Wartet auf {role}",
    writingStory: "Der Assistent schreibt die Geschichte",
  },
  // The setting round. The five
  // questions are a data file (the setting-question catalogue), not here.
  setting: {
    title: "Setting",
    discussHint: "Sprecht frei über alle fünf Fragen. Danach fragt CoThinker jede einzeln nach.",
    soon: "Gleich fragt CoThinker nach",
    asks: "CoThinker fragt",
    ofN: "Frage {n} von {total}",
    nextDiscuss: "Seid ihr so weit? Dann fragt CoThinker jetzt nach.",
    nextQuery: "Habt ihr euch geeinigt? Weiter zur nächsten Frage.",
    nextButtonDiscuss: "CoThinker fragt jetzt",    // the Next button itself
    nextButtonQuery: "Nächste Frage",              // ... one caption text, one short button label
    open: "offen",
    done: "Euer Setting steht",
    quote: "„{a}“",
    // Staged C2 `setting_hint` text, more explicit at 50/75/90 % of BLOCK_S.
    hint1: "Denkt an euer Setting.",
    hint2: "Noch offen: {questions}",
    hint3: "Noch offen: {questions}",
  },
  // Phone 3/5: the talk-share list.
  talkShare: {
    title: "Redeanteile",
    label: "Anteil der bisher gesprochenen Worte",
    unassigned: "{words} Worte noch keiner Rolle zugeordnet",
    // A placeholder's row before CoThinker has
    // recognised that person, not a blank name.
    unknown: "Unbekannt",
    // The
    // instance's discussion screen shows only the own share, two bars on one scale -- no list of five,
    // no minutes, no percentages. Wording = placeholder EN (assumptions), DE follows.
    own: {
      title: "Your speaking time",
      average: "Average",
      you: "You",
    },
  },
  // Sort + Setting (one block, no Next in between): the shared
  // contrast-pairs screen, phones 2/4/5. "From the introductions", never "Material per role" (that would
  // suggest the persons are the play's characters).
  contrastPairs: {
    disagree: "Wo ihr unterschiedlicher Meinung seid",
    proposed: "Vorschlag – redet darüber",
    fromIntroductions: "Aus den Vorstellungsrunden",
    additions: "Eure Ergänzungen",
    pending: "CoThinker ordnet euer Material.",
  },
  // Phone 3's W-checklist + staged hint banner. The wire event (`setting_check`) only
  // ever carries a question id, never its text -- this mirrors the fixed catalogue
  // (the setting-question catalogue); an id outside it falls back to the bare id
  // (table-state.js checklistRows), never "undefined". `setting_hint`'s own text/level
  // already arrive composed from the backend (the server's Hint), so no banner
  // strings live here.
  settingCheck: {
    questions: {
      wo: "Wo spielt es?",
      haus: "Wie sieht das Haus aus?",
      wer: "Wer ist beteiligt?",
      zeit: "Tageszeit?",
      beginn: "Womit beginnt es?",
      warum: "Warum passiert es? Was steht auf dem Spiel?",
    },
    finalQuery: "Letzte offene Frage",
  },
  // Phone 3 `timer` holds the control, phones 2/4/5 the status line.
  release: {
    ask: "Euer Prolog kann auf die Wand und in die Konferenz-App. Wollt ihr ihn freigeben?",
    button: "Freigeben",                  // = existing buttons.release
    done: "Freigegeben",                  // = existing sceneState.released
    onWall: "Auf der Wand:",
    // No "withdraw"/"again" here: there is no withdraw path on the phones. `withdrawn` only ever
    // renders as a read-only status line (the hub/facilitator drives the state).
    withdrawn: "Zurückgezogen – nichts davon ist mehr auf der Wand oder in der App.",
  },
  conn: {
    connecting: "Verbinde mit dem Tisch",
    closed: "Verbindung unterbrochen – neuer Versuch in {s} s",
  },
  stt: {
    ok: "",
    degraded: "Spracherkennung verzögert",
    fallback: "Spracherkennung ausgefallen – tippt auf euren Namen, wenn ihr sprecht",
  },
  // The closing card of the feedback round (all five identical, no heading: logo on top, poster
  // thumbnail, modest violet text link, small domain text" -- no title/body any more).
  feedback: {
    link: "Euer Prolog und Plakat →",
    domain: "example.org",
    // Room-wide feedback screen: shown only once a speak_queue event with scope "room" has been seen for the
    // current step (table-state.js feedbackMode) -- the fallback above stays unchanged.
    prologueLabel: "Euer Prolog",
    speakNow: "Jetzt sprechen",
    // The reference design's own ph-band text for the feedback cue
    // (band:"Feedback") -- same word in both
    // languages, same precedent as login.band ("Login") above. Already the literal uppercase
    // text the tool's CSS renders (.ph-band{text-transform:uppercase}), not relying on a CSS
    // transform here.
    band: "FEEDBACK",
    // The tool's band text on whichever seat currently holds the room-wide mic (band:"●
    // Microphone · you speak") -- translated, unlike `band` above (no exact tool wording to
    // pin on the German side, naming convention).
    micBand: "● Mikrofon · du sprichst",
    // "off": a closing card only, no link at all.
    offTitle: "Feedback beendet",
    offBody: "Danke fürs Mitmachen.",
    // This was a hard-coded
    // literal in table.js, moved here -- same text in both locales on purpose (like `domain`
    // above), not translated: the original comment
    // documented this link as English for everyone, shown once at the only.
    // this exact text is pinned unchanged (out of SCOPE,
    // not touched) -- a translation here would be the one behaviour change this change's own
    // "byte-for-byte unchanged" rule forbids.
    recordLink: "Record your feedback",
    // the feedback round's own-vs-average two-bar self-check -- row labels
    // only, no digits/minutes anywhere near them (scope correction).
    talkShareAverage: "Durchschnitt",
    talkShareYou: "Du",
  },
  // -- placeholder, the final text is delivered later. "Gruppe",
  // never "Tisch" (naming rule).
  // The seven approved W-questions replace five single words -- see strings.en.js's
  // own comment for the reason behind the fixed order.
  discussion: {
    // This is the ONE line
    // above the catalogue -- it switches once to summaryLabel below as soon as the first
    // answer is confirmed (table.js, swapDiscussionIntro()); the old, separate
    // "summarising now" block is gone entirely.
    // The own band label of the
    // step-independent #frame-band for, same word as desk.phaseLabel.sort.
    band: "Diskussion",
    summaryLabel: "Nach dem, was ich gehört habe, habt ihr geantwortet …",
    replacedMarker: "ersetzt",
    wLabels: { who: "Wer", what: "Was", where: "Wo", when: "Wann", why: "Warum",
              what_for: "Wozu", how: "Wie" },
    intro: "Sind die W-Fragen in Zukunft noch relevant? Vielleicht helfen sie euch bei "
      + "der Weiterentwicklung eurer Idee:",
    catalogue: {
      who: "Wer ist in der Szene? – Die Figuren und ihre Eigenarten",
      what: "Was passiert? – Worum es geht",
      where: "Wo findet es statt? – Der Ort",
      when: "Wann? – Die Zeit",
      why: "Warum? – Die Motivation",
      what_for: "Wozu? – Die Absicht",
      how: "Wie? – Die Mittel",
    },
    // Wording placeholder, to finalize
    // ("e.g. Who? — still open" -- the German line here is the
    // same placeholder status, not yet approved wording).
    stillOpen: "— noch offen",
    // The reference design's own ph-band text
    // for the discussion cue (band:"Discussion") -- same word in both languages,
    // same precedent as feedback.band ("FEEDBACK")/login.band ("Login"). micBand is the
    // same literal German wording feedback.micBand already carries for cue "8" (identical
    // tool text, "● Microphone · you speak", for this cue too).
    band: "DISCUSSION",
    micBand: "● Mikrofon · du sprichst",
  },
  // This table's prologue and poster are both done (or the poster
  // failed/timed out) -- distinct from the global feedback-round card above,
  // which fires for every table at once.
  micOff: {
    title: "Mikrofon aus",
    body: "Prolog und Plakat sind fertig. Schaut auf die Wand.",
  },
  // The 360° wall (the server). The only wall-visible string;
  // the label itself is pending (recommendation: keep it).
  wall: {
    group: "Tisch {n}",
    // appended to the master phase timer's mm:ss once elapsed
    // passes the configured limit (wall-config.js PHASE_MAX_S) -- placeholder; the final copy
    // is delivered later.
    phaseOverrun: "(Zeit überschritten)",
    // placeholder; the final DE copy
    // is delivered later -- literal EN replacement string is "Interview each other."
    interviewHint: "Befragt euch gegenseitig.",
    // Legend line for the anonymous speaker dots (placeholder,
    // EN wording "someone who spoke"; may be reworded).
    legendSpeaker: "jemand, der gesprochen hat",
  },
  // The speak queue in the open discussion, speak-queue.js:
  // the exact wording of
  // speakBtn() proposal -- wording = placeholder EN
  // (assumptions), DE follows. No more takeover/speaking/next/nth/leaveQueue/ownNth/
  // circleNext: the five-circle strip and the separate "Leave the queue" button are gone
  // and "dran" (head of the queue) now shows the plain "speak" wording, pulsing,
  // not a distinct "Take over" label.
  speakQueue: {
    speak: "Speak",
    done: "● Done",
    nextLabel: "next: {name}",
    // Standing phone rule (check on every cue): a
    // queued seat shows only its place in line, never a (fake-looking) tappable control --
    // "On the list · {n}."/"after {name}" are retired. wording = placeholder EN (assumptions),
    // DE follows, same posture as the rest of this block.
    youAreNext: "You are next",
    inLine: "You are in line · {n}",
    // shown instead of speak/done, disabled, while the socket is
    // down -- the tap is dropped, never buffered (speak-queue.js's `isConnected`).
    connecting: "Verbinde …",
  },
  // Waiting board: the five-object board before the first turn starts,
  // table.js's #panel-board. Object names themselves come from
  // roles.*.json (the hub's `seats` event), not from here -- this is only the board's own
  // chrome text (board()).
  board: {
    // "verbunden" names the signal this
    // count actually reports (the hub's own `seats.connected`), "da" read as if the
    // board could see who is physically present at the table.
    connectedOfTotal: "{n} von {total} verbunden",
    you: "Du",
    micHint: "Das Mikrofon nimmt nur bei deinem Zug auf.",
    start: "Start",
    // The button itself always says the plain word
    // "Start" -- locked or not, full or not. Only with exactly one seat still missing does
    // it name who, by their object (boardStart()'s `missingObject`, the only "who" the wire
    // gives for a seat that has not connected yet); every other count is left to the toast
    // above (board.waitAll/allHere), never the button's own text.
    startWithout: "Ohne {object} starten",
    waitAMoment: "Noch kurz warten",
    otherStarts: "Die Person mit {object} beginnt.",
    // The start seat's status toast before the first turn
    waitAll: "Warte, bis alle verbunden sind ({n} von {total})",
    allHere: "Alle da, du kannst starten",
    // Start-from-desk mode: the waiting-board toast while
    // the desk has not pressed Go yet, same wording as controlReason.startLocked.
    startLocked: "Warten -- die Moderation startet alle Tische gemeinsam",
  },
  // room modes -- the full-colour, one-word announcement on every
  // phone AND the wall while the moderator explains (no time limit). One key per
  // phase the hub ROOM_MODE_PHASES can transition into; colour lives there, not
  // here (one source of truth for phones and wall alike). Placeholders until
  // wording.
  room: {
    // Placeholder wording; the real word is delivered later.
    welcome: "Willkommen",
    // word + colour (the hub ROOM_MODE_PHASES) + short sentence + icon id,
    // one place -- the "<key>Sentence"/"<key>Icon" suffix convention lets wall.js/table.js
    // derive both from the transition's own label_key without a new wire field.
    timeTravel: "Zeitreise",
    // word + colour (the hub ROOM_MODE_PHASES) + short sentence + icon id,
    // one place -- the "<key>Sentence"/"<key>Icon" suffix convention lets wall.js/table.js
    // derive both from the transition's own label_key without a new wire field.
    timeTravel: "Zeitreise",
    timeTravelSentence: "Wir machen eine Zeitreise in die Zukunft. Vieles hat sich verändert, "
                        + "und du auch. Wie antwortet dein "
                        + "zukünftiges Ich auf die folgenden Fragen?",
    timeTravelIcon: "motion",
    // "Vision" (old placeholder) -> "Visionieren".
    envision: "Visionieren",
    envisionSentence: "Eure Visionen sind das Material für die Zukunft.",
    envisionIcon: "all",
    backPresent: "Zurück in der Gegenwart",
    // The word above
    // already says "Zurück in der Gegenwart" -- the subtitle repeated it, removed here.
    // Supersedes the earlier wording.
    backPresentSentence: "Feedback-Runde.",
    backPresentIcon: "reset",
  },
  // the greeting + mic-permission flow table.js shows at the top
  // of #panel-board, right after the QR scan -- 's
  // "text draft per cue" / login row (EN wording there, own German text
  // follows later; this is a placeholder, same status as every other board.* string).
  login: {
    // The reference design's own ph-band label (band:"Login") -- the same word in both languages.
    band: "Login",
    // The seat number used to be shown here -- removed, the tool shows only the name.
    hello: "Hallo {name}, du bist eingeloggt.",
    micIntro: "Um mitzumachen, braucht dein Browser die Erlaubnis, das Mikrofon auf "
      + "dieser Seite zu nutzen. Tippe auf den Knopf und wähle Erlauben.",
    allow: "Mikrofon erlauben",
    allowed: "✓ Mikrofon erlaubt",
    // hint line directly under the
    // confirmation; no literal asterisks --
    // allowedHintP renders this via textContent, never innerHTML, so `*…*` would show up
    // as two literal stars, not emphasis.
    allowedHint: "Lass diese Seite offen. Fragt dein Handy noch mal, wähl Erlauben.",
    blocked: "Dein Browser blockiert das Mikrofon. Öffne diese Seite bitte in Chrome "
      + "oder Safari.",
  },
  // One hint line per WORK phase on the wall, text via
  // "short text per phase" -- placeholder content, same posture as
  // `room` above. Keyed by the server's own `wall_hint_step()` string, not by
  // the hub `self.step` (role_finding/interview have no self.step value in common).
  // Wall-hint keys for the early cues too (reference design).
  wallHint: {
    roleFinding: "Wir stellen uns einander vor.",
    introduce: "Wer bist du? Erzähl es den anderen.",
    interview: "Interviewt euch gegenseitig. Eine Person nach der anderen.",
    // the seven W-questions as the short wall form, see
    // strings.en.js's own comment.
    sort: "Diskutiert: Wer? · Was? · Wo? · Wann? · Warum? · Wozu? · Wie?",
    prologue: "Es war einmal eine Zukunft … Lest euch eure Geschichte gegenseitig vor.",
    // Translation of strings.en.js's own exact
    // wording for the feedback cue -- supersedes the earlier ASSUMPTION placeholder.
    feedback: "Erzählt uns, wie es war. Tippt Speak, um zu sprechen.",
    // The old
    // "arrive" key is GONE on purpose, not left empty -- shows only the grid +
    // sky, no hint text at all, same "no entry -> STRINGS.wallHint[key]
    // || '' -> no text" posture updateHint() already has for any other unknown key.
    login: "Scanne den QR-Code und verbinde dein Mikrofon.",

    // "Goodbye" -- the hint line replaces "Feedback".
    goodbye: "Goodbye",
  },
  // the phone's goodbye screen -- header + newsletter link button.
  // the notice above the Speak button is an instruction, not "Your
  // turn" -- names the button's own word (speakQueue.speak).
  yourTurn: {
    pressSpeak: "Drück Speak",
  },
  goodbye: {
    header: "Goodbye",
    newsletter: "Newsletter",
    results: "Results",
  },
  // the newsletter QR overlay's heading (in place of the Wi-Fi QR's "Wi-Fi").
  wallNewsletter: {
    heading: "Newsletter",
  },
  wallResults: {
    heading: "Results",
  },
  // Role finding: the header ahead of the role text.
  rolle: {
    // The own band label of the
    // step-independent #frame-band for, same word as desk.phaseLabel.rolle.
    band: "Rolle finden",
    // informal "du" form, equivalent to the EN wording ("You are {name}. Take your
    // time to read your role description.").
    greeting: "Du bist {name}. Nimm dir Zeit, deine Rollenbeschreibung zu lesen.",
  },
  // Self-introduction round ("Vorstellen").
  vorstellen: {
    // The own band label of the
    // step-independent #frame-band for, same word as desk.phaseLabel.vorstellen.
    band: "Vorstellen",
    alreadyDone: "✓ Vorgestellt",
  },
  // The God Mode desk's own German text catalogue, kept here
  // like every other surface. A
  // literal that was a function there (the desk page computing its own dynamic bit, e.g.
  // row.ratio.toFixed(2)) is a template here with {name}-style placeholders, filled via
  // `.replace` at the call site, same as STRINGS.wall.group (wall.js groupLabel()).
  desk: {
    phaseLabel: { welcome: "Willkommen", sort: "Diskussion", prologue: "Prolog", release: "Release",
                 feedback: "Feedback", setting: "Setting", rolle: "Rolle finden", vorstellen: "Vorstellen",
                 role_finding: "Rolle finden" },
    turnState: { ready: "tippt gleich Start", listening: "stellt sich vor",
                not_recognised: "Rolle nicht erkannt", detected: "Rolle erkannt",
                answering: "antwortet", pass_on: "fertig, Übergabe" },
    connected: "verbunden", off: "verbinde neu …",
    allPlan: "alles im Plan", empty: "leer", notApplicable: "n/a",
    noneConnected: "niemand verbunden",
    live: "Live",   // the phones' last surviving ticker moved here, operator-only
    skip: "Skip role detection", passTurn: "Zug weitergeben", vorstellenSkip: "Nächste Person", next: "Nächste Phase",
    nextStart: "Start {phase}",
    reset: "Reset", fullDesk: "Volles Desk", allTables: "Alle Tische",
    // the desk's own un-stick for a poster that used up POSTER_ATTEMPTS
    // failures (the desk page retryPosterVisible() shows this while status is "failed" or "refused").
    retryPoster: "Plakat erneut versuchen",
    confirmRetryPoster: "Tisch {nn}: Plakat erneut versuchen? Status und Versuche werden zurückgesetzt.",
    nextAll: "Nächste Phase (alle)",
    format: "Format", portrait: "Hochkant", wide: "Breit", telefon: "Telefon",
    confirmJump: "Tisch {nn}: Interview jetzt beenden und in die Diskussion?",
    // real turn reset -- the open answer closes (text kept), the turn
    // goes to the next person/the next in the speak queue, every phone gets fresh state.
    confirmPassTurn: "Tisch {nn}: Zug jetzt wirklich weitergeben? Die laufende Antwort wird abgeschlossen.",
    confirmReset: "Tisch {nn} zurücksetzen? Neuer Run-Ordner, alte Daten bleiben erhalten.",
    confirmAll: "Alle Tische in die nächste Phase schalten? Leere Tische werden ausgelassen.",
    // room modes -- "Transition: <Phase>" sets every phone + the wall to a
    // full-colour screen with one word for the whole room at once, before that phase starts;
    // "Go" ends it and, in the same press, advances every table still waiting on the desk.
    roomTransition: "Übergang: {phase}",
    confirmRoomTransition: "Jedes Telefon und die Wand auf \"{phase}\" schalten? Der Moderator "
      + "erklärt, so lange nötig -- erst \"Go\" bringt den Raum zurück.",
    roomGo: "Go",
    roomModeOn: "Übergang läuft",
    // Self-introduction round: statusLine's idle fragment, nobody speaking yet.
    waitingForSpeak: " · wartet auf Speak",
    legendTitle: "Legende", feedTitle: "Meldungen", noFeed: "Keine Auffälligkeiten.",
    // the cue-list widget -- "Cue" is the row-label column header, the
    // other six headers come straight from the instance's own cue sheet's "columns" (already
    // German words, the fixed Wand/Boden/Handy/Moderation/Operator/Mikro order).
    cueListTitle: "Cue-Liste", cueLabelHeader: "Cue", cueGo: "Go",
    cueNextLabel: "Nächster Cue: {nr} – {name}",
    cueLastReached: "Letzter Cue erreicht",
    // Two-step Go -- 1st Go starts the arrival timer, 2nd Go goes to the next cue.
    cueQ0Ready: "Bereit – Go startet Ankommen", cueGoQ0Start: "Go → Ankommen starten",
    // the cue-list legend -- yellow = current, blue = next.
    cueLegendCurrent: "Gelb = aktueller Cue", cueLegendNext: "Blau = nächster Cue",
    cueBack: "◀ Cue zurück",
    confirmCueBack: "Der Cue-Zeiger zeigt dann „{pointerStep}“, die Tische bleiben aber bei „{tableStep}“ stehen -- das ändert sich hier nicht. Trotzdem zurück?",
    // The cue pointer AND every table
    // now go back together (sort/prologue/feedback) -- unlike confirmCueBack
    // above, which still describes the unchanged remaining case (role_finding/interview).
    confirmCueBackTakesTablesAlong: "Der Cue-Zeiger geht zurück auf „{pointerStep}“ -- jeder Tisch geht mit zurück. Trotzdem zurück?",
    // "Alles neu starten" replaces the old, single
    // "Reset → Ankommen" wording (same button/action -- pointer back to the arrival cue -- still
    // owns clearing the real timers/actual-starts); "Szene neu starten" is the NEW, separate
    // current-cue-only reset the skeleton names but whose timer-restart semantics are still open
    // (the hub has no matching action yet).
    cueReset: "Alles neu starten",
    confirmCueReset: "Alles neu starten: zurück auf Q0 Ankommen, alle Timer neu?",
    cueResetScene: "Szene neu starten",
    confirmCueResetScene: "Szene Q{nr} neu starten (inkl. Timer)?",
    cueTitleHeader: "Titel", cueModHeader: "Moderation",
    // the cue's OWN planned minutes, separate from the cumulative
    // Plan · Ist column below (which only ever showed the running total from arrival).
    cueDurationHeader: "Dauer", cueDurationText: "{min} Min",
    cuePlanHeader: "Plan · Ist",
    cuePlanPending: "geplant +{min} Min · tatsächlich –",
    cueJumpHint: "Springen zu …: Zeile anklicken · Sprung (Test) — live nur eingeschränkt",
    // red bar while the desk's hub socket is closed (auto-reconnect).
    offlineReconnecting: "Offline – verbinde neu",
    // Show (default) never shows demo material; Probe fills empty
    // groups with demo material when advancing, visibly marked (demoBadge).
    modeShow: "Show", modeProbe: "Probe",
    modeSwitchLabel: "Show/Probe",
    confirmModeProbe: "Auf Probe schalten? Leere Tische bekommen beim Vorrücken Demo-Material, "
      + "deutlich als „Demo“ markiert.",
    confirmModeShow: "Zurück auf Show schalten? Leere Tische bleiben beim Vorrücken leer, "
      + "nie wieder Demo-Material.",
    demoBadge: "Demo",
    // The manual QR release per room, independent
    // of the cue list.
    qrGateOpen: "QR-Gate: offen", qrGateClosed: "QR-Gate: geschlossen",
    confirmQrGateClose: "Sitzplatz-QR-Code jetzt für den ganzen Raum schließen?",
    confirmQrGateOpen: "Sitzplatz-QR-Code jetzt für den ganzen Raum öffnen?",
    // the desk's 'Room look' popup -- sliders/fields on the existing
    // room_look.RoomLookStore, room-wide over tables[0] like every
    // other control group above.
    roomLook: "Raum-Look",
    roomLookFloor: "Boden", roomLookWall: "Wand",
    // the grid sliders drive Boden UND Wand
    // together (ONE shared field each, room_look.py's own ROOM_LOOK_FIELDS),
    // so this gets its own section, not a "Boden"/"Wand" one.
    roomLookGrid: "Raster (Boden + Wand)",
    roomLookGridBrightness: "Raster-Helligkeit",
    roomLookGridWidth: "Raster-Linienbreite (px)",
    roomLookGridPitch: "Raster-Abstand (m)",
    // the wall GRAPH's own 11 relative
    // factors -- own group, "Wand-Graph", same roomLookFloor/roomLookWall
    // naming pattern above, so a reader of this list sees at a glance which
    // group a key's heading belongs to.
    roomLookWallGraph: "Wand-Graph",
    roomLookChairR: "Stuhlkreis-Radius (m)",
    roomLookMarkerR: "QR/Objekt-Abstand (m)",
    roomLookQrCm: "QR-Größe (cm)",
    roomLookLightRadius: "Lichtkreis-Radius (m)",
    roomLookLightBrightness: "Lichtkreis-Helligkeit",
    roomLookRingAlpha: "Stuhlkreis-Linie Alpha",
    roomLookRingWidth: "Stuhlkreis-Linie Breite (px)",
    roomLookMarkWidth: "Platzmarkierung Breite (cm)",
    roomLookMarkHeight: "Platzmarkierung Höhe (cm)",
    roomLookMarkBrightness: "Platzmarkierung Helligkeit",
    roomLookMarkFeather: "Platzmarkierung Weichzeichnung (cm)",
    // the big ring (big_ring, wall layout file).
    roomLookBigRingA: "Großer Ring – Halbachse lang (m)",
    roomLookBigRingB: "Großer Ring – Halbachse kurz (m)",
    roomLookBigRingBand: "Großer Ring – Bandbreite (m)",
    roomLookBigRingFeather: "Großer Ring – Weichzeichnung (m)",
    roomLookBigRingBrightness: "Großer Ring – Helligkeit",
    roomLookBigRingInnerFill: "Großer Ring – Innenfüllung (Anteil)",
    roomLookBigRingInnerFillQ8: "Großer Ring – Innenfüllung, zweite Variante (Anteil)",
    roomLookBigRingFadeIn: "Großer Ring – Einblenden (s)",
    roomLookBigRingCoreColor: "Großer Ring – Kernfarbe",
    roomLookBigRingEdgeColor: "Großer Ring – Randfarbe",
    roomLookSkyBrightness: "Himmel-Helligkeit",
    roomLookSkyFullHeight: "Himmel volle Höhe (m)",
    roomLookSkyFadeHeight: "Himmel Verblassen (m)",
    roomLookSkyColor: "Himmel-Farbe",
    // "poster size", the one Room-look slider row
    // reported as missing ("no slider").
    roomLookPosterSize: "Plakatgröße (Faktor)",
    roomLookHintSize: "Aufgabenzeile Größe (Faktor)",
    roomLookHintT: "Aufgabenzeile Höhe t (m von oben)",
    roomLookGoodbyeQrS: "Goodbye-QR Start s (m)",
    roomLookLegendFrontS: "Legende Stirnwand s (m)",
    roomLookPosterTitleStroke: "Plakattitel Kontur (em)",
    // Anonyme Sprecher-Punkte + Linien.
    roomLookQ8Feedback: "Feedback",
    roomLookSpeakerDot: "Sprecher-Punkt Größe (px)",
    roomLookSpeakerLineWidth: "Sprecher-Linie Breite (px)",
    roomLookSpeakerLineOpacity: "Sprecher-Linie Opazität",
    roomLookFeedbackGridOn: "Raster an (1) / aus (0)",
    roomLookFeedbackLightFactor: "Boden-Licht Faktor",
    // the wall GRAPH's own 11 relative factors.
    roomLookTermFont: "Begriffs-Schrift (Faktor)",
    roomLookThemeFont: "Themen-Schrift (Faktor)",
    roomLookTermGrowth: "Wachstum pro Erwähnung (Faktor)",
    roomLookEdgePersonWidth: "Linie Person→Begriff Breite (Faktor)",
    roomLookEdgePersonOpacity: "Linie Person→Begriff Opazität (Faktor)",
    roomLookEdgeThemeWidth: "Linie Thema→Begriff Breite (Faktor)",
    roomLookEdgeThemeOpacity: "Linie Thema→Begriff Opazität (Faktor)",
    roomLookRingMargin: "Abstand vom Stuhlkreis (Faktor)",
    roomLookLabelGap: "Mindest-Label-Abstand (Faktor)",
    roomLookCloudWidth: "Begriffswolke-Breite (Faktor)",
    roomLookPersonSymbol: "Personen-Symbolgröße (Faktor)",
    // the moving grid ride on the
    // room transition -- own section, own fields, "default off" (the
    // first field switches the ride on in the first place).
    roomLookTransition: "Raster-Übergangsfahrt (Wand + Telefon)",
    roomLookGridTransitionEnabled: "Übergangsfahrt aktiv",
    roomLookGridTransitionDuration: "Übergangsfahrt-Dauer (s)",
    roomLookGridTransitionSpeed: "Übergangsfahrt-Tempo",
    roomLookGridTransitionDirection: "Übergangsfahrt-Richtung (Grad)",
    roomLookGridTransitionFadeIn: "Übergangsfahrt Einblenden (s)",
    roomLookGridTransitionFadeOut: "Übergangsfahrt Ausblenden (s)",
    roomLookGridTransitionBrightness: "Übergangsfahrt-Helligkeit",
    roomLookGridTransitionEasing: "Übergangsfahrt-Kurve",
    roomLookStandard: "Standard",
    confirmRoomLookStandard: "Alle Raum-Look-Werte auf die akzeptierten Standardwerte zurücksetzen?",
    roomLookClose: "Schließen",
    // the one crossing that DOES also move every table --
    // back out of "Rolle finden", unlike every other step span above.
    confirmCueBackLeavesRoleFinding: "Der Cue-Zeiger geht zurück auf „{pointerStep}“ -- jedes Telefon verlässt \"Rolle finden\" und zeigt wieder das Einloggen. Trotzdem zurück?",
    wqSummary: "W-Fragen {done}/{total}",
    micLocked: "Mikro gesperrt", micLockedNA: "n/a (kein Signal vom Handy)",
    discussionFilter: "Diskussionsfilter",
    // the per-table mic-permission start gate -- distinct from
    // micLocked/micLockedNA above (that is the discussion's mic SLOT).
    micGate: "Mikro-Freigabe", micGateOk: "OK",
    // Freigabe-Alarm vs. das laufende Sprech-Mikro.
    micMissing: "Mikro fehlt · Platz {seats}",
    micSpeaking: "Mikro: Platz {seat} · spricht",
    micGateBlocked: "fehlt: {seats}",
    micGateOverrideActive: "Override aktiv",
    forceStart: "Trotzdem starten (Override)",
    confirmForceStart: "Tisch {nn} trotz fehlender Mikro-Freigabe starten ({seats})? Das ist ein "
      + "Override -- noch nicht bestätigt, wird hier aber als solcher angezeigt.",
    seatTxt: "Platz {seat}",
    notRegistered: "{seats}: Handy noch nicht verbunden",
    notRegisteredAct: "Hin zu Tisch {nn}: QR-Code scannen lassen, Akku und Bildschirm prüfen.",
    roleUnrecognised: "Rolle nicht erkannt",
    roleUnrecognisedWhy: "Stimme noch nicht als Rolle erkannt",
    roleUnrecognisedAct: "Abwarten; hält es länger an, Namen deutlich sagen lassen.",
    seatsEmptyInfo: "{n} von {ring} Plätzen besetzt, {empty} leer",
    seatsEmptyAct: "Beobachten, beim Zug eines leeren Platzes bereitstehen.",
    releaseSeat: "Platz freigeben",
    // The fixed 8-tile room map, same wording as the
    // reference design -- a side-by-side comparison
    // uses this text verbatim, so it is not reworded independently.
    roomMapFar: "Rückwand · Tür · weit weg", roomMapSideLeft: "Linke Wand",
    roomMapSideRight: "Rechte Wand", roomMapNear: "▲ du · Operator-Tisch + Monitor · Mitte Stirnwand",
    roomMapSource: "Anordnung wie vom Operator-Tisch Mitte Stirnwand aus gesehen",
    tileGroupLabel: "G{g}",
    tileNotConnectedStatus: "nicht verbunden", tileIdleMsg: "kein Tisch auf dieser Position angemeldet",
    // "next phase"/"pass on the turn" strings are the SAME per-table
    // actions, reused by the tile's own 3-button row (button order: pass on the turn,
    // next phase, reset table) -- resetTable replaces the old bare "Reset" label on
    // the tile's own reset button, matching the reference design's wording exactly.
    resetTable: "Tisch zurücksetzen",
    // STT-live panel: room-wide by default, tap a tile/seat to filter.
    sttLiveRoomTitle: "Raum · alle Gruppen", sttLiveBack: "← Raum",
    sttLiveEmpty: "— in dieser Phase keine Sprache (Mikros aus) —",
    sttLiveTableTitle: "Tisch {nn} — Gespräch am Tisch", sttLiveSeatTitle: "Tisch {nn} · {person} — Gespräch",
    // Meldungen/Redeliste right column.
    msgTitle: "Meldungen", msgNone: "keine Meldungen",
    queueTitle: "Redeliste", queueListEmpty: "Liste leer",
    // Head clock/drift/end (owned by the hub -- read defensively here: if the hub's
    // fields are absent, drift/end fall back to these neutral placeholders).
    driftNone: "±0 min", driftLate: "+{min} min Verzug", driftAhead: "−{min} min vor Plan",
    endPending: "–",
    endLine: "Ende voraussichtlich {end} (Plan {plan})",
    phaseQLabel: "Phase · Q{nr}",
    // Every remaining literal found scattered through the desk page -- phaseLabel()'s null-step fallback,
    // the two alert titles that were plain string literals (not in the old DE.ops),
    // the legend, the status-line/live-line fragments (statusLine()/liveLine(), pinned
    // byte-for-byte), aria-labels, the counts row and
    // the "no tables in the URL" message.
    interviewLabel: "Interview",
    notRegisteredTitle: "Nicht angemeldet",
    seatsNotConnected: "Plätze {seats} nicht verbunden",
    seatsEmptyTitle: "Plätze leer",
    notConnectedError: "nicht verbunden",
    tableLabel: "Tisch {nn}",
    legend: {
      normal: "Normal", problem: "Problem",
      seatConnected: "da, Handy verbunden (Farbe = Platz)",
      seatEmpty: "Platz leer (deaktiviert)",
      currentTurn: "ist gerade dran (heller Ring, hat das Mikro)",
      seatProblem: "Problem an diesem Platz (Kreuz rechts unten)",
      warning: "Warnung (am Platz oder Tisch)",
      error: "Fehler am Platz, hingehen",
    },
    badgeError: "Fehler", badgeWarning: "Warnung", badgeOk: "in Ordnung",
    roomPlanAria: "Raumplan mit Problemen",
    phoneConnectedTip: "Handy verbunden", seatEmptyTip: "Platz leer", micOnTip: "ist dran",
    seatCount: "{connected}/{ring} da",
    beginsWith: " · beginnt {role} · {seatCount}",
    roundLabel: " · Runde {lap}",
    hintPart: " · Hinweis {pct} %",
    speakingPart: " · spricht: {person}",
    waitingPart: ", wartet: {names}",
    queueEmpty: " · Redeliste leer",
    // "poster" = prologue text AND poster image
    // both done (prologueDisplayState()); stageLabel = the tile's [data-gm=stage] mark,
    // the reference design's own three words.
    sceneLabel: { waiting: "Prolog wird geschrieben", late: "Prolog braucht länger",
                 ready: "Prolog fertig", failed: "Prolog fehlgeschlagen", poster: "Plakat fertig" },
    stageLabel: { writing: "schreibt", done: "fertig", poster: "Plakat" },
    sceneLateAlertWhy: "Die Schreib-KI für den Prolog braucht länger als geplant.",
    sceneLateAlertAct: "Die Moderation überbrückt, am Tisch nichts tun.",
    feedbackStatus: "Feedback · Plakat und Prolog auf den Handys",
    workshopMinute: "Workshop-Minute {min} von {total}",
    phonesConnected: "Handys verbunden", tablesRed: "Tische rot", tablesAmber: "Tische gelb",
    interviewOver: "Interview vorbei → Go Sortieren",
    resultError: "Fehler – {error}", resultUnknown: "unbekannt", resultOk: "ok",
    noTables: "Keine Tische: URL mit #01=<token>&02=<token>… öffnen.",
    // the W-row's busy text + its manual trigger,
    // bound to desk_control action "evaluate_now" (the hub _disc_trigger_eval()).
    discEvaluating: "wertet aus …", discEvaluatingFor: "wertet aus … ({s}s)",
    discEvaluateNow: "Jetzt auswerten",
    // The God Mode desk message for a textfile (roles/
    // questions/setting_questions/app_strings/strings) that fell back to its last good
    // version on disk -- the server only carries the bare file name, this
    // template (not the Python side) is where the wording lives.
    // desk_state.asker_without_phone (an interview turn whose asker seat has no phone)
    askerNoPhoneTitle: "Tisch {nn}: Fragender ohne Handy",
    askerNoPhone: "Der fragende Platz hat kein eingeloggtes Handy: niemand sieht Fragekarten. Platz einloggen oder Zug weitergeben.",
    // poster record `refused` (image service moderated the motif, also the softened retry)
    posterRefusedTitle: "Tisch {nn}: Plakat abgelehnt",
    posterRefused: "Der Bilddienst hat das Motiv moderiert, auch nach dem entschärften Neuversuch.",
    posterRefusedAct: "→ „Plakat erneut versuchen“",
    textfileInvalidTitle: "Textdatei fehlerhaft",
    textfileInvalid: "Textdatei {name} fehlerhaft, alte Fassung aktiv",
    // Alerts -- title/why/action,
    // same structure as own alerts (short title, one line why, one line what to do).
    ops: {
      audio_doubled: { title: "Audio doppelt", why: "Handy schickt Audio {ratio}× Echtzeit",
                       act: "Seite am Platz neu laden." },
      speech_discarded: { title: "Viel verworfen", why: "{pct}% der Worte als unbekannte Stimme verworfen",
                          act: "Voiceprint/Sprecher-Erkennung prüfen; am Tisch kurz vorbeischauen." },
      stt_lag: { title: "Transkript hängt", why: "Verzögerung {median}s (Median)",
                act: "WLAN/Serverlast prüfen; meist löst es sich von selbst." },
      turn_stuck: { title: "Tisch hängt",
                   why: "Platz {seat} hält das Mikro seit über {minutes} Minuten ohne Start/Done",
                   act: "Handy an Platz {seat} neu laden, dann \"{passTurn}\" drücken." },
      // the earlier (~20s) warning, before turn_stuck's own 180s
      // boundary -- same seat, same hint, just said before the group has been stuck for minutes.
      turn_no_ack: { title: "Zug ohne Rückmeldung", why: "Platz {seat}: seit {secs}s kein Start/Done vom Handy",
                    act: "Handy an Platz {seat} neu laden, dann \"{passTurn}\" drücken." },
      reconnects: { title: "Viele Reconnects", why: "Platz {seat}: {count} Verbindungsabbrüche in 10 Minuten",
                   act: "WLAN/Akku am Platz prüfen." },
      tap_bursts: { title: "Taste prellt", why: "{person}: {count} Mehrfach-Taps in 5 Minuten",
                   act: "Meist WLAN-Wackler; nur eingreifen, wenn die Anzeige hängen bleibt." },
      voiceprint_short: { title: "Voiceprint kurz", why: "{person}: Stimmprobe nur {secs}s (Minimum {min}s)",
                         act: "Erkennung im Verlauf beobachten, ggf. Rolle manuell zuweisen." },
      nonmic_pcm: { title: "Falsches Mikro", why: "{count} Audio-Pakete von einem Handy ohne Mikro-Rolle verworfen",
                   act: "Prüfen, ob ein falsches Handy aufnimmt (Akku/WLAN-Last)." },
      model_calls: { titleSlow: "Modellaufruf langsam", titleTimeout: "Modellaufruf abgebrochen",
                    why: "{module}: {detail}",
                    act: "Kurz abwarten; bei Timeout ging die unrevidierte Fassung raus." },
      // A seat QR card scanned from a second, different device while the
      // seat is already held (the hub _on_seat_hello's refused branch) -- unlike a reconnect,
      // the two phones involved cannot resolve this themselves, so the alert itself carries
      // a "Platz freigeben" action (the desk page renderCard), not just words.
      poster_title: { title: "Plakattitel", why: "{note}",
                      act: "Titel auf dem Plakat prüfen; Plakat bei Bedarf neu starten." },
      seat_conflict: { title: "Platzkonflikt", why: "Platz {seat}: ein zweites Handy scannt denselben Sitzplatz",
                       act: "Prüfen, wer tatsächlich am Platz sitzt; bei Bedarf freigeben." },
    },
  },
  // desk.js (the desk
  // test page) -- a dev/test tool, not shown during a workshop, but still a page that
  // imports./strings.js like every other one, so its table's own language applies here
  // exactly as it does for table.js/the desk page.
  deskTest: {
    logOut: "Abmelden", logIn: "Anmelden",
    seatLabel: "Platz {n}", tableLabel: "Tisch {nn}",
    phaseLabel: { null: "Interview", sort: "Diskussion (Sortieren + Setting)", prologue: "Prolog",
                 feedback: "Feedback" },
    nextLabel: { sort: "Diskussion starten", prologue: "Prolog starten", feedback: "Feedback starten" },
    readyPrefix: "bereit: {phase}",
    nextPhaseFallback: "Nächste Phase", nextStepFallback: "Nächster Schritt",
    controlFailed: "Desk-Steuerung fehlgeschlagen: {error}", unknownError: "unbekannt",
    confirmReset: "Tisch zurücksetzen: neuer Run-Unterordner? Die alten Daten bleiben erhalten.",
    forceLive: "Live erzwingen", forceFallback: "Fallback erzwingen",
    manualSuffix: " · manuell", autoSuffix: " · automatisch",
    // Review fix: the toolbar/control/role-toolbar
    // button and option labels that the review named but never moved
    // out of desk.html -- same deskTest mechanism as every entry above.
    reloadAll: "Alle neu laden", jump: "Springen",
    resetTable: "Tisch zurücksetzen", demoMaterial: "Demo-Material",
    assignRole: "Aktuellen Zug der Rolle zuweisen", skipRoles: "Rollenerkennung überspringen",
    soloHint: "Solo-Test: meine Stimme ist, wer laut Ablauf gerade dran ist",
    nextQuestion: "Nächste Frage",
    jumpTarget: { interview_turn: "Interview (Zug k)", sort: "Sortieren + Setting-Block",
                 prologue: "Prolog", release: "Release", feedback: "Poster / Feedback",
                 interview_start: "Zurück zum Interviewstart" },
  },
};
