# InScribe Workshop — 1:1 port of phone, table desk and overview desk at every checkpoint (issue #383) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every checkpoint of the previous workshop (28 for the desks, 26 per phone seat) becomes a declared
design-gate state. Port back the server-side losses so the new surface draws every element of the reference
renders. Produce one original | new sheet per checkpoint and surface against the reference instance's content.

**Architecture:**
- **States** (spec §4). The existing launcher (`setup_state`) gains a declared state script, run through the
  existing `Room` entry points, plus a speech fixture read from the instance.
- **Port-backs** (spec §5). Each is a small, test-first change in `room.py`, `wire.py`, `desk.py` or `app.py`.
- **Sheets.** The design-gate renderer gains a comparison mode: reference viewports, per-seat variants, the
  overview desk, a stitched capture of the phone's inner scroll container, and pairing with the reference renders.

**Tech Stack:** Python 3.11, FastAPI `TestClient`, pytest, `tomllib`, Pillow, Playwright Chromium (reviewer-only,
lazy import; never needed by the test suite).

**Spec:**
- `docs/superpowers/specs/2026-12-09-inscribe-workshop-port-design.md` (cited as §n).
- Measurements: `docs/superpowers/specs/2026-12-09-inscribe-workshop-port-measurements.md` (cited as M§n; IDs L-, G-,
  K-, R- are defined there).

## Gate list — deliberate or out-of-scope differences (NOT implemented; each needs the maintainer's yes)

| id | difference (M§) | recommendation |
|---|---|---|
| G-1 | now-name no-break rules and clamp size (M§2.1) | keep (later fix of the previous implementation) |
| G-2 | poster slot takes the poster's own ratio (M§2.1) | keep (later fix) |
| G-3 | login board at cue 0b without a `turn` (M§2.1) | keep unless the `0b-login`/`0b` sheets differ after Task 9 |
| G-4 | `feedback_talk_share` carries every seat's seconds to every phone (M§2.1) | decide: privacy shape; restoring per-seat sends is a `room.py` change |
| G-5 | goodbye QR targets not instance-overridable (M§5, K-3) | own issue if the maintainer wants instance QR targets on the phone |
| G-6 | `#timer` skin size (M§2.1) | keep (later fix) |
| G-7 | `#feedback-record-link` tap target (M§2.1) | keep (later fix) |
| G-8 | term growth factor 3.0 (wall scope, #382) (M§2.1) | decided in #382 |
| G-9 | the phone's look comes from the skin `workshop.css`, not from the tokens (AGENTS.md rule 11, ADR 0023) | own issue (look work) |
| G-10 | desk clears the stale step on `step: null` (M§3) | keep (later fix) |
| G-11 | overview desk URL needs `?t=` (M§3) | keep (security shape) |
| G-12 | `pulse` has no emitter (M§4.2) | own issue (block work) |
| G-13 | interview `talk_share` (words per person) has no emitter: overview-desk talk bars, timer/setting panels (M§4.2) | own issue (block work) |
| G-14 | `discussion_eval_clock` has no emitter (M§4.2) | own issue (block work) |
| G-15 | speech-recognition `status` has no emitter (M§4.2) | own issue (block/STT work) |
| G-16 | per-table speak queue at cue 5: `speaker-queue` runs room-wide (M§4.2) | decide: template or block semantics |
| G-17 | `desk_state` fields without a source: `ops` (alerts, red/amber counters), `room_look`, `probe_mode`, `demo_active`, `asker_without_phone`, `mic_live`, `pending`, `textfile_errors`, `mic_gate.override`, `stt_tick` (M§4.4) | own issue (operator health) |
| G-18 | desk actions answered `bad_action`: `reset`, `assign_role`, `solo_test`, `force_start`, `release_seat`, `retry_poster`, `set_probe_mode`, `room_look_set`, `room_look_reset`, `cue_reset_scene` (M§4.4) | own issue (functional, no reference render depends on it) |
| G-19 | the feedback page (`/feedback/`, audio upload) has no counterpart; the phone links to a 404 (M§6.4) | decide: build it here or as its own issue |
| G-20 | terms at cue 8 need `capture-terms` in phase 8 of the template (M§4.2) | decide: template change |
| G-21 | the surface never sends `seat:presence` to the interview block: the mic opens at turn start, the lap-2 'Press Speak' state in 3-terms is missing, and after Done the finished speaker keeps the mic view until the next start | decide: build the presence signal |
| — | one sheet composer shared with #382's `render_external_display.py` | follow-up after both merge |

## Global Constraints

- Branch and PR per AGENTS.md rules 1-2: one PR, `Closes #383` in the body, plain language, no internal ids or tool
  names.
- Every commit: `git commit -s` with a `Reason:` line. No `Co-Authored-By:` trailer naming a real mailbox, no task ids
  (AGENTS.md rule 5, `CONTRIBUTING.md`).
- Everything in English (AGENTS.md rule 8).
- No new colour, font or size literal anywhere, with one exception: Task 12 restores `border-top: 0` exactly as the
  previous implementation had it. That is a reset, not a new look value (AGENTS.md rule 11).
- No dual structure (ADR 0018). The `turn` setup key is replaced by `script` in the same task that adds `script`.
- Surfaces never import `blocks.*` in production code (`tests/test_import_boundaries.py`). Tests may.
- No file under `surfaces/external_display/`, `surfaces/guest_view/` or `tools/design_gate/render_external_display.py`
  changes. The renderer keeps importing `_free_port` and `contact_sheet` from there, read-only.
- No reference PNG is written or changed (`tools/design_gate/reference_guard.py`). `surfaces/inscribe_workshop/reference/`
  stays byte-identical. New god states get no reference.
- Public files carry invented data only. The reference instance's content, its renders and the sheets never enter
  this repository. The private instance repository is referred to only as `$PRIVATE_INSTANCE`; the build card has its
  real path.
- Sheets are written outside the repository (default under the system temp directory).
- `surfaces/inscribe_workshop/PROVENANCE.toml`: every changed file under `surfaces/inscribe_workshop/static/` gets its
  new sha256 and a note in the same commit. The plan changes none today: L-1 is in `stage/static/workshop/workshop.css`,
  which `PROVENANCE.toml` does not list. If a task does touch a static file, it updates the entry.
- `stt/` is not touched, so `cd stt && python -m pytest -q` does not run (AGENTS.md rule 12).
- Test command of the build card: `python3 -m pytest -q`. Each task runs only its own tests; the full suite runs once,
  in Task 18.

## Shared files (hotspots with #382 and #381) — rebase onto the newest `main` before review

| file | touched here | also touched by |
|---|---|---|
| `surfaces/inscribe_workshop/room.py` | Tasks 3, 5, 6, 8, 9, 10 | #382 may (wall data sources in `room_source`/`display` wiring) |
| `surfaces/inscribe_workshop/app.py` | Task 11 | #382 (mounts the display router here) |
| `surfaces/inscribe_workshop/__main__.py` | Task 3 | #382 / #381 use `setup_state` for their own design gates (`ANNAHME:` check their drafts at rebase) |
| `surfaces/inscribe_workshop/states.toml` | Task 4 | #382 may add wall states (`ANNAHME:` its draft adds them in its own file) |
| `surfaces/inscribe_workshop/scenario_play.py` | Task 3 | #382 (scenario playback for the wall) |
| `instances/example-workshop/` (`fixtures/`, `content/`) | Tasks 2, 11 | #382 (`content/external-display/*`, `fixtures/one-day.json`), #381 |
| `stage/static/workshop/workshop.css` | Task 12 | none known |
| `tools/design_gate/render_inscribe_workshop.py` | Tasks 13-15 | none (#382 changes `render_external_display.py`, read-only here) |
| `surfaces/inscribe_workshop/static/wall-config.js`, `wall-separators.js`, `floor-config.js`, `floor-layout.js`, `room-grid.js`, `room-look-apply.js`, `wall-hint-fit.js`, `login-line.js` | not touched; loaded by the phone page (M§2.4) | #382 may change them; re-run Task 17 after a rebase that does |
| `surfaces/inscribe_workshop/PROVENANCE.toml` | only if a static file changes | #382 if it changes a shared static file |

## Coder loop

- Per task: the exact `Run:` command in the task.
- Loop command (after every task):
  `python3 -m pytest -q surfaces/inscribe_workshop tests/test_render_inscribe_workshop.py tests/test_import_boundaries.py surfaces/design/tests`
- Wide loop (after every task from Task 3 on; about 100 s). The loop command misses the root `tests/` files that
  read the workshop surface, and one of them (`tests/test_inscribe_workshop_setup_state.py`) breaks in Task 4:
  `python3 -m pytest -q surfaces/inscribe_workshop surfaces/inscribe_production/tests surfaces/design/tests surfaces/external_display/tests surfaces/guest_view/tests tests/test_render_inscribe_workshop.py tests/test_import_boundaries.py tests/test_inscribe_workshop_setup_state.py tests/test_inscribe_workshop_desk.py tests/test_inscribe_workshop_audio.py tests/test_inscribe_workshop_desk_step_js.py tests/test_inscribe_workshop_example_roles.py tests/test_inscribe_workshop_table_css.py tests/test_inscribe_workshop_format.py tests/test_inscribe_template_registration.py tests/test_inscribe_production_audio.py tests/test_one_day_room.py tests/test_one_day_phone_states.py tests/test_one_day_phone_wire.py tests/test_table_state_js.py tests/test_condense_production_limit.py tests/test_condense_long_wiring.py tests/test_interview_questions_own.py tests/test_external_display.py tests/test_reference_diff.py tests/test_design_reference_guard.py`
- A `-k` filter applies to every file of the command, and of two `-k` flags only the last counts. A `Run:` line
  that needs one file filtered and another file whole therefore names the wanted tests of both in one `-k`.
- `tests/test_write_text_prologue.py` fails collection when run on its own (`No module named 'write_text_cases'`,
  already so on `main`); it is collected correctly by the full suite only. Leave it out of targeted runs.
- Final (Task 18 only): `python3 -m pytest -q`, `python3 tools/publish_check.py`, the hygiene grep of the build card.

## File structure

| file | status | responsibility |
|---|---|---|
| `surfaces/inscribe_workshop/state_script.py` | create | parse and validate a state's setup keys and `script`; run the actions through `Room` |
| `surfaces/inscribe_workshop/speech_fixture.py` | create | load the instance's `fixtures/workshop-speech.json`; play one key into a room |
| `surfaces/inscribe_workshop/__main__.py` | modify | `setup_state` uses the two modules; new keys `scenario_upto`, `others = "held"`, `mic = "pending"`, `frames`; `turn` removed |
| `surfaces/inscribe_workshop/scenario_play.py` | unchanged | `play(room, scen, upto)` already takes the cue |
| `surfaces/inscribe_workshop/states.toml` | rewrite | every checkpoint as a state; `[compare.*]` for the signed god states |
| `surfaces/inscribe_workshop/room.py` | modify | live transcript relay (L-3), interview input (L-8), hello replays (L-6), state the desk reads (L-9) |
| `surfaces/inscribe_workshop/wire.py` | modify | `terms` rule (L-5), `role_prompt` per-seat prefix (L-7) |
| `surfaces/inscribe_workshop/desk.py` | modify | desk hello replays (L-6), `desk_state` fields (L-9) |
| `surfaces/inscribe_workshop/strings.py` | modify | `render_cue_sheet_bytes` (L-2) |
| `surfaces/inscribe_workshop/app.py` | modify | serve `cue-sheet-data.js` from the instance (L-2) |
| `stage/static/workshop/workshop.css` | modify | `border-top: 0` on the speak queue (L-1) |
| `instances/example-workshop/fixtures/workshop-speech.json` | create | invented speech fixture of every key the states use |
| `surfaces/inscribe_workshop/tests/test_state_script.py` | create | parser, runner, setup keys |
| `surfaces/inscribe_workshop/tests/test_speech_fixture.py` | create | loader and playback |
| `surfaces/inscribe_workshop/tests/test_port_backs.py` | create | one test per L-change |
| `surfaces/inscribe_workshop/tests/checkpoint_messages.toml` | create | message types each state must deliver (type names only) |
| `surfaces/inscribe_workshop/tests/test_checkpoint_messages.py` | create | the message-type oracle |
| `surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py` | modify | the states test follows the new state list (Task 4); the bullets test takes its frame by type (Task 6) |
| `tests/test_inscribe_workshop_setup_state.py` | modify | three tests use inline setups instead of the rewritten checkpoint setups (Task 4) |
| `tools/design_gate/render_inscribe_workshop.py` | modify | comparison mode, viewports, per-seat variants, god states, scroll capture, pairing, sheets, `pairs.json` |
| `tests/test_render_inscribe_workshop.py` | modify | render wiring for all of the above |

---

### Task 1: State script — parse, validate, run

**Files:**
- Create: `surfaces/inscribe_workshop/state_script.py`
- Test: `surfaces/inscribe_workshop/tests/test_state_script.py`

**Interfaces:**
- Produces:
  - `SETUP_KEYS: frozenset[str]`
  - `Action(kind: str, value: int | str, op: str | None)` (frozen dataclass)
  - `check_setup(setup: Mapping, phase_ids: Sequence[str]) -> None` (raises `ValueError`)
  - `parse_script(raw: object) -> list[Action]` (raises `ValueError`)
  - `run_script(room, nn: str, actions: Sequence[Action], speech=None) -> None`
- Consumes: `Room.vorstellen_tap`, `Room.speak_tap`, `Room.act_table`, `Room.table(nn).step()`,
  `room.table(nn).runtime.get("interview-round")._turns.flow.round.payload()` (the same access
  `surfaces/inscribe_workshop/__main__.py:110` already uses).

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/inscribe_workshop/tests/test_state_script.py
from __future__ import annotations

import pytest

from surfaces.inscribe_workshop.state_script import (Action, check_setup, parse_script,
                                                     run_script)

PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def test_parse_script_reads_every_action_kind():
    raw = [{"intro": 2, "op": "speak"}, {"turn": "start"}, {"pick": 1},
           {"say": "q3-turn1"}, {"speak": 3, "op": "request"}]
    assert parse_script(raw) == [Action("intro", 2, "speak"), Action("turn", "start", None),
                                 Action("pick", 1, None), Action("say", "q3-turn1", None),
                                 Action("speak", 3, "request")]
    assert parse_script(None) == []


@pytest.mark.parametrize("bad", [
    [{"jump": 1}], [{"intro": 6, "op": "speak"}], [{"intro": 1, "op": "shout"}],
    [{"turn": "maybe"}], [{"pick": 0}], [{"say": ""}], [{"speak": 2}],
    [{"turn": "start", "pick": 1}], "turn", [3],
])
def test_parse_script_refuses_unknown_or_malformed_actions(bad):
    # kills the mutant "unknown actions are skipped": a silently skipped action renders a wrong state
    with pytest.raises(ValueError):
        parse_script(bad)


def test_check_setup_refuses_unknown_keys_and_values():
    check_setup({"phase": "5", "seat": 1, "scenario_upto": "4", "others": "held",
                 "mic": "pending", "frames": "off", "checkpoint": "5", "script": []}, PHASES)
    for bad in ({"phase": "5", "seat": 1, "turn": "start"},          # the removed key
                {"phase": "5", "seat": 1, "others": "everyone"},
                {"phase": "5", "seat": 1, "mic": "maybe"},
                {"phase": "5", "seat": 1, "frames": "on"},
                {"phase": "5", "seat": 1, "scenario_upto": "6"},     # after the phase
                {"phase": "5", "seat": 1, "scenario_upto": "x"}):
        with pytest.raises(ValueError):
            check_setup(bad, PHASES)


class _Runtime:
    def __init__(self, calls):
        self.calls = calls

    def get(self, block_id):
        class _Round:
            @staticmethod
            def payload():
                return {"question_id": "q1", "options": [{"id": "o1"}, {"id": "o2"}]}

        class _Flow:
            round = _Round()

        class _Turns:
            flow = _Flow()

        class _Block:
            _turns = _Turns()
        return _Block()


class _Table:
    def __init__(self, calls, step):
        self.runtime = _Runtime(calls)
        self._step = step

    def step(self):
        return self._step


class _Room:
    def __init__(self, step="feedback"):
        self.calls = []
        self._table = _Table(self.calls, step)

    def clock(self):
        return 1.0

    def table(self, nn):
        return self._table

    def vorstellen_tap(self, nn, seat, kind, cause=None):
        self.calls.append(("intro", nn, seat, kind))

    def speak_tap(self, nn, seat, kind, cause=None):
        self.calls.append(("speak", nn, seat, kind))

    def act_table(self, nn, action, cause=None):
        self.calls.append(("act", nn, action.intent_id, dict(action.payload)))


def test_run_script_calls_the_room_entry_points_in_order():
    room = _Room()
    run_script(room, "01", parse_script([{"intro": 1, "op": "speak"}, {"intro": 1, "op": "done"},
                                         {"turn": "start"}, {"pick": 2},
                                         {"speak": 3, "op": "request"}]))
    assert room.calls == [
        ("intro", "01", 1, "vorstellen_speak"), ("intro", "01", 1, "vorstellen_done"),
        ("act", "01", "turn:control", {"op": "start"}),
        ("act", "01", "questions:round", {"op": "pick", "question_id": "q1", "option_id": "o2"}),
        ("speak", "01", 3, "speak_request"),
    ]


def test_a_speak_tap_outside_the_feedback_step_raises():
    # kills the mutant "pass speak taps through": Room.speak_tap only logs and drops them
    with pytest.raises(ValueError):
        run_script(_Room(step="sort"), "01", parse_script([{"speak": 1, "op": "request"}]))


def test_say_without_a_speech_fixture_raises():
    with pytest.raises(ValueError):
        run_script(_Room(), "01", parse_script([{"say": "q3-turn1"}]), speech=None)


def test_say_plays_the_fixture_key():
    played = []

    class _Speech:
        def play(self, room, key):
            played.append(key)
    run_script(_Room(), "01", parse_script([{"say": "q3-turn1"}]), speech=_Speech())
    assert played == ["q3-turn1"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_state_script.py`
Expected: FAIL. Collection error `ModuleNotFoundError: No module named 'surfaces.inscribe_workshop.state_script'`.

- [ ] **Step 3: Write the module**

```python
# surfaces/inscribe_workshop/state_script.py
# CoThinker — surfaces/inscribe_workshop: the setup actions of a design-gate state
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A state of `states.toml` names its checkpoint, the cue up to which the instance's fixture
scenario plays, who holds the seats, and an ordered `script` of actions. Every action is one
call of an existing `Room` entry point -- no runtime of its own. Unknown keys, actions or values
raise `ValueError`: a skipped action would render a wrong state silently."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

SETUP_KEYS = frozenset({"phase", "seat", "page", "others", "mic", "frames", "script",
                        "scenario_upto", "checkpoint"})
VALUES = {"page": {None, "desk", "god"}, "others": {None, "connected", "desk", "held"},
          "mic": {None, "allow", "pending"}, "frames": {None, "off"}}
SEAT_OPS = {"intro": {"speak": "vorstellen_speak", "done": "vorstellen_done"},
            "speak": {"request": "speak_request", "done": "speak_done"}}
TURN_OPS = ("start", "done")
KINDS = ("intro", "turn", "pick", "say", "speak")
TABLE_SIZE = 5


@dataclass(frozen=True)
class Action:
    kind: str
    value: int | str
    op: str | None = None


def _seat(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= TABLE_SIZE


def check_setup(setup: Mapping, phase_ids: Sequence[str]) -> None:
    unknown = set(setup) - SETUP_KEYS
    if unknown:
        raise ValueError(f"state setup: unknown key(s) {sorted(unknown)}")
    for key, allowed in VALUES.items():
        if setup.get(key) not in allowed:
            raise ValueError(f"state setup: {key} = {setup.get(key)!r} not one of {sorted(map(str, allowed))}")
    ids = list(phase_ids)
    phase = setup.get("phase")
    if phase not in ids:
        raise ValueError(f"state setup: unknown phase {phase!r}")
    upto = setup.get("scenario_upto", phase)
    if upto not in ids or ids.index(upto) > ids.index(phase):
        raise ValueError(f"state setup: scenario_upto {upto!r} is not a cue at or before {phase!r}")
    parse_script(setup.get("script"))


def parse_script(raw: object) -> list[Action]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("script: expected an array of action tables")
    out: list[Action] = []
    for i, entry in enumerate(raw):
        if not isinstance(entry, Mapping):
            raise ValueError(f"script[{i}]: expected a table")
        kinds = [k for k in entry if k != "op"]
        if len(kinds) != 1 or kinds[0] not in KINDS:
            raise ValueError(f"script[{i}]: unknown action {sorted(entry)!r}")
        kind, value, op = kinds[0], entry[kinds[0]], entry.get("op")
        if kind in SEAT_OPS:
            if not _seat(value) or op not in SEAT_OPS[kind]:
                raise ValueError(f"script[{i}]: {kind} needs a seat 1-{TABLE_SIZE} and op in {sorted(SEAT_OPS[kind])}")
        elif op is not None:
            raise ValueError(f"script[{i}]: {kind} takes no op")
        elif kind == "turn" and value not in TURN_OPS:
            raise ValueError(f"script[{i}]: turn must be one of {TURN_OPS}")
        elif kind == "pick" and not (isinstance(value, int) and not isinstance(value, bool) and value >= 1):
            raise ValueError(f"script[{i}]: pick needs an option number from 1")
        elif kind == "say" and not (isinstance(value, str) and value):
            raise ValueError(f"script[{i}]: say needs a fixture key")
        out.append(Action(kind, value, op))
    return out


def run_script(room, nn: str, actions: Sequence[Action], speech=None) -> None:
    from shared.surface import UserAction
    for a in actions:
        if a.kind == "intro":
            room.vorstellen_tap(nn, a.value, SEAT_OPS["intro"][a.op])
        elif a.kind == "speak":
            if room.table(nn).step() != "feedback":
                raise ValueError(f"script: speak tap at step {room.table(nn).step()!r}; "
                                 "the room speak queue takes taps only in the feedback step")
            room.speak_tap(nn, a.value, SEAT_OPS["speak"][a.op])
        elif a.kind == "turn":
            room.act_table(nn, UserAction("turn:control", "tap", "operator", {"op": a.value},
                                          room.clock()))
        elif a.kind == "pick":
            shown = room.table(nn).runtime.get("interview-round")._turns.flow.round.payload()
            options = shown["options"]
            if a.value > len(options):
                raise ValueError(f"script: pick {a.value} but the round shows {len(options)} options")
            room.act_table(nn, UserAction("questions:round", "tap", "operator",
                                          {"op": "pick", "question_id": shown["question_id"],
                                           "option_id": options[a.value - 1]["id"]}, room.clock()))
        elif a.kind == "say":
            if speech is None:
                raise ValueError(f"script: say {a.value!r} needs the instance's speech fixture "
                                 "(fixtures/workshop-speech.json)")
            speech.play(room, a.value)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_state_script.py`
Expected: `16 passed`

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/state_script.py surfaces/inscribe_workshop/tests/test_state_script.py
git commit -s -m "feat(inscribe-workshop): declared state script for design-gate states (#383)" -m "Reason: the sub-states of the previous workshop (intro per speaker, interview steps, queue) need a declared way to be reached."
```

---

### Task 2: Speech fixture — loader, playback, invented example

**Files:**
- Create: `surfaces/inscribe_workshop/speech_fixture.py`
- Create: `instances/example-workshop/fixtures/workshop-speech.json`
- Test: `surfaces/inscribe_workshop/tests/test_speech_fixture.py`

**Interfaces:**
- Produces:
  - `SPEECH: Path` (`fixtures/workshop-speech.json`)
  - `SpeechFixture(entries: dict[str, list[dict]])` with `.play(room, key: str) -> None`
  - `parse(data: object) -> SpeechFixture` (raises `ValueError`)
  - `load(instance) -> SpeechFixture | None`
- Keys the states of Task 4 use, and which the example **and** the private fixture must carry:
  - `q3-turn1` … `q3-turn5`: one interview answer each, as a `final` plus the `capture-bullets` `block_output`
    and a `words-confirmed` intent;
  - `q3-turn3-partial`: the first words of turn 3's answer, a `final` only;
  - `q5-discussion`: two discussion lines, as `final`s;
  - `prologue-writing`: a `write-text:scene_state` intent with `state = "waiting"`.
- Consumes: `Room.feed_final(nn, final)`, `Room.inject(intent, nn)`, `Table.handle_block_output(payload)`.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/inscribe_workshop/tests/test_speech_fixture.py
from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared import instance as instance_mod
from surfaces.inscribe_workshop import speech_fixture
from surfaces.inscribe_workshop.speech_fixture import parse

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
KEYS = {"q3-turn1", "q3-turn2", "q3-turn3", "q3-turn4", "q3-turn5", "q3-turn3-partial",
        "q5-discussion", "prologue-writing"}


class _Table:
    def __init__(self, log):
        self.log = log

    def handle_block_output(self, payload):
        self.log.append(("block_output", payload["from"]))


class _Room:
    def __init__(self):
        self.log = []

    def feed_final(self, nn, final):
        self.log.append(("final", nn, final["speaker"], final["text"]))

    def inject(self, intent, nn=None):
        self.log.append(("intent", nn, intent.id, intent.block))

    def table(self, nn):
        return _Table(self.log)


def test_play_sends_each_entry_through_its_entry_point_in_order():
    fx = parse({"k": [{"table": "01", "final": {"speaker": "P2", "text": "a lantern"}},
                      {"table": "01", "intent": {"id": "words-confirmed", "block": "capture-terms",
                                                 "payload": {"confirmed": []}}},
                      {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet"}}]})
    room = _Room()
    fx.play(room, "k")
    assert room.log == [("final", "01", "P2", "a lantern"),
                        ("intent", "01", "words-confirmed", "capture-terms"),
                        ("block_output", "capture-bullets")]


@pytest.mark.parametrize("bad", [
    [], {"k": {}}, {"k": [{"final": {"speaker": "P1", "text": "x"}}]},          # no table
    {"k": [{"table": "01"}]},                                                   # no entry point
    {"k": [{"table": "01", "final": {"text": "x"}}]},                           # final without speaker
    {"k": [{"table": "01", "intent": {"payload": {}}}]},                        # intent without id
    {"k": [{"table": "01", "final": {"speaker": "P1", "text": "x"}, "intent": {"id": "a", "payload": {}}}]},
])
def test_parse_refuses_malformed_fixtures(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_an_unknown_key_raises_at_play():
    with pytest.raises(ValueError):
        parse({"k": []}).play(_Room(), "missing")


def test_the_example_instance_ships_every_key_the_states_use():
    fx = speech_fixture.load(instance_mod.load(EXAMPLE))
    assert fx is not None and KEYS <= set(fx.entries)


def test_an_instance_without_the_file_has_none(tmp_path):
    class _Inst:
        root = tmp_path
    assert speech_fixture.load(_Inst()) is None
    assert speech_fixture.load(None) is None


def test_example_fixture_is_valid_json_with_invented_tables_only():
    data = json.loads((EXAMPLE / "fixtures" / "workshop-speech.json").read_text(encoding="utf-8"))
    tables = {e["table"] for entries in data.values() for e in entries}
    assert tables <= {"01", "02", "03"}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_speech_fixture.py`
Expected: FAIL. Collection error `ImportError: cannot import name 'speech_fixture' from 'surfaces.inscribe_workshop'`
(the test imports the module from its package).

- [ ] **Step 3: Write the module**

```python
# surfaces/inscribe_workshop/speech_fixture.py
# CoThinker — surfaces/inscribe_workshop: an instance's scripted speech for design-gate states
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`fixtures/workshop-speech.json` of an instance: per key, an ordered list of entries, each
going through one of the room's own entry points -- `final` through `Room.feed_final` (the
speech path), `intent` through `Room.inject` (what a block's emit does), `block_output` through
`Table.handle_block_output`. Model-made outputs (notes, confirmed terms) are carried as intents or
block outputs, because no model runs in the design gate. Separate from the display surface's
per-cue scenario (`surfaces/external_display/scenario.py`): this is ordered speech, keyed by state."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from shared.surface import ViewIntent

SPEECH = Path("fixtures") / "workshop-speech.json"
ENTRY_POINTS = ("final", "intent", "block_output")


@dataclass(frozen=True)
class SpeechFixture:
    entries: dict

    def play(self, room, key: str) -> None:
        if key not in self.entries:
            raise ValueError(f"speech fixture: no key {key!r}")
        for e in self.entries[key]:
            nn = e["table"]
            if "final" in e:
                room.feed_final(nn, e["final"])
            elif "intent" in e:
                i = e["intent"]
                room.inject(ViewIntent(id=i["id"], block=i.get("block", "fixture"),
                                       kind=i.get("kind", "status"),
                                       audience=i.get("audience", "room"),
                                       payload=i["payload"]), nn)
            else:
                room.table(nn).handle_block_output(e["block_output"])


def parse(data: object) -> SpeechFixture:
    if not isinstance(data, dict):
        raise ValueError("speech fixture: expected an object of key -> entry list")
    for key, entries in data.items():
        if not isinstance(entries, list):
            raise ValueError(f"speech fixture {key!r}: expected a list")
        for i, e in enumerate(entries):
            where = f"speech fixture {key!r}[{i}]"
            if not isinstance(e, dict) or not isinstance(e.get("table"), str):
                raise ValueError(f"{where}: needs a table")
            points = [p for p in ENTRY_POINTS if p in e]
            if len(points) != 1:
                raise ValueError(f"{where}: needs exactly one of {ENTRY_POINTS}")
            body = e[points[0]]
            if not isinstance(body, dict):
                raise ValueError(f"{where}: {points[0]} must be an object")
            if points[0] == "final" and not (isinstance(body.get("speaker"), str)
                                             and isinstance(body.get("text"), str)):
                raise ValueError(f"{where}: a final needs speaker and text")
            if points[0] == "intent" and not (isinstance(body.get("id"), str) and "payload" in body):
                raise ValueError(f"{where}: an intent needs id and payload")
            if points[0] == "block_output" and not isinstance(body.get("from"), str):
                raise ValueError(f"{where}: a block_output needs from")
    return SpeechFixture(entries=dict(data))


def load(instance) -> SpeechFixture | None:
    """None without an instance or without the file; a broken file raises."""
    if instance is None:
        return None
    path = Path(instance.root) / SPEECH
    if not path.is_file():
        return None
    return parse(json.loads(path.read_text(encoding="utf-8")))
```

- [ ] **Step 4: Write the invented example fixture**

`instances/example-workshop/fixtures/workshop-speech.json`. All words are invented and use the example's role
objects. The `capture-bullets` output has the shape `wire._bullet_rule` reads (`surfaces/inscribe_workshop/wire.py:261-276`).
The `words-confirmed` payload has the shape `blocks/capture_terms/table.py:134-140` produces.

```json
{
  "q3-turn1": [
    {"table": "01", "final": {"speaker": "P2", "text": "The map changes after every storm, so I redraw the bridge each time.", "turn_id": "t1"}},
    {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "answer_id": "a1", "person": "P2", "bullets": ["Redraws the map after storms"], "terms": ["map", "bridge"], "final": true}},
    {"table": "01", "intent": {"id": "words-confirmed", "block": "capture-terms", "kind": "artefact", "payload": {"confirmed": [{"word": "bridge", "mentions": 2, "persons": ["P1", "P2"], "confirmed": true}]}}}
  ],
  "q3-turn2": [
    {"table": "01", "final": {"speaker": "P3", "text": "My grandmother's cup is the first thing I hold in the morning.", "turn_id": "t2"}},
    {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "answer_id": "a2", "person": "P3", "bullets": ["Starts the day with her grandmother's cup"], "terms": ["cup"], "final": true}}
  ],
  "q3-turn3-partial": [
    {"table": "01", "final": {"speaker": "P4", "text": "I tie a red thread", "turn_id": "t3a"}}
  ],
  "q3-turn3": [
    {"table": "01", "final": {"speaker": "P4", "text": "I tie a red thread to every door I have measured.", "turn_id": "t3"}},
    {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "answer_id": "a3", "person": "P4", "bullets": ["Marks measured doors with a thread"], "terms": ["thread", "door"], "final": true}}
  ],
  "q3-turn4": [
    {"table": "01", "final": {"speaker": "P5", "text": "When the fog comes in I ring the bell and wait for the boats.", "turn_id": "t4"}},
    {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "answer_id": "a4", "person": "P5", "bullets": ["Rings the bell in fog"], "terms": ["bell", "fog"], "final": true}}
  ],
  "q3-turn5": [
    {"table": "01", "final": {"speaker": "P1", "text": "The looms sound different since the new machine arrived.", "turn_id": "t5"}},
    {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "answer_id": "a5", "person": "P1", "bullets": ["Hears the looms change"], "terms": ["loom", "machine"], "final": true}},
    {"table": "01", "intent": {"id": "words-confirmed", "block": "capture-terms", "kind": "artefact", "payload": {"confirmed": [{"word": "bridge", "mentions": 3, "persons": ["P1", "P2"], "confirmed": true}, {"word": "bell", "mentions": 2, "persons": ["P3", "P5"], "confirmed": true}]}}}
  ],
  "q5-discussion": [
    {"table": "01", "final": {"speaker": "P2", "text": "They rebuild the bridge by the river.", "turn_id": "d1"}},
    {"table": "01", "final": {"speaker": "P5", "text": "So the garden can be reached again.", "turn_id": "d2"}}
  ],
  "prologue-writing": [
    {"table": "01", "intent": {"id": "write-text:scene_state", "block": "write-text", "kind": "status", "payload": {"state": "waiting", "version": 0}}}
  ]
}
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_speech_fixture.py`
Expected: `12 passed`

- [ ] **Step 6: Commit**

```bash
git add surfaces/inscribe_workshop/speech_fixture.py surfaces/inscribe_workshop/tests/test_speech_fixture.py instances/example-workshop/fixtures/workshop-speech.json
git commit -s -m "feat(inscribe-workshop): instance speech fixture for scripted states (#383)" -m "Reason: the interview and discussion sub-states need scripted speech; the example ships invented lines."
```

---

### Task 3: `setup_state` runs the new keys; `turn` is replaced

**Files:**
- Modify: `surfaces/inscribe_workshop/__main__.py:59-114` (`_seat_others`, `setup_state`), `:161-168` (`main`: exit 2 on a
  bad setup)
- Modify: `surfaces/inscribe_workshop/states.toml:43-46,108-113` (`phone-3` and `desk-3`: `turn = "answer"` becomes a
  script; Task 4 rewrites the file anyway)
- Test: `surfaces/inscribe_workshop/tests/test_state_script.py` (append)

**Interfaces:**
- Consumes: Task 1 (`check_setup`, `parse_script`, `run_script`); Task 2 (`speech_fixture.load`);
  `scenario_play.play(room, scen, upto)`.
- Produces: `setup_state(room, template, setup, tables, base, attach=None) -> str` (same signature).
  - Behaviour after this task:
    - `others = "held"` seats every seat of every table in `tables`, except the driver seat of a phone page.
    - `mic = "pending"` keeps the in-process seats' microphone ungranted.
    - `frames = "off"` appends `&on=` to the table-desk URL.
    - `scenario_upto` limits the fixture scenario.
    - `script` runs after the scenario.
  - Raises `ValueError` on a bad setup. `main()` turns that into exit 2.

- [ ] **Step 1: Write the failing tests (append)**

```python
# appended to surfaces/inscribe_workshop/tests/test_state_script.py
import json as _json
from pathlib import Path as _Path

from shared import instance as _instance_mod
from shared.templates import load_template as _load_template
from surfaces.inscribe_workshop import __main__ as _launcher
from surfaces.inscribe_workshop.room import Connection as _Conn, Room as _RoomReal

_REPO = _Path(__file__).resolve().parents[3]
_EXAMPLE = _REPO / "instances" / "example-workshop"


def _real_room(tmp_path, tables=("01", "02")):
    tpl = _load_template(_REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = _RoomReal(template=tpl, run_dir=tmp_path, tables=list(tables),
                     instance=_instance_mod.load(_EXAMPLE), token="t",
                     base_url="http://x", log=lambda line: None)
    room.start()
    return room, tpl


def test_held_seats_every_table_but_the_driver_seat_of_a_phone(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        _launcher.setup_state(room, tpl, {"phase": "1", "seat": 1, "others": "held"},
                              ["01", "02"], "http://x")
        assert sorted(room.table("01").seats_payload()["connected"]) == [2, 3, 4, 5]
        assert sorted(room.table("02").seats_payload()["connected"]) == [1, 2, 3, 4, 5]
    finally:
        room.stop()


def test_held_desk_holds_the_driver_seat_too(tmp_path):
    # the reference desk frames show "seat already taken": every seat is held by another phone
    room, tpl = _real_room(tmp_path)
    try:
        url = _launcher.setup_state(room, tpl, {"phase": "1", "seat": 1, "page": "desk",
                                                "others": "held"}, ["01", "02"], "http://x")
        assert sorted(room.table("01").seats_payload()["connected"]) == [1, 2, 3, 4, 5]
        assert "/table/01/desk?t=" in url and "&on=" not in url
    finally:
        room.stop()


def test_frames_off_opens_the_desk_without_seat_frames(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        url = _launcher.setup_state(room, tpl, {"phase": "0", "seat": 1, "page": "desk",
                                                "frames": "off"}, ["01"], "http://x")
        assert url.endswith("&on=")
    finally:
        room.stop()


def test_mic_pending_leaves_the_in_process_seats_ungranted(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        _launcher.setup_state(room, tpl, {"phase": "0b", "seat": 1, "others": "held",
                                          "mic": "pending"}, ["01"], "http://x")
        payload = room.table("01").seats_payload()
        assert sorted(payload["connected"]) == [2, 3, 4, 5]      # the seats are held ...
        assert payload["mic"][1:] == [None, None, None, None]    # ... and none granted the mic
    finally:
        room.stop()


def _discussion_evals(tmp_path, setup):
    room, tpl = _real_room(tmp_path)
    sent = []
    try:
        def attach(url):
            conn = _Conn(lambda data: sent.append(_json.loads(data)) or True)
            room.table("01").connect(conn)
            room.table("01").on_text(conn, _json.dumps({"type": "hello", "seat": 1, "device": "d"}))
        _launcher.setup_state(room, tpl, setup, ["01"], "http://x", attach=attach)
        return [m for m in sent if m["type"] == "discussion_eval"]
    finally:
        room.stop()


def test_scenario_upto_withholds_the_cues_after_it(tmp_path):
    # kills the mutant "scenario always plays up to the phase": state 5 must not show the W-answers yet
    base = {"phase": "5", "seat": 1, "others": "connected"}
    assert _discussion_evals(tmp_path / "a", base)                       # the fixture's cue 5 shows them
    assert not _discussion_evals(tmp_path / "b", {**base, "scenario_upto": "4"})


def test_the_old_turn_key_is_refused(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        with pytest.raises(ValueError):
            _launcher.setup_state(room, tpl, {"phase": "3", "seat": 1, "turn": "start"}, ["01"],
                                  "http://x")
    finally:
        room.stop()
```

`seats_payload()["mic"]` is a per-seat list in seat order, `None` for a seat whose microphone is not yet granted
(`surfaces/inscribe_workshop/seats.py:290-306`; checked in the replay). The mic-pending and `scenario_upto` tests
each first prove the state is really reached (seats held; W-answers shown without the limit), so neither passes
before the implementation by asserting an absence alone.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_state_script.py`
Expected: `6 failed, 16 passed`. The 6 new tests FAIL (`others = "held"` is ignored, `&on=` is missing, the scenario
plays to 5, the `turn` key is accepted). The 16 tests of Task 1 PASS.

- [ ] **Step 3: Implement**

In `surfaces/inscribe_workshop/__main__.py`, replace `_seat_others` and `setup_state` with:

```python
def _seat_others(room, nn: str, own_seat: int, phones: bool = True, mic: bool = True) -> None:
    """Log every seat but `own_seat` (0: none spared) of table `nn` in with in-process phones
    that only listen; their microphone is granted unless `mic` is false (the reference login
    checkpoint). None when `phones` is false -- the desk page's own seat frames are the seats."""
    from surfaces.inscribe_workshop.room import TABLE_SIZE, Connection
    table = room.table(nn)
    for seat in range(1, TABLE_SIZE + 1):
        if phones and seat != own_seat:
            conn = Connection(lambda line: True)
            table.connect(conn)
            table.on_text(conn, json.dumps({"type": "hello", "seat": seat,
                                            "device": f"design-gate-{nn}-seat-{seat}"}))
            if mic:
                table.on_text(conn, json.dumps({"type": "mic_permission", "allowed": True}))


def setup_state(room, template, setup: dict, tables, base: str, attach=None) -> str:
    """Advance a fresh room to `setup`'s cue and return the URL of the state's page.

    Order: seats (`others`), the driver page (`attach`, while the room is still at its first
    cue -- role cards and the interview turn go only to phones connected when they are sent),
    the phase moves, the instance's fixture scenario up to `scenario_upto` (default: the phase),
    then the state's `script` (`state_script`). A bad setup raises `ValueError`."""
    from surfaces.external_display import scenario as scenario_mod
    from surfaces.inscribe_workshop import scenario_play, speech_fixture
    from surfaces.inscribe_workshop.state_script import check_setup, parse_script, run_script
    ids = [p.id for p in template.phases]
    check_setup(setup, ids)
    actions = parse_script(setup.get("script"))
    nn = tables[0]
    page = setup.get("page")
    if page == "desk":
        url = f"{base}/table/{nn}/desk?t={room.token_for(nn)}"
        if setup.get("frames") == "off":
            url += "&on="
    elif page == "god":
        fragment = "&".join(f"{n}={room.token_for(n)}" for n in tables)
        url = f"{base}/desk?t={room.token_for(nn)}#{fragment}"
    else:
        url = seat_url(base, nn, room.token_for(nn), setup["seat"])
    others = setup.get("others")
    mic = setup.get("mic") != "pending"
    if others in ("connected", "desk"):
        _seat_others(room, nn, setup["seat"], phones=others == "connected", mic=mic)
    elif others == "held":
        for t in tables:
            spared = setup["seat"] if (t == nn and page is None) else 0
            _seat_others(room, t, spared, mic=mic)
    if others is not None and attach is not None:
        attach(url)
    for step in ids[1:ids.index(setup["phase"]) + 1]:
        room.advance(step, "setup")
    scen = scenario_mod.load(room.instance)
    if scen is not None:
        scenario_play.play(room, scen, setup.get("scenario_upto", setup["phase"]))
    run_script(room, nn, actions, speech_fixture.load(room.instance) if actions else None)
    return url
```

In `main()`, wrap the call so that a bad setup exits 2:

```python
        base = a.base_url or f"http://{a.host}:{a.port}"
        try:
            url = setup_state(room, template, setup, tables, base)
        except ValueError as e:
            room.stop()
            return _fail(f"--state {a.state}: {e}")
        print(f"state={a.state} {url}", flush=True)
```

In `surfaces/inscribe_workshop/states.toml`:
- replace `turn = "answer"` in `[setup."phone-3"]` and `[setup."desk-3"]` with
  `script = [{turn = "start"}, {pick = 1}]`;
- delete the `turn = "start"` sentence from the header comment and describe `script` instead.

Task 4 rewrites the rest.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_state_script.py tests/test_render_inscribe_workshop.py`
Expected: `29 passed` (22 in `test_state_script.py`, 7 render tests unchanged and green). Then the wide loop (Coder
loop): all pass; `tests/test_inscribe_workshop_setup_state.py` stays green here because `phone-3`/`desk-3` still
reach the answering turn through their new script.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/__main__.py surfaces/inscribe_workshop/states.toml surfaces/inscribe_workshop/tests/test_state_script.py
git commit -s -m "feat(inscribe-workshop): setup_state runs held seats, pending mic, scenario cut-off and the state script (#383)" -m "Reason: the reference checkpoints were captured with every seat held by a phone and with sub-states the launcher could not reach; the old turn key is replaced, not kept beside the script."
```

---

### Task 4: Every checkpoint as a declared state

**Files:**
- Rewrite: `surfaces/inscribe_workshop/states.toml`
- Modify: `surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py:778-799`
  (`test_states_toml_declares_every_cue_phone_state`)
- Modify: `tests/test_render_inscribe_workshop.py:93-110` (the login state is now `phone-0b-login`)
- Modify: `tests/test_inscribe_workshop_setup_state.py:44-52,105-118,139-157` (three tests read setups this task
  changes; see Step 3b)

**Interfaces:**
- Produces:
  - state names `<page>-<checkpoint>` for every reference checkpoint;
  - `phone-0` kept (no reference partner);
  - `[compare.<state>]` tables for `god-0b` … `god-9`.
- Consumes: Task 3 keys.

- [ ] **Step 1: Rewrite the states test (fails on today's file)**

Replace `test_states_toml_declares_every_cue_phone_state` with:

```python
CHECKPOINTS = ["0", "0b-open", "0b-login", "0b", "1", "1b", "1b-speak-P1", "1b-speak-P2",
               "1b-speak-P3", "1b-speak-P4", "1b-speak-P5", "2", "3", "3-ask", "3-picked",
               "3-answer", "3-listen", "3-terms", "4", "5", "5-nach-12", "6", "6-fertig", "7",
               "8", "8-queue", "8-graph", "9"]
PHONE_CHECKPOINTS = [c for c in CHECKPOINTS if c not in ("0", "0b-open")]
SIGNED_GOD = [f"god-{p}" for p in ("0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9")]


def test_states_toml_declares_every_reference_checkpoint():
    from surfaces.inscribe_workshop.state_script import check_setup
    surface = REPO / "surfaces" / "inscribe_workshop"
    doc = tomllib.loads((surface / "states.toml").read_text(encoding="utf-8"))
    assert load_states(surface / "states.toml") == frozenset(doc["states"])
    phases = _phase_ids()
    want = (["phone-0"] + [f"phone-{c}" for c in PHONE_CHECKPOINTS]
            + [f"desk-{c}" for c in CHECKPOINTS] + [f"god-{c}" for c in CHECKPOINTS])
    assert sorted(doc["states"]) == sorted(want)
    assert set(doc["setup"]) == set(doc["states"])
    for state, setup in doc["setup"].items():
        kind, _, checkpoint = state.partition("-")
        check_setup(setup, phases)
        assert setup["phase"] == checkpoint.split("-")[0]      # "0b-login" -> "0b", "5-nach-12" -> "5"
        assert setup.get("page") == {"phone": None, "desk": "desk", "god": "god"}[kind]
        assert 1 <= setup["seat"] <= 5
    # the signed-off overview desk states keep their setup; only [compare.*] may differ
    signed = {s: doc["setup"][s] for s in SIGNED_GOD}
    assert all(set(v) <= {"phase", "page", "seat"} for v in signed.values())
    assert set(doc.get("compare", {})) <= set(SIGNED_GOD)
    for state, extra in doc.get("compare", {}).items():
        check_setup({**doc["setup"][state], **extra}, phases)
    from tools.design_gate import reference_diff
    entries = reference_diff.load_manifest(surface / "reference" / "manifest.toml")
    assert {e.state for e in entries} == set(SIGNED_GOD)     # new god states get no reference
    assert all(e.reference.is_file() for e in entries)
    on_disk = {p.resolve() for p in surface.rglob("*")
               if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}}
    assert on_disk == {e.reference.resolve() for e in entries}
```

In `tests/test_render_inscribe_workshop.py`:
- `test_the_login_state_shows_the_connect_button_untapped` uses `["phone-0b-login", "phone-5"]`;
- `test_a_state_with_mic_allow_taps_allow_for_the_microphone` asserts that exactly one Allow tap happens when
  rendering `["phone-0b", "phone-5"]` (`phone-0b` now carries `mic = "allow"`). Drop its `states.toml` rewrite and
  its `monkeypatch` parameter:

```python
def test_a_state_with_mic_allow_taps_allow_for_the_microphone(tmp_path):
    seen: list = []
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-0b", "phone-5"],
                       0, _recording_browser(seen))                  # wait_ms, browser (positional)
    taps = [s for s in seen if isinstance(s, tuple) and "login-mic-allow" in s[1]]
    assert len(taps) == 1                      # only the state that asks for it
```

- [ ] **Step 2: Run the tests to verify they fail**

Run (two commands; one `-k` would filter the render file too):
- `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py -k states_toml`
  Expected: `1 failed`. `test_states_toml_declares_every_reference_checkpoint`: the state lists differ
  (`desk-0b-login`, … are missing).
- `python3 -m pytest -q tests/test_render_inscribe_workshop.py`
  Expected: `1 failed, 6 passed`. `test_a_state_with_mic_allow_taps_allow_for_the_microphone`: `assert 0 == 1` (no
  state carries `mic = "allow"` yet).

The login test passes already: before the rewrite `phone-0b-login` is no declared state, so nothing taps. It turns
into a real check once Step 3 declares the state.

- [ ] **Step 3: Write `surfaces/inscribe_workshop/states.toml`**

```toml
# InScribe Workshop: phone, table-desk and overview-desk states for the design gate -- one per
# checkpoint of the previous workshop (issue #383), named <page>-<checkpoint>.
# Reference images are added only by a Design-Signoff change (not here); only god-0 ... god-9 have one.
# Keys of [setup.<state>] (surfaces/inscribe_workshop/state_script.py):
#   phase          the cue the room is advanced to
#   seat           the seat the phone page logs in as (also the asker/listener the state shows)
#   page           absent = the phone, "desk" = table 01's desk, "god" = the overview desk
#   others         "held": every seat of every table is held by an in-process phone (a phone page
#                  spares its own seat); "connected" / "desk" as before (one table)
#   mic            "allow": the driver taps Allow on the page; "pending": nobody grants the microphone
#   frames         "off": the table desk opens with no seat frame logged in
#   scenario_upto  the instance fixture scenario plays only up to this cue (default: phase)
#   script         ordered actions: {intro = k, op = "speak"|"done"}, {turn = "start"|"done"},
#                  {pick = n}, {say = "<speech fixture key>"}, {speak = k, op = "request"|"done"}
# [compare.<state>] keys are merged over the setup only under the renderer's --compare.
states = [
  "phone-0", "phone-0b-login", "phone-0b", "phone-1", "phone-1b",
  "phone-1b-speak-P1", "phone-1b-speak-P2", "phone-1b-speak-P3", "phone-1b-speak-P4", "phone-1b-speak-P5",
  "phone-2", "phone-3", "phone-3-ask", "phone-3-picked", "phone-3-answer", "phone-3-listen", "phone-3-terms",
  "phone-4", "phone-5", "phone-5-nach-12", "phone-6", "phone-6-fertig", "phone-7",
  "phone-8", "phone-8-queue", "phone-8-graph", "phone-9",
  "desk-0", "desk-0b-open", "desk-0b-login", "desk-0b", "desk-1", "desk-1b",
  "desk-1b-speak-P1", "desk-1b-speak-P2", "desk-1b-speak-P3", "desk-1b-speak-P4", "desk-1b-speak-P5",
  "desk-2", "desk-3", "desk-3-ask", "desk-3-picked", "desk-3-answer", "desk-3-listen", "desk-3-terms",
  "desk-4", "desk-5", "desk-5-nach-12", "desk-6", "desk-6-fertig", "desk-7",
  "desk-8", "desk-8-queue", "desk-8-graph", "desk-9",
  "god-0", "god-0b-open", "god-0b-login", "god-0b", "god-1", "god-1b",
  "god-1b-speak-P1", "god-1b-speak-P2", "god-1b-speak-P3", "god-1b-speak-P4", "god-1b-speak-P5",
  "god-2", "god-3", "god-3-ask", "god-3-picked", "god-3-answer", "god-3-listen", "god-3-terms",
  "god-4", "god-5", "god-5-nach-12", "god-6", "god-6-fertig", "god-7",
  "god-8", "god-8-queue", "god-8-graph", "god-9",
]

[setup]
"phone-0" = { phase = "0", seat = 1 }
"phone-0b-login" = { phase = "0b", seat = 1, others = "held", mic = "pending" }
"phone-0b" = { phase = "0b", seat = 1, others = "held", mic = "allow" }
"phone-1" = { phase = "1", seat = 1, others = "held" }
"phone-1b" = { phase = "1b", seat = 1, others = "held" }
"phone-1b-speak-P1" = { phase = "1b", seat = 1, others = "held", script = [{intro = 1, op = "speak"}] }
"phone-1b-speak-P2" = { phase = "1b", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}] }
"phone-1b-speak-P3" = { phase = "1b", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}] }
"phone-1b-speak-P4" = { phase = "1b", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}] }
"phone-1b-speak-P5" = { phase = "1b", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}, {intro = 4, op = "done"}, {intro = 5, op = "speak"}] }
"phone-2" = { phase = "2", seat = 1, others = "held" }
"phone-3" = { phase = "3", seat = 1, others = "held" }
"phone-3-ask" = { phase = "3", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}] }
"phone-3-picked" = { phase = "3", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}] }
"phone-3-answer" = { phase = "3", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3-partial"}] }
"phone-3-listen" = { phase = "3", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}] }
"phone-3-terms" = { phase = "3", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn5"}, {turn = "done"}] }
"phone-4" = { phase = "4", seat = 1, others = "held" }
"phone-5" = { phase = "5", seat = 1, others = "held", scenario_upto = "4" }
"phone-5-nach-12" = { phase = "5", seat = 1, others = "held", script = [{say = "q5-discussion"}] }
"phone-6" = { phase = "6", seat = 1, others = "held", scenario_upto = "5", script = [{say = "prologue-writing"}] }
"phone-6-fertig" = { phase = "6", seat = 1, others = "held" }
"phone-7" = { phase = "7", seat = 1, others = "held" }
"phone-8" = { phase = "8", seat = 1, others = "held", scenario_upto = "7" }
"phone-8-queue" = { phase = "8", seat = 1, others = "held", scenario_upto = "7", script = [{speak = 3, op = "request"}, {speak = 1, op = "request"}] }
"phone-8-graph" = { phase = "8", seat = 1, others = "held" }
"phone-9" = { phase = "9", seat = 1, others = "held" }
"desk-0" = { phase = "0", seat = 1, page = "desk", frames = "off" }
"desk-0b-open" = { phase = "0b", seat = 1, page = "desk", frames = "off" }
"desk-0b-login" = { phase = "0b", seat = 1, page = "desk", others = "held", mic = "pending" }
"desk-0b" = { phase = "0b", seat = 1, page = "desk", others = "held" }
"desk-1" = { phase = "1", seat = 1, page = "desk", others = "held" }
"desk-1b" = { phase = "1b", seat = 1, page = "desk", others = "held" }
"desk-1b-speak-P1" = { phase = "1b", seat = 1, page = "desk", others = "held", script = [{intro = 1, op = "speak"}] }
"desk-1b-speak-P2" = { phase = "1b", seat = 1, page = "desk", others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}] }
"desk-1b-speak-P3" = { phase = "1b", seat = 1, page = "desk", others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}] }
"desk-1b-speak-P4" = { phase = "1b", seat = 1, page = "desk", others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}] }
"desk-1b-speak-P5" = { phase = "1b", seat = 1, page = "desk", others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}, {intro = 4, op = "done"}, {intro = 5, op = "speak"}] }
"desk-2" = { phase = "2", seat = 1, page = "desk", others = "held" }
"desk-3" = { phase = "3", seat = 1, page = "desk", others = "held" }
"desk-3-ask" = { phase = "3", seat = 1, page = "desk", others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}] }
"desk-3-picked" = { phase = "3", seat = 1, page = "desk", others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}] }
"desk-3-answer" = { phase = "3", seat = 1, page = "desk", others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3-partial"}] }
"desk-3-listen" = { phase = "3", seat = 1, page = "desk", others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}] }
"desk-3-terms" = { phase = "3", seat = 1, page = "desk", others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn5"}, {turn = "done"}] }
"desk-4" = { phase = "4", seat = 1, page = "desk", others = "held" }
"desk-5" = { phase = "5", seat = 1, page = "desk", others = "held", scenario_upto = "4" }
"desk-5-nach-12" = { phase = "5", seat = 1, page = "desk", others = "held", script = [{say = "q5-discussion"}] }
"desk-6" = { phase = "6", seat = 1, page = "desk", others = "held", scenario_upto = "5", script = [{say = "prologue-writing"}] }
"desk-6-fertig" = { phase = "6", seat = 1, page = "desk", others = "held" }
"desk-7" = { phase = "7", seat = 1, page = "desk", others = "held" }
"desk-8" = { phase = "8", seat = 1, page = "desk", others = "held", scenario_upto = "7" }
"desk-8-queue" = { phase = "8", seat = 1, page = "desk", others = "held", scenario_upto = "7", script = [{speak = 3, op = "request"}, {speak = 1, op = "request"}] }
"desk-8-graph" = { phase = "8", seat = 1, page = "desk", others = "held" }
"desk-9" = { phase = "9", seat = 1, page = "desk", others = "held" }
"god-0" = { phase = "0", page = "god", seat = 1 }
"god-0b-open" = { phase = "0b", page = "god", seat = 1 }
"god-0b-login" = { phase = "0b", page = "god", seat = 1, others = "held", mic = "pending" }
"god-0b" = { phase = "0b", page = "god", seat = 1 }
"god-1" = { phase = "1", page = "god", seat = 1 }
"god-1b" = { phase = "1b", page = "god", seat = 1 }
"god-1b-speak-P1" = { phase = "1b", page = "god", seat = 1, others = "held", script = [{intro = 1, op = "speak"}] }
"god-1b-speak-P2" = { phase = "1b", page = "god", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}] }
"god-1b-speak-P3" = { phase = "1b", page = "god", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}] }
"god-1b-speak-P4" = { phase = "1b", page = "god", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}] }
"god-1b-speak-P5" = { phase = "1b", page = "god", seat = 1, others = "held", script = [{intro = 1, op = "speak"}, {intro = 1, op = "done"}, {intro = 2, op = "speak"}, {intro = 2, op = "done"}, {intro = 3, op = "speak"}, {intro = 3, op = "done"}, {intro = 4, op = "speak"}, {intro = 4, op = "done"}, {intro = 5, op = "speak"}] }
"god-2" = { phase = "2", page = "god", seat = 1 }
"god-3" = { phase = "3", page = "god", seat = 1 }
"god-3-ask" = { phase = "3", page = "god", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}] }
"god-3-picked" = { phase = "3", page = "god", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}] }
"god-3-answer" = { phase = "3", page = "god", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3-partial"}] }
"god-3-listen" = { phase = "3", page = "god", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}] }
"god-3-terms" = { phase = "3", page = "god", seat = 1, others = "held", script = [{turn = "start"}, {pick = 1}, {say = "q3-turn1"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn2"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn3"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn4"}, {turn = "done"}, {turn = "start"}, {pick = 1}, {say = "q3-turn5"}, {turn = "done"}] }
"god-4" = { phase = "4", page = "god", seat = 1 }
"god-5" = { phase = "5", page = "god", seat = 1 }
"god-5-nach-12" = { phase = "5", page = "god", seat = 1, others = "held", script = [{say = "q5-discussion"}] }
"god-6" = { phase = "6", page = "god", seat = 1 }
"god-6-fertig" = { phase = "6", page = "god", seat = 1, others = "held" }
"god-7" = { phase = "7", page = "god", seat = 1 }
"god-8" = { phase = "8", page = "god", seat = 1 }
"god-8-queue" = { phase = "8", page = "god", seat = 1, others = "held", scenario_upto = "7", script = [{speak = 3, op = "request"}, {speak = 1, op = "request"}] }
"god-8-graph" = { phase = "8", page = "god", seat = 1, others = "held" }
"god-9" = { phase = "9", page = "god", seat = 1 }

# The signed-off overview desk states keep their own setup (and reference). Under --compare they
# run under the reference conditions: every seat held, the fixture withheld at 5, 6 and 8.
[compare]
"god-0b" = { others = "held" }
"god-1" = { others = "held" }
"god-1b" = { others = "held" }
"god-2" = { others = "held" }
"god-3" = { others = "held" }
"god-4" = { others = "held" }
"god-5" = { others = "held", scenario_upto = "4" }
"god-6" = { others = "held", scenario_upto = "5", script = [{say = "prologue-writing"}] }
"god-7" = { others = "held" }
"god-8" = { others = "held", scenario_upto = "7" }
"god-9" = { others = "held" }
```

`load_states` (`tools/design_gate/reference_diff.py:86`) reads only `doc.get("states", [])`, so the extra `compare`
table is ignored (checked in the replay; no change needed).

- [ ] **Step 3b: Update the three setup tests that read the rewritten setups**

`tests/test_inscribe_workshop_setup_state.py` reads `states.toml`. After the rewrite three of its tests fail (seen in
the replay): `phone-1` now holds every table (`others = "held"`), and `phone-3`/`desk-3` no longer start a turn
(the interview sub-states have their own `3-*` states) and `desk-3` holds the seats instead of leaving them to the
frames. Each test keeps its purpose with an inline setup; the checkpoint states stay as the reference has them:

- `test_phone_zero_and_the_other_tables_stay_untouched`, second call:

```python
        # `others = "connected"` seats one table; `"held"` (every checkpoint state) seats them all
        setup_state(room, template, {"phase": "1", "seat": 1, "others": "connected"}, TABLES,
                    "http://x")
        assert room.table("02").seats_payload()["connected"] == []
```

- `test_the_interview_turn_starts_after_the_driver_phone_attached`:

```python
        setup_state(room, template, {**SETUP["phone-3"], "script": [{"turn": "start"}, {"pick": 1}]},
                    TABLES, "http://x", attach=lambda url: _phone(room, got))
```

- `test_the_desk_page_is_opened_first_and_its_five_seat_frames_hear_the_turn`:

```python
        setup_state(room, template, {**SETUP["desk-3"], "others": "desk",
                                     "script": [{"turn": "start"}, {"pick": 1}]},
                    TABLES, "http://x", attach=attach)
```

`ANNAHME` on the interview rotation: the reference shows seat 1 as the asker at `3-ask`. After Step 4, run
`python3 -m surfaces.inscribe_workshop --run "$(mktemp -d)" --instance instances/example-workshop --token t --state phone-3-ask`.
Stop it with Ctrl-C after the URL line, and check the `turn` payload in the run's desk log or a test print. If the
block rotates differently, keep the script (it is the block's rotation) and note it on the Task 17 sheet as a flow
difference for the maintainer.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py tests/test_render_inscribe_workshop.py tests/test_reference_diff.py tests/test_design_reference_guard.py`
Expected: `41 passed, 1 skipped`.
Then: `python3 -m pytest -q tests/test_inscribe_workshop_setup_state.py`. Expected: `12 passed`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/states.toml surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py tests/test_render_inscribe_workshop.py tests/test_inscribe_workshop_setup_state.py
git commit -s -m "feat(inscribe-workshop): declare every checkpoint of the previous workshop as a design-gate state (#383)" -m "Reason: the sign-off comparison needs the 28 desk and 26 phone checkpoints, not one state per cue; the signed overview-desk states keep their setup and reference."
```

---

### Task 5: Message-type oracle (baseline)

**Files:**
- Create: `surfaces/inscribe_workshop/tests/checkpoint_messages.toml`
- Create: `surfaces/inscribe_workshop/tests/test_checkpoint_messages.py`

**Interfaces:**
- Consumes: Tasks 3-4 (`setup_state`, `states.toml`), `create_app` (makes the room's desk).
- Produces: `received_types(state: str, tmp_path) -> set[str]`, used by later tasks through the TOML file only. Each
  L-task adds its types to `checkpoint_messages.toml`; that addition is the task's failing test.

The expected sets are type names from the reference run's frames (M§4.1). Only types the new side already sends are
listed, so this task is green. Gated types (G-12 to G-15, G-20) are never listed.

- [ ] **Step 1: Write the oracle data**

```toml
# surfaces/inscribe_workshop/tests/checkpoint_messages.toml
# Message types a page must have received by the time its design-gate state is set up -- the
# previous workshop's frames per checkpoint (type names only; issue #383 measurements M§4.1).
# Types the port has no source for (gate list G-12..G-15, G-20) are not listed.
[common]
phone = ["start_lock", "view_state", "seats", "room_mode", "goodbye", "speak_queue"]
desk = ["speak_queue", "room_mode", "goodbye", "start_lock", "desk_state", "seats"]

[phone]
"phone-1" = ["step", "role_finding_card"]
"phone-1b" = ["step", "vorstellen_points", "vorstellen"]
"phone-1b-speak-P3" = ["vorstellen"]
"phone-3" = ["questions", "role_names", "turn"]
"phone-3-ask" = ["questions", "turn", "picked", "bullets_live"]
"phone-3-picked" = ["questions", "turn", "picked"]
"phone-3-answer" = ["turn", "picked", "bullets_live"]
"phone-3-terms" = ["turn", "bullets_live"]
"phone-5" = ["step", "sort"]
"phone-5-nach-12" = ["step", "sort", "discussion_eval"]
"phone-6" = ["step", "scene_state"]
"phone-6-fertig" = ["scene_state", "release", "mic_off"]
"phone-8" = ["step"]
"phone-8-queue" = ["step", "speak_queue"]
"phone-8-graph" = ["feedback_keywords", "feedback_talk_share"]
"phone-9" = ["goodbye"]

[desk]
"desk-1b" = ["vorstellen", "vorstellen_points"]
"desk-3-ask" = ["turn", "questions", "picked"]
"god-3-terms" = ["turn"]
"god-6-fertig" = ["scene_state"]
"god-8-queue" = ["speak_queue"]
```

- [ ] **Step 2: Write the test**

```python
# surfaces/inscribe_workshop/tests/test_checkpoint_messages.py
"""Every design-gate state delivers the message types its reference checkpoint received.
Runs each state against the example instance with an in-process driver socket (no browser)."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from shared import instance as instance_mod
from shared.templates import load_template
from surfaces.inscribe_workshop.__main__ import setup_state
from surfaces.inscribe_workshop.app import create_app
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
EXPECT = tomllib.loads((HERE / "checkpoint_messages.toml").read_text(encoding="utf-8"))
STATES = tomllib.loads((REPO / "surfaces" / "inscribe_workshop" / "states.toml").read_text(encoding="utf-8"))
TABLES = ["01", "02", "03"]


def received_types(state: str, tmp_path: Path) -> set[str]:
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path, tables=TABLES,
                instance=instance_mod.load(REPO / "instances" / "example-workshop"),
                token="t", base_url="http://x", log=lambda line: None)
    room.start()
    create_app(room)                        # the room's desk, as the server has it
    seen: set[str] = set()
    setup = STATES["setup"][state]
    table = room.table(TABLES[0])
    conn = Connection(lambda data: seen.add(json.loads(data)["type"]) or True)

    def attach(url: str) -> None:
        table.connect(conn)
        hello = ({"type": "hello", "client": "desk"} if setup.get("page")
                 else {"type": "hello", "seat": setup["seat"], "device": "oracle"})
        table.on_text(conn, json.dumps(hello))
    try:
        setup_state(room, tpl, setup, TABLES, "http://x", attach=attach)
        if not table._conns or conn not in table._conns:   # a state without `others`: attach now
            attach("")
    finally:
        room.stop()
    return seen


def _cases():
    for section in ("phone", "desk"):
        for state, types in EXPECT[section].items():
            yield pytest.param(state, set(EXPECT["common"][section]) | set(types), id=state)


@pytest.mark.parametrize("state,want", list(_cases()))
def test_state_delivers_the_reference_message_types(state, want, tmp_path):
    missing = want - received_types(state, tmp_path)
    assert not missing, f"{state}: never received {sorted(missing)}"
```

- [ ] **Step 3: Run the test**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_checkpoint_messages.py`
Expected: `21 passed`. If a listed type is missing today, do **not** delete it. A missing baseline type is either a
state script that does not reach its checkpoint (fix the script in `states.toml`), or a port loss the measurements did
not list (add it to M§4.2 and fix it in a task of its own).

- [ ] **Step 4: Commit**

```bash
git add surfaces/inscribe_workshop/tests/checkpoint_messages.toml surfaces/inscribe_workshop/tests/test_checkpoint_messages.py
git commit -s -m "test(inscribe-workshop): message types each checkpoint state must deliver (#383)" -m "Reason: a public, content-free proof that the view-intent path delivers what each reference checkpoint received."
```

---

### Task 6: L-3 — the live transcript relay (`words`, `words_confirmed`)

**Files:**
- Modify: `surfaces/inscribe_workshop/room.py:575-582` (`Room.feed_final`), `Table.__init__` (an utterance counter)
- Modify: `surfaces/inscribe_workshop/tests/checkpoint_messages.toml`
- Modify: `surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py:403-413`
  (`test_capture_bullets_block_output_reaches_the_phone`; see Step 3b)
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (create)

**Interfaces:**
- Produces:
  - Each final with a speaker and non-empty text emits two table messages, in order:
    - `words` `{"person", "text", "final": True, "filtered": False, "utt_id"}`;
    - `words_confirmed` `{"person", "text", "utt_id"}`.
  - `person` is the speaker label without a table prefix (`"01:P2"` becomes `"P2"`).
  - `utt_id` is the final's `turn_id` when it is a string, else `"<nn>-u<n>"`.
  - `Table.intro_words: dict[str, int]` counts words per person while the intro round has a speaker (used by Task 10).

- [ ] **Step 1: Write the failing test**

```python
# surfaces/inscribe_workshop/tests/test_port_backs.py
"""One test per port-back of issue #383 (measurements L-n). Each names the mutant it kills."""
from __future__ import annotations

import json
from pathlib import Path

from shared import instance as instance_mod
from shared.surface import UserAction, ViewIntent
from shared.templates import load_template
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"


def room_at(tmp_path, phase: str, tables=("01",)) -> Room:
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path, tables=list(tables),
                instance=instance_mod.load(EXAMPLE), token="t", base_url="http://x",
                log=lambda line: None, clock=lambda: 1700000000.0)
    room.start()
    ids = [p.id for p in tpl.phases]
    for step in ids[1:ids.index(phase) + 1]:
        room.advance(step, "test")
    return room


def seat_socket(room: Room, seat: int, nn: str = "01") -> list[dict]:
    sent: list[dict] = []
    conn = Connection(lambda data: sent.append(json.loads(data)) or True)
    room.table(nn).connect(conn)
    room.table(nn).on_text(conn, json.dumps({"type": "hello", "seat": seat, "device": f"d{seat}"}))
    return sent


def of(sent: list[dict], typ: str) -> list[dict]:
    return [m for m in sent if m["type"] == typ]


def test_l3_a_final_reaches_every_phone_as_the_live_transcript(tmp_path):
    # kills the mutant "feed_final only dispatches to blocks" (today's code)
    room = room_at(tmp_path, "3")
    try:
        sent = seat_socket(room, 1)
        room.feed_final("01", {"speaker": "01:P2", "text": "the bridge is gone", "turn_id": "t9"})
        words = of(sent, "words")
        assert words and {k: words[-1][k] for k in ("person", "text", "final", "filtered", "utt_id")} == {
            "person": "P2", "text": "the bridge is gone", "final": True, "filtered": False, "utt_id": "t9"}
        assert of(sent, "words_confirmed")[-1]["text"] == "the bridge is gone"
        room.feed_final("01", {"speaker": "P2", "text": "   "})
        assert len(of(sent, "words")) == 1                      # a blank final sends nothing
    finally:
        room.stop()
```

In `checkpoint_messages.toml`, add `"words", "words_confirmed"` to:
- `phone-3-ask`, `phone-3-answer`, `phone-3-terms`, `phone-5-nach-12`;
- `desk-3-ask`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py`
Expected: `6 failed, 16 passed`. `test_l3_…` fails on `assert words`. The five oracle cases fail with `never received ['words', 'words_confirmed']`.

- [ ] **Step 3: Implement**

In `Table.__init__` add:

```python
        self._utt = 0                                 # live-transcript utterance counter
        self.intro_words: dict[str, int] = {}         # words per person in the intro round (desk)
```

Replace `Room.feed_final` with:

```python
    def feed_final(self, nn: str, final: Mapping) -> None:
        """The one entry point for recognised speech: raw transcript first, then the live
        transcript relay to the table's sockets (the previous implementation's `words` /
        `words_confirmed`), then blocks."""
        table = self.table(nn)
        line = (json.dumps(dict(final), ensure_ascii=False) + "\n").encode("utf-8")
        with open(table.dir / "raw.jsonl", "ab") as f:
            f.write(line)
            f.flush()
        table.relay_final(final)
        table.runtime.dispatch("utterance", {k: final.get(k) for k in UTTERANCE_KEYS})
```

and add to `Table`:

```python
    def relay_final(self, final: Mapping) -> None:
        speaker, text = final.get("speaker"), str(final.get("text") or "").strip()
        if not isinstance(speaker, str) or not text:
            return
        person = speaker.split(":")[-1]
        turn_id = final.get("turn_id")
        with self._lock:
            self._utt += 1
            utt = turn_id if isinstance(turn_id, str) else f"{self.nn}-u{self._utt}"
            intro = self._replay.get("vorstellen_live") or {}
            if intro.get("speaking") == person:
                self.intro_words[person] = self.intro_words.get(person, 0) + len(text.split())
        cause = self.room.current_cause()
        self.emit("words", {"person": person, "text": text, "final": True, "filtered": False,
                            "utt_id": utt}, cause=cause)
        self.emit("words_confirmed", {"person": person, "text": text, "utt_id": utt}, cause=cause)
```

`self._replay.get("vorstellen_live")` is filled in Task 10. Until then the intro count stays 0, which is correct
before Task 10.

- [ ] **Step 3b: Update the one existing test the relay changes**

`test_capture_bullets_block_output_reaches_the_phone` (`test_inscribe_workshop_surface.py:394-413`) feeds one final
and asserts `len(sent) == 1`. With the relay the same final now also sends `words` and `words_confirmed`, so the
socket gets three frames (`assert 3 == 1` in the replay), and from Task 7 on a fourth (`terms`, because
capture-terms emits `words-confirmed` on the same utterance). The change is correct: the previous implementation sent
`words` for every final (`original:workshop/hub.py:5953-5957`) before any block result reached the phone. The test
keeps every assertion on the bullets frame, takes it by type, and pins the order the original had:

```python
    room.feed_final("01", {"text": "I want three-week rehearsals", "speaker": "P1"})
    # issue #383 (L-3): the final is relayed as the live transcript (`words`, `words_confirmed`)
    # before the block's bullets frame, as the previous implementation sent `words` first
    types = [json.loads(s)["type"] for s in sent]
    assert types.index("words") < types.index("bullets_live")
    bullets = [json.loads(s) for s in sent if json.loads(s)["type"] == "bullets_live"]
    assert len(bullets) == 1
    line = bullets[0]
    assert line["type"] == "bullets_live"
    # ... the remaining assertions on `line` (answer_id, person, bullets, terms, final) unchanged
```

Do not assert the exact type list: Task 7 adds `terms` between them, and the replay caught that version failing.

The other existing `feed_final` tests stay as they are, checked in the replay:
- `test_final_reaches_raw_transcript_before_blocks` (`:349-366`) watches the raw file and the block dispatch only,
  not the socket, and has no seated socket; it stays green.
- `surfaces/inscribe_production/tests/*` run their own surface's room, not this `feed_final`; all stay green.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py`
Expected: `46 passed`, including the updated `test_capture_bullets_block_output_reaches_the_phone` (without Step 3b
it is `1 failed, 45 passed` with `assert 3 == 1`). `test_final_reaches_raw_transcript_before_blocks` stays green: the
raw line is still written first. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/room.py surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/checkpoint_messages.toml surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py
git commit -s -m "fix(inscribe-workshop): send the live transcript to phones and desks again (#383)" -m "Reason: the previous implementation relayed every recognised utterance as words/words_confirmed; the port dropped it, so the listening panels and the overview desk's strip stayed empty."
```

---

### Task 7: L-5 — confirmed terms reach the phones (`terms`)

**Files:**
- Modify: `surfaces/inscribe_workshop/wire.py:222-245` (append one rule), and add `_terms_rule` above `WIRE`
- Modify: `surfaces/inscribe_workshop/tests/checkpoint_messages.toml`
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:**
- Produces: the `capture-terms` intent `words-confirmed` `{confirmed: [{word, persons, …}]}` becomes the message
  `terms` `{terms: [{term, persons}]}`.

- [ ] **Step 1: Write the failing test (append)**

```python
from surfaces.inscribe_workshop.wire import TableWire


def test_l5_confirmed_words_reach_the_phone_as_terms():
    # kills the mutant "no rule for words-confirmed" (today's code)
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    wire = TableWire("01", [p.id for p in tpl.phases], start_from_desk=True)
    intent = ViewIntent(id="words-confirmed", block="capture-terms", kind="artefact", audience="room",
                        payload={"confirmed": [{"word": "bridge", "mentions": 2, "persons": ["P1", "P2"],
                                                "confirmed": True}, {"mentions": 1}]})
    assert wire.on_intent(intent) == [("terms", {"terms": [{"term": "bridge", "persons": ["P1", "P2"]}]})]
    words = ViewIntent(id="words", block="capture-terms", kind="artefact", audience="room",
                       payload={"words": []})
    assert wire.on_intent(words) == []          # the ranked word list is not the live transcript
```

Add `"terms"` to `phone-3-terms` in `checkpoint_messages.toml`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py -k "l5 or phone-3-terms"`
Expected: `2 failed, 21 deselected` (`[] != [('terms', …)]`; oracle `phone-3-terms: never received ['terms']`).

- [ ] **Step 3: Implement**

Above `WIRE` in `wire.py` (the first `WIRE: list[WireRule] = [`; `DESK_WIRE` further down has the same tail):

```python
def _terms_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """capture-terms' confirmed words, in the previous implementation's `terms` shape
    (`{terms: [{term, persons}]}`; the phone lists those named by two or more persons)."""
    if intent.id != "words-confirmed":
        return None
    rows = intent.payload.get("confirmed") or []
    return {"terms": [{"term": r["word"], "persons": list(r.get("persons") or [])}
                      for r in rows if isinstance(r, Mapping) and isinstance(r.get("word"), str)]}
```

Append to `WIRE`:

```python
    # issue #383: the confirmed terms of the interview and discussion (capture-terms).
    WireRule("words-confirmed", "terms", _terms_rule),
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py -k "l5 or wire_rule_unique or delivers"`
Expected: `23 passed, 24 deselected`. `test_wire_rule_unique_per_message_type` stays green: `terms` has one rule.
Then the wide loop. It runs the unfiltered `test_capture_bullets_block_output_reaches_the_phone`, which now also gets a
`terms` frame; with the Task 6 Step 3b version it stays green.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/wire.py surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/checkpoint_messages.toml
git commit -s -m "fix(inscribe-workshop): confirmed terms reach the phones again (#383)" -m "Reason: the previous implementation sent the table's confirmed terms; capture-terms emits them but no wire rule forwarded them."
```

---

### Task 8: L-7 — the role prompt reaches its own seat

**Files:**
- Modify: `surfaces/inscribe_workshop/wire.py:249-253,380-392` (a second per-seat prefix)
- Modify: `surfaces/inscribe_workshop/tests/checkpoint_messages.toml`
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:**
- Produces: `SEAT_PROMPT_PREFIX = "role_prompt:"`. An intent `role_prompt:<person>` (audience `person:<person>`)
  becomes `role_prompt` `{key, role}`. `Table.handle_intent` sends it to that seat's socket only, as it already does
  for `role_finding_card:`.

- [ ] **Step 1: Write the failing test (append)**

```python
def test_l7_the_role_prompt_goes_to_its_own_seat_only(tmp_path):
    # kills the mutant "role_prompt dropped" (today) and "role_prompt broadcast to the table"
    room = room_at(tmp_path, "1")
    try:
        one, two = seat_socket(room, 1), seat_socket(room, 2)
        room.inject(ViewIntent(id="role_prompt:P1", block="intro-round", kind="status",
                               audience="person:P1",
                               payload={"key": "roleDetected", "role": "Weaver"}), "01")
        assert of(one, "role_prompt")[-1] == {**of(one, "role_prompt")[-1],
                                              "key": "roleDetected", "role": "Weaver"}
        assert of(two, "role_prompt") == []
    finally:
        room.stop()
```

Add `"role_prompt"` to `phone-3` in `checkpoint_messages.toml`. The intro round emits it when role finding starts
(`blocks/intro_round/__init__.py:153`), and the driver phone is attached before that.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py -k "l7 or phone-3"`
Expected: `2 failed, 4 passed, 18 deselected` (`IndexError` on `of(one, "role_prompt")[-1]`; oracle `phone-3: never
received ['role_prompt']`; the four `phone-3-*` oracle cases pass).

- [ ] **Step 3: Implement**

In `wire.py` next to `SEAT_CARD_PREFIX`:

```python
SEAT_PROMPT_PREFIX = "role_prompt:"   # the seat's own detection prompt (say / detected / not recognised)
```

In `TableWire.on_intent`, after the `SEAT_CARD_PREFIX` branch:

```python
        elif intent.id.startswith(SEAT_PROMPT_PREFIX):
            return [("role_prompt", dict(intent.payload))]
```

Rewrite the comment at `wire.py:249-252` so it no longer says `role_prompt` has no route.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py`
Expected: `24 passed`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/wire.py surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/checkpoint_messages.toml
git commit -s -m "fix(inscribe-workshop): role prompt reaches the seat's own phone (#383)" -m "Reason: the intro round emits the per-seat role prompt but the port had no route for it, so the prompt line never showed."
```

---

### Task 9: L-8 — the phone's interview controls act again

**Files:**
- Modify: `surfaces/inscribe_workshop/room.py:62-66` (constants), `:226-258` (`Table.on_text`), and add `Room.interview_tap` after
  `vorstellen_tap`
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:**
- Produces:
  - `INTERVIEW_KINDS = ("turn_start", "turn_speak", "turn_done", "pick", "swipe")`
  - `Room.interview_tap(nn, seat, kind, msg, cause=None) -> None`. It sends a `UserAction` with person `P<seat>` to
    the table runtime:
    - `turn:control` `{op: start|speak|done}` (`speak` carries the seat);
    - `questions:round` `{op: pick|swipe, question_id[, option_id]}`.

- [ ] **Step 1: Write the failing test (append)**

```python
def test_l8_a_phone_pick_and_done_move_the_interview(tmp_path):
    # kills the mutant "phone interview input ignored" (today: on_text drops pick/turn_*)
    room = room_at(tmp_path, "2")              # seated before the interview opens, as a real table is
    try:
        sent = seat_socket(room, 1)
        for seat in (2, 3, 4, 5):
            seat_socket(room, seat)
        room.advance("3", "test")
        table = room.table("01")
        conn = table._conns[0]
        table.on_text(conn, json.dumps({"type": "turn_start", "t": 1.0, "id": "s1"}))
        q = of(sent, "questions")[-1]
        table.on_text(conn, json.dumps({"type": "pick", "question_id": q["question_id"],
                                        "option_id": q["options"][0]["id"], "t": 2.0, "id": "p1"}))
        assert of(sent, "picked"), "a phone pick must reach the interview block"
        turns_before = len(of(sent, "turn"))
        table.on_text(conn, json.dumps({"type": "turn_done", "t": 3.0, "id": "d1"}))
        assert len(of(sent, "turn")) > turns_before
    finally:
        room.stop()
```

The pick from seat 1 is accepted as written (checked in the replay: the test passes after Step 3 unchanged).

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py -k l8`
Expected: `1 failed, 3 deselected` (`a phone pick must reach the interview block`).

- [ ] **Step 3: Implement**

In `room.py` constants:

```python
INTERVIEW_KINDS = ("turn_start", "turn_speak", "turn_done", "pick", "swipe")
TURN_OPS = {"turn_start": "start", "turn_speak": "speak", "turn_done": "done"}
```

In `Table.on_text`, after the `VORSTELLEN_KINDS` branch:

```python
            elif kind in INTERVIEW_KINDS and conn.seat is not None:
                cid = msg.get("id")
                self.room.interview_tap(self.nn, conn.seat, kind, msg,
                                        cause=cid if isinstance(cid, str) else None)
```

In `Room`:

```python
    def interview_tap(self, nn: str, seat: int, kind: str, msg: Mapping,
                      cause: str | None = None) -> None:
        """A phone's interview control (the asker's pick or swipe, the turn's start, speak and
        done) to the table's interview-round block, as the previous hub took it from the phone."""
        if kind in ("pick", "swipe"):
            payload = {"op": kind, "question_id": msg.get("question_id")}
            if kind == "pick":
                payload["option_id"] = msg.get("option_id")
            action = UserAction("questions:round", "tap", f"P{seat}", payload, self.clock())
        else:
            op = TURN_OPS[kind]
            payload = {"op": op, "seat": seat} if op == "speak" else {"op": op}
            action = UserAction("turn:control", "tap", f"P{seat}", payload, self.clock())
        self.act_table(nn, action, cause=cause)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py`
Expected: `28 passed`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/room.py surfaces/inscribe_workshop/tests/test_port_backs.py
git commit -s -m "fix(inscribe-workshop): the phone's interview controls reach the interview block (#383)" -m "Reason: pick, swipe and the turn controls were sent by the phone but dropped by the server, so a real table could not run the exchange from the phones."
```

---

### Task 10: L-6 and L-9 — hello replays and the desk state

**Files:**
- Modify: `surfaces/inscribe_workshop/room.py:56-61` (`REPLAY_STEPS`), `:171-191` (`handle_intent`), `:291-323` (`_on_hello`)
- Modify: `surfaces/inscribe_workshop/desk.py:137-191` (`state`, `on_hello`)
- Modify: `surfaces/inscribe_workshop/tests/checkpoint_messages.toml`
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:**
- Produces:
  - `INTERVIEW_REPLAY = ("turn", "questions", "picked")`. Kept per table while the step is `None` (the interview)
    and replayed on any phone or desk hello.
  - The last room `vorstellen` payload is kept as `self._replay["vorstellen_live"]`. It is internal and never sent
    under that name. Task 6's word count reads it.
  - `Table.interview_t0_ms: float | None` is set when the first `turn` arrives in the interview.
  - Desk hello also sends `release`, `mic_off` and `scene_state` when kept.
  - `desk_state`:
    - `vorstellen`: the payload plus `stt` (`"STT ok (N words)"` / `"no text"`) and `stt_tick` (`"·"`), for every
      person done or speaking;
    - `speaking_seat`: during the interview, the turn's `person` while `state == "answering"`;
    - `interview_t0`;
    - `poster`: `{"status": "ok", "title", "title_notes": []}` once a `mic_off` (poster) was sent.

- [ ] **Step 1: Write the failing tests (append)**

```python
from surfaces.inscribe_workshop.app import create_app


def desk_socket(room: Room, nn: str = "01") -> list[dict]:
    create_app(room)
    sent: list[dict] = []
    conn = Connection(lambda data: sent.append(json.loads(data)) or True)
    room.table(nn).connect(conn)
    room.table(nn).on_text(conn, json.dumps({"type": "hello", "client": "desk"}))
    return sent


def test_l6_a_reloaded_phone_and_desk_get_the_interview_state(tmp_path):
    # kills the mutant "hello replays no turn/questions" (today)
    room = room_at(tmp_path, "3")
    try:
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        late_phone = seat_socket(room, 4)
        late_desk = desk_socket(room)
        for sent in (late_phone, late_desk):
            assert of(sent, "turn") and of(sent, "questions")
    finally:
        room.stop()


def test_l9_desk_state_carries_intro_speaker_interview_and_poster(tmp_path):
    # kills the mutants "vorstellen None", "speaking_seat only in feedback", "poster status None"
    room = room_at(tmp_path, "1b")
    try:
        for seat in range(1, 6):
            seat_socket(room, seat)
        room.vorstellen_tap("01", 1, "vorstellen_speak")
        room.feed_final("01", {"speaker": "P1", "text": "I weave cloth", "turn_id": "i1"})
        desk = desk_socket(room)
        v = of(desk, "desk_state")[-1]["vorstellen"]
        assert v and v["stt"]["P1"] == "STT ok (3 words)" and v["stt_tick"]["P1"] == "·"
    finally:
        room.stop()
    room = room_at(tmp_path / "b", "3")
    try:
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        create_app(room)
        state = room.desk.state("01")
        assert state["interview_t0"] is not None
        turn = room.table("01")._replay.get("turn") or {}
        if turn.get("state") == "answering":         # the turn's person holds the mic
            assert state["speaking_seat"] == int(turn["person"][1:])
        else:
            assert state["speaking_seat"] is None
    finally:
        room.stop()
    room = room_at(tmp_path / "c", "6")
    try:
        room.inject(ViewIntent(id="poster:01", block="poster", kind="artefact", audience="room",
                               payload={"artefact": "poster-01.png", "title": "Bridge",
                                        "w": 900, "h": 1200, "version": 1}), "01")
        create_app(room)
        assert room.desk.state("01")["poster"]["status"] == "ok"
    finally:
        room.stop()
```

The poster payload above is the shape `wire._poster_offer` accepts (it needs a non-empty `artefact`;
`surfaces/inscribe_workshop/wire.py:165-167`), as the example `fixtures/one-day.json` sends at cue 6. Without
`artefact` neither `release` nor `mic_off` is sent and the poster assertion could never pass.

In `checkpoint_messages.toml` add a new `[desk]` entry `"desk-6-fertig" = ["release", "mic_off"]`. (`desk-3-ask`
already lists `turn` and `questions`; nothing to add there.) This entry is a regression guard, not a failing test:
the oracle's desk is attached before the cue moves, so it receives `release`/`mic_off` live already today. The
reload case (a desk that connects after the poster) is what `test_l6_…` and Step 3's desk hello replay cover.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py -k "l6 or l9 or delivers"`
Expected: `2 failed, 22 passed, 4 deselected`:
- `l6`: the late phone has no `turn`.
- `l9`: `vorstellen` is `None`.
- the 22 oracle cases pass, `desk-6-fertig` included (see above).

- [ ] **Step 3: Implement**

`room.py`:

```python
REPLAY_STEPS: dict[str, tuple[str, ...]] = {
    "scene_state": ("prologue", "feedback"), "release": ("prologue", "feedback"),
    "mic_off": ("prologue", "feedback"), "discussion_eval": ("sort",),
    "feedback_keywords": ("feedback",), "feedback_talk_share": ("feedback",),
}
REPLAY_TYPES = tuple(REPLAY_STEPS)
INTERVIEW_REPLAY = ("turn", "questions", "picked")    # kept while the step is None (the interview)
```

In `Table.__init__` add `self.interview_t0_ms: float | None = None`.

In `Table.handle_intent`, inside the loop, next to the `REPLAY_STEPS` line:

```python
                if typ in INTERVIEW_REPLAY and conn is None and self.wire.step is None:
                    self._replay[typ] = payload
                    if typ == "turn" and self.interview_t0_ms is None:
                        self.interview_t0_ms = self.room.wall_ms()
                if typ == "vorstellen" and conn is None:
                    self._replay["vorstellen_live"] = payload
```

In the step-change branch, keep only what belongs to the new step:

```python
            if self.wire.step != before:
                self._replay = {t: p for t, p in self._replay.items()
                                if t in REPLAY_STEPS and self.wire.step in REPLAY_STEPS[t]
                                or t in INTERVIEW_REPLAY and self.wire.step is None
                                or t == "vorstellen_live"}
                if self.wire.step is not None:
                    self.interview_t0_ms = None
```

In `_on_hello`, replace the replay loop with:

```python
            for typ in REPLAY_TYPES + INTERVIEW_REPLAY:
                if typ in self._replay:
                    self.emit_to(conn, typ, self._replay[typ], cause=cause)
```

`desk.py` `on_hello`, after `table.emit_to(conn, "seats", table.seats_payload())`:

```python
            for typ in REPLAY_TYPES + INTERVIEW_REPLAY:
                if typ in table._replay:
                    table.emit_to(conn, typ, table._replay[typ])
```

with `INTERVIEW_REPLAY, REPLAY_TYPES` added to the existing `from surfaces.inscribe_workshop.room import …` line of
`desk.py` (`desk.py:31`).

`desk.py` `state()`: compute the four fields and pass them to `desk_state_payload` instead of the constants:

```python
        seat = None
        if step == "feedback" and holder and holder.startswith(f"{nn}:P"):
            seat = int(holder[len(nn) + 2:])
        turn = table._replay.get("turn") or {}
        if step is None and turn.get("state") == "answering" and str(turn.get("person", "")).startswith("P"):
            seat = int(turn["person"][1:])
        live = table._replay.get("vorstellen_live")
        vorstellen = None
        if live:
            vorstellen = dict(live)
            seen = list(live.get("done") or []) + ([live["speaking"]] if live.get("speaking") else [])
            vorstellen["stt"] = {p: (f"STT ok ({table.intro_words[p]} words)"
                                     if table.intro_words.get(p, 0) > 0 else "no text") for p in seen}
            vorstellen["stt_tick"] = {p: "·" for p in seen}
        poster_title = table._replay.get("mic_off")
        poster = ({"status": "ok", "title": poster_title.get("title"), "title_notes": []}
                  if poster_title else {"status": None, "title": None, "title_notes": []})
```

Then, in the `desk_state_payload(...)` call:
- `interview_t0=table.interview_t0_ms`
- `vorstellen=vorstellen`
- `speaking_seat=seat`
- `poster=poster`

The "STT ok (N words)" and "no text" lines are the previous server's own wording, which the overview desk shows
verbatim (`gp-desk.js:1196-1200`). They are kept as the previous implementation had them. Name this in the PR body.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_checkpoint_messages.py surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py`
Expected: `52 passed`. Then the wide loop (it includes `tests/test_inscribe_workshop_desk.py`, which reads
`desk_state`; it stays green).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/room.py surfaces/inscribe_workshop/desk.py surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/checkpoint_messages.toml
git commit -s -m "fix(inscribe-workshop): hello replays the interview state; desk state fills intro, speaker, interview start and poster (#383)" -m "Reason: the previous hub replayed turn/questions/picked on connect and filled these desk fields; the port sent constants, so the overview desk's cards and badges stayed empty."
```

---

### Task 11: L-2 — the overview desk's cue sheet comes from the instance

**Files:**
- Modify: `surfaces/inscribe_workshop/strings.py` (append `render_cue_sheet_bytes`)
- Modify: `surfaces/inscribe_workshop/app.py:146-159` (`overview_file`), `:205-217` (`table_file`)
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:**
- Produces: `render_cue_sheet_bytes(static_dir: Path, instance) -> bytes`.
  - With the instance's `content/cue-sheet.json` it returns `export const CUE_SHEET = <json>;\n`.
  - Without one it returns the static `cue-sheet-data.js` unchanged (the template default, like the `strings.js`
    master).
  - Served for `/desk/cue-sheet-data.js` and `/table/<nn>/cue-sheet-data.js`.

- [ ] **Step 1: Write the failing test (append)**

```python
from fastapi.testclient import TestClient


def test_l2_the_cue_sheet_comes_from_the_instance(tmp_path):
    # kills the mutant "static cue sheet only" (today: the desk always shows the example's cue sheet)
    import shutil
    inst_dir = tmp_path / "inst"
    shutil.copytree(EXAMPLE, inst_dir)
    sheet = json.loads((inst_dir / "content" / "cue-sheet.json").read_text(encoding="utf-8"))
    sheet["title"] = "Another invented title"
    (inst_dir / "content" / "cue-sheet.json").write_text(json.dumps(sheet), encoding="utf-8")
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path / "run", tables=["01"],
                instance=instance_mod.load(inst_dir), token="t", base_url="http://x",
                log=lambda line: None)
    room.start()
    try:
        client = TestClient(create_app(room))
        body = client.get("/desk/cue-sheet-data.js").text
        assert body.startswith("export const CUE_SHEET = ") and "Another invented title" in body
        assert "Another invented title" in client.get("/table/01/cue-sheet-data.js").text
    finally:
        room.stop()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py -k l2`
Expected: `1 failed, 6 deselected` (the served file is the static example).

- [ ] **Step 3: Implement**

Append to `strings.py`:

```python
CUE_SHEET_CONTENT = "cue-sheet.json"
CUE_SHEET_STATIC = "cue-sheet-data.js"


def render_cue_sheet_bytes(static_dir: Path, instance: InstanceConfig | None = None) -> bytes:
    """The overview desk's cue sheet: the instance's `content/cue-sheet.json` as the module
    `gp-desk.js` imports, else the template's own example file unchanged. Raises `OSError` /
    `ValueError` for a missing static file or a broken instance file."""
    if instance is not None:
        try:
            path = instance.content(CUE_SHEET_CONTENT)
        except InstanceError:
            path = None
        if path is not None and path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("cues"), list):
                raise ValueError(f"{CUE_SHEET_CONTENT}: expected an object with a cues list")
            return (f"export const CUE_SHEET = {json.dumps(data, ensure_ascii=False, indent=2)};\n"
                    ).encode("utf-8")
    return (static_dir / CUE_SHEET_STATIC).read_bytes()
```

In `app.py`:
- `overview_file`: next to the `strings.js` branch, add the branch below;
- `table_file`: add the same branch for `rest == "cue-sheet-data.js"`.

```python
        if name == "cue-sheet-data.js":
            try:
                body = render_cue_sheet_bytes(static_dir, room.instance)
            except (OSError, ValueError) as e:
                room.log(f"desk: cue sheet failed: {type(e).__name__}")
                return _not_found()
            return _bytes_response(body, CTYPE["js"])
```

Also import `render_cue_sheet_bytes` from `surfaces.inscribe_workshop.strings`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py -k "l2 or desk_pages or static"`
Expected: `3 passed, 28 deselected`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_workshop/strings.py surfaces/inscribe_workshop/app.py surfaces/inscribe_workshop/tests/test_port_backs.py
git commit -s -m "fix(inscribe-workshop): overview desk reads the instance's cue sheet (#383)" -m "Reason: the cue list, countdown and planned minutes were a static example file; the instance's own cue sheet was never read, so the desk could not show an instance's content."
```

---

### Task 12: L-1 — the speak-queue hairline

**Files:**
- Modify: `stage/static/workshop/workshop.css:1334-1335`
- Test: `surfaces/inscribe_workshop/tests/test_port_backs.py` (append)

**Interfaces:** none.

- [ ] **Step 1: Write the failing test (append)**

```python
def test_l1_the_speak_queue_carries_no_top_rule_in_the_discussion():
    # kills the mutant "border-top reset dropped" (today: the earlier sort/setting rule wins, a hairline shows)
    import re
    css = (REPO / "stage" / "static" / "workshop" / "workshop.css").read_text(encoding="utf-8")
    rule = re.search(r"\.speak-queue, body\[data-step\] \.speak-queue \{([^}]*)\}", css)
    assert rule and "border-top: 0" in rule.group(1)
    border = css.index('body[data-step="sort"] .speak-queue, body[data-step="setting"] .speak-queue')
    assert rule.start() > border               # the reset comes later, same specificity: it wins
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py -k l1`
Expected: `1 failed, 7 deselected` (`assert rule and "border-top: 0" in …`).

- [ ] **Step 3: Implement**

In `stage/static/workshop/workshop.css`, the rule becomes:

```css
.speak-queue, body[data-step] .speak-queue { position: static; z-index: auto; background: none;
  border-top: 0; padding: 0; margin: 0; }
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_port_backs.py surfaces/design/tests surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py -k "l1 or skin or workshop or color"`
Expected: `39 passed, 35 deselected`. `test_no_hardcoded_colors` stays green: `0` is not a colour. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add stage/static/workshop/workshop.css surfaces/inscribe_workshop/tests/test_port_backs.py
git commit -s -m "fix(inscribe-workshop): no hairline above the speak queue in the discussion (#383)" -m "Reason: the export lost the previous skin's border reset, so the sort/setting rule drew a line the previous implementation did not."
```

---

### Task 13: Renderer — comparison mode, reference viewports, per-seat phones, overview desk

**Files:**
- Modify: `tools/design_gate/render_inscribe_workshop.py`
- Test: `tests/test_render_inscribe_workshop.py` (append)

**Interfaces:**
- Produces:
  - `COMPARE_VIEWPORTS = {"phone": ({"width": 390, "height": 844}, 2), "desk": ({"width": 1440, "height": 900}, 1),
    "god": ({"width": 1920, "height": 1080}, 1)}`
  - `Shot(state: str, surface: str, checkpoint: str, variant: str, path: Path)` (frozen dataclass; `surface` is the
    reference name `phone` / `desk` / `gp-desk`; `variant` is `seat<k>` / `tisch-01` / `base`; `path` is the
    viewport PNG)
  - `checkpoint_of(state: str, setup: Mapping) -> str`
  - `compare_setup(data: Mapping, state: str) -> dict` (the setup with `[compare.<state>]` merged)
  - `render_compare(out_dir: Path, instance_dir: Path, *, tables: list[str], states: list[str] | None = None,
    seats: Sequence[int] = (1, 2, 3, 4, 5), wait_ms: int = 13000, open_browser=_chromium) -> list[Shot]`
  (`open_browser` plays the role `render_states`' fifth parameter plays: a context manager yielding a browser)
- `render_states` (the plain design gate) is unchanged in behaviour. Both share `_render_one(browser, state, setup,
  *, instance, template, tables, viewport, dsf, path, wait_ms, serve) -> Path`. `serve` starts the uvicorn server
  thread; it is true only for the real `_chromium` (a test's fake browser has no server to wait for, exactly as
  `render_states` decides today by comparing its fifth parameter with `_chromium`).

- [ ] **Step 1: Write the failing tests (append)**

```python
def _viewport_browser(seen):
    @contextmanager
    def fake():
        class B:
            def new_page(self, viewport, device_scale_factor=1):
                seen.append(("page", viewport, device_scale_factor))
                return _Page(seen)
        yield B()
    return fake


def test_compare_uses_the_reference_viewports_and_seat_variants(tmp_path):
    # kills the mutants "phone at dsf 1", "desk at 1280x800", "god not drawn", "one seat only"
    seen: list = []
    shots = tool.render_compare(tmp_path, REPO / "instances" / "example-workshop",
                                tables=["01", "02"], states=["phone-2", "desk-2", "god-2"],
                                seats=(1, 2), wait_ms=0, open_browser=_viewport_browser(seen))
    pages = [s for s in seen if isinstance(s, tuple) and s[0] == "page"]
    assert ("page", {"width": 390, "height": 844}, 2) in pages
    assert ("page", {"width": 1440, "height": 900}, 1) in pages
    assert ("page", {"width": 1920, "height": 1080}, 1) in pages
    assert [(s.surface, s.checkpoint, s.variant) for s in shots] == [
        ("phone", "2", "seat1"), ("phone", "2", "seat2"), ("desk", "2", "tisch-01"), ("gp-desk", "2", "base")]


def test_compare_merges_the_compare_section_for_signed_god_states():
    data = tool.tomllib.loads(tool.STATES.read_text(encoding="utf-8"))
    merged = tool.compare_setup(data, "god-5")
    assert merged["others"] == "held" and merged["scenario_upto"] == "4"
    assert data["setup"]["god-5"].get("others") is None          # the signed setup itself is unchanged


def test_checkpoint_of_strips_the_page_prefix():
    assert tool.checkpoint_of("phone-5-nach-12", {}) == "5-nach-12"
    assert tool.checkpoint_of("god-1b-speak-P3", {}) == "1b-speak-P3"
    assert tool.checkpoint_of("desk-3", {"checkpoint": "3-ask"}) == "3-ask"


def test_the_plain_gate_still_skips_god_states(tmp_path):
    seen: list = []
    out = tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["god-2", "phone-2"],
                             0, _viewport_browser(seen))             # wait_ms, browser (positional)
    assert [p.name for p in out] == ["phone-2.png"]
```

Update the existing fake browsers in this file (four `def new_page(self, viewport):`) so `new_page` accepts
`device_scale_factor=1`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py`
Expected: `3 failed, 8 passed` (`AttributeError: module … has no attribute 'render_compare'` / `'compare_setup'` /
`'checkpoint_of'`). `test_the_plain_gate_still_skips_god_states` passes already: it guards today's behaviour through
the refactor.

- [ ] **Step 3: Implement**

In `render_inscribe_workshop.py`:

1. Add `from dataclasses import dataclass` to the imports at the top.
2. Replace `render_states` with `_render_one` plus a `render_states` that calls it (same output: `VIEWPORT` /
   `DESK_VIEWPORT`, dsf 1):

```python
def _render_one(browser, state: str, setup, *, instance, template, tables: list[str], viewport: dict,
                dsf: int, path: Path, wait_ms: int, serve: bool) -> Path:
    """One state in a fresh room and server: the page opened (before the cue moves when the
    table is seated), the state set up, the Allow tap, the poster line, the screenshot.
    `serve` is false for a test's fake browser (no server is started)."""
    import uvicorn

    from surfaces.inscribe_workshop.__main__ import setup_state
    from surfaces.inscribe_workshop.app import create_app
    from surfaces.inscribe_workshop.room import Room

    with tempfile.TemporaryDirectory(prefix="design-gate-phone-") as run:
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        room = Room(template=template, run_dir=Path(run), tables=tables, instance=instance,
                    token=TOKEN, base_url=base, log=lambda line: None)
        room.start()
        server = None
        try:
            server = uvicorn.Server(uvicorn.Config(create_app(room), host="127.0.0.1",
                                                   port=port, log_level="warning"))
            if serve:
                threading.Thread(target=server.run, daemon=True).start()
                while not server.started:
                    time.sleep(0.05)
            page = browser.new_page(viewport=dict(viewport), device_scale_factor=dsf)
            opened: list[str] = []

            def attach(url: str) -> None:
                # the interview turn is sent only to phones connected when it starts
                page.goto(url)
                page.wait_for_timeout(1000)
                opened.append(url)

            url = setup_state(room, template, setup, tables, base, attach=attach)
            if not opened:
                page.goto(url)
            page.wait_for_timeout(wait_ms)
            if setup.get("mic") == "allow":
                page.evaluate(ALLOW_MIC)
                page.wait_for_timeout(wait_ms)
            line = poster_resolution_line(page.evaluate(POSTER_PROBE))
            if line:
                print(f"{state}: {line}", flush=True)
            page.screenshot(path=str(path))
            page.close()
            print(f"wrote {path}", flush=True)
            return path
        finally:
            if server is not None:
                server.should_exit = True
            room.stop()
```

   `render_states` keeps its signature, its `data`/`wanted`/`instance`/`template` lines and its `with … as browser:`
   loop. Its loop body (`render_inscribe_workshop.py:95-136`) becomes one call, and its function-level imports
   shrink to `instance_mod`, `load_template`, `TEMPLATE_FORMAT`, `TEMPLATE_NAME` (the others moved into
   `_render_one`). `<fifth>` below is `render_states`' own fifth parameter, the browser context manager:

```python
        for state in wanted:
            written.append(_render_one(
                browser, state, data["setup"][state], instance=instance, template=template,
                tables=TABLES, viewport=DESK_VIEWPORT if state.startswith("desk-") else VIEWPORT,
                dsf=1, path=out_dir / f"{state}.png", wait_ms=wait_ms,
                serve=<fifth> is _chromium))
```

3. Add, after `render_states`:

```python
COMPARE_VIEWPORTS = {"phone": ({"width": 390, "height": 844}, 2),
                     "desk": ({"width": 1440, "height": 900}, 1),
                     "god": ({"width": 1920, "height": 1080}, 1)}
REFERENCE_SURFACE = {"phone": "phone", "desk": "desk", "god": "gp-desk"}
COMPARE_WAIT_MS = 13000      # longer than the longest page motion, so no shot is caught mid-fade


@dataclass(frozen=True)
class Shot:
    state: str
    surface: str
    checkpoint: str
    variant: str
    path: Path


def checkpoint_of(state: str, setup) -> str:
    return setup.get("checkpoint") or state.partition("-")[2]


def compare_setup(data, state: str) -> dict:
    return {**data["setup"][state], **(data.get("compare", {}).get(state) or {})}


def render_compare(out_dir: Path, instance_dir: Path, *, tables: list[str], states: list[str] | None = None,
                   seats=(1, 2, 3, 4, 5), wait_ms: int = COMPARE_WAIT_MS,
                   open_browser=_chromium) -> list[Shot]:
    """Every state (or `states`) under the reference capture conditions: the reference
    viewports, every phone state once per seat, the overview desk included."""
    from shared import instance as instance_mod
    from shared.templates import load_template
    from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME
    data = tomllib.loads(STATES.read_text(encoding="utf-8"))
    wanted = [s for s in data["states"] if not states or s in states]
    instance = instance_mod.load(instance_dir)
    template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
    out_dir.mkdir(parents=True, exist_ok=True)
    shots: list[Shot] = []
    with open_browser() as browser:
        for state in wanted:
            page = state.partition("-")[0]
            viewport, dsf = COMPARE_VIEWPORTS[page]
            setup = compare_setup(data, state)
            variants = ([(f"seat{k}", {**setup, "seat": k}) for k in seats] if page == "phone"
                        else [("tisch-01" if page == "desk" else "base", setup)])
            for variant, s in variants:
                path = out_dir / "new" / f"{state}__{variant}.png"
                path.parent.mkdir(parents=True, exist_ok=True)
                _render_one(browser, state, s, instance=instance, template=template, tables=tables,
                            viewport=viewport, dsf=dsf, path=path, wait_ms=wait_ms,
                            serve=open_browser is _chromium)
                shots.append(Shot(state, REFERENCE_SURFACE[page], checkpoint_of(state, s), variant, path))
    return shots
```

The reference variant name of the table desk is the literal `tisch-01` used by the reference file names. It is a
file-name key, not content.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py`
Expected: `11 passed`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add tools/design_gate/render_inscribe_workshop.py tests/test_render_inscribe_workshop.py
git commit -s -m "feat(design-gate): inscribe workshop comparison renders at the reference viewports (#383)" -m "Reason: the sign-off sheets must show the new surface at the same size, density and seat as the reference renders, overview desk included."
```

---

### Task 14: Renderer — capture the phone's inner scroll container

**Files:**
- Modify: `tools/design_gate/render_inscribe_workshop.py`
- Test: `tests/test_render_inscribe_workshop.py` (append)

**Interfaces:**
- Produces:
  - `scroll_offsets(scroll_height: int, client_height: int) -> list[int]`
  - `stitch(tiles: list[Path], *, client_height_px: int, last_visible_px: int, out: Path) -> Path`
  - `PROLOGUE_TEXT` (JS returning the prologue lines' text or null)
  - Phone shots gain a second image `…__<variant>__scroll.png`; `Shot` gains `scroll: Path | None = None` and
    `text: str | None = None`.

The viewport is never resized: a resize re-runs `fitPanelToScreen` and changes the scale (M§10). Instead, the
renderer scrolls `#page-scroll` by its own client height and screenshots the viewport each time. The last tile keeps
only the part that was not shown before.

- [ ] **Step 1: Write the failing tests (append)**

```python
def test_scroll_offsets_cover_the_whole_container():
    assert tool.scroll_offsets(800, 800) == [0]
    assert tool.scroll_offsets(2000, 800) == [0, 800, 1200]        # the last one is clamped to the end
    assert tool.scroll_offsets(0, 800) == [0]


def test_stitch_stacks_tiles_and_crops_the_overlap(tmp_path):
    from PIL import Image
    tiles = []
    for i, colour in enumerate(["red", "green", "blue"]):
        p = tmp_path / f"t{i}.png"
        Image.new("RGB", (10, 100), colour).save(p)
        tiles.append(p)
    out = tool.stitch(tiles, client_height_px=100, last_visible_px=40, out=tmp_path / "s.png")
    im = Image.open(out)
    assert im.size == (10, 240)
    assert im.getpixel((5, 239)) == (0, 0, 255)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py -k "scroll or stitch"`
Expected: `2 failed, 11 deselected` (`AttributeError … scroll_offsets` / `… stitch`).

- [ ] **Step 3: Implement**

```python
SCROLL_PROBE = """() => {
  const el = document.getElementById("page-scroll");
  return el ? {scrollHeight: el.scrollHeight, clientHeight: el.clientHeight} : null;
}"""
SCROLL_TO = """(y) => { const el = document.getElementById("page-scroll"); if (el) el.scrollTop = y; }"""
PROLOGUE_TEXT = """() => {
  const el = document.getElementById("prologue-lines");
  return el && el.offsetParent !== null ? el.innerText : null;
}"""


def scroll_offsets(scroll_height: int, client_height: int) -> list[int]:
    if client_height <= 0 or scroll_height <= client_height:
        return [0]
    offsets = list(range(0, scroll_height - client_height, client_height))
    offsets.append(scroll_height - client_height)
    return offsets


def stitch(tiles: list[Path], *, client_height_px: int, last_visible_px: int, out: Path) -> Path:
    from PIL import Image
    ims = [Image.open(t).convert("RGB") for t in tiles]
    width = ims[0].width
    parts = ims[:-1] + [ims[-1].crop((0, ims[-1].height - last_visible_px, width, ims[-1].height))]
    sheet = Image.new("RGB", (width, sum(p.height for p in parts)))
    y = 0
    for p in parts:
        sheet.paste(p, (0, y))
        y += p.height
    sheet.save(out)
    return out
```

The capture itself, used by `_render_one` for phone pages under `render_compare` only:

```python
def _capture_scroll(page, dsf: int, path: Path) -> tuple[Path | None, str | None]:
    """The phone's whole `#page-scroll`, tile by tile at the unchanged viewport, stitched next
    to `path` as `<stem>__scroll.png`; plus the prologue's text. (None, None) on a page
    without the container (or a test's fake page)."""
    probe = page.evaluate(SCROLL_PROBE)
    if not probe:
        return None, None
    offsets = scroll_offsets(int(probe["scrollHeight"]), int(probe["clientHeight"]))
    client_px = int(probe["clientHeight"]) * dsf
    with tempfile.TemporaryDirectory(prefix="design-gate-scroll-") as tmp:
        tiles = []
        for i, y in enumerate(offsets):
            page.evaluate(SCROLL_TO, y)
            page.wait_for_timeout(300)
            tile = Path(tmp) / f"{i}.png"
            page.screenshot(path=str(tile))
            tiles.append(tile)
        last = (offsets[-1] - offsets[-2]) * dsf if len(offsets) > 1 else client_px
        out = stitch(tiles, client_height_px=client_px, last_visible_px=last,
                     out=path.with_name(f"{path.stem}__scroll.png"))
    text = page.evaluate(PROLOGUE_TEXT)
    page.evaluate(SCROLL_TO, 0)
    return out, text
```

Wire it in:
- `Shot` gains `scroll: Path | None = None` and `text: str | None = None` (after `path`).
- `_render_one` gains `scroll: bool = False` and returns `tuple[Path, Path | None, str | None]`: after
  `page.screenshot(path=str(path))` it calls
  `scroll_path, text = _capture_scroll(page, dsf, path) if scroll else (None, None)` and returns
  `path, scroll_path, text`.
- `render_states` appends `_render_one(...)[0]`.
- `render_compare` calls `_, scroll, text = _render_one(..., serve=open_browser is _chromium, scroll=page == "phone")`
  and builds `Shot(state, REFERENCE_SURFACE[page], checkpoint_of(state, s), variant, path, scroll, text)`.

`ANNAHME` (needs Chromium, so checked only in Task 17, not in the replay): the pinned action zone sits outside
`#page-scroll` (`surfaces/inscribe_workshop/static/table.html:322-330`), so it repeats on every tile, and the tile is
the whole viewport, not the container. If the repetition hides content, crop each tile to the `#page-scroll` element
box (`el.getBoundingClientRect()` times dsf) before stitching. Decide on the first render and keep the decision in
the code with a comment.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py`
Expected: `13 passed`. Then the wide loop.

- [ ] **Step 5: Commit**

```bash
git add tools/design_gate/render_inscribe_workshop.py tests/test_render_inscribe_workshop.py
git commit -s -m "feat(design-gate): capture the phone's whole scroll container for comparison (#383)" -m "Reason: a full-page screenshot captures one screen of the phone; the prologue and the role story continue inside the scroll container."
```

---

### Task 15: Renderer — pair with the reference renders, write sheets and `pairs.json`

**Files:**
- Modify: `tools/design_gate/render_inscribe_workshop.py` (functions plus `main()` flags `--compare`, `--old`, `--tables`, `--seats`)
- Test: `tests/test_render_inscribe_workshop.py` (append)

**Interfaces:**
- Consumes: Task 13 `Shot`, Task 14 `scroll`/`text`.
- Produces:
  - `pair(manifest: dict, shots: list[Shot]) -> tuple[list[dict], list[dict]]` returns `(pairs, unpaired)`.
    - Each pair: `{surface, checkpoint, variant, original, new, new_scroll, state}`.
    - Each unpaired item: `{surface, checkpoint, variant, original, reason}`.
  - `side_by_side(original: Path, new: Path, header: str, out: Path, scroll: Path | None = None) -> Path`
  - `write_sheets(old_dir: Path, shots: list[Shot], out_dir: Path) -> int`. It writes the sheets and `pairs.json`
    and returns the exit code: 1 when a `phone`, `desk` or `gp-desk` original has no partner, 2 for a broken manifest,
    else 0.
  - The gated or out-of-scope reasons are constants:
    - `NO_COUNTERPART = {"feedback": "no counterpart surface (gate list G-19)"}`;
    - `OTHER_ISSUE = {"wall": "#382", "floor": "#382", "room": "#382", "results": "#381"}`.

- [ ] **Step 1: Write the failing tests (append)**

```python
def _manifest(*rows):
    return {"states": [{"surface": s, "state": c, "variant": v, "png": f"{s}/{c}__{v}.png",
                        "viewport": {"width": 1, "height": 1, "device_scale_factor": 1}} for s, c, v in rows]}


def test_pair_matches_surface_checkpoint_variant_and_lists_the_rest():
    shots = [tool.Shot("phone-3-ask", "phone", "3-ask", "seat1", Path("n.png"))]
    pairs, unpaired = tool.pair(_manifest(("phone", "3-ask", "seat1"), ("desk", "3-ask", "tisch-01"),
                                          ("feedback", "8", "seat1-phone"), ("wall", "8", "full")), shots)
    assert [(p["surface"], p["checkpoint"], p["variant"]) for p in pairs] == [("phone", "3-ask", "seat1")]
    reasons = {u["surface"]: u["reason"] for u in unpaired}
    assert reasons["desk"] == "no new render for this checkpoint"
    assert "G-19" in reasons["feedback"] and "#382" in reasons["wall"]


def test_write_sheets_exits_1_on_an_unpaired_desk_and_0_otherwise(tmp_path):
    from PIL import Image
    old = tmp_path / "old"
    for rel in ("phone/2__seat1.png", "desk/2__tisch-01.png"):
        (old / rel).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (20, 40), "white").save(old / rel)
    new = tmp_path / "n.png"
    Image.new("RGB", (20, 40), "black").save(new)
    (old / "manifest.json").write_text(tool.json.dumps(_manifest(("phone", "2", "seat1"),
                                                                 ("desk", "2", "tisch-01"))))
    shots = [tool.Shot("phone-2", "phone", "2", "seat1", new)]
    assert tool.write_sheets(old, shots, tmp_path / "out") == 1
    data = tool.json.loads((tmp_path / "out" / "pairs.json").read_text())
    assert len(data["pairs"]) == 1 and data["unpaired"][0]["surface"] == "desk"
    assert (tmp_path / "out" / "phone__2__seat1.png").is_file()
    shots.append(tool.Shot("desk-2", "desk", "2", "tisch-01", new))
    assert tool.write_sheets(old, shots, tmp_path / "out2") == 0


def test_side_by_side_puts_the_original_left_at_the_same_height(tmp_path):
    from PIL import Image
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("RGB", (100, 200), "white").save(a)
    Image.new("RGB", (50, 100), "black").save(b)
    out = tool.side_by_side(a, b, "phone · 3-ask · seat1", tmp_path / "s.png")
    im = Image.open(out)
    assert im.height > 200 and im.getpixel((10, im.height - 10)) == (255, 255, 255)


def test_a_broken_manifest_exits_2(tmp_path):
    (tmp_path / "manifest.json").write_text("{}")
    assert tool.write_sheets(tmp_path, [], tmp_path / "out") == 2
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py -k "pair or sheets or side_by_side or broken"`
Expected: `4 failed, 13 deselected` (`AttributeError … pair` / `… json` / `… side_by_side` / `… write_sheets`).

- [ ] **Step 3: Implement**

Add `import json` to the imports at the top (the tests use `tool.json`), then, before `main()`:

```python
COMPARED = ("phone", "desk", "gp-desk")
NO_COUNTERPART = {"feedback": "no counterpart surface (gate list G-19)"}
OTHER_ISSUE = {"wall": "#382", "floor": "#382", "room": "#382", "results": "#381"}
HEADER_H = 28


def pair(manifest: dict, shots: list[Shot]):
    by_key = {(s.surface, s.checkpoint, s.variant): s for s in shots}
    pairs, unpaired = [], []
    for row in manifest["states"]:
        key = (row["surface"], row["state"], row["variant"])
        item = {"surface": key[0], "checkpoint": key[1], "variant": key[2], "original": row["png"]}
        if key[0] in OTHER_ISSUE:
            unpaired.append({**item, "reason": f"out of scope, compared in {OTHER_ISSUE[key[0]]}"})
        elif key[0] in NO_COUNTERPART:
            unpaired.append({**item, "reason": NO_COUNTERPART[key[0]]})
        elif key in by_key:
            s = by_key[key]
            pairs.append({**item, "state": s.state, "new": str(s.path),
                          "new_scroll": str(s.scroll) if getattr(s, "scroll", None) else None,
                          "new_text": getattr(s, "text", None)})
        else:
            unpaired.append({**item, "reason": "no new render for this checkpoint"})
    return pairs, unpaired


def side_by_side(original: Path, new: Path, header: str, out: Path, scroll: Path | None = None) -> Path:
    from PIL import Image, ImageDraw
    left = Image.open(original).convert("RGB")
    h = left.height
    cols = [left] + [Image.open(p).convert("RGB") for p in ([new] + ([scroll] if scroll else []))]
    cols = [cols[0]] + [c.resize((max(1, round(c.width * h / c.height)), h)) if c is not cols[-1] or not scroll
                        else c.resize((max(1, round(c.width * (h * 3) / c.height)), h * 3)) for c in cols[1:]]
    height = max(c.height for c in cols) + HEADER_H
    sheet = Image.new("RGB", (sum(c.width for c in cols) + 8 * (len(cols) - 1), height), "#444")
    ImageDraw.Draw(sheet).text((6, 8), header, fill="white")
    x = 0
    for c in cols:
        sheet.paste(c, (x, HEADER_H))
        x += c.width + 8
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def write_sheets(old_dir: Path, shots: list[Shot], out_dir: Path) -> int:
    try:
        manifest = json.loads((old_dir / "manifest.json").read_text(encoding="utf-8"))
        rows = manifest["states"]
        if not all("png" in r and "viewport" in r for r in rows):
            raise KeyError("png/viewport")
    except (OSError, ValueError, KeyError) as e:
        print(f"reference manifest unusable: {e}", flush=True)
        return 2
    pairs, unpaired = pair(manifest, shots)
    for p in pairs:
        vp = next(r["viewport"] for r in rows if r["png"] == p["original"])
        header = (f"{p['surface']} · {p['checkpoint']} · {p['variant']} · original | new ({p['state']}) · "
                  f"{vp['width']}x{vp['height']} dsf {vp.get('device_scale_factor', 1)}")
        side_by_side(old_dir / p["original"], Path(p["new"]), header,
                     out_dir / f"{p['surface']}__{p['checkpoint']}__{p['variant']}.png",
                     scroll=Path(p["new_scroll"]) if p["new_scroll"] else None)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pairs.json").write_text(json.dumps({"pairs": pairs, "unpaired": unpaired}, indent=1),
                                        encoding="utf-8")
    missing = [u for u in unpaired if u["surface"] in COMPARED]
    for u in missing:
        print(f"UNPAIRED {u['surface']} {u['checkpoint']} {u['variant']}: {u['reason']}", flush=True)
    return 1 if missing else 0
```

The scroll column is drawn at three times the viewport height cap. It shows the whole container next to the reference
viewport. The header names both.

`main()` gains:

```python
    ap.add_argument("--compare", action="store_true", help="render every state under the reference conditions")
    ap.add_argument("--old", type=Path, help="reference render directory with its manifest.json (needs --compare)")
    ap.add_argument("--tables", default="01-03", help="table range for --compare, e.g. 01-08")
    ap.add_argument("--seats", default="1-5")
```

and, right after `a = ap.parse_args(argv)`, the `--compare` branch:

```python
    if a.compare:
        from surfaces.inscribe_workshop.links import parse_tables
        lo, _, hi = a.seats.partition("-")
        shots = render_compare(a.out, a.instance, tables=list(parse_tables(a.tables)), states=a.state,
                               seats=range(int(lo), int(hi or lo) + 1))
        if a.old:
            return write_sheets(a.old, shots, a.out / "sheets")
        if shots and not a.no_sheet:
            print(f"wrote {contact_sheet([s.path for s in shots], a.out / 'contact-sheet.png')}")
        return 0
```

The output directory default stays under the system temp directory.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q tests/test_render_inscribe_workshop.py`
Expected: `17 passed`. Then the wide loop, and `python3 -m tools.design_gate.render_inscribe_workshop --help` lists the four new flags.

- [ ] **Step 5: Commit**

```bash
git add tools/design_gate/render_inscribe_workshop.py tests/test_render_inscribe_workshop.py
git commit -s -m "feat(design-gate): original | new sheets and pairs.json for the inscribe workshop (#383)" -m "Reason: the sign-off needs one side-by-side sheet per checkpoint and surface and a list of every reference render without a partner."
```

---

### Task 16: Private instance override (in the private instance repository, never here)

**Files (all under `$PRIVATE_INSTANCE`, the private instance repository; the build card has its path):**
- Modify: `$PRIVATE_INSTANCE/instance.toml`
- Create:
  - `$PRIVATE_INSTANCE/content/strings.override.json`
  - `$PRIVATE_INSTANCE/content/external-display/strings.json`
  - `$PRIVATE_INSTANCE/content/external-display/layout.json`
  - `$PRIVATE_INSTANCE/content/cue-sheet.json`
  - `$PRIVATE_INSTANCE/content/object_icons.json`
  - `$PRIVATE_INSTANCE/fixtures/one-day.json`
  - `$PRIVATE_INSTANCE/fixtures/workshop-speech.json`

**Interfaces:**
- Consumes:
  - the launcher's instance shape (M§9);
  - the speech-fixture keys of Task 2;
  - the scenario format of `surfaces/external_display/scenario.py:12-13`;
  - the reference run's recorded frames and scripted lines (private reference material).

- [ ] **Step 1: Branch in the private repository**

Run: `git -C "$PRIVATE_INSTANCE" switch -c <build-card-branch-name>`
Expected: `Switched to a new branch '<build-card-branch-name>'`

(The build card replaces `$PRIVATE_INSTANCE` and the branch name with its real values. Its run rules may forbid
`git -C`; then it uses the merge-check helper its rules name.)

- [ ] **Step 2: Write the instance shape**

Transcribe the content files the private repository already holds into the shape the launcher reads:
- `instance.toml` gains:
  - `[template] name = "inscribe", format = "workshop"`;
  - `[blocks.intro-round]` with `persons`, `per_person_s`, `icons` and one `[[blocks.intro-round.roles]]` per role
    (id, short, given, seat_order, object, bio, story, points — every point of the roles file, none dropped);
  - `[blocks.interview-round]` with `language`, `start_from_desk = true`, `icons`, the roles (id, short, given,
    seat_order, object) and `[blocks.interview-round.questions]` (the questions file, including its per-role pools
    under `roles`);
  - `[blocks.setting-round] questions = [...]` (the setting questions file);
  - `[blocks.timer] items = [{phase, minutes}, ...]`, from the cue sheet's minutes.
- `content/strings.override.json`: per language, every string key whose reference wording differs from the template
  (frame header, assistant name, domain, W-question intro, the feedback-card logo). Keys from M§2.1 K-1/K-2.
- `content/external-display/strings.json` and `layout.json`: the cue-2/4/7 room-mode words, sentences and icons, and
  the cue table that sets the room modes (cues 2, 4, 7). If #382's private branch already wrote them, reuse that
  branch's files; do not write a second copy.
- `content/cue-sheet.json`: the reference cue sheet in the shape of `instances/example-workshop/content/cue-sheet.json`.
- `fixtures/one-day.json`: per cue 5-9 and table, the payloads the reference run's frames carried:
  - `condense:discussion` from `discussion_eval`;
  - `write-text:scene_state` from `scene_state`;
  - `poster:<nn>` from `release`/`mic_off` plus the poster PNG path;
  - `feedback-round:status` from `feedback_keywords`;
  - `talk:feedback` from `feedback_talk_share`.
  Tables `01`-`08`.
- `fixtures/workshop-speech.json`: every key of Task 2, from the reference run's scripted interview, discussion and
  prologue lines and their recorded outputs. Notes go in as `capture-bullets` `block_output`, confirmed terms as
  `words-confirmed` intents.

- [ ] **Step 3: Check that the launcher accepts it**

Run: `python3 -m shared.instance check "$PRIVATE_INSTANCE"`
Expected: `ok`

Run: `python3 -m pytest -q surfaces/inscribe_workshop/tests/test_speech_fixture.py`
Expected: all pass. This checks the public loader only. Next, load the private fixture once.

Run: `python3 -c "from shared import instance as i; from surfaces.inscribe_workshop import speech_fixture as s; f = s.load(i.load('$PRIVATE_INSTANCE')); print(sorted(f.entries))"`
Expected: the eight keys of Task 2.

- [ ] **Step 4: Commit in the private repository**

```bash
git -C "$PRIVATE_INSTANCE" add instance.toml content fixtures
git -C "$PRIVATE_INSTANCE" commit -s -m "Instance shape for the new workshop launcher and the comparison fixtures" -m "Reason: the 1:1 comparison renders the new surface with the reference content."
```

Nothing from this task is added to the public repository. `git status` in the public worktree shows no change from
this task.

---

### Task 17: Acceptance run — sheets against the private instance

**Files:** none in the repository. Sheets go under the system temp directory.

- [ ] **Step 1: Render and pair**

Run: `python3 -m tools.design_gate.render_inscribe_workshop "$(mktemp -d)/inscribe-383" --instance "$PRIVATE_INSTANCE" --compare --tables 01-08 --old "<reference render directory>"`
Expected:
- the last line is `wrote …/sheets/pairs.json`, and the exit code is 0;
- every reference `phone`, `desk` and `gp-desk` render is paired;
- the `feedback` renders are listed as unpaired with reason G-19;
- `wall`, `floor`, `room` and `results` are listed as out of scope.

- [ ] **Step 2: Check every sheet against M§6**

For each sheet, every element of the reference column listed in M§6 must be in the new column, unless it is on the
gate list. Check these in particular:
- `0b-login` vs `0b` (G-3);
- `3-ask` (seat 1 as the asker);
- `3-answer` and `3-listen` (transcript lines, L-3);
- `3-terms` (terms, L-5);
- `5` (no W-answers yet);
- `6` (placeholder poster);
- `6-fertig` (compare `new_text` in `pairs.json` with the reference prologue lines);
- `8` (empty body);
- `8-queue` ("you are next");
- the desk frames ("seat already taken").

For every remaining difference, write one line under "Sheet findings":
- either it is a new port loss: open a follow-up task in this PR, test-first like Tasks 6-12;
- or it is deliberate: add it to the gate list.

Then render the three god states whose fixture changes their look, with and without the compare section:
`--state god-5 --state god-6 --state god-8`. Record in the PR whether the signed references (rendered without
`[compare.*]`) correspond to checkpoint `5`/`6`/`8` or to `5-nach-12`/`6-fertig`/`8-graph`. Never change their
reference.

- [ ] **Step 3: Attach**

Attach the sheets and `pairs.json` to issue #383 (the build card's own upload route). Never commit them. Post one
comment that lists the gate items still open, so the maintainer can answer them before the sign-off #81.

---

### Task 18: Final checks

- [ ] **Step 1: Full suite**

Run: `python3 -m pytest -q`
Expected: `… passed` with no failures (skips only for optional backends).

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py`
Expected: clean (exit 0, no finding).

- [ ] **Step 3: Hygiene grep on everything this PR adds or changes**

Run: `git diff --name-only origin/main...HEAD`
Then run, over the listed files, the hygiene grep that the build card's body gives: internal task ids, internal tool
names, absolute host paths, and the names of the reference instance.
Expected: no output. Also confirm that no file contains a word of the reference instance's content; Task 16 wrote it
only to `$PRIVATE_INSTANCE`.

- [ ] **Step 4: Reference images untouched**

Run: `git diff --stat origin/main...HEAD -- surfaces/inscribe_workshop/reference`
Expected: no output.

- [ ] **Step 5: Commit any fix from Steps 1-4, then hand over**

The PR body states:
- what changed: states, port-backs and the comparison tool;
- the gate list with its recommendations;
- the conflict with AGENTS.md rule 11 (G-9);
- the kept "STT ok (N words)" wording (Task 10);
- `Closes #383`.

No internal ids.


---

## Replay (planner check)

Every task from 1 to 15 was replayed in a detached scratch worktree of plan commit `4cea664b` (removed afterwards):
each task's test blocks first, its `Run:` command (RED), then its implementation blocks, its `Run:` command again
(GREEN), then the loop command. From Task 6 on, the wide loop (Coder loop) ran instead of the loop command; it
contains the loop command. Tasks 16 and 17 need the private instance and Chromium and are not part of the replay.
The numbers below are the pytest summary lines of those runs. Where the replay found a mismatch, the plan text above
is already corrected; the "RED as expected" column says what the plan at `4cea664b` had wrong.

Loop command before Task 1: `88 passed`.

| task | RED as expected | GREEN | existing tests broken and how fixed | plan sha replayed |
|---|---|---|---|---|
| 1 | yes: collection error `ModuleNotFoundError … state_script` | `16 passed`; loop `104 passed` | none | `4cea664b` |
| 2 | no: the error is `ImportError: cannot import name 'speech_fixture'`, not `ModuleNotFoundError`; Expected fixed | `12 passed`; loop `116 passed` | none | `4cea664b` |
| 3 | no: `4 failed, 18 passed` (mic-pending and `scenario_upto` tests passed before the code); both tests tightened, then `6 failed, 16 passed` | `29 passed` (22 + 7 render); loop `122 passed` | none | `4cea664b` |
| 4 | partly: states test `1 failed`, but the plan's single `-k states_toml` deselected all 7 render tests; split into two commands: `1 failed` and `1 failed, 6 passed` | `41 passed, 1 skipped`; loop `122 passed` | `tests/test_inscribe_workshop_setup_state.py`: 3 failed (`[1, 2, 3, 4, 5] == []` twice, `'ready' == 'answering'`), outside the loop command, found by the wide set after Task 6; fixed by Step 3b (inline setups), then `12 passed` (measured with Tasks 4-6 applied) | `4cea664b` |
| 5 | n/a (baseline, green by design) | `21 passed`; loop `143 passed` | none | `4cea664b` |
| 6 | yes: `6 failed, 16 passed` | `1 failed, 45 passed` without the test update (`assert 3 == 1`), `46 passed` with Step 3b; loop `144 passed` | `test_capture_bullets_block_output_reaches_the_phone`: now filtered to `bullets_live`, order `words` before `bullets_live` asserted (Step 3b); `test_final_reaches_raw_transcript_before_blocks` and `surfaces/inscribe_production/tests` unaffected (the wide set without the loop files: `3 failed, 311 passed`, the 3 being Task 4's) | `4cea664b` |
| 7 | partly: the plan's `-k l5` deselected the oracle (`1 failed, 22 deselected`); one `-k "l5 or phone-3-terms"`: `2 failed, 21 deselected` | `23 passed, 24 deselected`; wide `1 failed, 458 passed` with an exact-list version of the Task 6 update; after loosening it to the order check `test_inscribe_workshop_surface.py`: `24 passed` | the Task 6 update (first written with the exact type list) broke on the added `terms` frame; Task 6 Step 3b now asserts order only | `4cea664b` |
| 8 | no: two `-k` flags, the last won, the l7 test was deselected (`1 failed, 4 passed, 19 deselected`); one `-k "l7 or phone-3"`: `2 failed, 4 passed, 18 deselected` | `24 passed`; wide `460 passed` | none | `4cea664b` |
| 9 | yes: `1 failed, 3 deselected` | `28 passed`; wide `461 passed` | none | `4cea664b` |
| 10 | partly: l6 and l9 fail as written (`2 failed, 22 passed, 4 deselected`), but the oracle `desk-6-fertig` passes already (received live); the poster payload needed `artefact` | `52 passed`; wide `464 passed` | none | `4cea664b` |
| 11 | yes: `1 failed, 6 deselected` | `3 passed, 28 deselected`; wide `465 passed` | none | `4cea664b` |
| 12 | yes: `1 failed, 7 deselected` (rule at `workshop.css:1334-1335`, not `1333-1334`) | `39 passed, 35 deselected`; wide `466 passed` | none | `4cea664b` |
| 13 | partly: `3 failed, 8 passed` (the plain-gate test is a guard and passes); `_render_one` needed a `serve` flag the prose did not name | `11 passed`; wide `470 passed` | none (the four fake `new_page`s take `device_scale_factor`) | `4cea664b` |
| 14 | yes: `2 failed, 11 deselected` | `13 passed`; wide `472 passed` | none | `4cea664b` |
| 15 | yes: `4 failed, 13 deselected` | `17 passed`; wide plus `tests/test_reference_diff.py tests/test_design_reference_guard.py`: `486 passed, 1 skipped`; `tests/test_external_display.py surfaces/external_display/tests surfaces/guest_view/tests`: `98 passed`; `--help` lists the new flags | none | `4cea664b` |

Not replayed: the Task 4 interview-rotation check and the Task 14 action-zone crop decision (both need a real
browser; Task 17), and Tasks 16-18.
