# InScribe Production group page, remaining gaps (issue #358): measurements

State 2026-12-07. Base `main` at `c081978a` plus the launcher fix of issue
#357 (not yet merged when this was measured; it drops
`group-interviews-cothinker` and `group-script-cothinker` from `states.toml`,
leaving 42 states, and makes `Gate.render` wait until a tab is shown).
Numbers and `file:line` only. Two trees are cited:

- **new**: this repository, paths relative to the repository root.
- **original**: the original build at its final long-format tag, cited as
  `original:<path>:<line>`; `<format dir>` is the format directory of the
  original's long format. Read-only reference material, not committed here.

Reference renders of the original (phone 390, desktop 1280) are named
`<phase>__<surface>__<variant>__<device>.png`; surfaces `chat`, `stand`
(Workbench), `textbuch` (Script), `buehne` (CoThinker), `chat_mithoeren`
(listening), `chat_interview` (recording), `leitfaden` (guide page),
`probenansicht` (rehearsal page). They are kept outside the repository.

## 0. Pairing

The previous comparison round paired the original's standalone rehearsal
page (`probenansicht`) and guide page (`leitfaden`) with the new CoThinker and
Workbench tabs and skipped the original's `buehne` renders. The correct
pairing (issue #358):

| original render | new state |
|---|---|
| `<n>__chat__default` | `group-<phase>-chat` |
| `<n>__stand__default` | `group-<phase>-workbench` |
| `<n>__textbuch__default` | `group-<phase>-script` |
| `<n>__buehne__default` (n = 1, 2, 4, 5, 6) | `group-<phase>-cothinker` |
| `1__chat_mithoeren__listening`, `4__chat_mithoeren__listening` | `group-terms-listening`, `group-frame-listening` |
| `3__chat_interview__recording-on` | `group-interviews-listening` |
| `<n>__leitfaden__default` | new guide page (no state) |

Phase numbers 1..7 = new ids `terms, questions, interviews, frame, selection,
cards, script` (`templates/inscribe/template.toml:292-353`).

States after #357: 34 `group-*` states (7 phases x chat, workbench, script,
listening = 28; cothinker in 5 phases = 5; `group-interviews-paused` = 1),
8 dashboard states; 2 viewports (`surfaces/inscribe_production/states.toml:74-80`).

## 1. Chat

### 1a. "Phase N complete" summary with "Continue to phase N+1" / "Change something first"

| | original | new |
|---|---|---|
| built by | `original:interview_theater/knoepfe/stationen.py:124` (`biete_phase_proaktiv`), `:155-175`, `:222-239`; deterministic, no model call | nothing emits it |
| trigger | the prerequisites of the next phase are met: `original:interview_theater/phasen.py:351` (`voraussetzungen`), `:523` (`offenes_angebot`), checked after a save | no prerequisite model: `shared/phases.py:22-29` (`PhaseSpec` has no requirement field); template phases carry `enter_when = ["group"]` only (`templates/inscribe/template.toml:299`) |
| text | head `✅ Phase {bezeichnung} complete` (`original:interview_theater/sprachen/en/texte.toml:788`), one `Label: value` line per filled field (`original:interview_theater/phasentexte.py:577-588`), `Continue to phase {phase}?` (`texte.toml:357`) | values exist: `surfaces/inscribe_production/progress.py:47` (terms), `:55` (questions), `:74` (interviews), `:97` (piece) |
| buttons | `Continue to phase {phase}` (`texte.toml:364`) -> phase change (`original:interview_theater/knoepfe/wirkung.py:1489`); `Change something first` (`texte.toml:358`) -> stay (`wirkung.py:1474`) | a bubble button acts `choose` on the bubble's intent (`surfaces/inscribe_production/app.py:343-352`); a surface-made bubble has `intent_id=None` (`group_view.py:63`); phase change is only `chat/phase` (`app.py:313-341`) |
| captures | phase 1: "✅ Phase 1 · Terms complete" + terms + both buttons; phase 4: same with setting, characters, story, scene sequence; phase 6: one button "Continue to phase 7 · Stage Script" | -- |

Verdict: **gap without a data source on new** (the rule that decides when to offer is missing, not the values).

### 1b. Longer phase suggestion text

Original intro = head, offer line `My suggestion for this phase - tell me if you want it differently:` (`texte.toml:787`; German `original:interview_theater/phasentexte.py:165`), one paragraph, "What it takes" (`original:interview_theater/phasentexte.py:489-523`).

| phase | paragraph source | words |
|---|---|---|
| 1 | `original:workshop/<format dir>/phasentexte.toml:22` | 55 |
| 2 | `:27` | 80 |
| 3 | `:37` (start, ⏸ Pause, ▶ Continue, ■ Stop) | 69 |
| 4 | `:44` | 103 |
| 5 | `texte.toml:777` (card variant, the format runs cards) | 49 |
| 6 | `texte.toml:778` | 54 |
| 7 | `texte.toml:781` | 31 |

German originals: phase 1 `original:workshop/<second format dir>/phasentexte.toml:26` (same content), phases 5-7 `original:interview_theater/phasentexte.py:526`, `:533`, `:541`. Phases 2-4 of the long format have no German original (the format ran in English).

New: `surfaces/inscribe_production/intro.py:19-28` = head, template `goal` (one sentence, `templates/inscribe/template.toml:296-350`), `phase_needs` (`page-text.toml:397-404`). Pinned by `surfaces/inscribe_production/tests/test_phase_intro.py:56-62`.

Renders: `3__chat__default` shows the phase-3 paragraph; `group-interviews-chat` shows the one-line goal.

Verdict: **gap, source = fixed text**.

### 1c. Interview-guide bubble

| | original | new |
|---|---|---|
| when | phase-3 entry, right after the entry bubble, once per group (`original:interview_theater/knoepfe/stationen.py:445-446`, `original:interview_theater/leitfaden.py:276`) | never |
| text | `Your interview guide:` (`texte.toml:766`), `How to start:` / `Your questions:` / `How to finish:` (`:767-769`); German `original:interview_theater/leitfaden.py:36-42` | -- |
| source | the group's questions, opening, closing | `build_guide` (`blocks/interview_questions/long.py:153-172`): markdown `## How you start:`, `## Your questions:` + `1. …`, `## How you close:`; written by `_commit_questions` (`blocks/interview_questions/__init__.py:326-334`) as the artefact file `guide.<lang>.md` |
| where the file lands | -- | `<session_dir>/artefacts/<block id>/` (`shared/session_runtime.py:123-133`), block id `interview-questions` (`templates/inscribe/template.toml:245-248`) |
| intent | -- | none: the block emits no intent for the guide; `group_view.py:88` bubbles only `prompt` / `choice_list` |
| production | -- | the production entry sets no `mode` (`templates/inscribe/template.toml:245-248`), so the block runs `own-question` (`blocks/interview_questions/__init__.py:129`) and `build_guide` never runs |

Capture: phase-3 message 22 "Your interview guide: …". Renders `3__chat__default`, `4__chat__default`.

Verdict: **gap; source = the block's guide file** (no intent; empty in production until the block runs in `long` mode, issue #86).

### 1d. Mic button in phase 7

| | original | new |
|---|---|---|
| markup | `#ptt` always (`original:interview_theater/web_chat.py:4673`) | `#ptt` always (`surfaces/inscribe_production/page.py:523`) |
| hidden when | `an || wechsel || ((nebenAn||diskussionErlaubt) && mithoerenZiel !== 'brainstorm')` (`original:interview_theater/web_chat.py:2616-2618`) | same rule (`surfaces/inscribe_production/static/chat.js:1856-1858`) |
| phase 7 offer | no listening (`diskussion_knopf: false`, capture `7__chat_zustand_json`) | production `previous_application`: none in phase 7 (`listen_offer.py:33-37`, default `app.py:96`); design gate `everywhere`: discussion in every phase (`listen_offer.py:40-43`, `design_gate.py:113`, `:129`) |

Renders: `7__chat__default` shows 🎤; `group-script-chat` (round 3) shows "Start listening" and no 🎤. Same effect in phases 2, 5, 6.

Verdict: **refuted for production; a design-gate artefact** (the gate offers listening in chat states too).

## 2. Workbench

Original `werkbank_koerper` `original:interview_theater/web.py:4119-4169`, content `_wb_inhalt_html` `:3950-4049`. New `surfaces/inscribe_production/workbench.py:91-106`.

| phase | original content | new today | verdict |
|---|---|---|---|
| 1 | terms `<p>` + `dl.wb-begriffe`: term, reason, double meaning (`web.py:3961-3972`) | terms line (`workbench.py:30-32`) | details: gap with source `terms:board` `terms[].reason`, `terms[].double_meaning` (`blocks/capture_terms/board.py:196-203`) |
| 2 | questions (`web.py:1331`), own/AI line (`texte.toml:261`), guide: `<dt>Interview guide</dt><dd><pre class="leitfaden">…</pre><a href="…/leitfaden">Large and printable</a></dd>` (`web.py:1419-1480`, `texte.toml:2058`, `:1957`; German `web.py:1416`) | question list (`workbench.py:35-37`) | guide + link: gap, source = guide file (§1c); own/AI line: no source |
| 3 | transcript PDFs (operator-supplied files, `web.py:5807`) + interviews (`web.py:3980-3985`) | interviews (`workbench.py:40-52`) | interviews same; transcripts: operator content, no counterpart |
| 4 | setting, format, story, forms, characters with description, scenes with "what happens", "Also agreed" (`web.py:3986-4010`) | title, place/time, cast names, scene titles from `piece:*` (`workbench.py:55-66`) | rest: no source (no block emits `piece:*`; only the fixture does, `fixture.py:30`) |
| 5 | rows only ("Assignments", "Scene N: prose · title") | empty text (`workbench.py:69-70`) | rows are the "x of y" checklist (#353); content same |
| 6 | rows only ("Card N · title", `texte.toml:782`) | "Card n · title" list (`workbench.py:73-78`) | same text, different element |
| 7 | speaking shares (`texte.toml:907`, `:1840`), dramaturgy check (`:1833-1834`) | script download links (`workbench.py:81-84`) | no source (no production block emits shares; `checks:<scene>` carries counts only, `blocks/dramaturgy_checks/__init__.py:212-214`) |

Renders: `2__stand__default` (guide label, `pre` with the guide), `4__stand`, `5__stand`, `6__stand`, `7__stand` as above.

Byte-pinned client: `surfaces/inscribe_production/static/look-b-effects-interview.js:11-28` fills an in-recording "Guide" panel from the first `pre.leitfaden` in the page (label `js_effects.leitfaden`, `page-text.toml:382`).

## 3. Interview guide page

| | original | new |
|---|---|---|
| route | `/g/<token>/leitfaden` (`original:interview_theater/web.py:5942-5950`) | none |
| title | `Interview guide — {titel}` (`texte.toml:1946`; German `web.py:1186`) | -- |
| body | `h1` group title; `How to start:` + opening; `Your questions:` + numbered questions; `How to finish:` + closing (`web.py:5559-5630`) | -- |
| back | `← back to where we are` (`texte.toml:1966`; German `web.py:5556`) | -- |
| empty | `The interview guide is created in phase 2.` (`texte.toml:1965`; German `web.py:5555`) | -- |
| source | phase-2 fields | guide file, §1c |

Renders: `1__leitfaden` (empty text), `2__leitfaden` ... `post__leitfaden` (guide).

## 4. Script tab

Original `textbuch_koerper` `original:interview_theater/web.py:5391-5521`; new `surfaces/inscribe_production/workbench.py:109-129`.

| element | original | new | verdict |
|---|---|---|---|
| "‹ Where we are" link | `web.py:5457`, text `texte.toml:1906` (German `web.py:1162`) | none | gap, fixed text |
| print hint | `web.py:5514`, `To print: use your browser's print function — one page per scene, without bars and colours.` (`texte.toml:1914`; German `web.py:1170-1173`) | none | gap, fixed text |
| written/concept badge per scene | `web.py:5024-5029`, from `szene.volltext` | none | no source: scene text state lives in block state only (`blocks/piece_model/texts.py:7-20`, `blocks/write_text/long/script.py:262-276`), no intent; `has_gap` means a missing title, cast or text (`blocks/piece_model/gaps.py:26-34`) |

Renders: `2__textbuch` (link, empty text, print hint), `7__textbuch`.
Hash routing: `#stand` opens the Workbench tab (`surfaces/inscribe_production/static/combined-page.js:32-41`).

## 5. CoThinker tab

Original `_buehne_html` `original:interview_theater/web.py:3654` picks one view per data. New `surfaces/inscribe_production/app.py:205-230`, `page.py:639-675`.

| phase | original view | new data source | new today |
|---|---|---|---|
| 1 | term board `ol.begriffsboard` (`web.py:3376`) | `terms:board`, claimed by the `term-board` extension (`templates/inscribe/extensions/term-board/extension.toml:12-14`) | fragment rendered; rows animate in from opacity 0 (`templates/inscribe/extensions/term-board/term-board.js:103-127`); round-3 render invalid (launcher bug, #357) |
| 2 | questions overview per term: `h2.fragen-kopf` "Your questions", `ol.fragenuebersicht`, per term `li[data-begriff]` with `span.begriff` + `ul.fragen` or `p.fragen-offen` "no question yet"; empty `p.buehne-leer` "Your questions will appear here, term by term." (`web.py:3432-3470`, `texte.toml:1970-1972`; German `web.py:1094-1096`) | terms (`progress.py:47`) + `choices:questions` groups, `heading` = term (`blocks/interview_questions/selection.py:26-46`) | empty text; byte-pinned CSS already styles `.fragenuebersicht` (`static/look-b-cothinker.css:40-56`) |
| 4 | brainstorm card or empty text (render shows empty text) | none emits a cothinker `prompt` | empty text |
| 5 | interview-selection Yes/No list (`web.py:3523`) | none (quote-anchoring emits nothing) | empty text |
| 6 | scene cards "Card k of n" (`web.py:4851`) | none (no card intents) | empty text; client JS exists (`static/selection-list.js:98-205`) |

No block emits `view: "cothinker"` (`grep '"view"' blocks/` hits only a tool-schema enum, `blocks/piece_model/tools_read.py:49`). The `workbench` extension claims `piece:` artefacts (`templates/inscribe/extensions/workbench/extension.toml`), the `term-board` extension `terms:` choice lists; both fragments render in every phase whose board holds the intent.

`choices:questions` has no `view` key, so `group_view.py:92-96` turns it into a chat bubble with its title and no buttons (round-3 `group-interviews-chat` shows a "Questions" bubble).

## 6. Listening and interview states

### 6a. Countdown before listening

| | original | new |
|---|---|---|
| text | `Stay quiet — {s} s left, measuring the room …` (`texte.toml:2308`), Skip (`:2326`); German `Ruhe für noch {s} Sekunden — wir messen den Raum …` (`original:interview_theater/web_chat.py:618`) | en `Quiet for {s} more seconds — we are measuring the room …` (`page-text.toml:352`), de identical to the original (`:137`); Skip `calibration_skip` (`:264`) |
| flow | 5 s silence measure right after "Start listening", skipped if this device calibrated today (`original:interview_theater/web_chat.py:2869-2890`) | same flow in the byte-pinned script: `kalStarteStille` (`static/chat.js:2110-2131`), discussion runs the room check before recording (`:2652-2656`); panel markup `page.py:402-424`, `data-vad-kalibrierung="1"` (`page.py:483`) |
| renders | `1__`, `4__`, `pre__chat_mithoeren__listening`: panel "Stay quiet — 3 s left …", Skip, "Listening (0:00)", "Discussion done" | `group-terms-listening` (round 3): no panel |
| why | -- | `Gate.render` returns once `#diskussion[data-laeuft="1"]` (`design_gate.py:196-200`); the attribute is set before the panel opens |

Verdict: **no product gap; the gate screenshots too early; English wording differs**.

### 6b. "This phone isn't recording"

| | original | new |
|---|---|---|
| condition | interview open on the server, no recording on this phone | `fremd = modusAn() && !zustand.aufnahme && !zustand.wechsel && zustand.servermodus` (`static/chat.js:1789`), `servermodus` from `chat/state` `interviewmodus` (`chat.js:585`, `app.py:429`, `progress.py:125-127`) |
| labels | `Interview open · this phone isn't recording`, `▶ Record on this phone` | `js_chat.interview_fremd`, `interview_hier`, `interview_hier_sicher`, `diskussion_gesperrt` (`page-text.toml:325-327`, `:333`), set at `chat.js:1801-1842` |
| reachable | -- | `POST chat/interview {an: true}` acts `start_interview` (`app.py:357-362`); the block's status intent sets `interview:recording` (`blocks/interview_round/recording.py:64`); a second page turns `fremd` after its first poll |

Render `3__chat_interview__recording-on` shows exactly this variant (the rig had no recording on the screenshot phone).

Verdict: **no product gap; no test and no rendered evidence**.

## 7. Tests and tools touched

| what | where |
|---|---|
| Chromium fixture, skip without playwright | `surfaces/inscribe_production/tests/conftest.py:40-51` |
| builder `make_host`, `group_server` | `conftest.py:54-109` |
| fixture payloads pinned to block views | `surfaces/inscribe_production/tests/test_fixture.py:35-51` |
| text-table key sets | `surfaces/inscribe_production/tests/test_page_text.py:32-41` |
| md5 per phase (from #357) | `surfaces/inscribe_production/tests/test_design_gate_tabs_chromium.py` `test_no_two_tab_renders_of_a_phase_are_identical` |
| static pin | `surfaces/inscribe_production/static/SOURCES.toml` |
| authored look, no colour literal | `surfaces/inscribe_production/look-dark.css`, `test_authored_look_file_writes_no_colour_literal` (`test_inscribe_production_surface.py`) |
