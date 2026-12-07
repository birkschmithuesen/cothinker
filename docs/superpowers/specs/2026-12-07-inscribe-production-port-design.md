# InScribe production: port the group page and the per-group progress monitor (issue #347)

- **Spec:** GitHub issue #347 is the task description. This document turns it
  into a design.
- **Measurements:** `2026-12-07-inscribe-production-port-measurements.md`
  (numbers and `file:line` in both trees; cited below as **M§n**).
- **Base:** `main` at `73ed825c`, 2026-12-07.
- **Reference:** the original build (the archived interview-theater
  repository at its final long-format tag) and its renders for `pre, 1..7, post`.
  The original is the reference for **structure, flow and content only**. The
  look comes from the design tokens (AGENTS.md rule 11, ADR 0023, ADR 0033).

## 1. What #347 asks, and what is out

In scope (the elements #347 names):

1. **Group page.**
   - Every phase opens with an intro message: phase n of 7, what the phase is
     for, what it takes.
   - In the interview phase a large *Start interview* button records on the
     phone (pause, continue, stop), and the interview is then written up.
   - The tabs Chat, Workbench and Script sit next to CoThinker.
2. **Operator monitor.**
   - One progress card per group that changes with the phase: *Act n/7* with
     a seven-step bar, the interview lines so far, the group's terms, its
     questions, a collapsible log and the bot assignment.
   - Plus the ticker view.
3. Design-gate states per phase for both screens, renders at 390 and 1280 px.
4. A test that asserts, per phase:
   - the monitor shows the act bar, the terms and the questions of each group;
   - the interview phase offers the record button.

Not in #347 (shown by the original, follow-up, not planned here):

| original element | why out | follow-up |
|---|---|---|
| monitor fields setting, story, characters, core theme, main conflict; card title from the group's theme | not named in #347; also no emitter (piece-model has no `make_block`, M§2.4) | new issue: "monitor: piece fields once piece-model emits `piece:*`" |
| monitor attention hint, incidents, cost cap, model-call statistics, "Interview mode" marker | no equivalent in the new architecture (M§3.3) | none (the old database is gone) |
| Workbench checklist counts "x of y" and done/open dots per item | no phase-prerequisite model in the new tree (M§2.4) | new issue: phase prerequisites |
| "What it takes" check marks (✅/⬜) in the intro | same | same issue |
| Workbench footer: journal, research, per-phase summaries; Workbench term details; own/AI question line | not named in #347 | new issue |
| Script tab: PDF EN/IT, EN/IT toggle, "Setup & roles" table, overview table, per-scene concept/written badge | PDFs excluded by the plan card; the rest has no data source (M§2.5) | #87/#88 or a new issue |
| interview guide page, rehearsal view, phone-setup card images, calibration panel changes | not in #347 | none |
| ticker "Tech" traffic light, stale-file warning | the new ticker has no technical feed (M§3.3) | none |
| original offer line and long intro paragraph per phase | #347 names three parts only (n of 7, purpose, needs) | none |

## 2. Findings against the issue and the plan card

1. **Partly refuted: "the group page has only the chat tab without … the
   interview button".**
   - The record button exists. `#interview` is in the page (`page.py:508-514`),
     it is offered in phase 3 (`listen_offer.py:33-37`, `app.py:399-405`), and
     pause/continue run client-side (M§2.3).
   - It does **not work in production**. The endpoint calls a tool that no
     block declares, so it answers 409. The block's `recording` mode is never
     configured. Nothing writes an interview up. Every label is German.
   - So the button is present but the flow is broken. §5 plans the missing
     pieces.
2. **Confirmed: "the monitor is a count dashboard with a single state".** It
   is worse than that. Its only source, `status:operator`, is never emitted in
   a production session:
   - `status-line` runs in `meeting` mode;
   - in `group` mode the block would read the phase from a key the runtime
     does not send (M§3.3).
   - The monitor stops reading that intent (§6). The `status-line` group-mode
     defect is reported as a follow-up issue, not fixed here: once the monitor
     reads the runtime directly, nothing in this port depends on it.
3. **Confirmed:** `TABS = ("chat", "buehne")` (`page.py:75`),
   `COTHINKER_PHASES = {1,2,4,5,6}` (`page.py:373`), 21 group states plus
   `dashboard` and `dashboard-ticker` (`states.toml:26-50`).
4. **Stale docstring:** `page.py:454` ("inert, audio is not served here") and
   `app.py:20-22` ("still hidden and inert"). Since `listen_offer.py` and
   `audio.py` both are wrong. Fixed on the way (§5).
5. **Found:** the design gate cannot render the monitor at all (`parse_state`
   refuses non-`group-` states, M§4). It also has no fixture data, so every
   current render shows an empty board.
6. **Found:** the page script already carries the Workbench and Script tab
   logic (`static/combined-page.js:11-13`, `:50`, `:63-67`, `:330-375`,
   `:897-920`). Only the server side is missing: the `TABS` entries, the two
   panels and the `parts/stand` / `parts/textbuch` fragments. This is wiring,
   not new client code.
7. **Found (D4):** the page has a `[de]` text table only, so an `en` group
   reads German everywhere (M§5). Every key on the paths this port touches is
   German. That is the whole page (tabs, stepper, chat foot, interview
   controls), so the plan adds a complete `[en]` table (§8).
8. **Found, outside this port:** the production pipeline is largely
   unconfigured.
   - Block modes are unset: capture-terms runs `table`, interview-questions
     `own-question`, write-text `prologue`.
   - piece-model does not load.
   - `SessionHost` hands blocks no LLM or agent.
   - These belong to #86 (production end to end). This port wires only what
     the interview flow needs (D7). The monitor and the tabs read the intents
     **in the shapes the blocks emit**, so they fill as soon as #86 wires the
     blocks; the design gate and the tests seed those shapes (§9).

## 3. Approaches considered

**A. The surface reads what exists (chosen).**
- The phase comes from the runtime.
- Terms, questions, interview write-ups, piece and script come from the
  group's `room` intents, in the payload shapes the blocks already emit.
- Log and bot assignment come from data the runtime and the session host
  already keep.
- New block-side work is limited to the interview flow: the template mode, an
  additive `condense` payload and an `llm_for` pass-through.
- Reversible, no new intent kind, no new subsystem.

**B. A new operator intent (`progress:operator`) emitted by a block.** A
single feed for the monitor, but:
- it adds an intent and a block mode;
- it duplicates data already on the board;
- it is a contract decision (D5 would make it an ADR task with a maintainer
  go).

Rejected: A reaches the same screen without it.

**C. Fix `status-line` group mode and extend `status:operator` with terms,
questions and interviews.** Rejected:
- it repairs a feed the monitor no longer needs;
- the payload grows into a second copy of room data;
- the projector page would still depend on a block being configured.

## 4. Group page

### 4.1 Tabs

- `TABS = ("chat", "stand", "textbuch", "buehne")`. These are the internal
  keys the byte-pinned script uses (M§2.1).
- Labels come from `page-text.toml` `[<lang>.page]`:
  - `tab_chat` = Chat
  - `tab_workbench` = Workbench
  - `tab_script` = Script
  - `tab_cothinker` = CoThinker
- Order is Chat, Workbench, Script, CoThinker, as in the original.
- Chat, Workbench and Script show in every phase. CoThinker keeps
  `COTHINKER_PHASES = {1,2,4,5,6}`.
- New panels, both hidden at load like the CoThinker panel:
  - `<section class="panel panel-stand" id="tab-stand" role="tabpanel" hidden>`
  - `<section class="panel panel-textbuch" id="tab-textbuch" role="tabpanel" hidden>`
- `GET /g/{token}/parts/stand` returns the Workbench body, and
  `GET /g/{token}/parts/textbuch` the Script body. Both are added to the
  existing `part` route (`app.py:258-268`). The fragment names are dictated by
  the static script, so they have no English twin (same rule as `roadmap` and
  `buehne`).

### 4.2 Phase intro message

- **Who emits it:** `GroupView.sync()` (`group_view.py`).
  - When the `phase:bar` intent's `current` differs from the phase the view
    last introduced, it appends one bot chat message: the intro of the new
    current phase.
  - The first sync of a fresh group therefore shows phase 1's intro, and every
    later phase entry (forward or back) adds the new phase's intro.
  - Earlier intros stay in the history, as in the original (the phase-4
    render still shows the phase-3 intro).
  - The message is an ordinary chat message (`von = "bot"`, `typ = "text"`).
    The poll (`chat/state`) and the page reload carry it with no change to
    the static script.
- **Content:** three parts, words from content, never from Python.
  - **Head:** `[<lang>.phase_intro] head = "Phase {number} of {total} · {name}"`,
    rendered bold (`**…**`, which `safe_html` already supports).
    - `number` is the 1-based position in the template's production phases.
    - `total` is their count (7).
    - `name` is the template title in the group's language
      (`page._title`, the same helper the stepper uses).
  - **What it is for:** the template's `goal` for the phase (single source:
    `templates/inscribe/template.toml`, `PhaseSpec.goal`).
  - **What it takes:** `[<lang>.phase_intro] needs = "What it takes: {needs}"`
    with `{needs}` from `[<lang>.phase_needs] <phase id> = "…"`.
- **Where the per-phase needs text lives:** keyed by phase id in this
  surface's `page-text.toml`, because:
  - the surface is the production format's own page;
  - `PhaseSpec` has no such field;
  - adding one would change the shared template schema for one surface's
    words.
  A test keeps the `phase_needs` keys equal to the template's production
  phase ids (the same pattern that keeps `states.toml` in step).
  - Needs text per phase (English, written for this port, short, no
    check-state):
    1. the terms collected in the plenary;
    2. the terms of phase 1;
    3. the question list and a phone that can record;
    4. the interview write-ups;
    5. the frame and the interview write-ups;
    6. the scenes of the frame;
    7. the scene cards.

### 4.3 Workbench tab (original `stand`)

`surfaces/inscribe_production/workbench.py` builds the body. The structure
follows `original:interview_theater/web.py:4119-4169`:

1. Heading: the group's name. Hint line `[<lang>.workbench] hint` ("To change
   something, just tell the bot in the chat.").
2. Seven `<details class="wb-phase" data-phase="<n>">`, one per template
   production phase:
   - summary "n · name";
   - a ✓ mark (`<span class="wb-done">`) when n is before the current phase;
   - `open` only on the current phase.
3. Content of each block comes from a fixed section table in `workbench.py`,
   `SECTIONS = {phase id: section name}`. A test keeps its keys equal to the
   template's production phase ids.

| phase | section | renders | source (reader in `progress.py`) |
|---|---|---|---|
| terms | `terms` | the terms, comma-separated | `terms_of(intents)`: `terms:board` `terms[].term`, else `words-confirmed` `confirmed`, else empty |
| questions | `questions` | numbered list | `questions_of(intents)`: `choices:questions` rows, state not `rejected`, in display order |
| interviews | `interviews` | per interview a `<details>`: summary "Interview N · short · short" (at most 3 short forms), body: summary text, then topic + quote per finding | `interviews_of(intents)`: `condense:interview` `interviews[]` (§5.3) |
| frame | `piece` | title, place/time, cast names, scene titles | `piece_of(intents)`: first `piece:*` artefact, its `piece_summary` |
| selection | `selection` | empty state (no emitter, M§2.4) | none |
| cards | `cards` | "Card n · title" per scene | `piece_of(intents)` scenes |
| script | `script` | download links of the exported script | `script_of(intents)`: `export:script:*` artefacts whose file exists |

- A block with nothing to show renders `[<lang>.workbench] empty` ("Nothing
  here yet.").
- No checklist counts and no item dots (§1).
- Styling goes in `look-dark.css`, using the page tokens only (§7).

### 4.4 Script tab (original `textbuch`)

`workbench.py` builds the Script body as well:

- **Heading:** `[<lang>.script] heading = "{title} — rehearsal view"`, where
  title is the group's name.
- **Stamp:** a `data-stempel` attribute on the root, the SHA-256 (first 16 hex
  characters) of the rendered body. The static script swaps the panel only
  when the stamp changes (M§2.1).
- **Empty state:** `[<lang>.script] empty` ("No scene yet — the play will be
  here as soon as there is one."). Shown in phases 1-6 of the fixture, and
  whenever no script artefact exists.
- **With a script:**
  - the text of the newest `export:script:<lang>:md` artefact (the group's
    language first, else the first one), read from the group's `artefacts/`
    directory and rendered with the existing safe `card_markdown` subset;
  - under it, download links for every script artefact (`files/<name>`, the
    existing route);
  - scene titles from `piece_of(intents)` as an overview list, when a piece
    exists.

## 5. Interview recording, end to end

### 5.1 Flow

1. **Phase 3 offers the button.** `chat/state` sends `interview_knopf: true`
   (default `listen_offer.previous_application`). The static script shows
   `#interview` with the label "Start interview" from the new `[en]` table.
2. **Start.** The page posts `POST chat/interview {an: true}`. The handler
   **acts** instead of calling a tool:
   - `runtime.act(UserAction(intent_id="start_interview", kind="tap", person, payload={}))`;
   - `interview-round` in mode `recording` starts `iv-1`, `iv-2`, … and emits
     `status {"interview:recording": true}` (room).
   - `INTERVIEW_TOOL`, the 409 path and the design-gate fixture tool are
     removed (no dual structure, D3).
3. **Audio.** The audio path is unchanged:
   - chunks arrive at `POST chat/audio`;
   - they go through `AudioHub` and STT to `feed_final`, then to the
     `utterance` event;
   - the recording block appends one segment per final utterance.
4. **Pause / Continue.** Client only, as in the original
   (`original:interview_theater/web_chat.py:1806`): the script stops and
   resumes sending audio. Nothing is posted.
5. **Stop.** `POST chat/interview {an: false}` acts `end_interview`. The block
   emits `status {"interview:recording": false}` and
   `block_output {interview_ended: {id, name, segments}}`.
6. **Write-up.** `condense` (mode `interview`, active in the interviews
   phase) handles `block_output` carrying `interview_ended`:
   - it condenses that interview's segments at once (same
     `interview_mod.condense_interview` call, same prompt);
   - it emits the `condense:interview` artefact intent (§5.3).
7. **Visible.**
   - The Workbench phase-3 block lists the interview with its short forms.
   - The monitor card lists "Interview N · short forms" under "From the
     interviews".
8. **Other phones.** `chat/state` answers `interviewmodus: true` while the
   board holds `status` from block `interview-round` with
   `"interview:recording": true` (it is `False` constantly today, `app.py:403`).
   The static script then shows "Interview open · this phone isn't recording"
   on other phones.

### 5.2 Configuration changes

| change | file | kind |
|---|---|---|
| `mode = "recording"` on the production `interview-round` entry | `templates/inscribe/template.toml` (production half only, the workshop half is untouched) | config, same pattern as `condense` `mode = "interview"` |
| `SessionHost(..., llm_for=None)` passed into `RuntimeConfig.llm_for` | `surfaces/inscribe_production/session_host.py` | additive keyword, default keeps today's behaviour |

The deployment that constructs `SessionHost` decides which LLM `condense`
gets. The tests and the design gate pass a fake `LlmPort`. Without
`llm_for`, `condense` traces `condense_no_llm` and writes nothing up (today's
behaviour). The interview is still recorded, and its segments are in the raw
transcript.

### 5.3 `condense:interview` payload (additive)

The board keeps one intent per id (`shared/surface.py:104-106`), so a single
`condense:interview` intent would show only the latest interview. The payload
gains two keys and keeps every existing key:

```
{"mode": "interview", "summary": str, "findings": [{"topic","short","quote"}],   # unchanged: the latest
 "interview": {"id": "iv-2", "name": "Interview 2"},                              # new: which interview the above is
 "interviews": [{"id","name","summary","findings":[...]}, ...]}                   # new: every interview so far, in order
```

- The `block_output {"condensed": …}` the block returns gains the same
  `interview` key.
- The existing tick/`desk:evaluate` path stays.
- A write-up from that path has no `interview` key and is appended as
  `{"id": None, "name": None, …}`.
- Purely additive (D5): no consumer breaks.

## 6. Operator monitor

Replaces `surfaces/inscribe_production/dashboard.py`'s count rows in the same
PR (D3).
- Routes, operator-token rule and translation hook are unchanged:
  `GET /dashboard/{token}` and `GET /dashboard/{token}/ticker`, 404 for a
  wrong or missing token.
- The module keeps its name and `create_app` signature.
- `tests/test_inscribe_production_dashboard.py` and
  `surfaces/inscribe_production/tests/test_dashboard_phase_name.py` are
  rewritten for the new card. No test keeps asserting the old rows.

### 6.1 Data (`progress.py`, pure functions, shared with the Workbench)

`group_progress(group) -> GroupProgress`:

| field | source |
|---|---|
| `group_id` | `group.group_id` |
| `number`, `total`, `phase_name` | position of `group.runtime.phases.current()` in `group.runtime.cfg.template.phases`, title via `page._title` |
| `interviews` | `interviews_of(room intents)` |
| `terms` | `terms_of(room intents)` |
| `questions` | `questions_of(room intents)` |
| `log` | `phase_changes`: `group.runtime.phases.history()`, newest first, at most 20; `tool_calls`: `group.runtime.tool_calls_since(0)`, newest first, at most 20, each `{tool, block, ok, at}` |
| `bot` | `{"role": "main", "model": model.default from group.profile_dir/config.yaml or None, "last_change": at of the newest phase change or None}` |

- The monitor now reads each group's `room` intents (read-only) as well as
  its `operator` intents. This replaces the docstring rule "operator only,
  never room" (`dashboard.py:11-15`).
  - The operator sees everything a group sees.
  - The group page's rule (never `operator`, `page.for_group`) is unchanged.
- It still never calls `runtime.act()`.
- It shows interview short forms and topics, never transcript lines, as the
  original's projector page did. "Interview lines so far" in #347 is read as
  the original's "From the interviews" lines (M§3.1).

### 6.2 Markup

- Page heading `[<lang>.monitor] heading` ("Progress of all groups"), then
  "As of HH:MM" (the server clock, local time), then a link to the ticker.
- `<ul class="monitor-groups">`, one card per group, ordered by `group_id`:

```
<li class="monitor-card" data-group="<id>" data-act="<n>">
  <h2>{group_id}</h2>
  <p class="monitor-act">Act {n}/{total} · {phase_name}</p>          # [monitor] act = "Act {number}/{total} · {name}"
  <ol class="monitor-bar" aria-hidden="true">                         # exactly `total` items
    <li class="done"></li> … <li class="current"></li> … <li class="open"></li>
  </ol>
  <section class="monitor-interviews"><h3>From the interviews</h3><ul><li><b>Interview N</b> short · short</li>…</ul></section>
  <section class="monitor-terms"><h3>Terms</h3><p>t1, t2, …</p></section>
  <section class="monitor-questions"><h3>Questions</h3><ol><li>…</li></ol></section>
  <details class="monitor-log"><summary>Log</summary>
     <p class="monitor-counts">Interviews written up: n · Terms: n · Questions: n</p>
     <ul class="monitor-phase-changes"><li>HH:MM from → to (cause)</li>…</ul>
     <ul class="monitor-tool-calls"><li>HH:MM tool (block) ok|failed</li>…</ul>
  </details>
</li>
```

- A section renders only when it has data, as in the original. A card with
  none of the three shows `[monitor] nothing_yet` ("Nothing decided yet.").
- Below the list, one page-level
  `<details class="monitor-bots"><summary>Bot assignment</summary><table>`
  holds the columns Group / Agent / Model / Last phase change, one row per
  group. This mirrors the original's single page-level table (M§3.1).
  - Agent is the role name `main`.
  - Model is "—" when the profile has none.
- No groups: `[monitor] no_groups` ("No group has started yet.").

### 6.3 Reading the bot assignment (D6)

- The original showed one bot process per group (env `IT_BOT_NAME`) and its
  last activity.
- The new architecture has no bot process per group. Each group gets one
  agent profile (role `main`) written by the session host, and the model
  comes from that profile.
- The smaller reversible variant is chosen: render the assignment from that
  data, with no new subsystem.

### 6.4 Reading the log (D6)

- The original's log showed counts, incidents and model-call statistics.
- The new runtime keeps a phase history and a tool-call log. Those two plus
  the counts of what the card shows are the log.
- Incidents and cost do not exist here and are omitted.

### 6.5 Ticker

`GET /dashboard/{token}/ticker`:
- Heading `[monitor] ticker_heading` ("Director's ticker").
- Entries are the operator `prompt` notes of every group, as today, with
  optional translation. They are ordered newest first, meaning reverse board
  order across groups in `host.groups()` order.
- The newest entry is an open `<article class="ticker-new">`: group name plus
  text.
- Older entries are `<details class="ticker-old">`, with the group name as
  summary and the text inside.
- Empty: `[monitor] ticker_empty` ("No entries yet.").

### 6.6 Reload

- A new authored `surfaces/inscribe_production/monitor.js` (served inline
  like the page scripts) re-fetches the page every 10 s on the monitor and
  every 60 s on the ticker, the original's two intervals.
- It swaps `<body>` and reopens every `<details>` that was open, matched by
  summary text (the original's rule, M§3.1).
- The interval is a `data-reload-ms` attribute on `<body>`.

## 7. Look

- **Monitor.** It moves onto the design tokens:
  - a generated copy `surfaces/inscribe_production/tokens.css`
    (`python3 -m surfaces.design.build --out-dir surfaces/inscribe_production`);
  - `"inscribe_production"` added to `GENERATED_SURFACE_COPIES` in
    `surfaces/design/tests/test_no_hardcoded_colors.py`;
  - an authored `surfaces/inscribe_production/monitor.css` that reads only
    `var(--ct-*)`.
  - Both are inlined into the monitor's `<style>`, and the hex `_CSS` string
    in `dashboard.py` is deleted.
  - Bar segments: `done` uses the accent token, `current` the success/active
    token, `open` an outline in the line token. The coder picks the token
    names from `tokens.yaml`.
  - Dark default per ADR 0033.
- **Group page.** It stays on its page tokens (`TOKENS_B`) until issue #256
  decides the mapping. The new Workbench, Script and intro rules go into
  `look-dark.css`, which reads page tokens only and is already guarded by
  `test_authored_look_file_writes_no_colour_literal`. No new hex literal
  anywhere.

## 8. Words

- `page-text.toml` gains a complete `[en]` table: every `de` key gets an `en`
  value.
  - Short labels follow the original's English text table where it has one
    (M§2.3, M§2.5, M§3.1). Longer texts are written fresh in plain English.
  - The `js_*` key names stay (the static scripts read them).
- New sections in both languages:
  - `[*.page] tab_workbench`, `tab_script`;
  - `[*.phase_intro] head`, `needs`;
  - `[*.phase_needs] <phase id>`;
  - `[*.workbench] hint`, `empty`, `interview_short`;
  - `[*.script] heading`, `empty`, `downloads`;
  - `[*.monitor]` with every monitor word: heading, as_of, ticker_link, act,
    interviews, terms, questions, log, counts, phase_change, tool_ok,
    tool_failed, bots, bot_columns, nothing_yet, no_groups, ticker_heading,
    ticker_empty.
- `de` values for new keys are added too, so the de table stays complete.
- The monitor takes its language from `operator_language` (default `en`).
- Example data in fixtures uses invented neutral names only (§9).

## 9. Design gate and fixture data

### 9.1 States (`states.toml`, naming pattern kept)

| family | states | count |
|---|---|---|
| group page per phase | `group-<phase>-chat`, `group-<phase>-workbench`, `group-<phase>-script`, `group-<phase>-cothinker`, `group-<phase>-listening` | 35 |
| interview recording | `group-interviews-listening` is the recording state (it clicks `#interview`), plus the new `group-interviews-paused` (record, then `#interview-pause`) | +1 |
| monitor per phase | `dashboard-<phase>` (replaces the single `dashboard`) | 7 |
| ticker | `dashboard-ticker` | 1 |

That is 44 states, each rendered at `mobile` (390x844) and `laptop`
(1280x800).
- `cothinker` in phases 3 and 7 keeps today's rule: it renders the tab-less
  phase view.
- `test_states_toml_declares_every_phase_state` is updated to the new set,
  built from the template's phase ids.

### 9.2 Fixture

`surfaces/inscribe_production/fixtures/progress.toml` holds the example
content of two invented groups, `group-a` and `group-b`: terms, questions,
interviews with summary and findings, piece, script markdown.

`surfaces/inscribe_production/fixture.py`:
- `seed(group, phase_id, data)` puts on the group's board the intents of
  every section whose phase is at or before `phase_id`, **in the block
  payload shapes**:
  - `terms:board`;
  - `choices:questions`, built with `blocks.choice_list.views.build_view`;
  - `condense:interview` with `interviews[]`;
  - `piece:summary`, built with `blocks.piece_model.views.piece_summary`
    from a piece dict;
  - `export:script:en:md`, plus the artefact file.
- It removes those of later phases, so states can be rendered in any order.

Used by the design gate and by the tests.

### 9.3 Launcher

`design_gate.Gate` starts two groups (`group-a` with token `design-gate`,
`group-b` with token `design-gate-b`), an `AudioHub` on `FixtureEngine` and
a fake `llm_for` (§10). It also starts the monitor app with an operator token
on a second server thread.
- **`group-<phase>-<tab>`:** move `group-a` to the phase, seed it, open the
  tab (`.tabs button[data-tab="stand"|"textbuch"|"buehne"]`).
- **`dashboard-<phase>`:**
  - `group-a` is moved to `<phase>` and seeded;
  - `group-b` is moved to the next phase (phase 1 when `<phase>` is the
    last) and seeded with its own data;
  - the page opened is `/dashboard/<operator token>`.
- **`dashboard-ticker`:** seed operator notes for both groups, then open
  `/dashboard/<token>/ticker`.
- **New `--all OUT_DIR`:** renders every declared state at `--viewport` into
  `OUT_DIR/<state>__<viewport>.png` with one browser, for the evidence run
  (§10.4). Renders are evidence only, never committed. Reference images stay
  with sign-off issue #83.

## 10. Testing

Standard tools only:
- `pytest` with FastAPI `TestClient`;
- the existing `chromium` fixture (playwright, skips cleanly when absent);
- the stdlib `html.parser` for structure checks.

### 10.1 Acceptance test (#347, verbatim rule)

`surfaces/inscribe_production/tests/test_monitor_acceptance.py`.

`check_monitor(html, expected) -> list[str]` parses the monitor page into
cards and returns one violation string per broken rule:

- **R1** every expected group has exactly one card (and there are no extra
  cards);
- **R2** the card's act text says `Act n/7 · <name>` for that group's phase;
- **R3** the bar has 7 segments, with `done` for i<n, `current` for i=n,
  `open` for i>n;
- **R4** the card's terms are exactly that group's terms;
- **R5** the card's questions are exactly that group's questions, in order.

`check_record_offer(client, phase) -> list[str]` checks two things:
- **R6** `chat/state` offers `interview_knopf` true in `interviews` and false
  in every other phase;
- the page carries `#interview` with the English "Start interview" label.

Tests:
- `test_monitor_shows_each_group_per_phase[phase]`: for each of the 7 phases,
  `group-a` at the phase and `group-b` at a different phase, each seeded with
  different data (fixture). Asserts `check_monitor(...) == []`.
- `test_interview_phase_offers_the_record_button[phase]`: asserts
  `check_record_offer(...) == []` for each phase.
- Single-rule mutants. Each feeds `check_monitor` a monitor HTML broken in
  exactly one way, and asserts the violations name **only** that rule:
  - one card removed → R1;
  - the two groups' term lists swapped → R4 only;
  - questions of one card reordered → R5;
  - `data-act`/bar of one card from the other phase → R3, and act text from
    the other phase → R2;
  - an extra `current` segment → R3.
  - The record offer is checked with a fake `listen_offer` that offers the
    button in phase 2 too, which fires R6 for phase 2 only, and with one that
    never offers it, which fires R6 for phase 3 only.

### 10.2 Unit and integration tests (per feature, failing first)

- **Readers.** For `terms_of`, `questions_of`, `interviews_of`, `piece_of`
  and `script_of`, against payloads built by the blocks' own view functions
  or emit paths. Rejected questions are dropped, and the order is kept.
- **Intro.**
  - Per phase: the intro bubble carries the head with n/7 and the name, the
    template goal, and the `phase_needs` text.
  - Re-entering a phase adds a new intro.
  - A monkeypatched text table changes the output, which proves the words
    come from content.
  - `phase_needs` keys equal the template's phase ids.
- **Tabs.**
  - The page has four tab buttons in order, with English labels.
  - `parts/stand` and `parts/textbuch` answer 200 and render per phase.
  - The Workbench opens exactly the current phase block, and ✓ marks are
    exactly the earlier phases.
  - The Script empty state shows without an artefact. With one it shows the
    script text and the download link, and the stamp changes with the content.
- **Interview flow.**
  - The flow uses `SessionHost` with the real `interview-round`
    (`mode = "recording"`) and the real `condense` with a fake `LlmPort`.
  - Through the FastAPI app it runs: `chat/interview {an:true}`, then
    `feed_final` × n, then `{an:false}`.
  - It asserts the `interviewmodus` true/false transitions in `chat/state`,
    the `condense:interview` `interviews[0]` with the fake summary, and its
    appearance in `parts/stand` and on the monitor card.
  - Pause/continue is client-only. A Chromium test (fake microphone)
    clicks start, pause, continue, stop, and asserts `data-laeuft` /
    `data-pausiert` and that no request is posted on pause.
- **condense.** `interview_ended` triggers an immediate write-up. `interviews`
  accumulates across two interviews, and the existing keys are unchanged.
- **Text tables.** Every `de` key has an `en` value. No `en` value equals the
  German original on the touched sections; the check covers known German
  words such as "Zuhoeren" and "Hoert".
- **Look.** `monitor.css` has no hex literal (the existing gate, once the
  surface is in `GENERATED_SURFACE_COPIES`). The generated `tokens.css`
  matches a fresh build. `look-dark.css` stays literal-free.
- **Design gate.**
  - `parse_state` accepts the new families and refuses unknown ones.
  - `fixture.seed` is idempotent and removes later phases.
  - A Chromium smoke test renders one state of each family.

### 10.3 Commands

- Coder loop: `python3 -m pytest -q surfaces/inscribe_production`, plus the
  touched block tests (`blocks/condense`, `blocks/interview_round`) and
  `surfaces/design/tests`.
- Final: `python3 -m pytest -q` (full suite) and `python3 tools/publish_check.py`.

### 10.4 Render evidence

`python3 -m surfaces.inscribe_production.design_gate --all <OUT_DIR> --viewport mobile`,
then the same with `--viewport laptop`. The output directory lies outside the
repository.

The comparison against the original's renders is a per-phase
structure/content checklist (the plan lists it), not pixels.

## 11. Assumptions (ANNAHME)

1. `materialize_session` copies the instance profile's `model.default` into
   `group.profile_dir/config.yaml` (it writes `config.yaml`,
   `shared/profiles.py:148-164`; the key path is not verified). If it does
   not, the Model column shows "—". No new code path is added for it.
2. (verified) `blocks.piece_model.views.piece_summary(piece: dict, scene=None)`
   (`blocks/piece_model/views.py:28`) takes a piece dict of the `store.py`
   shape, and the fixture builds that dict.
3. The intent id the fixture uses for the piece is `piece:summary`. The
   workbench extension claims any `piece:` prefix. No emitter exists yet, so
   the id is the fixture's choice, and the reader takes any `piece:*`
   artefact.
4. The monitor's "As of" time uses the server's local clock. The original
   did the same.

No open `FRAGE`: every choice above is reversible inside this surface or
additive (`condense` payload keys, a `SessionHost` keyword, a template `mode`
line), and no new intent kind or ADR-level choice is needed.

## 12. Hotspots

- `surfaces/inscribe_production/page.py`, `app.py`, `group_view.py`,
  `dashboard.py`, `design_gate.py`, `states.toml`, `page-text.toml`. No open
  PR touches them.
- `blocks/condense/__init__.py`: PR #209 (tracked `__pycache__`) and PR #165
  (moves `blocks/condense/tests`). Put the new condense test where `main`
  keeps condense tests at merge time.
- `templates/inscribe/template.toml`: the workshop half is append-only. Only
  the production `interview-round` entry changes.
- Issue #256 (page tokens) will later touch `look-dark.css` and `TOKENS_B`.
  The new rules use page tokens only, so the mapping covers them.
