# InScribe production port (issue #347): measurements

State 2026-12-07, base `main` at `73ed825c`. Numbers and `file:line` only.
Two trees are cited:

- **new**: this repository, paths relative to the repository root.
- **original**: the original build (the archived interview-theater
  repository at its final long-format tag), cited as `original:<path>:<line>`.
  It is read-only reference material and is not committed here.

Reference renders of the original: states `pre, 1..7, post`, surfaces chat,
chat_interview, stand (Workbench), textbuch (Script), buehne (CoThinker),
phasennav, dashboard, dashboard_ticker. Viewports: phone 390x844, desktop
1280x800, projector 1920x1080. They are kept outside the repository.

## 1. Phases

| # | new id (`templates/inscribe/template.toml`) | line | title en |
|---|---|---|---|
| 1 | `terms` | 292 | Terms |
| 2 | `questions` | 301 | Questions |
| 3 | `interviews` | 310 | Interviews |
| 4 | `frame` | 319 | Frame |
| 5 | `selection` | 328 | Interview Selection |
| 6 | `cards` | 337 | Scene Cards |
| 7 | `script` | 346 | Stage Script |

Original phase list: `original:workshop/<format dir>/phasen.toml:15-68`, same
seven names in the same order.

## 2. Group page

### 2.1 Tabs

| | original | new (`main` 73ed825c) |
|---|---|---|
| tab keys, order | `chat, stand, textbuch` + `buehne` always appended (`original:interview_theater/web_vereint.py:59`, `:2649`) | `TABS = ("chat", "buehne")` (`surfaces/inscribe_production/page.py:75`) |
| en labels | Chat, Workbench, Script, CoThinker (`original:interview_theater/sprachen/en/texte.toml:2354-2361`) | `tab_chat`, `tab_cothinker` only, `[de]` table only (`surfaces/inscribe_production/page-text.toml:58-60`) |
| default tab | `chat` (`original:interview_theater/web_vereint.py:63`) | `__VORGABE__ = "chat"` (`page.py:757`) |
| CoThinker visible | phases 1, 2, 4, 5, 6 (`original:interview_theater/web_vereint.py:734-741`, `:2654-2655`) | `COTHINKER_PHASES = {1,2,4,5,6}` (`page.py:373`), JS `istCoThinkerPhase` (`static/combined-page.js:24-31`) |
| Workbench / Script visible | every phase | absent |

The byte-pinned page script already handles the two missing tabs:
`static/combined-page.js:11-13` (hash keys `stand`, `textbuch`), `:50`
(`ladeTextbuch` on open), `:63-67` (`ladeStand` on open), `:330-375`
(`ladeStand`: fetch `parts/stand`, swap `#tab-stand`, keep open `<details>` by
summary text), `:897-920` (`ladeTextbuch`: fetch `parts/textbuch`, swap
`#tab-textbuch` only when `[data-stempel]` changed). `:89-101` (`friskeNonce`)
also fetches `parts/stand`. The server serves only `parts/roadmap` and
`parts/buehne` (`surfaces/inscribe_production/app.py:258-268`), so `stand` and
`textbuch` answer 404 today.

### 2.2 Phase intro message

Original, at every phase entry (`original:interview_theater/knoepfe/stationen.py:354-546`,
text built by `original:interview_theater/phasentexte.py:489-523`):

| part | original source |
|---|---|
| headline "Phase n of 7 · name" | `original:interview_theater/sprachen/en/texte.toml:785` |
| offer line (13 words) | `:787` |
| intro paragraph | `original:workshop/<format dir>/phasentexte.toml:22,27,37,44`; phases 5-7 replaced by `texte.toml:777,778,781` |
| "What it takes:" + per item done/open mark | `:786`, item labels `:797-816` |

Intro word counts: phase 1: 55, 2: 80, 3: 69, 4: 103, 5: 49, 6: 54, 7: 31.
Renders: `1__chat`, `3__chat`, `5__chat` show the message as the first bot
bubble of the phase. It stays in the history: the phase-4 render still shows
the phase-3 intro above.

New: no intro. The runtime emits `phase:bar` (`shared/session_runtime.py:226-228`)
and the event `phase {from,to,cause}` (`:229`). No block emits an intro
(`blocks/conversation_agent/__init__.py:97-100` reads `prompt`/`entry_text`,
and the runtime's payload carries neither). Template `goal` per phase exists
(`templates/inscribe/template.toml:292-353`, `shared/phases.py:27`).
`templates/inscribe/prompts/production/phase-*.{en,de}.md` are agent
instructions, referenced only in `templates/inscribe/PROVENANCE.toml`.

### 2.3 Interview recording (phase 3)

| step | original | new |
|---|---|---|
| button shown | phase 3 only, or while recording (`original:interview_theater/web_daten.py:2448`, `original:interview_theater/web_chat.py:2581`) | `listen_offer.previous_application`: interview in phase 3 (`surfaces/inscribe_production/listen_offer.py:22,33-37`), sent as `interview_knopf` in `chat/state` (`app.py:399-405`) |
| labels en | Start interview / ● Starting mic … / ● Interview running · t / Paused · t / ⏸ Pause / ▶ Continue / ■ Stop / Interview open · this phone isn't recording / ▶ Record on this phone (`original:interview_theater/sprachen/en/texte.toml:2260-2296`) | German only (`page-text.toml:26-30`, `:101-115`); an `en` group falls back to `de` (`page.py:134-141`) |
| start / stop | `POST chat/interview {an}` -> command `/interview` / `/fertig` (`original:interview_theater/web_chat.py:5269-5300`) | `POST chat/interview {an}` -> `runtime.call_tool("interview_round", ...)` (`app.py:51`, `:330-337`); **no block declares that tool**; only the design-gate fixture does (`surfaces/inscribe_production/design_gate.py:73-81`); production answers 409 |
| pause / continue | client only, no server call (`original:interview_theater/web_chat.py:1806`) | client only (`static/chat.js:2937-3089`) |
| audio | segments of 45000 ms (`original:interview_theater/web_chat.py:3172-3177`) | `SEGMENT_MS = 45_000` (`page.py:61`); `POST chat/audio` -> `AudioHub.handle_audio` -> STT -> `SessionHost.feed_final` -> event `utterance` (`audio.py:159-178`, `session_host.py:224-251`) |
| interview state | `gruppe.interviewmodus_seit` | block `interview-round` mode `recording`: actions `start_interview` / `end_interview` / `name_interview` (`blocks/interview_round/__init__.py:150-161`), status intent `status {"interview:recording": bool}` (`blocks/interview_round/recording.py:64,73`), output `block_output {interview_ended: {id,name,segments}}` (`:74-75`). The production entry sets no mode (`templates/inscribe/template.toml:278`), so the block runs in `seats` (`__init__.py:98`). `chat/state` always answers `interviewmodus: False` (`app.py:403`) |
| write-up | `original:interview_theater/aufnahme.py:2087-2118` -> `verdichter.verdichte`; chat line "{name} saved · topics" (`:1633-1658`); full write-up in the Workbench phase-3 block (`original:interview_theater/web.py:3281-3320`) | `condense` mode `interview` buffers `segment` events and evaluates on `tick` or `desk:evaluate` (`blocks/condense/__init__.py:333-344`). The surface dispatches only `utterance` and never ticks. It never sees `interview_ended`. Output would be `condense:interview` artefact, room, `{mode, summary, findings:[{topic,short,quote}]}` (`:357-358`). One intent id, and the board keeps only the latest per id (`shared/surface.py:104-106`) |
| LLM for blocks | -- | `SessionHost` builds `RuntimeConfig` without `llm_for` / `agent_for` (`session_host.py:179-186`), so `ctx.llm` is `None` (`shared/session_runtime.py:161-163`). `llm_for` gets the package id (`:152-154`). Precedent: `gateway/block_host_wiring.py:80-85` |

Render `3__chat_interview__recording-on`: round record button with timer
label, action row "▶ Record on this phone" / "■ Stop", notice line.

### 2.4 Workbench tab (original `stand`)

Original `werkbank_koerper` (`original:interview_theater/web.py:4119-4169`),
read-only (`original:workshop/<format dir>/profil.toml:182`):

1. title `h1`, hint line (`original:interview_theater/sprachen/en/texte.toml:1879`);
2. seven `details.wb-phase`, summary "n · name", ✓ when done, "x of y"
   checklist count; only the current phase `open` (`web.py:4139`);
3. rows with a done/open/later dot (`web.py:3856-3869`, `original:interview_theater/roadmap.py:478-485`);
4. content per phase (`web.py:3950-4049`): 1 terms + term details; 2 question
   list, own/AI line, guide; 3 per interview a `details` with short forms as
   summary, themes, quote, summary text; 4 setting, format, story, forms,
   characters, scenes; 5 assignments count (no content block); 6 "Card n ·
   title" per scene; 7 "Script n · title" per scene, speaking shares;
5. footer: journal, research, per-phase summaries (`web.py:4149-4154`, `:3801-3820`).

Renders: `1__stand` (terms open, 2-7 closed), `3__stand` (interviews open,
"Interview n · short · short"), `6__stand` (cards 1-3).

New data per section (all audience `room`):

| section | intent (id / kind) | payload | emitter |
|---|---|---|---|
| terms | `terms:board` / choice_list | `{terms:[{term,...}], selectable}` | `blocks/capture_terms/__init__.py:193-195` (board mode) |
| terms (table mode) | `words-confirmed` / artefact | `{confirmed:[...]}` | `blocks/capture_terms/__init__.py:156-157` |
| questions | `choices:questions` / choice_list | `{list_id,title,groups:[{heading,rows:[{id,text,state}]}],counter,...}` | `blocks/choice_list/views.py:43-52`, list id `blocks/interview_questions/__init__.py:259` |
| interviews | `condense:interview` / artefact | `{mode,summary,findings:[{topic,short,quote}]}` | `blocks/condense/__init__.py:357-358` |
| piece (frame, cards) | `piece:*` / artefact | `piece_summary {rev,title,frame{place,time},cast:[{id,name}],scenes:[{order,phase,title,has_gap}]}` | `blocks/piece_model/views.py`; **no emitter** (piece-model has no `make_block`, `blocks/piece_model/__init__.py:12-13`) |
| selection | -- | -- | quote-anchoring emits nothing (`blocks/quote_anchoring/__init__.py` docstring) |
| script | `export:script:<lang>:<fmt>` / artefact | `{name, artefact, kind:"script", language, format}` | `blocks/export/__init__.py:160`; text in `artefacts/script-<lang>.md` |

Checklist ("x of y", done dots): the new tree has no phase-prerequisite model.
The stepper writes `data-bereit="1" data-fehlt=""` for every phase (`page.py:314`).

### 2.5 Script tab (original `textbuch`)

`textbuch_koerper` (`original:interview_theater/web.py:5391-5521`): heading
"{title} — rehearsal view" (`texte.toml:1905`); empty state "No scene yet —
the play will be here as soon as there is one." (`:1904`, `web.py:5427`); PDF
EN/IT buttons (`web.py:5464-5467`); EN/IT toggle (`:5470-5494`); overview table
(`original:interview_theater/web_skript.py:355-381`); "Setup & roles" table
(`:277-336`); per scene "Scene N — title", place badge, status badge
concept/written (`web.py:4996ff`, `:5024-5029`). Renders: `2__textbuch` (empty
state), `7__textbuch` (setup & roles, scenes).

## 3. Operator monitor

### 3.1 Original (`dashboard_html`, `original:interview_theater/web.py:2379-2547`)

| element | source |
|---|---|
| page heading "Progress of all groups" + "As of {time}" + link "Ticker" | `web.py:2534-2543`, `texte.toml:2001-2002` |
| soft reload every 10 s, swaps `<body>`, reopens open `<details>` | `web.py:68`, `:319-340`, `:1312` |
| group order: title, then id | `original:interview_theater/web_daten.py:508` |
| no groups | `web.py:2503-2507` |
| card title (theme, or group name) | `web.py:2408-2415`, `:2476-2481` |
| "Act n/7 · name" + seven `<i>` in `span.ux-segmente`, classes `fertig` (i<n), `jetzt` (i=n), `offen` (i>n) | `web.py:2768-2787`, `texte.toml:2019`, CSS `original:interview_theater/web_gestalt.py:549-553` |
| attention hint (failed calls, incidents, cost, unread posts) | `web.py:2790-2829` |
| results `<dl>`, set fields only: setting, story, characters, "From the interviews" (Interview N + short forms), core theme, conflict, terms, questions | `web.py:2832-2890`, `web_daten.py:361-387` |
| "Log": closed `<details>`, counts (recordings, summaries, scenes, last activity, questions kept), incidents (2 h), model-call table per day | `web.py:2463-2472`, `:2308-2314`, `web_daten.py:234-300` |
| "Bot assignment": ONE page-level closed `<details>` below all cards, table Bot / Group / chat id / Last activity | `web.py:2509-2527`, `web_daten.py:303-341`, `texte.toml:2003-2004` |

Renders: `1__dashboard` (Act 1/7, terms), `3__dashboard` (Act 3/7, from the
interviews 3 lines, terms, questions 3), `7__dashboard` (Act 7/7, setting,
story, characters, interviews, terms, questions). Every render: "Log"
collapsed inside the card, "Bot assignment" collapsed below the cards.

### 3.2 Ticker (original)

`original:interview_theater/web.py:2550-2765`: JSON-lines file, newest first;
newest entry open (`article.ticker-neu`), older collapsed to time + age
(`details.ticker-alt`, `:2705-2720`); lines grouped by group prefix
(`:2652-2679`); "Tech" traffic light (`:2682-2702`); reload every 60000 ms
(`:2765`); empty "No entries yet." Render `3__dashboard_ticker`.

### 3.3 New (`main` 73ed825c)

| element | where |
|---|---|
| reads only `audience == "operator"` intents | `surfaces/inscribe_production/dashboard.py:76-82` |
| per group: phase name, "piece revision", "n interviews recorded", "n grounding findings" from `status:operator` | `dashboard.py:54-56`, `:106-151` |
| hex colours in Python CSS string | `dashboard.py:60-73` (not scanned: the colour gate scans `*.css` files only, `surfaces/design/tests/test_no_hardcoded_colors.py:66-81`) |
| English literals in Python | `dashboard.py:112-135`, `:180`, `:196` |
| ticker: operator `prompt` intents, flat list, optional translation | `dashboard.py:154-163`, `:193-201`, `:204-217` |
| tests | `tests/test_inscribe_production_dashboard.py`, `surfaces/inscribe_production/tests/test_dashboard_phase_name.py` |

`status:operator` is never emitted in a production session:

- the production `status-line` entry sets no `mode` (`templates/inscribe/template.toml:258-260`),
  so the block runs `meeting` (`blocks/status_line/__init__.py:75`), which
  reacts only to `tick` (`:114`); the surface never ticks;
- with `mode = "group"` the phase would still be `None`: the block reads
  `ev.payload.get("id")` (`:84`), the runtime sends `{from,to,cause}`
  (`shared/session_runtime.py:229`);
- no block emits `block_output` with top-level `piece_rev` / `interviews` / `findings`.

Data the new tree has for the monitor:

| monitor field | source |
|---|---|
| act n/7 | `group.runtime.phases.current()` position in `group.runtime.cfg.template.phases` (as `app.py:202-203`) |
| terms, questions, interview short forms | the group's `room` intents of §2.4 |
| log | `group.runtime.phases.history()` -> `PhaseChange(from_id,to_id,cause,at)` (`shared/phases.py:33-37`, `:60-61`); `group.runtime.tool_calls_since(0)` -> `{tool,block,ok,at}` (`shared/session_runtime.py:304`, `shared/blocks.py:160-166`) |
| bot assignment | per group one agent profile, role `main` (`surfaces/inscribe_production/session_host.py:53`), written to `group.profile_dir` (`:193-197`); model in the instance profile `config.yaml` (`instances/example/profiles/main/config.yaml:5-7`) |
| no equivalent | incidents, cost cap, model-call statistics, unread posts |

## 4. Design gate

| | value |
|---|---|
| states today | 21 group states `group-<phase>-{chat,cothinker,listening}` + `dashboard` + `dashboard-ticker` (`surfaces/inscribe_production/states.toml:26-50`) |
| viewports | `mobile` 390x844, `laptop` 1280x800 (`states.toml:52-58`) |
| launcher | `python3 -m surfaces.inscribe_production.design_gate STATE [OUT.png] [--viewport mobile\|laptop]` (`design_gate.py:9`) |
| dashboard states renderable | no: `parse_state` refuses anything not starting `group-` (`design_gate.py:97-102`) |
| fixture data | none: one group, no blocks (`_NoBlock`, `design_gate.py:65-90`), empty board |
| fake microphone | `--use-fake-device-for-media-stream`, `--use-fake-ui-for-media-stream` (`design_gate.py:37`), `FixtureEngine` (`:42-62`) |
| state/template sync test | `test_states_toml_declares_every_phase_state` (`surfaces/inscribe_production/tests/test_inscribe_production_surface.py:106-126`) |
| Chromium tests | `tests/conftest.py:38-51` (`chromium` fixture skips without playwright), `test_listening_states_chromium.py` |

## 5. Text tables

`surfaces/inscribe_production/page-text.toml`: 174 lines, top-level table `de`
only (`:15-174`); `DEFAULT_LANGUAGE = "de"` (`page.py:48`). Every production
group in the tests and the design gate uses `language="en"`
(`design_gate.py:128`, `tests/conftest.py:88`), so every label on the page is
German. German strings on the paths this port touches: `tab_*`
(`page-text.toml:59-60`), `stepper_hint`, `sheet_stay` (`:61-62`), the interview
keys (`:26-30`, `:101-112`), the listen keys (`:31-34`, `:113-116`), `[de.js_phase]`
(`:67-72`), `[de.js_effects]` `rec_*` (`:159-164`).

## 6. Look

| | value |
|---|---|
| design tokens | `surfaces/design/tokens.yaml` (ADR 0023), generated copies per surface listed in `surfaces/design/tests/test_no_hardcoded_colors.py:47-48` |
| group page tokens | page-local `TOKENS_B` (`page.py:84-94`); taken-over static CSS exempt from the colour gate until issue #256 (`test_no_hardcoded_colors.py:25-29`, `:42`) |
| authored group-page rules | `surfaces/inscribe_production/look-dark.css` (page tokens only, checked by `test_authored_look_file_writes_no_colour_literal`, `test_inscribe_production_surface.py:658`) |

## 7. Open pull requests and issues touching the same area

`gh pr list` (2026-12-07): none touch `surfaces/inscribe_production/`,
`templates/inscribe/` production entries, `blocks/interview_round`,
`blocks/condense` or `blocks/status_line` (#349 is the workshop surface; #209
touches tracked `__pycache__` files of `blocks/condense` and
`blocks/status_line`; #165 moves `blocks/condense/tests` and
`blocks/status_line/tests`). Issues: #256 (page stylesheet onto tokens), #83
(sign-off of reference images), #86 (production end to end), #87 (hand edit of
scene texts), #88 (production pack).
