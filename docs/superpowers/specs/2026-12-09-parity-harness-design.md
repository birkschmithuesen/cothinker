# Parity harness (issue #384): design

State 2026-12-09, base `main` at `844a1303`. Measurements:
`2026-12-09-parity-harness-measurements.md` (cited as **M §n**). Trees and
citation forms as there: `original:<path>:<line>` for the original workshop
build at `2da3bf02`, `original:interview_theater/<path>:<line>` for the
interview-theater build, `rig:<module>:<line>` for the reference rig (rig v2)
in the private instance repository.

## 1. What the harness is for

A port is 1:1 only if it behaves like the original. One render per cue covers
none of the special cases (fewer than five people, late join, reconnect,
skip, pass, timeout, mic blocked or suspended, unknown voice, STT reconnect).
The harness drives one scripted scenario identically against the original
build and the port, records per step and per surface what is visible (as
named facts), the events between server and surfaces, and a screenshot, and
lists every difference.

Issue #384 acceptance, and where this design meets it:

| acceptance clause | met by |
|---|---|
| the runner reproduces a known recorded run of the original | §10 (`reproduce` check, exact command and output) |
| for every matrix row there is a scenario | §5.4 (`coverage` check; a row without a reaching step fails a test) |
| the diff report and the test-port list are attached | §9 (public-safe report), §11 (test-port list) |
| the port chains #381, #382, #383, #358, #359 use the harness | §13 (one command per chain) |

## 2. Approaches considered

1. **Per-target runs into vocabulary snapshots, offline diff (chosen).** Each
   target runs the scenario in its own process and writes a snapshot file in
   the matrix vocabulary; `diff` compares two snapshot files. The original
   target needs the private build and content and the port target must run
   in public CI, so the two sides never need to share a process, a Python
   environment or a machine. A full original run took about 14.5 minutes in a
   6 GB memory limit (M §2.3), so running both stacks at once would also
   double the peak memory for no gain. A snapshot of the original can be
   recorded once and reused by all five chains.
2. **Both targets in lockstep in one process.** This gives no extra
   precision: the scenario is deterministic per step, so lockstep adds
   nothing over two runs of the same script. It also couples the public
   runner to the private build at import time, which breaks D2 (the public
   repository must test green without the private one).
3. **Replay recorded original rows into the port (the #382 approach).**
   Rejected as the harness's mechanism. Replay drives the port's pages with
   the original's server output, so it never checks the port's server-side
   behaviour, and the issue asks to drive both builds. #382 can keep replay
   for its visual sheets. The harness gives #382 the behavioural half (§13).

## 3. Architecture

```
            scenario (TOML, matrix vocabulary)
                 |                       |
        +--------v--------+     +--------v---------+
        | port target     |     | original target  |   (private plugin,
        | (public)        |     | wraps rig v2     |    found by path; absent -> skip)
        +--------+--------+     +--------+---------+
           raw DOM probes / frames / PNG per step and surface
        +--------v--------+     +--------v---------+
        | port extractor  |     | orig. extractor  |   raw -> facts + events (§7)
        +--------+--------+     +--------+---------+
                 |  snapshot.jsonl (parity-snapshot/1)  |
                 +-----------------+--------------------+
                                   v
              normalise -> diff -> report (public-safe md+json; private full)
```

The code lives in `tools/parity/`, a namespace package like
`tools/design_gate/`. Its CLI is `python3 -m tools.parity <command>`:

| command | part | what it does | exit |
|---|---|---|---|
| `matrix-check` | A | validates `docs/parity/state-matrix.toml`; prints `matrix ok: <rows> rows, <facts> facts, <events> events, <surfaces> surfaces` | 0 ok, 1 rule failures (one line `FAIL <rule> <where>` each) |
| `matrix-md` | A | regenerates `docs/parity/state-matrix.md` from the TOML; `--check` compares only | 0 / 1 on drift |
| `run` | B | runs scenarios against one target and writes `<out>/<target>/snapshot.jsonl` plus PNGs | 0 all steps ran; 1 a step failed; 2 target unavailable or bad arguments |
| `diff` | B | diffs two snapshot dirs and writes `report.json` and `report.md` | 0 no unaccepted difference; 1 differences |
| `conform` | B | checks one snapshot against the scenarios' `expect` rows, with no second target | 0 / 1 |
| `coverage` | B | lists matrix rows that no scenario step expects | 0 / 1 |
| `accept <chain>` | B | `run` port + `conform` + (with `--original DIR`) `diff`, limited to the chain's surfaces | 0 / 1 |
| `reproduce` | C | compares a raw rig-format behaviour log with the recorded run (§10) | 0 / 1 |
| `test-port-check` | C | validates `docs/parity/test-port.toml` against the module list (§11) | 0 / 1 |

### 3.1 Standard tools first (D1)

| need | tool |
|---|---|
| test runner, skips | pytest (`importorskip`, `pytest.skip`) |
| browser, DOM probes, screenshots, permission control | Playwright (sync API, Chromium), already used on both sides |
| PNG size and pixel diff | Pillow, through the existing `tools/design_gate/reference_diff.diff_images` |
| scenario, matrix, test-port files | TOML via stdlib `tomllib` (the repository's existing format for `states.toml`); no new dependency |
| server under test (port) | the port's own FastAPI app on uvicorn, started like `tools/design_gate/render_inscribe_workshop.py:77-139` |
| wire clients for phones without a browser | `websockets` (already installed; rig v2's `seat_phone.py` uses it) |
| JSON diffing | stdlib; DeepDiff was considered, but the diff has to compare in the matrix vocabulary (D3), not as a generic structure diff, so DeepDiff's output would need re-keying anyway |

Custom pieces and why no maintained tool covers them:

- **Net guard for the port target.** No maintained tool, because
  `pytest-socket` only works inside pytest and the runner is a CLI. A
  `socket.connect` wrapper of about 50 lines, the same technique as
  `rig:netguard.py`. The rig's copy is private, so the port gets its own.
- **Mic shim (`mic_shim.js`).** No maintained tool: Playwright can grant or
  deny the `microphone` permission but cannot suspend a granted track. The
  shim wraps `getUserMedia` and `AudioContext`.
- **Scripted STT engine for the port.** No maintained tool. It has to
  implement the engine surface `shared.stt.open_stt` accepts and must release
  words at the pace of received PCM, as `rig:fake_stt.py` does.
- **Extractors, normaliser, diff, report.** These are the vocabulary mapping
  itself (D3) and cannot be generic.

## 4. The state matrix (Part A, D4)

### 4.1 Files

| file | role |
|---|---|
| `docs/parity/state-matrix.toml` | machine-readable matrix head: schema, origins, surfaces, events; `include = [...]` lists the per-surface files |
| `docs/parity/matrix/<surface>.toml` | one file per surface: its `[facts.*]` and its `rows = [...]` (one inline table per row, one line each); a chain reviews the file of its surfaces; the loader merges them into the shapes shown in §4.2 |
| `docs/parity/state-matrix.md` | human-readable twin, generated by `matrix-md`; a test fails on drift |
| `docs/parity/README.md` | how to read and cite the matrix; verdict vocabulary |
| `tools/parity/matrix.py` | loader and validator: `load(path) -> Matrix`, `validate(doc) -> set[str]` (failed rule ids) |
| `tools/parity/__main__.py` | the `matrix-check` / `matrix-md` subcommands (Part A ships only these two) |
| `tests/test_parity_matrix.py` | schema test plus single-rule mutants (§4.5) |

### 4.2 Format

```toml
# docs/parity/state-matrix.toml
schema = "cothinker-parity-matrix/1"

[origins.workshop]
title = "the original workshop build"
commit = "2da3bf02"
[origins.interview]
title = "the interview-theater build (original of the InScribe Production surfaces)"
commit = "a4485ce7"     # the interview-theater build's final long-format tag

[surfaces.phone]
title = "seat phone"
origin = "workshop"
port = "surfaces/inscribe_workshop (table.html)"
# ... tdesk, odesk, wall, floor, room, results, feedback (origin workshop);
#     group, monitor, ticker (origin interview)

[facts."phone.panel"]
surface = "phone"
type = "enum"            # enum | bool | count | text
values = ["all", "board", "combined", "seat-taken", "interview-mic", "interview-questions",
          "timer", "now", "role-finding", "prologue", "prologue-timer", "mic",
          "setting-check", "vorstellen", "pick"]
says = "panel the phone shows (body data-panel)"
evidence = ["original:workshop/static/table.js:1956-1964", "original:workshop/static/views.js:1"]

[facts."phone.mic_resume"]
surface = "phone"
type = "enum"
values = ["hidden", "tap", "busy", "blocked"]
says = "the 'tap to turn the microphone back on' bar and its text variant"
evidence = ["original:workshop/static/table.js:1076-1083", "original:workshop/static/table.js:133-134"]

[events."ev.seat.refused"]
dir = "s2c"              # s2c | c2s | poll
surface = "phone"
says = "the server refuses a seat claim (seat taken)"
evidence = ["original:workshop/hub.py:1969", "original:workshop/hub.py:1994"]
facts = ["reason"]       # payload facts kept after extraction, vocabulary values only
reason = ["busy", "reclaimed", "released"]
count_stable = true      # false: repeat counts vary between runs, the diff compares presence only (§8.1)

[[rows]]
id = "M-phone-mic-resume-suspended"
surface = "phone"
state = "mic suspended mid-answer: resume bar with tap text"
when = { "phone.mic_resume" = "tap", "phone.step" = "interview" }
trigger = "view mic, mic status recording, no audio flowing (track ended or context suspended)"
evidence = ["original:workshop/static/table.js:1076-1083"]
pinned_by = ["workshop_mic_resume"]
reference_checkpoints = []   # recorded-run checkpoints where the original showed it; empty = not in the recorded run
```

Field rules:

- `rows[].id`: `^M-(phone|tdesk|odesk|wall|floor|room|results|feedback|group|monitor|ticker)-[a-z0-9]+(-[a-z0-9]+)*$`,
  and the surface part equals `surface`. Ids are stable: a row that turns out
  wrong is never renumbered, it gets `retired = "<reason>"`.
- `when`: a non-empty table of `fact = value` (enum/bool), `fact = ">=N"` /
  `"==N"` (count) or `fact = "present"` / `"absent"` (text). The row is
  *reached* in a snapshot when every predicate holds for that surface. The
  same evaluator serves both targets, which is the vocabulary rule of D3.
- `trigger`: the condition in words (no original text), plus `evidence` with
  at least one `original:` citation of the branch.
- `pinned_by`: original test module names without the `test_` prefix (as in
  the input list), or acceptance scenario ids. It may be empty only when
  `unpinned = "<reason>"` is given (for example "branch has no original test").
- `reference_checkpoints`: optional; checkpoint names of the recorded run in
  which the row's `when` held on the original. Chains #381 to #383 already
  talk in these names.
- `facts.*.type = "text"` facts never carry text into a snapshot. They are
  reduced to `present`/`absent` and, where the same input must yield the same
  output on both builds (for example the transcript of a spoken fixture
  line), `sha8` of the whitespace-normalised text (`compare = "hash"`).

No row ever holds original content: ids, identifiers from the original's
code, counts and conditions only.

### 4.3 Surfaces and expected size

| key | surface | origin | port location | expected rows (M §3) |
|---|---|---|---|---|
| `phone` | seat phone | workshop | `surfaces/inscribe_workshop` `table.html` | ~45 |
| `tdesk` | table desk `/table/NN/desk` | workshop | `desk.html` | ~12 |
| `odesk` | overview (operator) desk | workshop | `gp-desk.html` | ~30 |
| `wall` | wall | workshop | `surfaces/external_display` `/wall` | ~20 |
| `floor` | floor | workshop | `/floor` | ~10 |
| `room` | room composite `/room` | workshop | `/room` | 2 |
| `results` | public results pages | workshop | `surfaces/guest_view` | ~9 |
| `feedback` | feedback recorder phone page | workshop | (#381 adds it) | 7 |
| `group` | InScribe Production group page | interview | `surfaces/inscribe_production` `/g/{token}/` | ~16 |
| `monitor` | operator monitor | interview | `dashboard.py` `/dashboard/{token}` | ~6 |
| `ticker` | operator ticker | interview | `/dashboard/{token}/ticker` | ~4 |

Total about 160 rows. The interview rows come from the interview-theater
rig's phase x surface matrix and that build's code (D4). Its cells are
phase-level, so the rows add the state variables found there (tab
visibility, interview mode, workbench editable, ticker newest/age/status).

### 4.4 The event vocabulary

Events are named `ev.<topic>.<what>` with a direction (`s2c` server to
surface, `c2s` surface to server, `poll` a polled endpoint changed). The
first set comes from the original's wire (`original:workshop/hub.py`
message types, M §2.1 rig rows) and the port's `wire.py` (M §5). It is
fixed in Part A:

`ev.seat.hello`, `ev.seat.assigned`, `ev.seat.refused`, `ev.seat.released`,
`ev.view.assign`, `ev.step.changed`, `ev.turn.state`, `ev.turn.picked`,
`ev.speak.queue`, `ev.speak.request`, `ev.speak.done`, `ev.mic.permission`,
`ev.mic.off`, `ev.intro.state`, `ev.questions`, `ev.release`, `ev.goodbye`,
`ev.room.mode`, `ev.cue.index`, `ev.desk.state`, `ev.desk.control`,
`ev.desk.result`, `ev.speech.final`, `ev.feedback.mode`, `ev.poster.state`,
`ev.wall.state`, `ev.floor.seats`, `ev.qr.gate`, plus for the interview
surfaces `ev.chat.message`, `ev.chat.phase`, `ev.chat.stream`,
`ev.interview.mode`, `ev.ticker.entry`.

An original or port frame that maps to no event is extracted as
`ev.unmapped` with its raw type name. That is a diff row, so an unmapped
frame type is never dropped silently.

### 4.5 Validator rules and their single-rule mutants

`validate(doc) -> set[str]` returns the ids of the failed rules. Every rule
has its own test with a minimal matrix that breaks exactly that rule and
asserts `validate(...) == {rule}`. Removing that rule from the validator
makes exactly that test fail.

| rule id | checks |
|---|---|
| `R-schema` | `schema == "cothinker-parity-matrix/1"` |
| `R-surface-known` | every row/fact/event surface is one of the 11 keys and has a `[surfaces.*]` entry |
| `R-id-grammar` | row id matches the pattern and its surface part equals `surface` |
| `R-id-unique` | no two rows share an id |
| `R-when-nonempty` | `when` has at least one predicate |
| `R-fact-declared` | every `when` key is a declared fact of the row's surface |
| `R-value-allowed` | every `when` value is allowed by the fact's type/values |
| `R-evidence` | every row, fact and event has at least one `original:<path>:<line>[-<line>]` |
| `R-pinned` | `pinned_by` non-empty, or `unpinned` reason given |
| `R-when-distinct` | no two live rows of one surface have identical `when` |
| `R-origin` | the surface's origin exists under `[origins]` |

With the private trees present (environment variables
`PARITY_ORIGINAL_WORKSHOP_TREE` and `PARITY_ORIGINAL_INTERVIEW_TREE`), an
extra test checks that every cited path exists and every cited line is
within the file. Without them it skips.

## 5. Scenarios (Part B, D7)

### 5.1 Format

Scenario files live in `tools/parity/scenarios/<id>.toml`. Text that is
spoken comes from `tools/parity/fixtures/speech.toml` (invented English
lines, keyed). Both targets get the same keys.

```toml
# tools/parity/scenarios/late-join-small-table.toml
schema = "cothinker-parity-scenario/1"
id = "late-join-small-table"
title = "two people start at table 01, a third joins late during the intro round"
domain = "workshop"                 # workshop | production
tables = ["01"]                     # tables with phones; others stay empty
browser_seats = { "01" = [1, 2, 3] } # seats driven by real browser pages (DOM facts + PNG); others are wire clients
surfaces = ["phone", "tdesk", "odesk", "wall", "floor"]
covers = ["small table (2)", "late join"]

[[steps]]
id = "open"
do = "cue"
cue = "0b"
expect = { odesk = ["M-odesk-mic-gate-dash"], floor = ["M-floor-seat-qr"] }

[[steps]]
id = "p1-join"
do = "join"
table = "01"
seat = 1
mic = "allowed"                     # allowed | blocked | busy | hang (a later `mic` step can suspend/resume)
expect = { phone = ["M-phone-login-mic-allowed"] }

[[steps]]
id = "p2-join-blocked"
do = "join"
table = "01"
seat = 2
mic = "blocked"
expect = { phone = ["M-phone-login-mic-blocked"], odesk = ["M-odesk-mic-gate-blocked"] }

[[steps]]
id = "intro"
do = "cue"
cue = "1b"
expect = { phone = ["M-phone-panel-vorstellen"] }

[[steps]]
id = "p1-intro"
do = "say"
table = "01"
seat = 1
line = "intro-short-1"              # key in fixtures/speech.toml

[[steps]]
id = "p3-late"
do = "join"
table = "01"
seat = 3
mic = "allowed"
expect = { phone = ["M-phone-panel-vorstellen"], tdesk = ["M-tdesk-phase-bar"] }

[[steps]]
id = "p2-mic-suspended"
do = "mic"
table = "01"
seat = 2
state = "suspended"
expect = { phone = ["M-phone-mic-resume-suspended"] }

[[steps]]
id = "wait-timeout"
do = "wait"
until = "turn-timeout"              # named waits: turn-timeout, dead-seat-skip, mic-amber, settle
expect = { odesk = ["M-odesk-alert-mic-missing-amber"] }
```

### 5.2 Step kinds (the action vocabulary)

| `do` | fields | port target | original target |
|---|---|---|---|
| `cue` | `cue` | a desk wire client sends the desk page's own frame `{"type": "desk_control", "action": "cue_advance"}` until `Room.current_phase()` is the cue, so the server's desk path runs (`desk.py:69-78`) | `rig:drive.py:180` `go_to` (the Go button) |
| `join` | `table, seat, mic` | browser seat: open `/table/NN/?t=`, mic shim mode, claim the seat; wire seat: `hello` + `mic_permission` | browser seat: rig's phone page; wire seat: `SeatPhones.connect` + `allow_mic`/`set_mic` |
| `leave` | `table, seat` | close page / socket | same |
| `reconnect` | `table, seat, after_s` | close, wait, reopen with the same device id | same |
| `mic` | `table, seat, state` (`allowed`, `blocked`, `busy`, `hang`, `suspended`, `resume`) | mic shim (§6.1) | mic shim (the same file) |
| `say` | `table, seat, line, speaker` (`speaker = "unknown"` for an unknown voice) | scripted STT engine (§6.2) | `rig:fake_stt.py` `ReactiveStt.say` |
| `tap` | `table, seat, control` (`pick`, `speak`, `done`, `enroll`, `start`, `queue`) | Playwright click on the port's control | rig conductor taps |
| `desk` | `action` (`skip_roles`, `pass_turn`, `next_step`, `back`, `room_transition`, `force_start`, `release_seat`) | the same desk wire client sends `desk_control` with the action (handled by `Desk.apply`, `desk.py:226`); an action the port has no handler for comes back as `desk_control_result` with an error and is recorded as `unsupported-action` | operator desk button through the page |
| `stt` | `table, event` (`drop`, `restore`) | scripted engine ends or resumes its stream | rig fake STT server closes or accepts |
| `wait` | `seconds` or `until` (named) | test clock or real wait | real wait (rig `PACE` patched values) |
| `checkpoint` | none | snapshot only | snapshot only |
| `macro` | `name` | per-target implementation registry; unknown -> `unsupported-action` diff row | e.g. `q3-round`, `q5-discussion`, `q8-feedback` (rig conductor) |
| `phase` | `phase` (production) | `chat/phase` POST | interview-theater rig `prepare_state` |
| `chat` | `group, line` (production) | `chat/send` | interview-theater rig `converse` |

Every step ends with a settle and a snapshot of every surface in
`surfaces`, with no exceptions. `expect` names matrix rows that must be
reached on that surface at that step. The port target is checked against
`expect` by `conform`, and so is the original target, which shows that the
scenario really reaches the state on the original.

### 5.3 Scenario set

| scenario id | covers (issue / D7 variant) |
|---|---|
| `full-day-five` | 5 people at table 01, all cues `0`..`9`, all browser seats |
| `small-table-1` .. `small-table-4` | 1, 2, 3, 4 people per table (`workshop_small_tables`, `start_seats_spread`) |
| `late-join-small-table` | late join during intro and during interview (`intro-06-late-joiner` idea, `_is_ghost`, `vorstellen.add_late`) |
| `reconnect-mid-answer` | reconnect, seat reload, duplicate hello (`workshop_seat_reload`, `workshop_mic_resume`) |
| `seat-taken` | second device claims a taken seat; desk releases a seat (reasons busy/reclaimed/released) |
| `skip-roles` | desk `skip_roles` mid lap 1 (`hub_seat_after_skip_roles`) |
| `pass-turn` | desk `pass_turn` lap 1, lap 2, discussion; no-op with nobody speaking (`hub_pass_turn`) |
| `turn-timeout` | dead seat auto-pass after the skip delay (`live-02-turn-timeout` idea, `DEAD_SEAT_SKIP_S`) |
| `mic-gate` | mic allowed / blocked / busy / pending, force start, override (`hub_login_gate`, `table_login_mic`, `gp_desk_mic_gate`) |
| `mic-suspended` | suspended mid-answer, resume tap, resume fails -> busy (`workshop_mic_resume`) |
| `mic-off` | mic off after poster (`workshop_mic_off`) |
| `unknown-voice` | a turn by an unenrolled speaker -> `not_recognised` (`speakers-09-unknown-voice` idea) |
| `stt-reconnect` | STT stream drops twice and comes back (`faults-19c-stt-reconnect` idea) |
| `wall-empty-groups` | groups empty / filled / feedback active (`workshop_wall_empty_groups`) |
| `results-release` | results before and after release, withdrawn table, gone (results rows) |
| `feedback-recorder` | idle / recording / uploading / saved / failed / denied / unsupported |
| `production-phases` | group page and monitor through `pre`, `1`..`7`, `post` |
| `production-interview` | interview mode on/off, ticker newest/aging |

The four original acceptance scenarios drive the meeting consumer, not the
workshop (M §4). They are carried over as *ideas* (the workshop paths of the
same special case); the test-port list marks the files themselves (§11).

### 5.4 Coverage rule

`coverage` fails when a live matrix row appears in no scenario step's
`expect`. It also fails when a scenario names an unknown row id. The test
`tests/test_parity_coverage.py` runs it, which is the D7 check. The coverage
test arrives in Part B with the scenarios; Part A has no dependency on it.

## 6. Client fakes

### 6.1 Phones and the mic shim

- **Browser seats** (DOM facts and screenshots): one Playwright page per seat,
  viewport 390x844 dsf 2 like the reference, Chromium with
  `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream` (the
  port's design gate already uses these, `render_inscribe_workshop.py:37`).
  `tools/parity/fakes/mic_shim.js` is added as an init script:
  - `allowed`: passes through to the fake device.
  - `blocked`: `getUserMedia` rejects with `NotAllowedError`, and the
    context's `microphone` permission is not granted.
  - `busy`: `getUserMedia` rejects with `NotReadableError` (the device is
    held elsewhere). The original's phone tells this apart from blocked
    (`original:workshop/static/table.js:1056-1057`), and its login gate does
    the same (`original:workshop/login_gate.py:34-38`).
  - `hang`: `getUserMedia` never settles. This drives the phone's own
    mic-open timeout into its busy text
    (`original:workshop/static/table.js` `MIC_OPEN_TIMEOUT_MS`).
  - `suspended`: after a grant, every live audio track gets `stop()` plus an
    `ended` event, and every tracked `AudioContext` is `suspend()`ed.
  - `resume`: further calls pass through again.

  The mode is switched by `window.__parityMic(mode)`. Both targets load the
  same file, so the browser-level behaviour is identical by construction.
- **Wire seats** (no browser): `tools/parity/fakes/port_seat.py`
  `PortSeat(url, nn, seat, device)` speaks the port's websocket protocol
  (`hello`, `mic_permission`, `speak_request`, `speak_done`) and streams
  silence PCM in real time. The original target uses `rig:seat_phone.py`.
  Wire seats give events and server-side facts only (no DOM, no PNG), so
  their surface facts are marked `source = "wire"` in the snapshot.

### 6.2 Replayed speech

- **Port:** `tools/parity/fakes/scripted_stt.py` `ScriptedSession`
  implements `shared.stt.SttAudioSession` (`state`, `send_pcm`, `flush`,
  `events`, `close`; `shared/stt.py:106-117`) and runs the config's
  `stages` like the real session. `ScriptedStt.open(cfg)` is passed to the
  port's `Room` as `open_stt`, together with a non-`None` `stt_config`
  (`surfaces/inscribe_workshop/room.py:342-343`, `:108-111`). Like `rig:fake_stt.py`, it releases one word per
  `word_s` of PCM actually received. Speech therefore depends on the phone
  really streaming, and a blocked or suspended mic yields no words on both
  builds.
  - `speaker = "unknown"` emits the final with a speaker label that matches
    no enrolled voice.
  - `stt drop` ends `events()` with a connection error. `stt restore`
    accepts the reconnect.
- **Original:** `rig:fake_stt.py` `ReactiveStt.say` with the same fixture
  line text. The public fixture text is invented, so feeding it to the
  original carries no original content.

### 6.3 The "fake table hub" of the issue

Both builds run their **real** hub, because the hub is what is being
compared. The table-side driving the issue calls a fake table hub is done by
the `desk` and `cue` steps through the real desk pages. The original's
`tests/fake_table_hub.py` is used only where an original phone-page test
ran against it; those tests are ported as phone scenarios (§11). A fake hub
on the harness side would replace exactly the behaviour under test.

## 7. Target adapters and the extractor contract (D3)

### 7.1 Target interface

```python
# tools/parity/target.py
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, Mapping, Sequence

@dataclass(frozen=True)
class SurfaceView:
    surface: str            # matrix surface key
    variant: str            # "seat1", "tisch-01", "full", "strip", ...
    source: str             # "dom" | "wire" | "poll"

@dataclass
class RawCapture:
    view: SurfaceView
    dom: Mapping | None     # raw probe result (target-specific keys)
    frames: Sequence[Mapping] # raw frames/polls since the previous capture, {dir, json}
    png: Path | None
    settle_ok: bool

class Target(Protocol):
    name: str                                   # "port" | "original" | "port-production" | "original-interview"
    def available(self) -> str | None: ...      # None, or the reason it cannot run (-> exit 2 / pytest skip)
    def start(self, scenario: "Scenario", out: Path) -> None: ...
    def views(self) -> Sequence[SurfaceView]: ...
    def act(self, step: "Step") -> None: ...    # raises UnsupportedAction(step.do) for an action it cannot perform
    def settle(self) -> bool: ...
    def capture(self, step_id: str) -> Sequence[RawCapture]: ...
    def stop(self) -> None: ...                 # must stop every thread/process it started; raises on a leak
    extractor: "Extractor"
```

Targets are found by name. `port` and `port-production` are built in.
`original` and `original-interview` come from a plugin directory given by
`--plugin PATH` or the environment variable `PARITY_PLUGIN_PATH`. The
directory must contain `parity_plugin.py` with `TARGETS: dict[str, type]`.
If no plugin is found, `available()` returns `"plugin not found"`: `run`
exits 2 with that reason and every public test that would need it skips.

### 7.2 Extractor contract

```python
# tools/parity/extract.py
UNEXPRESSIBLE = "<unexpressible>"

class Extractor(Protocol):
    def facts(self, cap: RawCapture, matrix: Matrix) -> dict[str, object]: ...
    def events(self, cap: RawCapture, matrix: Matrix) -> list[dict]: ...
```

Rules, each enforced by `tools/parity/extract.py:check_extracted` and its
own test:

| rule id | rule |
|---|---|
| `E-declared` | every returned fact name is a declared fact of `cap.view.surface` |
| `E-complete` | every declared fact of the surface is returned; a fact the target cannot read is returned as `UNEXPRESSIBLE`, never omitted |
| `E-typed` | enum values are in `values`, bools are bools, counts are ints >= 0, text facts are `present`/`absent` or `sha8:<8 hex>` |
| `E-event-known` | every event name is declared or is `ev.unmapped` carrying `raw_type` |
| `E-no-text` | no event payload value is a free string outside the vocabulary (D6) |

Extractors are pure functions of `RawCapture`, so they are tested offline
against stored raw captures: the port's from Part B fixtures, the original's
from recorded rig rows in the private repository.

### 7.3 Snapshot rows

```json
{"schema": "parity-snapshot/1", "target": "port", "scenario": "late-join-small-table",
 "step": "p3-late", "step_index": 5, "surface": "phone", "variant": "seat3", "source": "dom",
 "facts": {"phone.panel": "vorstellen", "phone.mic_resume": "hidden", "phone.step": "role_finding"},
 "events": [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}, {"name": "ev.view.assign", "dir": "s2c", "n": 1}],
 "rows": ["M-phone-panel-vorstellen"], "png": "png/late-join-small-table/05-p3-late/phone__seat3.png",
 "png_size": [780, 1688], "settle_ok": true}
```

`rows` is computed by the runner from `facts` using the matrix `when`
predicates; targets never set it.

## 8. Normalisation and diff

### 8.1 Normaliser (`tools/parity/normalise.py`)

Snapshot rows are already in the vocabulary, so normalisation is small:
- drop `png`, `png_size`;
- sort `events` by `(name, dir)` and merge them into counts;
- in `tolerant_events` mode, compare event presence instead of counts for
  events declared `count_stable = false` in the matrix. The interleaving and
  repeat counts of status frames differ between runs (M §2.4, T2).

### 8.2 Diff (`tools/parity/diff.py`)

Two snapshot files are paired by `(scenario, step, surface, variant)`. Diff
rows:

| class | when |
|---|---|
| `step-missing` | a step exists on one side only (an action failed or was unsupported; the reason is kept) |
| `view-missing` | a surface/variant captured on one side only, e.g. port `feedback` before #381 |
| `fact-differs` | both have the fact, values differ |
| `fact-unexpressible` | one side returned `UNEXPRESSIBLE` (D3: "a fact the port cannot express is a diff row") |
| `event-missing` / `event-extra` | event name present on one side only (or count differs where count-stable) |
| `row-differs` | the reached matrix row set differs (derived; it makes the matrix-level difference visible) |
| `settle-failed` | one side did not settle |
| `pixel-info` | informational: `diff_images` ratio when sizes match (never fails the run; the look is the design gate's job) |

Each diff row has a stable key `<scenario>/<step>/<surface>/<variant>/<class>/<fact-or-event>`.

### 8.3 Accepted differences

`docs/parity/accepted.toml` holds `[[accepted]]` entries with these fields:
`key` (glob allowed only on `<variant>`), `reason`, `issue` (the issue or PR
where the maintainer accepted it). `diff` exits 0 only if every non-info
diff row matches an accepted entry. Two rules apply, each with a test:

- `A-stale`: an accepted entry that matches no diff row in a full run makes
  `diff --full` fail, so stale acceptances do not pile up.
- `A-reviewed`: every entry has a non-empty `issue`.

The maintainer reviews `accepted.toml` in the chain's pull request; that
review is the "accepted by the maintainer" of the issue.

## 9. Reports (D6)

`diff` writes two forms:

- `report.json` (`parity-report/1`) and `report.md`: **public-safe**. They
  contain scenario/step/surface/variant ids, diff class, fact and event
  names, vocabulary values, booleans, counts, `sha8` hashes, pixel ratios and
  the acceptance status. `report.md` has one table per scenario and a summary
  line `diff: <n> rows, <a> accepted, <u> unaccepted, <i> info`.
  `tools/parity/report.py:assert_public_safe(report)` raises on any string
  value that is not an id, a declared vocabulary value, a hash or a
  number-like string. The rule has its own test and mutant.
- `--private DIR` additionally writes `private/side-by-side/<scenario>/<step>/<surface>__<variant>.png`
  (original | port) and `private/report-full.json` with raw values. It is
  meant only for the private instance repository's runs and is never
  attached to the public issue.

The test-port list (§11) is attached as `test-port.md`, generated from the
public TOML.

## 10. Recorded-run reproduction (D5)

The original target, replaying rig v2's cue script, must give normalised
rows equal to the recorded run per checkpoint.

- The private scenario `reference-run.toml` (in the private instance
  repository) expresses rig v2's `_run_sequence` (`rig:drive.py:794`) as
  steps: `cue` plus `macro` (`q3-round`, `q5-discussion`, `q8-feedback`,
  `prologue-release`, `poster`) plus `checkpoint` with the 63 checkpoint
  names. The original target also writes rig-format rows
  (`rig:common.py:264` `BehaviourLog`) to `<out>/original/raw/behaviour.jsonl`.
- The check:

```
python3 -m tools.parity reproduce \
    --reference <recorded run>/behaviour.jsonl \
    --run <out>/original/raw/behaviour.jsonl \
    --normaliser <private rig dir>:common.normalise \
    --tolerances T1,T2,T3,T4,T5
```

- Comparison: per checkpoint, the multiset of
  `canon(normaliser(row))`, where `canon` applies the tolerances:
  - T1: loopback `127.0.0.1:<n>` -> `127.0.0.1:PORT` in strings;
  - T2: list items sorted by their canonical JSON;
  - T3, T4, T5: drop the keys `clock`, `phase_t0`, `device` at any depth.
- Expected output (exit 0):

```
reproduce: 63/63 checkpoints, 871/871 rows equal
tolerances: T1 loopback-port, T2 list-order, T3 clock, T4 phase_t0, T5 device
```

- On any mismatch, exit 1 and one line per missing or extra row:
  `<checkpoint> <source> <kind> missing|extra keys=<differing keys>`. No
  values are printed.
- The tolerance list is closed. Adding a tolerance means adding a `T<n>`
  entry with key, reason and the measurement that showed it to
  `tools/parity/reproduce.py:TOLERANCES`. A test asserts the exact set
  `{T1..T5}`, so a new one shows up in review. The prefix `0`..`0b` is
  already measured at 92/92 with exactly T1..T5 (M §2.4).

The public part (`reproduce.py`, the tolerance table and its tests on
synthetic rows) lives in this repository. Running it against the recorded
run happens in the private instance repository.

## 11. Test-port list (D8)

`docs/parity/test-port.toml` contains:

```toml
# docs/parity/test-port.toml
schema = "cothinker-parity-test-port/1"
source_list = "workshop: 259 modules; interview: group page + monitor modules"

[workshop.hub_pass_turn]
verdict = "ported"
to = ["scenario:pass-turn"]

[workshop.hub_config]
verdict = "not-applicable"
reason = "module absent at the original commit"

[workshop.wall_hint_timer]
verdict = "covered"
rows = ["M-wall-hint-interview", "M-wall-hint-prologue"]

[interview.web_ticker]
verdict = "ported"
to = ["scenario:production-interview"]
```

Rules, each with a test: `T-complete` (every module of the input list has an
entry), `T-one-verdict` (exactly one of `ported`/`not-applicable`/`covered`),
`T-target-exists` (a `ported` target names an existing scenario id or test
node id `tests/...::name`), `T-rows-exist` (a `covered` row exists in the
matrix), `T-reason` (a `not-applicable` entry has a non-empty reason).

The input module list is public-safe (M §4: module names only). It is
committed as `docs/parity/original-test-modules.txt` (259 workshop modules,
then the interview group page/monitor modules under a header line).

Reasons used for `not-applicable` include: "module absent at the original
commit" (7 modules, M §4), "tests the meeting consumer, not a workshop
surface", "tests a deployment script / systemd unit", "tests a paid model
prompt, not visible behaviour", and "tests original-only content".

## 12. Public/private split (D2)

| part | repository | path |
|---|---|---|
| state matrix + md twin + README | public | `docs/parity/state-matrix.toml`, `state-matrix.md`, `README.md` |
| matrix loader/validator + tests | public | `tools/parity/matrix.py`, `tests/test_parity_matrix.py` |
| scenario format, loader, scenarios, speech fixture (invented) | public | `tools/parity/scenario.py`, `tools/parity/scenarios/*.toml`, `tools/parity/fixtures/speech.toml` |
| runner, CLI, target interface, plugin loader | public | `tools/parity/__main__.py`, `runner.py`, `target.py`, `plugins.py` |
| port target + extractor + net guard | public | `tools/parity/targets/port.py`, `targets/port_production.py`, `extract_port.py`, `netguard.py` |
| client fakes | public | `tools/parity/fakes/mic_shim.js`, `port_seat.py`, `scripted_stt.py` |
| normaliser, diff, report, accepted list | public | `tools/parity/normalise.py`, `diff.py`, `report.py`, `docs/parity/accepted.toml` |
| reproduce check (generic) | public | `tools/parity/reproduce.py` |
| test-port list + module list | public | `docs/parity/test-port.toml`, `docs/parity/original-test-modules.txt` |
| chain profiles | public | `docs/parity/chains.toml` |
| original workshop target (wraps rig v2), original extractor | private instance repository | `reference-rig/parity/parity_plugin.py`, `original_target.py`, `extract_original.py` |
| reference-run scenario, rig-content speech keys | private instance repository | `reference-rig/parity/scenarios/reference-run.toml` |
| interview-theater target | private instance repository | `reference-rig/parity/interview_target.py` (boots that build through its own rig, found by path; an assumption, see §15) |
| original snapshots, recorded runs, full reports, side-by-side images | private instance repository (not committed: outputs) | `<out>/` |

The public repository runs and tests green without the private one: no
public module imports anything from the plugin path, the plugin is loaded
only by `plugins.load(path)`, and every public test that needs a browser or
the plugin skips with a reason.

## 13. How the five port chains use the harness

`docs/parity/chains.toml` maps each chain to surfaces and scenarios. One
command per chain; `--original DIR` points at the private original snapshot
for the same scenarios (made once with `run --target original` in the
private instance repository).

| chain | command | proves | stays visual |
|---|---|---|---|
| #383 InScribe Workshop | `python3 -m tools.parity accept 383 --out <dir> [--original <snap>]` (surfaces `phone`, `tdesk`, `odesk`; all workshop scenarios) | every `expect`ed phone/desk row is reached at its step on the port, including mic blocked/suspended, late join, reconnect, skip, pass, timeout; with `--original`: no unaccepted fact/event difference | look of each state: #383's own sheets (`render_inscribe_workshop.py --compare`) and the design gate references |
| #382 External display | `python3 -m tools.parity accept 382 --out <dir> [--original <snap>]` (`wall`, `floor`, `room`) | room mode, hints, empty groups, feedback wall, goodbye, seat QR/marker/gate behave as on the original at the same steps | graph layout, term placement, colours: #382's 252 replay sheets |
| #381 Guest view | `python3 -m tools.parity accept 381 --out <dir> [--original <snap>]` (`results`, `feedback`) | before/after release, withdrawn, gone, empty, poster absent; recorder idle..saved/failed/denied; until #381 serves the pages, every row is a `view-missing` diff row | page look: #381's side-by-side sheets |
| #358 group page | `python3 -m tools.parity accept 358 --out <dir> [--original <snap>]` (`group`; production scenarios, target `port-production` vs `original-interview`) | tab visibility per phase, interview mode, workbench editable, chat stream events per phase | the 68-row PR comparison table of #358 |
| #359 monitor/ticker | `python3 -m tools.parity accept 359 --out <dir> [--original <snap>]` (`monitor`, `ticker`) | per-group badge/progress/attention per phase, ticker newest/aging/status | the 16-row PR comparison table of #359 |

Without `--original`, `accept` still runs `conform`: the port must reach
every expected row. Public CI and a chain's own PR can therefore run it
without the private repository. The original snapshot adds the diff. A
chain's PR attaches `report.md` and states
`accept <chain>: conform ok, diff <u> unaccepted`.

## 14. Safety rules, error handling and tests

| rule | enforced in | test (single-rule mutant) |
|---|---|---|
| N1 the port target refuses any non-loopback connect and any loopback port it did not open | `tools/parity/netguard.py` | `test_parity_netguard.py`: one test per clause asserts the exact refused set |
| N2 an out dir is cleared only if it carries the marker `.parity-out` | `runner.prepare_out` | own test |
| N3 public tests never start the original build: `plugins.load` is the only path to the plugin, and the default is none | `plugins.py` | test that `import tools.parity.*` with `PARITY_PLUGIN_PATH` unset imports no module outside the repository |
| N4 `stop()` leaks no thread | `runner` checks `threading.enumerate()` before/after | own test with a fake target that leaks |
| matrix rules `R-*` | `matrix.py` | §4.5 |
| extractor rules `E-*` | `extract.py` | §7.2 |
| acceptance rules `A-*` | `diff.py` | §8.3 |
| report hygiene | `report.py` | §9 |
| test-port rules `T-*` | `test_port.py` | §11 |
| coverage | `coverage.py` | §5.4 |

All validators return a set of failed rule ids, and tests assert that exact
set. Exit codes: 0 ok, 1 differences or rule failures, 2 unavailable target
or bad arguments. Browser tests use the repository's skip idiom
(`surfaces/inscribe_production/tests/conftest.py:38-51`).

## 15. Assumptions and open points

- Assumption: the interview-theater original target lives in the private
  instance repository next to rig v2 and boots that build through its own
  rig, found by path. D2 puts "everything that imports or boots the original
  build" there; that rig is today a local branch of the interview-theater
  build. If the maintainer wants it elsewhere, only the plugin path changes.
- Assumption: Part C reproduces the whole recorded run (63 checkpoints). Only
  the prefix `0`..`0b` is measured. If later cues need a tolerance beyond
  T1..T5, Part C adds it with its measurement, and the maintainer sees it in
  the PR.
- A decision record: the vocabulary-first diff and the private-plugin split
  exclude the replay approach and an in-repo original. They get ADR 0034 in
  its own pull request (§2, AGENTS.md rule 3). Part A does not wait for it.
