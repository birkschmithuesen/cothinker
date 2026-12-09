# Parity harness (issue #384) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a harness that drives one scripted workshop scenario against the original build and the port, records per step and per surface the visible state as named facts, the server<->surface events and a screenshot, and diffs the two sides in the vocabulary of a reviewed state matrix.

**Architecture:** Part A is a self-contained state matrix in `docs/parity/`, and it fixes the vocabulary: row ids, fact names, event names, triggers with `original:<path>:<line>` evidence and pinning tests. Part B builds the public runner in `tools/parity/`. Each target (the port here; the original as a private plugin) runs a TOML scenario in its own process and writes a vocabulary snapshot. An offline diff then compares two snapshots and writes a public-safe report. Part C adds the test-port list and the generic reproduce check here, and the original targets and the recorded-run reproduction in the private instance repository.

**Tech Stack:** Python 3.11 (stdlib `tomllib`, `dataclasses`, `socket`, `threading`), pytest, Playwright (Chromium, sync API), Pillow via `tools/design_gate/reference_diff.py`, `websockets`, uvicorn + the port's FastAPI apps.

Design: `docs/superpowers/specs/2026-12-09-parity-harness-design.md` (cited **D §n**). Measurements: `docs/superpowers/specs/2026-12-09-parity-harness-measurements.md` (cited **M §n**).

## Global Constraints

- English in every file, identifier, comment, commit message and PR text (AGENTS.md rule 8).
- Every commit is made with `git commit -s` under the project's bot identity `Robo` and its GitHub noreply address, which the operator's shell sets. The body ends with `Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)`, followed by the sign-off trailer.
- No committed file, branch name or commit message may contain: a task id (`t_` + 8 hex), the two words the final hygiene grep spells as `fac[t]ory` and `arch[i]ve`, a volume or home path, a city, venue, event, instance or person name. Say "the original build", "the private instance repository", "the original content". Python keyword arguments that contain one of these words are not written in new code. The port target uses `Room(open_stt=...)`, which takes a whole session.
- Public reports and public files carry structure only: ids, fact names, booleans, counts, classes, lengths and hashes of text. They never carry original text, names or images (D §9).
- The public repository must work and test green without the private one. The original target is an optional plugin, found only through `--plugin PATH` or the environment variable `PARITY_PLUGIN_PATH`; if it is absent, the run skips and never fails. Public tests never start the original build.
- New public tests skip cleanly when Playwright or Chromium is absent. Use the idiom of `surfaces/inscribe_production/tests/conftest.py:38-51`: `pytest.importorskip("playwright.sync_api")`, then `pytest.skip(f"chromium unavailable: {exc}")`.
- Public test command: `python3 -m pytest -q` (only targeted test paths while iterating; the full suite runs once at the end of each part).
- Private test command: `python3.11 -m pytest -q reference-rig/tests`, run in the private instance repository with the rig's two environment variables (show worktree, source repository) pointing at an existing checkout of the original at `2da3bf02` (measured: 109 passed, M §2.3).
- Every safety rule has its own test, and that test fails when only its rule is removed. Validators return the set of failed rule ids, and tests assert the exact set.
- Surfaces never get colour, font or size literals (AGENTS.md rule 11). The harness adds no surface code.
- Agents never push or open PRs themselves. The calling shell pushes. "Open PR" below means: the branch is ready, and its PR body text is in the task.

## Parts, repositories and branches

| part | repository | base | branch | PR |
|---|---|---|---|---|
| A state matrix | public (this repository) | `origin/main` | `384-parity-state-matrix` | yes: "Parity state matrix (part of #384)", draft until Task A9 |
| A0 decision record | public | `origin/main` | `384-adr-parity-harness` | yes, its own PR (AGENTS.md rule 3); it does not block A, B or C |
| B runner, fakes, port target, diff, report | public | `origin/main` after A is merged | `384-parity-runner` | yes: "Parity runner, port target and behaviour diff (part of #384)" |
| C-public test-port list + reproduce check | public | `origin/main` after B is merged (a `ported` verdict names scenario ids from B15) | `384-parity-test-port` | yes: "Parity test-port list and recorded-run check (closes #384 together with C-private)" |
| C-private original targets, recorded-run reproduction, first report | the private instance repository | its rig v2 branch head | `parity-original-target` | no public PR. The maintainer merges it in the private repository. Its structure-only report is attached to #384 |

## File map

Part A (public):
- `docs/parity/state-matrix.toml`: matrix head (schema, origins, surfaces, events, include list).
- `docs/parity/matrix/{phone,tdesk,odesk,wall,floor,room,results,feedback,group,monitor,ticker}.toml`: facts and rows per surface.
- `docs/parity/original-test-modules.txt`: the 259 workshop modules plus 47 interview modules. Names only.
- `docs/parity/state-matrix.md`: generated twin.
- `docs/parity/README.md`: how to read and cite the matrix.
- `tools/parity/__init__.py`, `tools/parity/matrix.py`, `tools/parity/matrix_md.py`, `tools/parity/__main__.py`.
- `tests/test_parity_matrix.py`, `tests/test_parity_matrix_rows.py`, `tests/test_parity_matrix_evidence.py`.

Part A0 (public): `docs/adr/0034-parity-harness-vocabulary-and-private-original.md`, `docs/adr/README.md`.

Part B (public):
- `tools/parity/scenario.py`, `vocab.py`, `rows.py`, `target.py`, `plugins.py`, `netguard.py`, `extract.py`, `runner.py`, `probes.py`, `extract_common.py`, `extract_port.py`, `normalise.py`, `diff.py`, `report.py`, `coverage.py`, `accept.py`.
- `tools/parity/fakes/__init__.py`, `fakes/mic_shim.js`, `fakes/scripted_stt.py`, `fakes/port_seat.py`.
- `tools/parity/targets/__init__.py`, `targets/port_stack.py`, `targets/port.py`, `targets/port_production.py`.
- `tools/parity/scenarios/*.toml`, `tools/parity/fixtures/speech.toml`.
- `docs/parity/accepted.toml`, `docs/parity/chains.toml`.
- Tests `tests/test_parity_*.py`.

Part C-public: `tools/parity/test_port.py`, `tools/parity/reproduce.py`, `docs/parity/test-port.toml`, `docs/parity/test-port.md`, `tests/test_parity_test_port.py`, `tests/test_parity_reproduce.py`.

Part C-private (the private instance repository): `reference-rig/parity/__init__.py`, `rig.py`, `rig_normalise.py`, `parity_plugin.py`, `original_target.py`, `extract_original.py`, `interview_target.py`, `scenarios/reference-run.toml`; tests `reference-rig/tests/test_parity_original.py`, `reference-rig/tests/test_parity_reproduce_smoke.py`.

---

# Part A: the state matrix (own branch, own PR, first)

Start: `git fetch origin` then `git switch -c 384-parity-state-matrix origin/main`.

Part A depends on nothing in B or C. It fixes the vocabulary (D §4) that the five port chains cite.

### Task A1: matrix loader, validator and the module list

**Files:**
- Create: `tools/parity/__init__.py`
- Create: `tools/parity/matrix.py`
- Create: `docs/parity/state-matrix.toml`
- Create: `docs/parity/original-test-modules.txt`
- Test: `tests/test_parity_matrix.py`

**Interfaces:**
- Produces: `tools.parity.matrix.load(head: Path = DEFAULT_HEAD) -> dict` with keys `schema, origins, surfaces, events, facts, rows, modules`. `facts` maps a name to a dict with `surface`. `rows` is a list of dicts with `surface`. `modules` is the set of module names from the list file.
- Produces: `tools.parity.matrix.validate(doc: dict) -> set[str]`, `value_allowed(fact: dict, value) -> bool`, constants `SCHEMA`, `SURFACES`, `ROW_ID`, `EVIDENCE`, `ACCEPTANCE_SCENARIOS`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_matrix.py
"""Schema rules of the parity state matrix (issue #384). Each rule has one test whose
broken matrix breaks exactly that rule, so removing the rule fails exactly that test."""
import copy

import pytest

from tools.parity import matrix


def minimal() -> dict:
    return {
        "schema": matrix.SCHEMA,
        "origins": {"workshop": {"title": "the original workshop build", "commit": "2da3bf02"}},
        "surfaces": {"phone": {"title": "seat phone", "origin": "workshop", "port": "x"}},
        "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s", "says": "s",
                                     "evidence": ["original:workshop/hub.py:1"]}},
        "facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"],
                                  "says": "s", "evidence": ["original:workshop/static/table.js:1956-1964"]},
                  "phone.turns": {"surface": "phone", "type": "count", "says": "s",
                                  "evidence": ["original:workshop/hub.py:2"]}},
        "rows": [{"id": "M-phone-panel-board", "surface": "phone", "state": "board",
                  "when": {"phone.panel": "board"}, "trigger": "seat known, turn ready",
                  "evidence": ["original:workshop/static/table.js:1841"], "pinned_by": ["table_login_mic"]}],
        "modules": {"table_login_mic"},
    }


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


def _second_row(doc, **over):
    row = dict(doc["rows"][0], id="M-phone-panel-now", when={"phone.panel": "now"})
    row.update(over)
    doc["rows"].append(row)


CASES = [
    ("R-schema", broken(lambda d: d.update(schema="x/1"))),
    ("R-surface-known", broken(lambda d: d["surfaces"].update(xyz={"title": "t", "origin": "workshop"}))),
    ("R-origin", broken(lambda d: d["surfaces"]["phone"].update(origin="nope"))),
    ("R-fact-type", broken(lambda d: d["facts"]["phone.turns"].update(type="float"))),
    ("R-event-dir", broken(lambda d: d["events"]["ev.seat.hello"].update(dir="up"))),
    ("R-id-grammar", broken(lambda d: d["rows"][0].update(id="M-wall-panel-board"))),
    ("R-id-unique", broken(lambda d: _second_row(d, id="M-phone-panel-board"))),
    ("R-when-nonempty", broken(lambda d: d["rows"][0].update(when={}))),
    ("R-fact-declared", broken(lambda d: d["rows"][0].update(when={"phone.nope": "board"}))),
    ("R-value-allowed", broken(lambda d: d["rows"][0].update(when={"phone.panel": "zzz"}))),
    ("R-evidence", broken(lambda d: d["rows"][0].update(evidence=["table.js:1"]))),
    ("R-trigger", broken(lambda d: d["rows"][0].update(trigger=""))),
    ("R-pinned", broken(lambda d: d["rows"][0].update(pinned_by=[]))),
    ("R-pin-known", broken(lambda d: d["rows"][0].update(pinned_by=["no_such_module"]))),
    ("R-when-distinct", broken(lambda d: _second_row(d, when={"phone.panel": "board"}))),
]


def test_minimal_matrix_is_valid():
    assert matrix.validate(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert matrix.validate(make()) == {rule}


def test_unpinned_reason_replaces_pins():
    doc = minimal()
    doc["rows"][0].update(pinned_by=[], unpinned="branch has no original test")
    assert matrix.validate(doc) == set()


def test_acceptance_scenario_ids_count_as_pins():
    doc = minimal()
    doc["rows"][0].update(pinned_by=["intro-06-late-joiner"])
    assert matrix.validate(doc) == set()


def test_count_and_text_predicates():
    f = {"type": "count"}
    assert matrix.value_allowed(f, ">=1") and matrix.value_allowed(f, "==0")
    assert not matrix.value_allowed(f, "1")
    assert matrix.value_allowed({"type": "text"}, "present")
    assert not matrix.value_allowed({"type": "text"}, "hello")
    assert matrix.value_allowed({"type": "bool"}, True) and not matrix.value_allowed({"type": "bool"}, "true")


def test_real_matrix_is_valid():
    doc = matrix.load()
    assert matrix.validate(doc) == set()
    assert set(doc["surfaces"]) == set(matrix.SURFACES)


def test_module_list_counts():
    doc = matrix.load()
    workshop = [m for m in doc["modules"] if not m.startswith("interview:")]
    interview = [m for m in doc["modules"] if m.startswith("interview:")]
    assert (len(workshop), len(interview)) == (259, 47)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix.py`
Expected: collection error `ModuleNotFoundError: No module named 'tools.parity'`.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/__init__.py
"""Parity harness (issue #384): drive one scenario against the original build and the port,
record visible state in the state matrix's vocabulary, and diff the two sides."""
```

```python
# tools/parity/matrix.py
"""The parity state matrix: load the head file plus its per-surface files, and validate.

`load` merges `docs/parity/state-matrix.toml` and the files it includes into one dict:
{schema, origins, surfaces, events, facts: {name: {..., surface}}, rows: [{..., surface}],
modules: set of original test module names}. `validate` returns the ids of the failed
rules; an empty set means valid (design section 4.5)."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SCHEMA = "cothinker-parity-matrix/1"
SURFACES = ("phone", "tdesk", "odesk", "wall", "floor", "room", "results", "feedback",
            "group", "monitor", "ticker")
FACT_TYPES = ("enum", "bool", "count", "text")
EVENT_DIRS = ("s2c", "c2s", "poll")
ROW_ID = re.compile(r"^M-(%s)-[a-z0-9]+(-[a-z0-9]+)*$" % "|".join(SURFACES))
EVIDENCE = re.compile(r"^original:[A-Za-z0-9_./-]+:\d+(-\d+)?$")
COUNT_PRED = re.compile(r"^(>=|==)\d+$")
# the original's four acceptance scenarios (M section 4); valid as pins next to module names
ACCEPTANCE_SCENARIOS = frozenset({"intro-06-late-joiner", "live-02-turn-timeout",
                                  "speakers-09-unknown-voice", "faults-19c-stt-reconnect"})
DOCS = Path(__file__).resolve().parents[2] / "docs" / "parity"
DEFAULT_HEAD = DOCS / "state-matrix.toml"
MODULES = DOCS / "original-test-modules.txt"


def read_modules(path: Path = MODULES) -> set[str]:
    """Workshop module names as they are; interview modules prefixed `interview:`
    (the lines after the `# interview` header)."""
    names, prefix = set(), ""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line == "# interview":
            prefix = "interview:"
        elif line and not line.startswith("#"):
            names.add(prefix + line)
    return names


def load(head: Path = DEFAULT_HEAD) -> dict:
    head = Path(head)
    doc = tomllib.loads(head.read_text(encoding="utf-8"))
    facts: dict[str, dict] = {}
    rows: list[dict] = []
    for rel in doc.get("include", []):
        part = tomllib.loads((head.parent / rel).read_text(encoding="utf-8"))
        surface = part.get("surface")
        for name, fact in part.get("facts", {}).items():
            facts[name] = {"surface": surface, **fact}
        for row in part.get("rows", []):
            rows.append({"surface": surface, **row})
    return {"schema": doc.get("schema"), "origins": doc.get("origins", {}),
            "surfaces": doc.get("surfaces", {}), "events": doc.get("events", {}),
            "facts": facts, "rows": rows, "modules": read_modules(head.parent / MODULES.name)}


def value_allowed(fact: dict, value) -> bool:
    kind = fact.get("type")
    if kind == "enum":
        return isinstance(value, str) and value in fact.get("values", [])
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "count":
        return isinstance(value, str) and bool(COUNT_PRED.match(value))
    if kind == "text":
        return value in ("present", "absent")
    return False


def _evidence_ok(item: dict) -> bool:
    ev = item.get("evidence") or []
    return bool(ev) and all(isinstance(e, str) and EVIDENCE.match(e) for e in ev)


def _pin_known(pin: str, modules: set[str]) -> bool:
    return pin in modules or pin in ACCEPTANCE_SCENARIOS


def validate(doc: dict) -> set[str]:
    failed: set[str] = set()
    if doc.get("schema") != SCHEMA:
        failed.add("R-schema")
    surfaces, origins = doc.get("surfaces", {}), doc.get("origins", {})
    facts, modules = doc.get("facts", {}), doc.get("modules", set())
    for key, s in surfaces.items():
        if key not in SURFACES:
            failed.add("R-surface-known")
        if s.get("origin") not in origins:
            failed.add("R-origin")

    def known(surface) -> bool:
        return surface in SURFACES and surface in surfaces

    for f in facts.values():
        if not known(f.get("surface")):
            failed.add("R-surface-known")
        if f.get("type") not in FACT_TYPES or (f.get("type") == "enum" and not f.get("values")):
            failed.add("R-fact-type")
        if not _evidence_ok(f):
            failed.add("R-evidence")
    for e in doc.get("events", {}).values():
        if not known(e.get("surface")):
            failed.add("R-surface-known")
        if e.get("dir") not in EVENT_DIRS:
            failed.add("R-event-dir")
        if not _evidence_ok(e):
            failed.add("R-evidence")
    seen: set[str] = set()
    whens: set[tuple] = set()
    for row in doc.get("rows", []):
        rid, surface = row.get("id", ""), row.get("surface")
        if not known(surface):
            failed.add("R-surface-known")
        m = ROW_ID.match(rid)
        if not m or m.group(1) != surface:
            failed.add("R-id-grammar")
        if rid in seen:
            failed.add("R-id-unique")
        seen.add(rid)
        when = row.get("when") or {}
        if not when:
            failed.add("R-when-nonempty")
        for name, value in when.items():
            fact = facts.get(name)
            if fact is None or fact.get("surface") != surface:
                failed.add("R-fact-declared")
            elif not value_allowed(fact, value):
                failed.add("R-value-allowed")
        if not _evidence_ok(row):
            failed.add("R-evidence")
        if not str(row.get("trigger", "")).strip() or not str(row.get("state", "")).strip():
            failed.add("R-trigger")
        pins = row.get("pinned_by") or []
        if not pins and not str(row.get("unpinned", "")).strip():
            failed.add("R-pinned")
        if any(not _pin_known(p, modules) for p in pins):
            failed.add("R-pin-known")
        if not row.get("retired") and when:
            key = (surface, tuple(sorted((k, repr(v)) for k, v in when.items())))
            if key in whens:
                failed.add("R-when-distinct")
            whens.add(key)
    return failed
```

Interview pins are written in rows with the `interview:` prefix (for example `interview:web_ticker`), so `_pin_known` matches the set from `read_modules`.

```toml
# docs/parity/state-matrix.toml
# Parity state matrix (issue #384): the head. One file per surface under matrix/.
# Rows hold ids, identifiers from the original's code, counts and conditions only --
# never text of the original content.
schema = "cothinker-parity-matrix/1"
include = []

[origins.workshop]
title = "the original workshop build"
commit = "2da3bf02"

[origins.interview]
title = "the interview-theater build, original of the InScribe Production surfaces"
commit = "a4485ce7"

[surfaces.phone]
title = "seat phone"
origin = "workshop"
port = "surfaces/inscribe_workshop/static/table.html"

[surfaces.tdesk]
title = "table desk (/table/NN/desk)"
origin = "workshop"
port = "surfaces/inscribe_workshop/static/desk.html"

[surfaces.odesk]
title = "overview (operator) desk"
origin = "workshop"
port = "surfaces/inscribe_workshop/static/gp-desk.html"

[surfaces.wall]
title = "wall"
origin = "workshop"
port = "surfaces/external_display (/wall)"

[surfaces.floor]
title = "floor"
origin = "workshop"
port = "surfaces/external_display (/floor)"

[surfaces.room]
title = "room composite (/room)"
origin = "workshop"
port = "surfaces/external_display (/room)"

[surfaces.results]
title = "public results pages"
origin = "workshop"
port = "surfaces/guest_view"

[surfaces.feedback]
title = "feedback recorder phone page"
origin = "workshop"
port = "none on main yet (issue #381)"

[surfaces.group]
title = "InScribe Production group page"
origin = "interview"
port = "surfaces/inscribe_production (/g/{token}/)"

[surfaces.monitor]
title = "InScribe Production operator monitor"
origin = "interview"
port = "surfaces/inscribe_production/dashboard.py (/dashboard/{token})"

[surfaces.ticker]
title = "InScribe Production operator ticker"
origin = "interview"
port = "surfaces/inscribe_production/dashboard.py (/dashboard/{token}/ticker)"
```

`docs/parity/original-test-modules.txt` gets exactly this content: 259 workshop module names, sorted,
then the `# interview` header and the 47 interview modules. These are names only, with no content.

```text
# docs/parity/original-test-modules.txt
# workshop: original test modules touching workshop surfaces (names without test_ prefix)
cue_table
design_gate_hub_url
design_gate_phone_capture
design_gate_phone_checks
design_gate_wall_coords
discussion_eval_phone_ui
feedback_e2e
feedback_points
floor_demo_build
gp_desk_discussion_w_line
gp_desk_mic_gate
gp_desk_retry_poster
gp_desk_room_look_transition
gp_desk_room_wide_strips
gp_desk_transcript_history
hub_board_start_seat
hub_config
hub_discussion_not_seat_turn
hub_discussion_seats_panel
hub_feedback_keywords_reset
hub_interview_clock_from_intro
hub_interview_connected_ring
hub_login_gate
hub_mic_restart_graceful_shutdown
hub_mic_restart_restore
hub_ops_metrics
hub_own_question_pick
hub_pass_turn
hub_phone_poster
hub_prologue_seats_show_prologue
hub_q3_turn_done_flush
hub_restart_bound_roles
hub_seat_after_skip_roles
hub_seat_enrolled_label_detect
hub_seat_hello_start_lock_log
hub_seat_label_filter
hub_seat_person_view_state
hub_seat_role_binding_stable
hub_seat_wins
hub_seats_file
hub_setting_check_replay
hub_short_link
hub_speak_queue_unified
hub_stale_label_binding
hub_start_seat_mic
hub_strings_js_route
hub_talk_share_waits_voiceprint
hub_turn_auto_start
login_gate
mic_badge_reported_only
own_role_stays
phone_fit
phone_frame_standard
role_enroll
room_config
room_grid
room_talk_time
start_seats_spread
table_frame_band
table_login_mic
table_own_turn_live
table_pulse_cue_gating
table_q5_order
table_speak_queue_sticky
table_state_login_gate
table_your_turn_start_lock
wall_demo_build
wall_demo_tables
wall_feedback_layout
wall_geometry
wall_hint_feedback_wording
wall_hint_fit
wall_hint_look
wall_hint_timer
wall_hub_identity
wall_legend
wall_person_symbol_measure_browser
wall_q0b_seat_ring_browser
wall_q8_cross_table_merge
wall_q8_no_duplicates
wall_q8_open_page_sync
wall_q8_poster_repel
wall_q8_transition
wall_term_growth_367
wall_theme_layout
wall_themes
wall_themes_machine
wall_themes_page
wall_themes_q8
wall_themes_step
wall_themes_strength
wall_themes_style
wall_wifi
workshop_app
workshop_block
workshop_bullets
workshop_client_log
workshop_contrast
workshop_cue_actuals_hub
workshop_cue_back_interview
workshop_cue_pointer_hub
workshop_dark_mode
workshop_dark_mode_phones
workshop_desk
workshop_desk_control
workshop_discussion_eval_hub
workshop_dossier
workshop_echo
workshop_effects_control
workshop_fake_hub
workshop_fallback
workshop_feedback
workshop_feedback_eval_hub
workshop_feedback_rec
workshop_floor_calibrate
workshop_floor_feedback_circle
workshop_floor_layout
workshop_floor_markers
workshop_floor_markers_render
workshop_floor_page
workshop_floor_qrcode
workshop_floor_room_look_live
workshop_floor_spot
workshop_flow
workshop_frame_band
workshop_gain_cal_takeover
workshop_hot_reload
workshop_hub
workshop_hub_attribution_mic
workshop_hub_echo_pairs
workshop_hub_feedback_mode
workshop_hub_parts
workshop_hub_speaking_person
workshop_hub_views
workshop_item_diff
workshop_js
workshop_js_object_literal
workshop_label_filter_hub
workshop_language
workshop_language_guard
workshop_latency
workshop_login_line
workshop_login_line_gate_browser
workshop_manual_phases
workshop_mic_button
workshop_mic_off
workshop_mic_resume
workshop_motion
workshop_no_stray_literals
workshop_object_icons
workshop_ops_state
workshop_page
workshop_passive_view
workshop_phone_one_screen
workshop_phones
workshop_pinned_action
workshop_poster
workshop_poster_agent
workshop_poster_motif
workshop_poster_strip
workshop_probe_demo
workshop_prologue_check
workshop_prologue_editor
workshop_prologue_fast
workshop_prologue_genre
workshop_prologue_hint
workshop_prologue_input
workshop_prologue_one_screen
workshop_prologue_orchestrator
workshop_prologue_premise
workshop_prologue_run
workshop_prologue_run_profiles
workshop_prologue_style
workshop_prologue_time
workshop_q2q3_ui
workshop_q3_entry_roles
workshop_q5_wall_live
workshop_questions
workshop_release
workshop_results
workshop_room_grid_seam
workshop_room_login_lines
workshop_room_look
workshop_room_look_apply
workshop_room_look_hub
workshop_room_mode
workshop_room_mode_floor
workshop_room_mode_phone
workshop_room_mode_wall
workshop_room_page
workshop_scene
workshop_scroll_stripe_devices
workshop_seat
workshop_seat_qr_gate_hub
workshop_seat_reload
workshop_setting
workshop_setting_answer
workshop_setting_check
workshop_skin
workshop_small_tables
workshop_sort
workshop_start_from_desk
workshop_start_race
workshop_strings_file
workshop_table_grid_transition_live
workshop_table_views
workshop_term_merge
workshop_terms
workshop_test_pages
workshop_test_pages_hub
workshop_textfiles
workshop_trace
workshop_trace_quiet_events
workshop_transcript_strip
workshop_vorstellen_mic_open
workshop_wall
workshop_wall_cue_pointer
workshop_wall_details
workshop_wall_embed_deadline
workshop_wall_empty_groups
workshop_wall_english_fixture
workshop_wall_exclusion_zones
workshop_wall_feedback_hint
workshop_wall_feedback_look
workshop_wall_feedback_step
workshop_wall_grid_transition_live
workshop_wall_login_line_live_browser
workshop_wall_mic_browser
workshop_wall_object_icon_browser
workshop_wall_overlap
workshop_wall_page
workshop_wall_person_overlap
workshop_wall_person_symbol_browser
workshop_wall_persons
workshop_wall_poster_repel
workshop_wall_poster_visible_timing
workshop_wall_preview10
workshop_wall_prologue
workshop_wall_prologue_hint
workshop_wall_q0b_prego
workshop_wall_repel
workshop_wall_reset_browser
workshop_wall_room_look
workshop_wall_room_look_graph_live
workshop_wall_room_look_live
workshop_wall_separators
workshop_wall_sky
workshop_wall_sky_layer
workshop_wall_speaking_browser
workshop_wall_static_imports
workshop_wall_steps
workshop_wall_style_tokens
workshop_wall_timer
workshop_wall_venue
workshop_wall_venue_anchor
workshop_wall_watchdog
workshop_wall_wifi
workshop_wall_wifi_page
workshop_writing_scene
# interview
web_dashboard_gestalt
web_dashboard_en
web_dashboard_fragen
web_dashboard_token
web_dashboard_uebersetzung
dashboard_interviews_voll
web_ticker
ticker_status_lauf
web_kopfzeilen
web_sprache
fragen_auswertung
web
web_vereint
web_vereint_bitgleich
web_vereint_nachladen
web_vereint_textbuch_nachladen
web_vereint_sprache
web_vereint_strom_js
web_vereint_js_syntax
web_vereint_cothinker_status
web_vereint_auswahl_hash_js
werkbank_vereint
werkbank_web
werkbank_bitgleich
werkbank_gestalt
werkbank_post
werkbank_schalter
web_daten_werkbank
bedarf_werkbank
web_textbuch
web_skript
web_koerper
web_gestalt_css
buehne_markdown
buehne_markdown_js
buehne_nav_js
buehne_tafel_struktur
buehnenkarte
begriffsboard_web
roadmap
roadmap_werkbank
phasen_summary_werkbank
web_chat_buehne_link
web_auswahl
schaerfung_cothinker
p2_livefix
fragen_sortieren
```

Check: `grep -cv '^#' docs/parity/original-test-modules.txt` prints `306`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_matrix.py`
Expected: `21 passed` (1 minimal + 15 rules + 5 others).

- [ ] **Step 5: Commit**

```bash
git add tools/parity/__init__.py tools/parity/matrix.py docs/parity/state-matrix.toml docs/parity/original-test-modules.txt tests/test_parity_matrix.py
git commit -s -m "feat(parity): state matrix loader and schema rules" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A2: `matrix-check`, `matrix-md` and the generated twin

**Files:**
- Create: `tools/parity/matrix_md.py`
- Create: `tools/parity/__main__.py`
- Create: `docs/parity/state-matrix.md` (generated)
- Test: `tests/test_parity_matrix.py` (append)

**Interfaces:**
- Consumes: `matrix.load`, `matrix.validate`.
- Produces: `matrix_md.render(doc: dict) -> str`. The CLI `python3 -m tools.parity matrix-check` prints `matrix ok: <rows> rows, <facts> facts, <events> events, <surfaces> surfaces` (exit 0) or one line `FAIL <rule>` per rule (exit 1). `python3 -m tools.parity matrix-md [--check]` writes the twin, or exits 1 on drift. The `main(argv) -> int` entry point is extended by Part B and Part C-public with more subcommands through `SUBCOMMANDS: dict[str, Callable[[list[str]], int]]`.

- [ ] **Step 1: Write the failing test** (append to `tests/test_parity_matrix.py`)

```python
# tests/test_parity_matrix.py (appended)
import subprocess
import sys
from pathlib import Path

from tools.parity import matrix_md

REPO = Path(__file__).resolve().parents[1]


def test_md_twin_has_no_drift():
    md = (REPO / "docs" / "parity" / "state-matrix.md").read_text(encoding="utf-8")
    assert md == matrix_md.render(matrix.load())


def test_md_lists_every_row_id():
    doc = minimal()
    out = matrix_md.render(doc)
    assert "| `M-phone-panel-board` |" in out
    assert "## phone" in out


def test_cli_matrix_check_ok():
    r = subprocess.run([sys.executable, "-m", "tools.parity", "matrix-check"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("matrix ok: ")


def test_cli_matrix_check_reports_rules(tmp_path):
    head = tmp_path / "state-matrix.toml"
    head.write_text('schema = "x/1"\ninclude = []\n', encoding="utf-8")
    (tmp_path / "original-test-modules.txt").write_text("", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "tools.parity", "matrix-check", "--head", str(head)],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 1
    assert r.stdout.splitlines() == ["FAIL R-schema"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix.py`
Expected: FAIL. The new tests fail with an `ImportError` for `matrix_md`, and the CLI reports `No module named tools.parity.__main__`.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/matrix_md.py
"""Human-readable twin of the state matrix, generated so it cannot drift."""
from __future__ import annotations


def _cell(v) -> str:
    if isinstance(v, dict):
        return ", ".join(f"`{k}`={_cell(x)}" for k, x in v.items())
    if isinstance(v, (list, tuple, set)):
        return ", ".join(f"`{x}`" for x in v)
    return str(v).replace("|", "\\|")


def render(doc: dict) -> str:
    out = ["# Parity state matrix", "",
           "Generated by `python3 -m tools.parity matrix-md` from `state-matrix.toml` and",
           "`matrix/*.toml`. Do not edit by hand. Schema: `" + str(doc.get("schema")) + "`.", ""]
    for key, origin in doc.get("origins", {}).items():
        out.append(f"- origin `{key}`: {origin.get('title')} at `{origin.get('commit')}`")
    out.append("")
    for surface, s in doc.get("surfaces", {}).items():
        out += [f"## {surface}", "", f"{s.get('title')}; origin `{s.get('origin')}`; port: {s.get('port')}", ""]
        facts = {n: f for n, f in doc.get("facts", {}).items() if f.get("surface") == surface}
        if facts:
            out += ["| fact | type | values | says | evidence |", "|---|---|---|---|---|"]
            for n, f in facts.items():
                out.append(f"| `{n}` | {f.get('type')} | {_cell(f.get('values', []))} | "
                           f"{_cell(f.get('says', ''))} | {_cell(f.get('evidence', []))} |")
            out.append("")
        rows = [r for r in doc.get("rows", []) if r.get("surface") == surface]
        if rows:
            out += ["| id | state | when | trigger | evidence | pinned by |", "|---|---|---|---|---|---|"]
            for r in rows:
                pins = r.get("pinned_by") or [f"(unpinned: {r.get('unpinned')})"]
                state = r.get("state", "") + (f" (retired: {r['retired']})" if r.get("retired") else "")
                out.append(f"| `{r['id']}` | {_cell(state)} | {_cell(r.get('when', {}))} | "
                           f"{_cell(r.get('trigger', ''))} | {_cell(r.get('evidence', []))} | {_cell(pins)} |")
            out.append("")
        events = {n: e for n, e in doc.get("events", {}).items() if e.get("surface") == surface}
        if events:
            out += ["| event | dir | says | evidence |", "|---|---|---|---|"]
            for n, e in events.items():
                out.append(f"| `{n}` | {e.get('dir')} | {_cell(e.get('says', ''))} | {_cell(e.get('evidence', []))} |")
            out.append("")
    return "\n".join(out).rstrip() + "\n"
```

```python
# tools/parity/__main__.py
"""`python3 -m tools.parity <command>`: the parity harness CLI (issue #384)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

from tools.parity import matrix, matrix_md


def _matrix_check(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-check")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    a = ap.parse_args(argv)
    doc = matrix.load(a.head)
    failed = matrix.validate(doc)
    if failed:
        for rule in sorted(failed):
            print(f"FAIL {rule}")
        return 1
    print(f"matrix ok: {len(doc['rows'])} rows, {len(doc['facts'])} facts, "
          f"{len(doc['events'])} events, {len(doc['surfaces'])} surfaces")
    return 0


def _matrix_md(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-md")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = matrix_md.render(matrix.load(a.head))
    target = Path(a.head).parent / "state-matrix.md"
    if a.check:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print("matrix-md: up to date" if same else "matrix-md: drift, run without --check")
        return 0 if same else 1
    target.write_text(text, encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS: dict[str, Callable[[list[str]], int]] = {
    "matrix-check": _matrix_check,
    "matrix-md": _matrix_md,
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in SUBCOMMANDS:
        print("usage: python3 -m tools.parity {" + ",".join(SUBCOMMANDS) + "} ...", file=sys.stderr)
        return 2
    return SUBCOMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Generate the twin, run the tests**

Run: `python3 -m tools.parity matrix-md`
Expected: `wrote state-matrix.md`

Run: `python3 -m pytest -q tests/test_parity_matrix.py`
Expected: `25 passed`

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 0 rows, 0 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/matrix_md.py tools/parity/__main__.py docs/parity/state-matrix.md tests/test_parity_matrix.py
git commit -s -m "feat(parity): matrix-check and the generated matrix twin" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### How the row tasks A3 to A7 work (read once)

Each row task adds one or more `docs/parity/matrix/<surface>.toml`. Each file starts with `surface = "<key>"`, has `[facts."<surface>.<name>"]` tables and one `rows = [ ... ]` array with one inline table per row. The task also appends the file to `include` in the head, regenerates the twin, and extends `tests/test_parity_matrix_rows.py` with the surface's minimum row count and the rows the issue names explicitly.

The evidence lines below were measured at `2da3bf02` (M §3). Before committing, open the original at every cited line and confirm that the branch is there. If a line moved, correct the number; never drop the citation. Task A8's evidence test checks every path and line mechanically on a host that has the original.

The `pinned_by` names below were picked from the module list by subject. Confirm each pin with
`grep -ln "<identifier>" <original>/tests/test_<module>.py` (the identifier is the fact value or the function named in the trigger). If the grep is empty, pick another module whose file contains the identifier: `grep -l "<identifier>" <original>/tests/test_*.py`, keeping only names in `docs/parity/original-test-modules.txt`. If no module contains it, replace `pinned_by` with `unpinned = "no original test references <identifier>"`.

### Task A3: seat phone rows

**Files:**
- Create: `docs/parity/matrix/phone.toml`
- Modify: `docs/parity/state-matrix.toml` (`include = ["matrix/phone.toml"]`)
- Modify: `docs/parity/state-matrix.md` (regenerated)
- Test: `tests/test_parity_matrix_rows.py`

**Interfaces:**
- Produces: phone fact names `phone.panel`, `phone.step`, `phone.turn_state`, `phone.mic_button`, `phone.mic_status`, `phone.control`, `phone.mic`, `phone.login_mic`, `phone.mic_resume`, `phone.seat_taken`, `phone.room_mode`, `phone.goodbye`, `phone.feedback_mode`, `phone.audio`, `phone.mic_off`, `phone.scene` (16 facts). Also every `M-phone-*` row id below. Part B's extractors and scenarios use exactly these names.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_matrix_rows.py
"""Rows the issue names must exist, and each surface has its expected size (design section 4.3)."""
import pytest

from tools.parity import matrix

DOC = matrix.load()
IDS = {r["id"] for r in DOC["rows"]}
MINIMUM = {"phone": 45}

NAMED = {
    "phone": ["M-phone-mic-resume-suspended", "M-phone-mic-resume-busy", "M-phone-mic-resume-blocked",
              "M-phone-login-mic-allowed", "M-phone-login-mic-blocked", "M-phone-login-mic-busy",
              "M-phone-turn-pass-on", "M-phone-turn-not-recognised", "M-phone-seat-taken-busy",
              "M-phone-seat-taken-reclaimed", "M-phone-seat-taken-released", "M-phone-panel-vorstellen"],
}


@pytest.mark.parametrize("surface, minimum", sorted(MINIMUM.items()))
def test_surface_has_rows(surface, minimum):
    assert sum(1 for r in DOC["rows"] if r["surface"] == surface) >= minimum


@pytest.mark.parametrize("surface", sorted(NAMED))
def test_named_rows_exist(surface):
    assert [i for i in NAMED[surface] if i not in IDS] == []


def test_matrix_still_valid():
    assert matrix.validate(DOC) == set()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_rows.py`
Expected: FAIL. `test_surface_has_rows[phone-45]` fails (0 >= 45) and `test_named_rows_exist[phone]` lists the 12 ids.

- [ ] **Step 3: Write the rows**

```toml
# docs/parity/matrix/phone.toml
surface = "phone"

[facts."phone.panel"]
type = "enum"
values = ["all", "board", "combined", "seat-taken", "interview-mic", "interview-questions", "timer", "now",
          "role-finding", "prologue", "prologue-timer", "mic", "setting-check", "vorstellen", "pick"]
says = "panel the phone shows (body data-panel)"
evidence = ["original:workshop/static/table.js:1956-1964", "original:workshop/static/views.js:63"]

[facts."phone.step"]
type = "enum"
values = ["intro", "interview", "role_finding", "prologue", "feedback", "setting", "sort"]
says = "step the phone derives from the hub's step message"
evidence = ["original:workshop/static/views.js:81", "original:workshop/static/table-state.js:1088"]

[facts."phone.turn_state"]
type = "enum"
values = ["none", "ready", "listening", "detected", "not_recognised", "answering", "pass_on"]
says = "turn state of the table as the phone holds it"
evidence = ["original:workshop/hub.py:1082", "original:workshop/static/table-state.js:156-181"]

[facts."phone.mic_button"]
type = "enum"
values = ["start", "done", "speak", "disabled"]
says = "mode of the phone's main mic button"
evidence = ["original:workshop/static/table-state.js:190-200"]

[facts."phone.mic_status"]
type = "enum"
values = ["not_yet", "paused", "recording", "off"]
says = "mic status line mode"
evidence = ["original:workshop/static/table-state.js:237"]

[facts."phone.control"]
type = "enum"
values = ["locked", "unlocked"]
says = "the phone's control button locked (data-locked) or not; the finer controlState values (ready/running/done) are not in the DOM of either build"
evidence = ["original:workshop/static/table-state.js:278-325"]

[facts."phone.mic"]
type = "enum"
values = ["granted", "refused", "pending"]
says = "this socket's mic state from view_state (body data-mic)"
evidence = ["original:workshop/static/table-state.js:1123", "original:workshop/static/table.js:2059"]

[facts."phone.login_mic"]
type = "enum"
values = ["allowed", "blocked", "busy", "pending", "hidden"]
says = "own mic line on the login board"
evidence = ["original:workshop/static/table.js:1885-1925", "original:workshop/static/table-state.js:612-632"]

[facts."phone.mic_resume"]
type = "enum"
values = ["hidden", "tap", "busy", "blocked"]
says = "the bar asking to turn the microphone back on, and its text variant"
evidence = ["original:workshop/static/table.js:1076-1083", "original:workshop/static/table.js:133-134"]

[facts."phone.seat_taken"]
type = "enum"
values = ["none", "busy", "reclaimed", "released"]
says = "seat-taken reason shown on the seat-taken panel"
evidence = ["original:workshop/hub.py:1969", "original:workshop/hub.py:1994", "original:workshop/hub.py:4657"]

[facts."phone.room_mode"]
type = "bool"
says = "room transition overlay on (body data-room-mode = transition)"
evidence = ["original:workshop/static/table.js:1473-1475"]

[facts."phone.goodbye"]
type = "bool"
says = "goodbye overlay on"
evidence = ["original:workshop/static/table.js:825-827"]

[facts."phone.feedback_mode"]
type = "enum"
values = ["audio", "live", "off"]
says = "feedback mode (body data-feedback-mode)"
evidence = ["original:workshop/static/table-state.js:1290-1295", "original:workshop/static/table.js:1288"]

[facts."phone.audio"]
type = "enum"
values = ["on", "off"]
says = "audio route state (body data-audio)"
evidence = ["original:workshop/static/table.js:1205", "original:workshop/static/table.js:1262"]

[facts."phone.mic_off"]
type = "bool"
says = "mic switched off after the poster (body data-mic-off)"
evidence = ["original:workshop/static/table.js:1268-1278", "original:workshop/mic_off.py:49-112"]

[facts."phone.scene"]
type = "enum"
values = ["none", "waiting", "late", "failed", "ready"]
says = "prologue scene state (body data-scene-state)"
evidence = ["original:workshop/static/table.js:3241", "original:workshop/static/table.js:3321-3335"]

rows = [
  { id = "M-phone-panel-board", state = "login board", when = { "phone.panel" = "board" }, trigger = "seat known, turn ready, seats present, not role finding or prologue, lap below 2, not seat taken", evidence = ["original:workshop/static/table.js:1841-1878"], pinned_by = ["table_login_mic", "hub_board_start_seat"] },
  { id = "M-phone-panel-vorstellen", state = "intro round", when = { "phone.panel" = "vorstellen" }, trigger = "step role_finding and an intro round is running", evidence = ["original:workshop/static/table.js:1962"], pinned_by = ["workshop_vorstellen_mic_open", "intro-06-late-joiner"] },
  { id = "M-phone-panel-combined", state = "combined passive view", when = { "phone.panel" = "combined" }, trigger = "view combined (passive view of a listener)", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_passive_view"] },
  { id = "M-phone-panel-seat-taken", state = "seat taken panel", when = { "phone.panel" = "seat-taken" }, trigger = "hub sends view_state with view seat_taken", evidence = ["original:workshop/static/table.js:2759", "original:workshop/hub.py:1969"], pinned_by = ["hub_seat_wins"] },
  { id = "M-phone-panel-interview-mic", state = "interview, mic job", when = { "phone.panel" = "interview-mic" }, trigger = "interview or intro step, view mic", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_table_views"] },
  { id = "M-phone-panel-interview-questions", state = "interview, question cards", when = { "phone.panel" = "interview-questions" }, trigger = "interview step, view questions", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_questions"] },
  { id = "M-phone-panel-timer", state = "interview, timer job", when = { "phone.panel" = "timer" }, trigger = "interview step, view timer or all", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_table_views"] },
  { id = "M-phone-panel-now", state = "interview, now job", when = { "phone.panel" = "now" }, trigger = "interview step, view now", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_table_views"] },
  { id = "M-phone-panel-role-finding", state = "role finding", when = { "phone.panel" = "role-finding" }, trigger = "step role_finding, no intro round running", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["role_enroll"] },
  { id = "M-phone-panel-prologue", state = "prologue", when = { "phone.panel" = "prologue" }, trigger = "step prologue or feedback", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_prologue_one_screen"] },
  { id = "M-phone-panel-prologue-timer", state = "prologue, timer job", when = { "phone.panel" = "prologue-timer" }, trigger = "step prologue, view timer", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_prologue_time"] },
  { id = "M-phone-panel-mic", state = "sort/setting, mic job", when = { "phone.panel" = "mic" }, trigger = "step sort or setting, view mic", evidence = ["original:workshop/static/views.js:63", "original:workshop/static/table.js:1978"], pinned_by = ["workshop_sort"] },
  { id = "M-phone-panel-setting-check", state = "sort/setting check", when = { "phone.panel" = "setting-check" }, trigger = "step sort or setting, view not mic", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_setting_check"] },
  { id = "M-phone-panel-all", state = "fallback all", when = { "phone.panel" = "all" }, trigger = "no other panel applies", evidence = ["original:workshop/static/views.js:63"], pinned_by = ["workshop_table_views"] },
  { id = "M-phone-panel-pick", state = "view picker", when = { "phone.panel" = "pick" }, trigger = "long press on the status opens the view picker", evidence = ["original:workshop/static/table.js:3951-3955"], pinned_by = ["workshop_table_views"] },
  { id = "M-phone-turn-ready", state = "turn ready", when = { "phone.step" = "interview", "phone.turn_state" = "ready" }, trigger = "turn created, nobody speaking yet", evidence = ["original:workshop/hub.py:1082"], pinned_by = ["hub_turn_auto_start"] },
  { id = "M-phone-turn-listening", state = "turn listening", when = { "phone.step" = "interview", "phone.turn_state" = "listening" }, trigger = "start tapped, hub listens for the expected voice", evidence = ["original:workshop/hub.py:2297"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-turn-detected", state = "speaker detected", when = { "phone.step" = "interview", "phone.turn_state" = "detected" }, trigger = "the expected label was recognised", evidence = ["original:workshop/hub.py:2340", "original:workshop/hub.py:2381"], pinned_by = ["hub_seat_enrolled_label_detect"] },
  { id = "M-phone-turn-answering", state = "answering", when = { "phone.step" = "interview", "phone.turn_state" = "answering" }, trigger = "interviewee answers after the pick", evidence = ["original:workshop/hub.py:2360", "original:workshop/hub.py:2389"], pinned_by = ["hub_own_question_pick"] },
  { id = "M-phone-turn-pass-on", state = "pass on", when = { "phone.step" = "interview", "phone.turn_state" = "pass_on" }, trigger = "turn done or passed by the desk, the next seat is due", evidence = ["original:workshop/hub.py:2419", "original:workshop/hub.py:4701"], pinned_by = ["hub_pass_turn"] },
  { id = "M-phone-turn-not-recognised", state = "voice not recognised", when = { "phone.step" = "interview", "phone.turn_state" = "not_recognised" }, trigger = "speech arrived with a label that matches no enrolled seat", evidence = ["original:workshop/hub.py:5253", "original:workshop/hub.py:5356"], pinned_by = ["hub_seat_label_filter", "speakers-09-unknown-voice"] },
  { id = "M-phone-mic-button-start", state = "mic button start", when = { "phone.mic_button" = "start" }, trigger = "own turn, not yet started", evidence = ["original:workshop/static/table-state.js:190-200"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-button-done", state = "mic button done", when = { "phone.mic_button" = "done" }, trigger = "own turn running", evidence = ["original:workshop/static/table-state.js:190-200"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-button-speak", state = "mic button speak", when = { "phone.mic_button" = "speak" }, trigger = "seat mode, speaking queue open", evidence = ["original:workshop/static/table-state.js:190-200"], pinned_by = ["table_speak_queue_sticky"] },
  { id = "M-phone-mic-button-disabled", state = "mic button disabled", when = { "phone.mic_button" = "disabled" }, trigger = "not this seat's turn", evidence = ["original:workshop/static/table-state.js:190-200"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-status-recording", state = "recording", when = { "phone.mic_status" = "recording" }, trigger = "own mic open and the hub records it", evidence = ["original:workshop/static/table-state.js:237"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-status-paused", state = "mic paused", when = { "phone.mic_status" = "paused" }, trigger = "turn paused, mic held", evidence = ["original:workshop/static/table-state.js:237"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-status-off", state = "mic off status", when = { "phone.mic_status" = "off" }, trigger = "no mic for this seat", evidence = ["original:workshop/static/table-state.js:237"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-mic-status-not-yet", state = "mic not yet", when = { "phone.mic_status" = "not_yet" }, trigger = "turn not started", evidence = ["original:workshop/static/table-state.js:237"], pinned_by = ["workshop_mic_button"] },
  { id = "M-phone-control-locked", state = "control locked", when = { "phone.control" = "locked" }, trigger = "connecting, start lock, someone else's turn, recognition or queue wait", evidence = ["original:workshop/static/table-state.js:278-325"], pinned_by = ["table_your_turn_start_lock"] },
  { id = "M-phone-control-unlocked", state = "control unlocked", when = { "phone.control" = "unlocked" }, trigger = "own action possible (connected, no start lock, own turn or no turn gate)", evidence = ["original:workshop/static/table-state.js:278-325"], pinned_by = ["table_your_turn_start_lock"] },
  { id = "M-phone-mic-granted", state = "socket mic granted", when = { "phone.mic" = "granted" }, trigger = "hub view_state mic granted for this socket", evidence = ["original:workshop/static/table-state.js:1123"], pinned_by = ["hub_seat_person_view_state"] },
  { id = "M-phone-mic-refused", state = "socket mic refused", when = { "phone.mic" = "refused" }, trigger = "hub refuses the mic (demoted socket), audio stops", evidence = ["original:workshop/static/table.js:2064", "original:workshop/hub.py:3563"], pinned_by = ["hub_seat_wins"] },
  { id = "M-phone-login-mic-allowed", state = "login: mic allowed", when = { "phone.login_mic" = "allowed" }, trigger = "own seat's mic permission reported allowed", evidence = ["original:workshop/static/table.js:1885-1925", "original:workshop/login_gate.py:34-38"], pinned_by = ["table_login_mic", "hub_login_gate"] },
  { id = "M-phone-login-mic-blocked", state = "login: mic blocked", when = { "phone.login_mic" = "blocked" }, trigger = "permission denied by the browser", evidence = ["original:workshop/static/table.js:1885-1925", "original:workshop/login_gate.py:34-38"], pinned_by = ["table_login_mic", "hub_login_gate"] },
  { id = "M-phone-login-mic-busy", state = "login: mic busy", when = { "phone.login_mic" = "busy" }, trigger = "device held elsewhere (treated as blocked by the gate)", evidence = ["original:workshop/static/table.js:1885-1925", "original:workshop/login_gate.py:34-38"], pinned_by = ["table_login_mic", "hub_login_gate"] },
  { id = "M-phone-login-mic-pending", state = "login: mic pending", when = { "phone.login_mic" = "pending" }, trigger = "seat greeted, permission not yet asked or answered", evidence = ["original:workshop/static/table-state.js:612-632"], pinned_by = ["table_login_mic"] },
  { id = "M-phone-login-mic-hidden", state = "login: mic line hidden", when = { "phone.login_mic" = "hidden", "phone.panel" = "board" }, trigger = "older hub without seat login data, or the ring is empty", evidence = ["original:workshop/static/table.js:1885-1925"], pinned_by = ["table_login_mic"] },
  { id = "M-phone-mic-resume-suspended", state = "resume bar, tap text", when = { "phone.mic_resume" = "tap" }, trigger = "view mic, mic status recording, no audio flowing (track ended or context suspended)", evidence = ["original:workshop/static/table.js:1076-1083"], pinned_by = ["workshop_mic_resume"] },
  { id = "M-phone-mic-resume-busy", state = "resume bar, busy text", when = { "phone.mic_resume" = "busy" }, trigger = "resume failed: device busy or the open timed out", evidence = ["original:workshop/static/table.js:1056", "original:workshop/static/table.js:1090"], pinned_by = ["workshop_mic_resume"] },
  { id = "M-phone-mic-resume-blocked", state = "resume bar, blocked text", when = { "phone.mic_resume" = "blocked" }, trigger = "resume failed: permission denied", evidence = ["original:workshop/static/table.js:1057"], pinned_by = ["workshop_mic_resume"] },
  { id = "M-phone-seat-taken-busy", state = "seat taken: busy", when = { "phone.seat_taken" = "busy" }, trigger = "another device holds the seat", evidence = ["original:workshop/hub.py:1969", "original:workshop/hub.py:1978"], pinned_by = ["hub_seat_wins"] },
  { id = "M-phone-seat-taken-reclaimed", state = "seat taken: reclaimed", when = { "phone.seat_taken" = "reclaimed" }, trigger = "a newer tab of the seat demoted this one", evidence = ["original:workshop/hub.py:1994"], pinned_by = ["workshop_seat_reload"] },
  { id = "M-phone-seat-taken-released", state = "seat taken: released", when = { "phone.seat_taken" = "released" }, trigger = "the desk released the seat", evidence = ["original:workshop/hub.py:4657"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-phone-room-mode", state = "room transition overlay", when = { "phone.room_mode" = true }, trigger = "room mode transition", evidence = ["original:workshop/static/table.js:1473-1475"], pinned_by = ["workshop_room_mode_phone"] },
  { id = "M-phone-goodbye", state = "goodbye overlay", when = { "phone.goodbye" = true }, trigger = "goodbye active", evidence = ["original:workshop/static/table.js:825-827"], pinned_by = ["workshop_feedback"] },
  { id = "M-phone-feedback-live", state = "live feedback overlay", when = { "phone.feedback_mode" = "live" }, trigger = "feedback step in live mode", evidence = ["original:workshop/static/table-state.js:1290-1295"], pinned_by = ["workshop_hub_feedback_mode"] },
  { id = "M-phone-feedback-audio", state = "audio feedback", when = { "phone.feedback_mode" = "audio" }, trigger = "feedback step in audio mode", evidence = ["original:workshop/static/table-state.js:1290-1295"], pinned_by = ["workshop_hub_feedback_mode"] },
  { id = "M-phone-audio-off", state = "audio route off", when = { "phone.audio" = "off" }, trigger = "audio stopped (mic refused, mic off, page hidden)", evidence = ["original:workshop/static/table.js:1262"], pinned_by = ["workshop_mic_off"] },
  { id = "M-phone-mic-off", state = "mic switched off after poster", when = { "phone.mic_off" = true }, trigger = "poster done, the mic-off hook fires once (paused unless feedback is live)", evidence = ["original:workshop/static/table.js:1268-1278", "original:workshop/mic_off.py:95-109"], pinned_by = ["workshop_mic_off"] },
  { id = "M-phone-scene-waiting", state = "prologue waiting", when = { "phone.scene" = "waiting" }, trigger = "prologue requested, not released", evidence = ["original:workshop/static/table.js:3321-3335"], pinned_by = ["workshop_writing_scene"] },
  { id = "M-phone-scene-late", state = "prologue late", when = { "phone.scene" = "late" }, trigger = "prologue past its expected time", evidence = ["original:workshop/static/table.js:3321-3335"], pinned_by = ["workshop_writing_scene"] },
  { id = "M-phone-scene-failed", state = "prologue failed", when = { "phone.scene" = "failed" }, trigger = "prologue run failed", evidence = ["original:workshop/static/table.js:3321-3335"], pinned_by = ["workshop_writing_scene"] },
  { id = "M-phone-scene-ready", state = "prologue ready", when = { "phone.scene" = "ready" }, trigger = "prologue released for the table", evidence = ["original:workshop/static/table.js:3321-3335"], pinned_by = ["workshop_release"] },
]
```

The original phone has no transcript strip: its comments at `original:workshop/static/table.js:3700-3766` record that the strip was removed. So the phone has no transcript fact. Spoken text is compared through the `ev.speech.final` event's `text_sha8` payload fact (Task A8).

- [ ] **Step 4: Wire it in and run**

Set `include = ["matrix/phone.toml"]` in `docs/parity/state-matrix.toml`.

Run: `python3 -m tools.parity matrix-md`
Expected: `wrote state-matrix.md`

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py`
Expected: all pass (`28 passed`).

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 54 rows, 16 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tests/test_parity_matrix_rows.py
git commit -s -m "feat(parity): seat phone rows of the state matrix" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A4: table desk and overview desk rows

**Files:**
- Create: `docs/parity/matrix/tdesk.toml`, `docs/parity/matrix/odesk.toml`
- Modify: `docs/parity/state-matrix.toml` (include), `docs/parity/state-matrix.md` (regenerated), `tests/test_parity_matrix_rows.py`

**Interfaces:**
- Produces: facts `tdesk.layout`, `tdesk.size`, `tdesk.phase_bar`, `tdesk.timer_over`, `tdesk.pending`, `tdesk.demo`, `tdesk.solo`, `tdesk.stt`; `odesk.tile`, `odesk.alert_<kind>` (bool each), `odesk.mic_gate_line`, `odesk.force_start`, `odesk.ring_mic_ok` (count), `odesk.ring_mic_missing` (count), `odesk.room_chip`, `odesk.status_line`, `odesk.prologue_stage`, `odesk.live`, `odesk.vorstellen_skip`, `odesk.retry_poster`, `odesk.next_due`, `odesk.pass_due`, `odesk.offline`, `odesk.go_due`. Rows `M-tdesk-*`, `M-odesk-*`.

- [ ] **Step 1: Write the failing test**: in `tests/test_parity_matrix_rows.py` set

```python
MINIMUM = {"phone": 45, "tdesk": 12, "odesk": 30}
```

and add to `NAMED`:

```python
    "tdesk": ["M-tdesk-phase-bar", "M-tdesk-timer-over", "M-tdesk-stt-fallback"],
    "odesk": ["M-odesk-mic-gate-dash", "M-odesk-mic-gate-ok", "M-odesk-mic-gate-blocked",
              "M-odesk-mic-gate-override", "M-odesk-force-start", "M-odesk-alert-mic-missing-amber",
              "M-odesk-alert-mic-speaking-red", "M-odesk-alert-turn-stuck", "M-odesk-pass-due",
              "M-odesk-alert-seat-conflict", "M-odesk-vorstellen-skip"],
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_rows.py`
Expected: FAIL on `tdesk-12`, `odesk-30` and the two named lists.

- [ ] **Step 3: Write the rows**

```toml
# docs/parity/matrix/tdesk.toml
surface = "tdesk"

[facts."tdesk.layout"]
type = "enum"
values = ["seats", "views"]
says = "five seat iframes, or five fixed views (?seats=0)"
evidence = ["original:workshop/static/desk.js:30"]

[facts."tdesk.size"]
type = "enum"
values = ["phone", "big"]
says = "size key of the desk tiles"
evidence = ["original:workshop/static/desk.js:110"]

[facts."tdesk.phase_bar"]
type = "enum"
values = ["hidden", "manual", "auto"]
says = "phase bar: hidden until the first desk state, then with manual or auto suffix"
evidence = ["original:workshop/static/desk.js:168-190"]

[facts."tdesk.timer_over"]
type = "bool"
says = "phase timer past its limit (class over)"
evidence = ["original:workshop/static/desk.js:168-190"]

[facts."tdesk.pending"]
type = "bool"
says = "pending label shown, next button due"
evidence = ["original:workshop/static/desk.js:168-190"]

[facts."tdesk.demo"]
type = "bool"
says = "demo banner after jump/next_step with demo material"
evidence = ["original:workshop/static/desk.js:225", "original:workshop/static/desk.js:234"]

[facts."tdesk.solo"]
type = "bool"
says = "solo mode: next-question button visible"
evidence = ["original:workshop/static/desk.js:236-239"]

[facts."tdesk.stt"]
type = "enum"
values = ["live", "fallback", "disabled"]
says = "STT fallback toggle; disabled while the socket is not open"
evidence = ["original:workshop/static/desk.js:267-271"]

[facts."tdesk.header"]
type = "text"
says = "state header line (step, lap, turn state, asker -> interviewee); compared as presence"
evidence = ["original:workshop/static/desk.js:208"]

rows = [
  { id = "M-tdesk-layout-seats", state = "seat iframes", when = { "tdesk.layout" = "seats" }, trigger = "default desk URL", evidence = ["original:workshop/static/desk.js:30"], pinned_by = ["workshop_desk"] },
  { id = "M-tdesk-layout-views", state = "fixed views", when = { "tdesk.layout" = "views" }, trigger = "desk URL with seats=0", evidence = ["original:workshop/static/desk.js:30"], pinned_by = ["workshop_desk"] },
  { id = "M-tdesk-size-phone", state = "phone-size tiles", when = { "tdesk.size" = "phone" }, trigger = "narrow window", evidence = ["original:workshop/static/desk.js:110"], pinned_by = ["workshop_desk"] },
  { id = "M-tdesk-size-big", state = "big tiles", when = { "tdesk.size" = "big" }, trigger = "wide window", evidence = ["original:workshop/static/desk.js:110"], pinned_by = ["workshop_desk"] },
  { id = "M-tdesk-phase-bar-hidden", state = "phase bar hidden", when = { "tdesk.phase_bar" = "hidden" }, trigger = "no desk state received yet", evidence = ["original:workshop/static/desk.js:168-190"], pinned_by = ["workshop_desk_control"] },
  { id = "M-tdesk-phase-bar", state = "phase bar, manual", when = { "tdesk.phase_bar" = "manual" }, trigger = "desk state received, manual phases", evidence = ["original:workshop/static/desk.js:168-190"], pinned_by = ["workshop_manual_phases"] },
  { id = "M-tdesk-phase-bar-auto", state = "phase bar, auto", when = { "tdesk.phase_bar" = "auto" }, trigger = "desk state received, automatic phases", evidence = ["original:workshop/static/desk.js:168-190"], pinned_by = ["workshop_manual_phases"] },
  { id = "M-tdesk-timer-over", state = "phase timer over", when = { "tdesk.timer_over" = true }, trigger = "elapsed time past the phase limit", evidence = ["original:workshop/static/desk.js:168-190"], pinned_by = ["workshop_desk_control"] },
  { id = "M-tdesk-pending", state = "next step due", when = { "tdesk.pending" = true }, trigger = "desk state carries a pending step", evidence = ["original:workshop/static/desk.js:168-190"], pinned_by = ["workshop_desk_control"] },
  { id = "M-tdesk-demo", state = "demo banner", when = { "tdesk.demo" = true }, trigger = "jump or next_step answered with demo material", evidence = ["original:workshop/static/desk.js:225"], pinned_by = ["workshop_desk_control"] },
  { id = "M-tdesk-solo", state = "solo mode", when = { "tdesk.solo" = true }, trigger = "solo on: next-question button shown", evidence = ["original:workshop/static/desk.js:236-239"], pinned_by = ["workshop_desk"] },
  { id = "M-tdesk-stt-live", state = "STT live", when = { "tdesk.stt" = "live" }, trigger = "socket open, live STT", evidence = ["original:workshop/static/desk.js:267-271"], pinned_by = ["workshop_fallback"] },
  { id = "M-tdesk-stt-fallback", state = "STT fallback", when = { "tdesk.stt" = "fallback" }, trigger = "fallback toggled on", evidence = ["original:workshop/static/desk.js:267-271"], pinned_by = ["workshop_fallback"] },
  { id = "M-tdesk-stt-disabled", state = "STT toggle disabled", when = { "tdesk.stt" = "disabled" }, trigger = "socket not open", evidence = ["original:workshop/static/desk.js:267-271"], pinned_by = ["workshop_fallback"] },
]
```

```toml
# docs/parity/matrix/odesk.toml
surface = "odesk"

[facts."odesk.tile"]
type = "enum"
values = ["idle", "ok", "amber", "red"]
says = "table tile status from alertLevel"
evidence = ["original:workshop/static/gp-desk.js:863", "original:workshop/static/gp-desk.js:1622", "original:workshop/static/gp-desk.js:2129"]

[facts."odesk.mic_gate_line"]
type = "enum"
values = ["dash", "ok", "blocked", "override"]
says = "mic gate line text kind"
evidence = ["original:workshop/static/gp-desk.js:1590", "original:workshop/hub.py:4930-4932"]

[facts."odesk.force_start"]
type = "bool"
says = "force-start button visible (gate not ok and no override)"
evidence = ["original:workshop/static/gp-desk.js:1600"]

[facts."odesk.ring_mic_ok"]
type = "count"
says = "seat-ring badges with mic ok"
evidence = ["original:workshop/static/gp-desk.js:1087-1103"]

[facts."odesk.ring_mic_missing"]
type = "count"
says = "seat-ring badges with mic missing"
evidence = ["original:workshop/static/gp-desk.js:1087-1103"]

[facts."odesk.room_chip"]
type = "enum"
values = ["idle", "held", "live"]
says = "room-wide mic chip"
evidence = ["original:workshop/static/gp-desk.js:712"]

[facts."odesk.status_line"]
type = "enum"
values = ["no-seats", "interview", "sort", "prologue", "feedback", "vorstellen"]
says = "status line branch"
evidence = ["original:workshop/static/gp-desk.js:1176"]

[facts."odesk.prologue_stage"]
type = "enum"
values = ["none", "writing", "done", "poster"]
says = "prologue stage shown on the tile"
evidence = ["original:workshop/static/gp-desk.js:1154", "original:workshop/static/gp-desk.js:1163"]

[facts."odesk.live"]
type = "bool"
says = "table connected; all controls disabled when false"
evidence = ["original:workshop/static/gp-desk.js:2301-2315"]

[facts."odesk.vorstellen_skip"]
type = "bool"
says = "skip button of the intro round visible"
evidence = ["original:workshop/static/gp-desk.js:1058"]

[facts."odesk.retry_poster"]
type = "bool"
says = "retry-poster button visible"
evidence = ["original:workshop/static/gp-desk.js:1609"]

[facts."odesk.next_due"]
type = "bool"
says = "next button marked due"
evidence = ["original:workshop/static/gp-desk.js:2301-2315"]

[facts."odesk.pass_due"]
type = "bool"
says = "pass-turn button marked due (turn stuck)"
evidence = ["original:workshop/static/gp-desk.js:2277", "original:workshop/static/gp-desk.js:2301-2315"]

[facts."odesk.offline"]
type = "bool"
says = "offline bar shown"
evidence = ["original:workshop/static/gp-desk.js:1968", "original:workshop/static/gp-desk.js:2010"]

[facts."odesk.go_due"]
type = "bool"
says = "cue list Go marked due"
evidence = ["original:workshop/static/gp-desk.js:2011", "original:workshop/static/gp-desk.js:2735"]

[facts."odesk.q0_ready"]
type = "bool"
says = "arrival cue ready to start"
evidence = ["original:workshop/static/gp-desk.js:546"]

[facts."odesk.qr_gate_open"]
type = "bool"
says = "seat QR gate open"
evidence = ["original:workshop/static/gp-desk.js:2549"]

[facts."odesk.alert_mic_missing"]
type = "enum"
values = ["none", "amber", "red"]
says = "mic-missing alert: red when the speaking seat is blocked, amber after 20 s blocked"
evidence = ["original:workshop/static/gp-desk.js:732-733", "original:workshop/static/gp-desk.js:832-841"]

[facts."odesk.alert_turn_stuck"]
type = "bool"
says = "turn-stuck alert (red)"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_turn_no_ack"]
type = "bool"
says = "turn not acknowledged (amber)"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_seat_conflict"]
type = "count"
says = "seat-conflict alerts, one per seat, with a release action"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_seats_missing"]
type = "enum"
values = ["none", "info", "amber"]
says = "seats not connected: amber in the interview, info otherwise"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_not_recognised"]
type = "bool"
says = "turn not recognised alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_prologue_late"]
type = "bool"
says = "prologue late alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_poster_refused"]
type = "bool"
says = "poster refused alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_reconnects"]
type = "bool"
says = "reconnects alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_stt_lag"]
type = "bool"
says = "STT lag alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

[facts."odesk.alert_asker_without_phone"]
type = "bool"
says = "asker without phone alert"
evidence = ["original:workshop/static/gp-desk.js:741-860"]

rows = [
  { id = "M-odesk-tile-idle", state = "tile idle", when = { "odesk.tile" = "idle" }, trigger = "table not started", evidence = ["original:workshop/static/gp-desk.js:1622"], pinned_by = ["gp_desk_room_wide_strips"] },
  { id = "M-odesk-tile-ok", state = "tile ok", when = { "odesk.tile" = "ok" }, trigger = "no alert", evidence = ["original:workshop/static/gp-desk.js:863"], pinned_by = ["gp_desk_room_wide_strips"] },
  { id = "M-odesk-tile-amber", state = "tile amber", when = { "odesk.tile" = "amber" }, trigger = "highest alert amber", evidence = ["original:workshop/static/gp-desk.js:863"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-tile-red", state = "tile red", when = { "odesk.tile" = "red" }, trigger = "highest alert red", evidence = ["original:workshop/static/gp-desk.js:863"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-mic-gate-dash", state = "mic gate: no desk state", when = { "odesk.mic_gate_line" = "dash" }, trigger = "no desk state yet", evidence = ["original:workshop/static/gp-desk.js:1590"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-mic-gate-ok", state = "mic gate ok", when = { "odesk.mic_gate_line" = "ok" }, trigger = "every seated mic allowed", evidence = ["original:workshop/static/gp-desk.js:1590", "original:workshop/login_gate.py:67"], pinned_by = ["gp_desk_mic_gate", "hub_login_gate"] },
  { id = "M-odesk-mic-gate-blocked", state = "mic gate blocked seats", when = { "odesk.mic_gate_line" = "blocked" }, trigger = "a seat is blocked, busy or pending", evidence = ["original:workshop/static/gp-desk.js:1590", "original:workshop/login_gate.py:61"], pinned_by = ["gp_desk_mic_gate", "hub_login_gate"] },
  { id = "M-odesk-mic-gate-override", state = "mic gate override", when = { "odesk.mic_gate_line" = "override" }, trigger = "force start given; the override stays visible", evidence = ["original:workshop/static/gp-desk.js:1590", "original:workshop/login_gate.py:70"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-force-start", state = "force start offered", when = { "odesk.force_start" = true }, trigger = "gate not ok and no override", evidence = ["original:workshop/static/gp-desk.js:1600"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-ring-mic-missing", state = "seat ring shows a missing mic", when = { "odesk.ring_mic_missing" = ">=1" }, trigger = "a seated phone has no allowed mic", evidence = ["original:workshop/static/gp-desk.js:1087-1103"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-ring-all-mic-ok", state = "seat ring all mics ok", when = { "odesk.ring_mic_ok" = ">=1", "odesk.ring_mic_missing" = "==0" }, trigger = "every seated phone allowed its mic", evidence = ["original:workshop/static/gp-desk.js:1087-1103"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-room-chip-idle", state = "room chip idle", when = { "odesk.room_chip" = "idle" }, trigger = "nobody holds the room mic", evidence = ["original:workshop/static/gp-desk.js:712"], pinned_by = ["gp_desk_room_wide_strips"] },
  { id = "M-odesk-room-chip-held", state = "room chip held", when = { "odesk.room_chip" = "held" }, trigger = "room mic held, not speaking", evidence = ["original:workshop/static/gp-desk.js:712"], pinned_by = ["gp_desk_room_wide_strips"] },
  { id = "M-odesk-room-chip-live", state = "room chip live", when = { "odesk.room_chip" = "live" }, trigger = "room mic speaking", evidence = ["original:workshop/static/gp-desk.js:712"], pinned_by = ["gp_desk_room_wide_strips"] },
  { id = "M-odesk-status-no-seats", state = "status: no seats", when = { "odesk.status_line" = "no-seats" }, trigger = "seats unknown", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-status-interview", state = "status: interview", when = { "odesk.status_line" = "interview" }, trigger = "step null (interview)", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-status-sort", state = "status: sort", when = { "odesk.status_line" = "sort" }, trigger = "step sort", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-status-prologue", state = "status: prologue", when = { "odesk.status_line" = "prologue" }, trigger = "step prologue", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-status-feedback", state = "status: feedback", when = { "odesk.status_line" = "feedback" }, trigger = "step feedback", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-status-vorstellen", state = "status: intro round", when = { "odesk.status_line" = "vorstellen" }, trigger = "intro round running", evidence = ["original:workshop/static/gp-desk.js:1176"], pinned_by = ["workshop_ops_state"] },
  { id = "M-odesk-prologue-writing", state = "prologue writing", when = { "odesk.prologue_stage" = "writing" }, trigger = "prologue requested", evidence = ["original:workshop/static/gp-desk.js:1163"], pinned_by = ["gp_desk_retry_poster"] },
  { id = "M-odesk-prologue-done", state = "prologue done", when = { "odesk.prologue_stage" = "done" }, trigger = "prologue released", evidence = ["original:workshop/static/gp-desk.js:1163"], pinned_by = ["gp_desk_retry_poster"] },
  { id = "M-odesk-prologue-poster", state = "poster stage", when = { "odesk.prologue_stage" = "poster" }, trigger = "poster running or done", evidence = ["original:workshop/static/gp-desk.js:1163"], pinned_by = ["gp_desk_retry_poster"] },
  { id = "M-odesk-not-live", state = "table offline, controls disabled", when = { "odesk.live" = false }, trigger = "table not connected", evidence = ["original:workshop/static/gp-desk.js:2301-2315"], pinned_by = ["workshop_desk_control"] },
  { id = "M-odesk-vorstellen-skip", state = "intro skip offered", when = { "odesk.vorstellen_skip" = true }, trigger = "an intro speaker is current", evidence = ["original:workshop/static/gp-desk.js:1058"], pinned_by = ["hub_seat_after_skip_roles"] },
  { id = "M-odesk-retry-poster", state = "retry poster offered", when = { "odesk.retry_poster" = true }, trigger = "poster failed or refused", evidence = ["original:workshop/static/gp-desk.js:1609"], pinned_by = ["gp_desk_retry_poster"] },
  { id = "M-odesk-next-due", state = "next due", when = { "odesk.next_due" = true }, trigger = "something pending", evidence = ["original:workshop/static/gp-desk.js:2301-2315"], pinned_by = ["workshop_desk_control"] },
  { id = "M-odesk-pass-due", state = "pass turn due", when = { "odesk.pass_due" = true }, trigger = "turn stuck; pass sends pass_turn", evidence = ["original:workshop/static/gp-desk.js:2277"], pinned_by = ["hub_pass_turn"] },
  { id = "M-odesk-offline", state = "offline bar", when = { "odesk.offline" = true }, trigger = "desk socket lost", evidence = ["original:workshop/static/gp-desk.js:1968"], pinned_by = ["workshop_desk_control"] },
  { id = "M-odesk-go-due", state = "Go due", when = { "odesk.go_due" = true }, trigger = "next cue due (room transition on)", evidence = ["original:workshop/static/gp-desk.js:2011", "original:workshop/static/gp-desk.js:2735"], pinned_by = ["workshop_cue_pointer_hub"] },
  { id = "M-odesk-q0-ready", state = "arrival cue ready", when = { "odesk.q0_ready" = true }, trigger = "arrival timer ready to start", evidence = ["original:workshop/static/gp-desk.js:546"], pinned_by = ["workshop_start_from_desk"] },
  { id = "M-odesk-qr-gate-open", state = "seat QR gate open", when = { "odesk.qr_gate_open" = true }, trigger = "desk opened the seat QR gate", evidence = ["original:workshop/static/gp-desk.js:2549"], pinned_by = ["workshop_seat_qr_gate_hub"] },
  { id = "M-odesk-alert-mic-missing-amber", state = "mic missing (amber)", when = { "odesk.alert_mic_missing" = "amber" }, trigger = "a seat blocked for at least 20 s", evidence = ["original:workshop/static/gp-desk.js:732-733"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-alert-mic-speaking-red", state = "mic missing for the speaker (red)", when = { "odesk.alert_mic_missing" = "red" }, trigger = "the speaking seat is blocked", evidence = ["original:workshop/static/gp-desk.js:832-841"], pinned_by = ["gp_desk_mic_gate"] },
  { id = "M-odesk-alert-turn-stuck", state = "turn stuck (red)", when = { "odesk.alert_turn_stuck" = true }, trigger = "ops reports a stuck turn", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_ops_metrics"] },
  { id = "M-odesk-alert-turn-no-ack", state = "turn not acknowledged (amber)", when = { "odesk.alert_turn_no_ack" = true }, trigger = "turn sent, no ack", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_ops_metrics"] },
  { id = "M-odesk-alert-seat-conflict", state = "seat conflict alert", when = { "odesk.alert_seat_conflict" = ">=1" }, trigger = "a seat claim was refused (seat taken)", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_seat_wins"] },
  { id = "M-odesk-alert-seats-missing-amber", state = "seats missing in the interview", when = { "odesk.alert_seats_missing" = "amber" }, trigger = "interview running with seats not connected", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_interview_connected_ring"] },
  { id = "M-odesk-alert-not-recognised", state = "not recognised alert", when = { "odesk.alert_not_recognised" = true }, trigger = "turn state not_recognised", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_seat_label_filter"] },
  { id = "M-odesk-alert-prologue-late", state = "prologue late alert", when = { "odesk.alert_prologue_late" = true }, trigger = "prologue late", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["workshop_prologue_time"] },
  { id = "M-odesk-alert-reconnects", state = "reconnects alert", when = { "odesk.alert_reconnects" = true }, trigger = "phones reconnecting repeatedly", evidence = ["original:workshop/static/gp-desk.js:741-860"], pinned_by = ["hub_ops_metrics"] },
]
```

- [ ] **Step 4: Wire it in and run**

Set `include = ["matrix/phone.toml", "matrix/tdesk.toml", "matrix/odesk.toml"]`. Then run `python3 -m tools.parity matrix-md`.

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py`
Expected: all pass.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 109 rows, 53 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tests/test_parity_matrix_rows.py
git commit -s -m "feat(parity): table desk and overview desk rows of the state matrix" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A5: wall, floor and room rows

**Files:**
- Create: `docs/parity/matrix/wall.toml`, `docs/parity/matrix/floor.toml`, `docs/parity/matrix/room.toml`
- Modify: head include, twin, `tests/test_parity_matrix_rows.py`

**Interfaces:**
- Produces: facts `wall.room_mode`, `wall.hint`, `wall.empty`, `wall.empty_groups`, `wall.groups`, `wall.feedback`, `wall.goodbye`, `wall.steps_band`, `wall.legend`, `wall.terms`, `wall.posters`; `floor.seat_qr`, `floor.seat_marker`, `floor.mic_badges`, `floor.table_complete`, `floor.qr_gate`, `floor.grid_faded`, `floor.blackout`, `floor.testgrid`, `floor.feedback_circle`; `room.mode`. Rows `M-wall-*`, `M-floor-*`, `M-room-*`.

- [ ] **Step 1: Write the failing test**: `MINIMUM` gains `"wall": 20, "floor": 10, "room": 2`. `NAMED` gains:

```python
    "wall": ["M-wall-room-mode-transition", "M-wall-empty", "M-wall-empty-groups", "M-wall-feedback",
             "M-wall-goodbye", "M-wall-hint-interview", "M-wall-hint-prologue"],
    "floor": ["M-floor-seat-qr", "M-floor-seat-marker", "M-floor-qr-gate-open", "M-floor-grid-faded"],
    "room": ["M-room-projection", "M-room-fit"],
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_rows.py`
Expected: FAIL on `wall-20`, `floor-10`, `room-2` and the named lists.

- [ ] **Step 3: Write the rows**

```toml
# docs/parity/matrix/wall.toml
surface = "wall"

[facts."wall.room_mode"]
type = "enum"
values = ["work", "transition"]
says = "room mode; transition shows the overlay and hides hint, timers and legend"
evidence = ["original:workshop/static/wall.js:4527", "original:workshop/hub.py:564", "original:workshop/hub.py:621"]

[facts."wall.room_phase"]
type = "enum"
values = ["none", "welcome", "time_travel", "envision", "feedback"]
says = "room-mode phase of the overlay"
evidence = ["original:workshop/hub.py:591"]

[facts."wall.hint"]
type = "enum"
values = ["none", "arrive", "login", "introduce", "roleFinding", "interview", "sort", "prologue", "feedback", "goodbye"]
says = "hint key the wall shows (cleared while someone speaks or the overlay is up)"
evidence = ["original:workshop/wall.py:965-1027", "original:workshop/wall.py:1070", "original:workshop/static/wall.js:574"]

[facts."wall.empty"]
type = "bool"
says = "no terms seen yet (body data-wall-empty)"
evidence = ["original:workshop/static/wall.js:3213-3218"]

[facts."wall.empty_groups"]
type = "count"
says = "groups drawn empty (class group-point-empty)"
evidence = ["original:workshop/static/wall.js:2569-2598", "original:workshop/static/wall.js:1370"]

[facts."wall.groups"]
type = "count"
says = "groups on the wall"
evidence = ["original:workshop/static/wall.js:2569-2598"]

[facts."wall.terms"]
type = "count"
says = "term nodes on the wall"
evidence = ["original:workshop/static/wall.js:3213-3218"]

[facts."wall.posters"]
type = "count"
says = "posters on the wall"
evidence = ["original:workshop/static/wall.js:2816"]

[facts."wall.feedback"]
type = "bool"
says = "feedback wall active (quotes, posters, persons frozen)"
evidence = ["original:workshop/static/wall.js:1316", "original:workshop/wall.py:2088"]

[facts."wall.goodbye"]
type = "bool"
says = "goodbye hint and QR codes shown"
evidence = ["original:workshop/wall.py:2090", "original:workshop/static/wall.js:3239", "original:workshop/static/wall.js:3252"]

[facts."wall.steps_band"]
type = "bool"
says = "steps band shown (body data-wall-step)"
evidence = ["original:workshop/static/wall.js:478"]

[facts."wall.legend"]
type = "bool"
says = "legend started (latched)"
evidence = ["original:workshop/static/wall.js:3250"]

[facts."wall.speaking"]
type = "count"
says = "persons highlighted as speaking"
evidence = ["original:workshop/static/wall.js:574"]

rows = [
  { id = "M-wall-room-mode-work", state = "work mode", when = { "wall.room_mode" = "work" }, trigger = "room mode work", evidence = ["original:workshop/static/wall.js:4527"], pinned_by = ["workshop_room_mode_wall"] },
  { id = "M-wall-room-mode-transition", state = "transition overlay", when = { "wall.room_mode" = "transition" }, trigger = "room mode transition", evidence = ["original:workshop/static/wall.js:4527"], pinned_by = ["workshop_room_mode_wall"] },
  { id = "M-wall-transition-welcome", state = "transition: welcome", when = { "wall.room_mode" = "transition", "wall.room_phase" = "welcome" }, trigger = "transition into the welcome phase", evidence = ["original:workshop/hub.py:591"], pinned_by = ["workshop_room_mode"] },
  { id = "M-wall-transition-time-travel", state = "transition: time travel (grid latched hidden)", when = { "wall.room_mode" = "transition", "wall.room_phase" = "time_travel" }, trigger = "transition into time travel", evidence = ["original:workshop/hub.py:591", "original:workshop/static/wall.js:4527"], pinned_by = ["workshop_wall_grid_transition_live"] },
  { id = "M-wall-transition-envision", state = "transition: envision", when = { "wall.room_mode" = "transition", "wall.room_phase" = "envision" }, trigger = "transition into envision", evidence = ["original:workshop/hub.py:591"], pinned_by = ["workshop_room_mode"] },
  { id = "M-wall-transition-feedback", state = "transition: feedback", when = { "wall.room_mode" = "transition", "wall.room_phase" = "feedback" }, trigger = "transition into feedback", evidence = ["original:workshop/hub.py:591"], pinned_by = ["wall_q8_transition"] },
  { id = "M-wall-hint-arrive", state = "hint arrive", when = { "wall.hint" = "arrive" }, trigger = "cue 0, before login", evidence = ["original:workshop/static/wall-hint-timer.js:88-94"], pinned_by = ["wall_hint_timer"] },
  { id = "M-wall-hint-login", state = "hint login", when = { "wall.hint" = "login" }, trigger = "cue 0b login", evidence = ["original:workshop/static/wall-hint-timer.js:88-94"], pinned_by = ["workshop_wall_q0b_prego"] },
  { id = "M-wall-hint-introduce", state = "hint introduce", when = { "wall.hint" = "introduce" }, trigger = "intro round at the highest-ranked table", evidence = ["original:workshop/wall.py:965-1027"], pinned_by = ["wall_hint_timer"] },
  { id = "M-wall-hint-role-finding", state = "hint role finding", when = { "wall.hint" = "roleFinding" }, trigger = "role finding", evidence = ["original:workshop/wall.py:965-1027"], pinned_by = ["wall_hint_timer"] },
  { id = "M-wall-hint-interview", state = "hint interview", when = { "wall.hint" = "interview" }, trigger = "interview step", evidence = ["original:workshop/wall.py:965-1027"], pinned_by = ["wall_hint_timer"] },
  { id = "M-wall-hint-sort", state = "hint sort", when = { "wall.hint" = "sort" }, trigger = "sort step", evidence = ["original:workshop/wall.py:965-1027"], pinned_by = ["wall_hint_timer"] },
  { id = "M-wall-hint-prologue", state = "hint prologue", when = { "wall.hint" = "prologue" }, trigger = "prologue step, or feedback without an active round", evidence = ["original:workshop/wall.py:965-1027", "original:workshop/static/wall-hint-timer.js:116"], pinned_by = ["workshop_wall_prologue_hint"] },
  { id = "M-wall-hint-feedback", state = "hint feedback", when = { "wall.hint" = "feedback" }, trigger = "feedback round active", evidence = ["original:workshop/static/wall-hint-timer.js:116"], pinned_by = ["workshop_wall_feedback_hint"] },
  { id = "M-wall-hint-none-speaking", state = "hint cleared while speaking", when = { "wall.hint" = "none", "wall.speaking" = ">=1" }, trigger = "someone speaks", evidence = ["original:workshop/static/wall.js:574"], pinned_by = ["workshop_wall_speaking_browser"] },
  { id = "M-wall-empty", state = "empty wall", when = { "wall.empty" = true }, trigger = "no term seen yet", evidence = ["original:workshop/static/wall.js:3213-3218"], pinned_by = ["workshop_wall_page"] },
  { id = "M-wall-terms", state = "terms on the wall", when = { "wall.empty" = false, "wall.terms" = ">=1" }, trigger = "first term arrived", evidence = ["original:workshop/static/wall.js:3213-3218"], pinned_by = ["workshop_terms"] },
  { id = "M-wall-empty-groups", state = "some groups drawn empty", when = { "wall.empty_groups" = ">=1" }, trigger = "a group has no persons, terms, quote or poster (or feedback is active)", evidence = ["original:workshop/static/wall.js:2569-2598"], pinned_by = ["workshop_wall_empty_groups"] },
  { id = "M-wall-no-empty-groups", state = "every group filled", when = { "wall.empty_groups" = "==0", "wall.groups" = ">=1" }, trigger = "every group has content (class removed again)", evidence = ["original:workshop/static/wall.js:2569-2598"], pinned_by = ["workshop_wall_empty_groups"] },
  { id = "M-wall-posters", state = "posters on the wall", when = { "wall.posters" = ">=1" }, trigger = "a poster is done", evidence = ["original:workshop/static/wall.js:2816"], pinned_by = ["workshop_wall_poster_visible_timing"] },
  { id = "M-wall-feedback", state = "feedback wall", when = { "wall.feedback" = true }, trigger = "feedback wall active", evidence = ["original:workshop/static/wall.js:1316"], pinned_by = ["workshop_wall_feedback_step"] },
  { id = "M-wall-goodbye", state = "goodbye", when = { "wall.goodbye" = true }, trigger = "goodbye active", evidence = ["original:workshop/wall.py:2090"], pinned_by = ["workshop_wall_feedback_look"] },
  { id = "M-wall-steps-band", state = "steps band", when = { "wall.steps_band" = true }, trigger = "steps band shown", evidence = ["original:workshop/static/wall.js:478"], pinned_by = ["workshop_wall_steps"] },
  { id = "M-wall-legend", state = "legend shown", when = { "wall.legend" = true }, trigger = "legend started", evidence = ["original:workshop/static/wall.js:3250"], pinned_by = ["wall_legend"] },
]
```

```toml
# docs/parity/matrix/floor.toml
surface = "floor"

[facts."floor.seat_qr"]
type = "count"
says = "seats showing a QR code"
evidence = ["original:workshop/static/floor-markers.js:161", "original:workshop/static/floor-markers.js:201"]

[facts."floor.seat_marker"]
type = "count"
says = "seats showing a marker"
evidence = ["original:workshop/static/floor-markers.js:161"]

[facts."floor.mic_badges"]
type = "count"
says = "seats with a connected-mic badge"
evidence = ["original:workshop/static/floor-markers.js:113"]

[facts."floor.table_complete"]
type = "count"
says = "tables pulsing as complete"
evidence = ["original:workshop/static/floor-markers.js:211"]

[facts."floor.qr_gate"]
type = "bool"
says = "seat QR gate open"
evidence = ["original:workshop/static/floor.js:831", "original:workshop/static/floor.js:868", "original:workshop/static/floor.js:891"]

[facts."floor.grid_faded"]
type = "bool"
says = "grid faded by a room transition (no colour overlay on the floor)"
evidence = ["original:workshop/static/floor.js:993"]

[facts."floor.blackout"]
type = "bool"
says = "blackout"
evidence = ["original:workshop/static/floor.js:791"]

[facts."floor.testgrid"]
type = "bool"
says = "test grid"
evidence = ["original:workshop/static/floor.js:803"]

[facts."floor.feedback_circle"]
type = "bool"
says = "feedback circle on"
evidence = ["original:workshop/static/floor.js:1080"]

rows = [
  { id = "M-floor-seat-qr", state = "seat QR codes", when = { "floor.seat_qr" = ">=1" }, trigger = "seat not logged in; strict from cue 2 (only seats that logged in before)", evidence = ["original:workshop/static/floor-markers.js:201"], pinned_by = ["workshop_floor_qrcode"] },
  { id = "M-floor-no-seat-qr", state = "no seat QR codes", when = { "floor.seat_qr" = "==0" }, trigger = "every seat logged in, or QR not allowed", evidence = ["original:workshop/static/floor-markers.js:201"], pinned_by = ["workshop_floor_qrcode"] },
  { id = "M-floor-seat-marker", state = "seat markers", when = { "floor.seat_marker" = ">=1" }, trigger = "seat logged in (with grace after a disconnect)", evidence = ["original:workshop/static/floor-markers.js:161"], pinned_by = ["workshop_floor_markers"] },
  { id = "M-floor-mic-badge", state = "mic badges", when = { "floor.mic_badges" = ">=1" }, trigger = "a seat's mic connected", evidence = ["original:workshop/static/floor-markers.js:113"], pinned_by = ["workshop_floor_markers_render"] },
  { id = "M-floor-table-complete", state = "complete table pulse", when = { "floor.table_complete" = ">=1" }, trigger = "every seat of a table logged in", evidence = ["original:workshop/static/floor-markers.js:211"], pinned_by = ["workshop_floor_markers_render"] },
  { id = "M-floor-qr-gate-open", state = "QR gate open", when = { "floor.qr_gate" = true }, trigger = "desk or hub opened the seat QR gate", evidence = ["original:workshop/static/floor.js:831"], pinned_by = ["workshop_seat_qr_gate_hub"] },
  { id = "M-floor-qr-gate-closed", state = "QR gate closed", when = { "floor.qr_gate" = false }, trigger = "gate closed", evidence = ["original:workshop/static/floor.js:831"], pinned_by = ["workshop_seat_qr_gate_hub"] },
  { id = "M-floor-grid-faded", state = "grid faded", when = { "floor.grid_faded" = true }, trigger = "room transition", evidence = ["original:workshop/static/floor.js:993"], pinned_by = ["workshop_room_mode_floor"] },
  { id = "M-floor-blackout", state = "blackout", when = { "floor.blackout" = true }, trigger = "blackout switched on", evidence = ["original:workshop/static/floor.js:791"], pinned_by = ["workshop_floor_page"] },
  { id = "M-floor-testgrid", state = "test grid", when = { "floor.testgrid" = true }, trigger = "test grid switched on", evidence = ["original:workshop/static/floor.js:803"], pinned_by = ["workshop_floor_calibrate"] },
  { id = "M-floor-feedback-circle", state = "feedback circle", when = { "floor.feedback_circle" = true }, trigger = "feedback circle mode on", evidence = ["original:workshop/static/floor.js:1080"], pinned_by = ["workshop_floor_feedback_circle"] },
]
```

```toml
# docs/parity/matrix/room.toml
surface = "room"

[facts."room.mode"]
type = "enum"
values = ["projection", "fit"]
says = "projection mode (?mode=projection) or fit to window; everything else comes from the embedded floor and wall frames"
evidence = ["original:workshop/static/room.js:20", "original:workshop/static/room.js:67-78"]

[facts."room.frames"]
type = "count"
says = "embedded frames (one floor plus four wall frames)"
evidence = ["original:workshop/static/room.js:20"]

rows = [
  { id = "M-room-projection", state = "projection", when = { "room.mode" = "projection" }, trigger = "URL mode projection", evidence = ["original:workshop/static/room.js:20"], pinned_by = ["workshop_room_page"] },
  { id = "M-room-fit", state = "fit to window", when = { "room.mode" = "fit" }, trigger = "no mode parameter", evidence = ["original:workshop/static/room.js:67-78"], pinned_by = ["workshop_room_page"] },
]
```

- [ ] **Step 4: Wire it in and run**

Extend `include` with `"matrix/wall.toml", "matrix/floor.toml", "matrix/room.toml"`, then `python3 -m tools.parity matrix-md`.

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py`
Expected: all pass.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 146 rows, 77 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tests/test_parity_matrix_rows.py
git commit -s -m "feat(parity): wall, floor and room rows of the state matrix" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A6: results and feedback rows

**Files:**
- Create: `docs/parity/matrix/results.toml`, `docs/parity/matrix/feedback.toml`
- Modify: head include, twin, `tests/test_parity_matrix_rows.py`

**Interfaces:**
- Produces: facts `results.page`, `results.http`, `results.entries`, `results.poster`, `results.graph_empty`; `feedback.state`. Rows `M-results-*`, `M-feedback-*`.

- [ ] **Step 1: Write the failing test**: `MINIMUM` gains `"results": 9, "feedback": 7`. `NAMED` gains:

```python
    "results": ["M-results-landing", "M-results-redirect", "M-results-gone", "M-results-table-404"],
    "feedback": ["M-feedback-idle", "M-feedback-recording", "M-feedback-saved", "M-feedback-failed",
                 "M-feedback-denied"],
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_rows.py`
Expected: FAIL on `results-9`, `feedback-7` and the named lists.

- [ ] **Step 3: Write the rows**

```toml
# docs/parity/matrix/results.toml
surface = "results"

[facts."results.page"]
type = "enum"
values = ["landing", "index", "table", "graph", "list", "gone", "not-found"]
says = "which results page answered"
evidence = ["original:workshop/conference_app.py:813", "original:workshop/conference_app.py:714", "original:workshop/conference_app.py:788"]

[facts."results.http"]
type = "enum"
values = ["200", "302", "404", "410"]
says = "HTTP status of the page"
evidence = ["original:workshop/conference_app.py:192-225", "original:workshop/conference_app.py:714"]

[facts."results.entries"]
type = "count"
says = "released table entries in the gallery"
evidence = ["original:workshop/conference_app.py:474", "original:workshop/conference_app.py:494"]

[facts."results.poster"]
type = "bool"
says = "poster block present"
evidence = ["original:workshop/conference_app.py:159"]

[facts."results.graph_empty"]
type = "bool"
says = "empty-graph state"
evidence = ["original:workshop/conference_app.py:546"]

rows = [
  { id = "M-results-landing", state = "landing page", when = { "results.page" = "landing" }, trigger = "cue before results_from_cue, or retention expired, or no entries", evidence = ["original:workshop/conference_app.py:813"], pinned_by = ["workshop_results"] },
  { id = "M-results-redirect", state = "root redirects to results", when = { "results.http" = "302" }, trigger = "cue at or past results_from_cue, retention valid, entries exist", evidence = ["original:workshop/conference_app.py:813"], pinned_by = ["workshop_results"] },
  { id = "M-results-index-empty", state = "gallery empty", when = { "results.page" = "index", "results.entries" = "==0" }, trigger = "no released entry", evidence = ["original:workshop/conference_app.py:474"], pinned_by = ["workshop_results"] },
  { id = "M-results-index", state = "gallery with entries", when = { "results.page" = "index", "results.entries" = ">=1" }, trigger = "at least one released table", evidence = ["original:workshop/conference_app.py:494"], pinned_by = ["workshop_release"] },
  { id = "M-results-table", state = "table page", when = { "results.page" = "table", "results.http" = "200" }, trigger = "table released", evidence = ["original:workshop/conference_app.py:192-225"], pinned_by = ["workshop_release"] },
  { id = "M-results-table-404", state = "table page not found", when = { "results.page" = "not-found", "results.http" = "404" }, trigger = "table not released, withdrawn, invalid or wrong", evidence = ["original:workshop/conference_app.py:192-225"], pinned_by = ["workshop_release"] },
  { id = "M-results-poster-absent", state = "table page without poster", when = { "results.page" = "table", "results.poster" = false }, trigger = "poster not ok, version mismatch, file missing or placeholder title", evidence = ["original:workshop/conference_app.py:159"], pinned_by = ["workshop_poster"] },
  { id = "M-results-graph", state = "graph page", when = { "results.page" = "graph", "results.graph_empty" = false }, trigger = "graph with terms", evidence = ["original:workshop/conference_app.py:546"], pinned_by = ["workshop_results"] },
  { id = "M-results-graph-empty", state = "empty graph", when = { "results.page" = "graph", "results.graph_empty" = true }, trigger = "graph without terms", evidence = ["original:workshop/conference_app.py:546"], pinned_by = ["workshop_results"] },
  { id = "M-results-gone", state = "gone (410)", when = { "results.page" = "gone", "results.http" = "410" }, trigger = "retention expired", evidence = ["original:workshop/conference_app.py:714", "original:workshop/conference_app.py:788"], pinned_by = ["workshop_results"] },
  { id = "M-results-list-empty", state = "app list empty", when = { "results.page" = "list", "results.entries" = "==0" }, trigger = "token list view without entries", evidence = ["original:workshop/conference_app.py:344", "original:workshop/conference_app.py:361"], pinned_by = ["workshop_app"] },
]
```

```toml
# docs/parity/matrix/feedback.toml
surface = "feedback"

[facts."feedback.state"]
type = "enum"
values = ["idle", "recording", "uploading", "saved", "failed", "denied", "unsupported"]
says = "feedback recorder page state"
evidence = ["original:workshop/static/feedback.html:83", "original:workshop/static/feedback.html:120-122"]

[facts."feedback.http"]
type = "enum"
values = ["200", "400", "404"]
says = "status of the page or its upload"
evidence = ["original:workshop/feedback_rec.py:177-205"]

rows = [
  { id = "M-feedback-idle", state = "idle", when = { "feedback.state" = "idle" }, trigger = "page loaded, speak button visible", evidence = ["original:workshop/static/feedback.html:120-122"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-recording", state = "recording", when = { "feedback.state" = "recording" }, trigger = "speak tapped, mic granted", evidence = ["original:workshop/static/feedback.html:120-122"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-uploading", state = "uploading", when = { "feedback.state" = "uploading" }, trigger = "stop tapped, upload running", evidence = ["original:workshop/static/feedback.html:83"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-saved", state = "saved", when = { "feedback.state" = "saved" }, trigger = "upload accepted", evidence = ["original:workshop/static/feedback.html:92"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-failed", state = "upload failed, retry", when = { "feedback.state" = "failed" }, trigger = "upload refused (bad table or seat, length, size) or network error", evidence = ["original:workshop/static/feedback.html:95-96", "original:workshop/feedback_rec.py:181-205"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-denied", state = "mic denied", when = { "feedback.state" = "denied" }, trigger = "mic permission refused", evidence = ["original:workshop/static/feedback.html:106"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-unsupported", state = "unsupported browser", when = { "feedback.state" = "unsupported" }, trigger = "no recorder support, speak disabled", evidence = ["original:workshop/static/feedback.html:132-133"], pinned_by = ["workshop_feedback_rec"] },
  { id = "M-feedback-404", state = "token refused", when = { "feedback.http" = "404" }, trigger = "wrong token", evidence = ["original:workshop/feedback_rec.py:177"], pinned_by = ["workshop_feedback_rec"] },
]
```

- [ ] **Step 4: Wire it in and run**

Extend `include` with `"matrix/results.toml", "matrix/feedback.toml"`, then run `python3 -m tools.parity matrix-md`.

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py`
Expected: all pass.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 165 rows, 84 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tests/test_parity_matrix_rows.py
git commit -s -m "feat(parity): results and feedback recorder rows of the state matrix" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A7: group page, monitor and ticker rows (InScribe Production, for #358/#359)

**Files:**
- Create: `docs/parity/matrix/group.toml`, `docs/parity/matrix/monitor.toml`, `docs/parity/matrix/ticker.toml`
- Modify: head include, twin, `tests/test_parity_matrix_rows.py`

**Interfaces:**
- Produces: facts `group.phase`, `group.tab`, `group.tab_cothinker`, `group.chat`, `group.workbench_editable`, `group.workbench_content`, `group.workbench_phase`, `group.interview_mode`, `group.interview_button`, `group.discussion_button`, `group.stepper`; `monitor.groups`, `monitor.progress`, `monitor.interview_badge`, `monitor.attention`, `monitor.log_collapsed`, `monitor.designed`, `monitor.translated`; `ticker.entries`, `ticker.newest`, `ticker.aged`, `ticker.status`. Rows `M-group-*`, `M-monitor-*`, `M-ticker-*`.

The rows come from the interview-theater rig's phase x surface matrix (9 phases `pre, 1..7, post`; the `dashboard` and `dashboard_ticker` cells apply in all 9) and from that build's code. Pins carry the `interview:` prefix.

- [ ] **Step 1: Write the failing test**: `MINIMUM` gains `"group": 16, "monitor": 6, "ticker": 4`. `NAMED` gains:

```python
    "group": ["M-group-tab-cothinker-visible", "M-group-interview-mode", "M-group-workbench-editable"],
    "monitor": ["M-monitor-interview-badge", "M-monitor-attention"],
    "ticker": ["M-ticker-newest", "M-ticker-aged"],
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_rows.py`
Expected: FAIL on `group-16`, `monitor-6`, `ticker-4` and the named lists.

- [ ] **Step 3: Write the rows**

```toml
# docs/parity/matrix/group.toml
surface = "group"

[facts."group.phase"]
type = "enum"
values = ["pre", "1", "2", "3", "4", "5", "6", "7", "post"]
says = "working phase of the group"
evidence = ["original:interview_theater/web_vereint.py:2649-2652"]

[facts."group.tab"]
type = "enum"
values = ["chat", "stand", "textbuch", "buehne"]
says = "active tab (chat, workbench, script, CoThinker)"
evidence = ["original:interview_theater/web_vereint.py:2609"]

[facts."group.tab_cothinker"]
type = "bool"
says = "CoThinker tab visible (discussion active or cards in the CoThinker)"
evidence = ["original:interview_theater/web_vereint.py:2649-2652"]

[facts."group.chat"]
type = "bool"
says = "chat present"
evidence = ["original:interview_theater/web_vereint.py:2635"]

[facts."group.workbench_editable"]
type = "bool"
says = "workbench editable"
evidence = ["original:interview_theater/web_vereint.py:2631"]

[facts."group.workbench_content"]
type = "enum"
values = ["none", "terms", "questions", "interviews", "frame"]
says = "workbench content branch by phase number"
evidence = ["original:interview_theater/web.py:3961", "original:interview_theater/web.py:3973", "original:interview_theater/web.py:3980", "original:interview_theater/web.py:3986"]

[facts."group.workbench_phase"]
type = "enum"
values = ["open", "active", "done"]
says = "workbench phase marker"
evidence = ["original:interview_theater/web.py:4137-4139"]

[facts."group.interview_mode"]
type = "bool"
says = "interview mode on (since a timestamp)"
evidence = ["original:interview_theater/web_daten.py:2435", "original:interview_theater/web_daten.py:2444"]

[facts."group.interview_button"]
type = "bool"
says = "interview button shown in the chat footer"
evidence = ["original:interview_theater/web_daten.py:2448"]

[facts."group.discussion_button"]
type = "bool"
says = "discussion button shown in the chat footer"
evidence = ["original:interview_theater/web_daten.py:2467"]

[facts."group.stepper"]
type = "count"
says = "phase stepper segments"
evidence = ["original:interview_theater/web_vereint.py:2633"]

rows = [
  { id = "M-group-phase-pre", state = "before the first phase", when = { "group.phase" = "pre" }, trigger = "group created, no phase started", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-1", state = "phase 1", when = { "group.phase" = "1" }, trigger = "phase 1 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-2", state = "phase 2", when = { "group.phase" = "2" }, trigger = "phase 2 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-3", state = "phase 3", when = { "group.phase" = "3" }, trigger = "phase 3 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-4", state = "phase 4", when = { "group.phase" = "4" }, trigger = "phase 4 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-5", state = "phase 5", when = { "group.phase" = "5" }, trigger = "phase 5 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-6", state = "phase 6", when = { "group.phase" = "6" }, trigger = "phase 6 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-7", state = "phase 7", when = { "group.phase" = "7" }, trigger = "phase 7 active", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-phase-post", state = "after the last phase", when = { "group.phase" = "post" }, trigger = "all phases done", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:roadmap"] },
  { id = "M-group-tab-cothinker-visible", state = "CoThinker tab visible", when = { "group.tab_cothinker" = true }, trigger = "discussion active or cards in the CoThinker", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:web_vereint_cothinker_status"] },
  { id = "M-group-tab-cothinker-hidden", state = "CoThinker tab hidden", when = { "group.tab_cothinker" = false }, trigger = "no discussion and no cards", evidence = ["original:interview_theater/web_vereint.py:2649-2652"], pinned_by = ["interview:web_vereint_cothinker_status"] },
  { id = "M-group-tab-chat", state = "chat tab", when = { "group.tab" = "chat" }, trigger = "default tab", evidence = ["original:interview_theater/web_vereint.py:2609"], pinned_by = ["interview:web_vereint"] },
  { id = "M-group-tab-workbench", state = "workbench tab", when = { "group.tab" = "stand" }, trigger = "workbench tab chosen", evidence = ["original:interview_theater/web.py:4119"], pinned_by = ["interview:werkbank_vereint"] },
  { id = "M-group-tab-script", state = "script tab", when = { "group.tab" = "textbuch" }, trigger = "script tab chosen", evidence = ["original:interview_theater/web.py:5391"], pinned_by = ["interview:web_textbuch"] },
  { id = "M-group-tab-cothinker", state = "CoThinker tab", when = { "group.tab" = "buehne" }, trigger = "CoThinker tab chosen", evidence = ["original:interview_theater/web.py:3654"], pinned_by = ["interview:buehne_nav_js"] },
  { id = "M-group-no-chat", state = "no chat", when = { "group.chat" = false }, trigger = "no chat for the group", evidence = ["original:interview_theater/web_vereint.py:2635"], pinned_by = ["interview:web_vereint"] },
  { id = "M-group-workbench-editable", state = "workbench editable", when = { "group.workbench_editable" = true }, trigger = "the phase allows editing", evidence = ["original:interview_theater/web_vereint.py:2631"], pinned_by = ["interview:werkbank_schalter"] },
  { id = "M-group-workbench-readonly", state = "workbench read-only", when = { "group.workbench_editable" = false }, trigger = "the phase forbids editing", evidence = ["original:interview_theater/web_vereint.py:2631"], pinned_by = ["interview:werkbank_schalter"] },
  { id = "M-group-workbench-terms", state = "workbench: terms", when = { "group.workbench_content" = "terms" }, trigger = "phase number selects terms", evidence = ["original:interview_theater/web.py:3961"], pinned_by = ["interview:begriffsboard_web"] },
  { id = "M-group-workbench-questions", state = "workbench: questions", when = { "group.workbench_content" = "questions" }, trigger = "phase number selects questions", evidence = ["original:interview_theater/web.py:3973"], pinned_by = ["interview:fragen_sortieren"] },
  { id = "M-group-workbench-interviews", state = "workbench: interviews", when = { "group.workbench_content" = "interviews" }, trigger = "phase number selects interviews", evidence = ["original:interview_theater/web.py:3980"], pinned_by = ["interview:werkbank_web"] },
  { id = "M-group-workbench-frame", state = "workbench: frame", when = { "group.workbench_content" = "frame" }, trigger = "phase number selects the frame", evidence = ["original:interview_theater/web.py:3986"], pinned_by = ["interview:werkbank_web"] },
  { id = "M-group-interview-mode", state = "interview mode", when = { "group.interview_mode" = true }, trigger = "interview mode switched on", evidence = ["original:interview_theater/web_daten.py:2435"], pinned_by = ["interview:web_vereint_strom_js"] },
  { id = "M-group-interview-button", state = "interview button offered", when = { "group.interview_button" = true }, trigger = "interview possible in this phase", evidence = ["original:interview_theater/web_daten.py:2448"], pinned_by = ["interview:web_vereint"] },
  { id = "M-group-discussion-button", state = "discussion button offered", when = { "group.discussion_button" = true }, trigger = "discussion possible", evidence = ["original:interview_theater/web_daten.py:2467"], pinned_by = ["interview:web_vereint"] },
]
```

```toml
# docs/parity/matrix/monitor.toml
surface = "monitor"

[facts."monitor.groups"]
type = "count"
says = "group cards on the monitor"
evidence = ["original:interview_theater/web.py:2379"]

[facts."monitor.progress"]
type = "enum"
values = ["pre", "1", "2", "3", "4", "5", "6", "7", "post"]
says = "progress marker of the first group card"
evidence = ["original:interview_theater/web.py:2487", "original:interview_theater/web.py:2768"]

[facts."monitor.interview_badge"]
type = "count"
says = "group cards showing the interview badge"
evidence = ["original:interview_theater/web.py:2413"]

[facts."monitor.attention"]
type = "count"
says = "group cards showing an attention marker"
evidence = ["original:interview_theater/web.py:2790"]

[facts."monitor.log_collapsed"]
type = "bool"
says = "log collapsed by profile switch"
evidence = ["original:interview_theater/web.py:2398"]

[facts."monitor.designed"]
type = "bool"
says = "designed look by profile switch"
evidence = ["original:interview_theater/web.py:2401"]

[facts."monitor.translated"]
type = "bool"
says = "English translation by profile switch"
evidence = ["original:interview_theater/web.py:2405"]

rows = [
  { id = "M-monitor-groups", state = "group cards", when = { "monitor.groups" = ">=1" }, trigger = "groups exist", evidence = ["original:interview_theater/web.py:2379"], pinned_by = ["interview:web_dashboard_gestalt"] },
  { id = "M-monitor-no-groups", state = "no group cards", when = { "monitor.groups" = "==0" }, trigger = "no group", evidence = ["original:interview_theater/web.py:2379"], pinned_by = ["interview:web_dashboard_gestalt"] },
  { id = "M-monitor-interview-badge", state = "interview badge", when = { "monitor.interview_badge" = ">=1" }, trigger = "a group is in interview mode", evidence = ["original:interview_theater/web.py:2413"], pinned_by = ["interview:dashboard_interviews_voll"] },
  { id = "M-monitor-attention", state = "attention marker", when = { "monitor.attention" = ">=1" }, trigger = "a group needs attention", evidence = ["original:interview_theater/web.py:2790"], pinned_by = ["interview:web_dashboard_fragen"] },
  { id = "M-monitor-log-collapsed", state = "log collapsed", when = { "monitor.log_collapsed" = true }, trigger = "profile collapses the log", evidence = ["original:interview_theater/web.py:2398"], pinned_by = ["interview:web_dashboard_gestalt"] },
  { id = "M-monitor-translated", state = "translated", when = { "monitor.translated" = true }, trigger = "profile translates to English", evidence = ["original:interview_theater/web.py:2405"], pinned_by = ["interview:web_dashboard_uebersetzung"] },
  { id = "M-monitor-progress-post", state = "progress after the last phase", when = { "monitor.progress" = "post" }, trigger = "group finished", evidence = ["original:interview_theater/web.py:2768"], pinned_by = ["interview:web_dashboard_gestalt"] },
]
```

```toml
# docs/parity/matrix/ticker.toml
surface = "ticker"

[facts."ticker.entries"]
type = "count"
says = "ticker entries"
evidence = ["original:interview_theater/web.py:2550"]

[facts."ticker.newest"]
type = "bool"
says = "first entry marked newest"
evidence = ["original:interview_theater/web.py:2746"]

[facts."ticker.aged"]
type = "count"
says = "entries shown with an age"
evidence = ["original:interview_theater/web.py:2591", "original:interview_theater/web.py:2599"]

[facts."ticker.status"]
type = "enum"
values = ["none", "running", "stopped"]
says = "ticker status line"
evidence = ["original:interview_theater/web.py:2627"]

rows = [
  { id = "M-ticker-empty", state = "no entries", when = { "ticker.entries" = "==0" }, trigger = "ticker file empty or not configured", evidence = ["original:interview_theater/web.py:2723", "original:interview_theater/web.py:2735"], pinned_by = ["interview:web_ticker"] },
  { id = "M-ticker-newest", state = "newest entry marked", when = { "ticker.entries" = ">=1", "ticker.newest" = true }, trigger = "entries exist; the first is the newest", evidence = ["original:interview_theater/web.py:2746"], pinned_by = ["interview:web_ticker"] },
  { id = "M-ticker-aged", state = "entries with age", when = { "ticker.aged" = ">=1" }, trigger = "entries older than the age threshold", evidence = ["original:interview_theater/web.py:2591"], pinned_by = ["interview:web_ticker"] },
  { id = "M-ticker-status-running", state = "status running", when = { "ticker.status" = "running" }, trigger = "ticker source running", evidence = ["original:interview_theater/web.py:2627"], pinned_by = ["interview:ticker_status_lauf"] },
  { id = "M-ticker-status-stopped", state = "status stopped", when = { "ticker.status" = "stopped" }, trigger = "ticker source stopped", evidence = ["original:interview_theater/web.py:2627"], pinned_by = ["interview:ticker_status_lauf"] },
]
```

- [ ] **Step 4: Wire it in and run**

Extend `include` with `"matrix/group.toml", "matrix/monitor.toml", "matrix/ticker.toml"`, then run `python3 -m tools.parity matrix-md`.

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py`
Expected: all pass.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 202 rows, 106 facts, 0 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tests/test_parity_matrix_rows.py
git commit -s -m "feat(parity): group page, monitor and ticker rows of the state matrix" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A8: event vocabulary, README and the evidence-path test

**Files:**
- Modify: `docs/parity/state-matrix.toml` (append `[events.*]`)
- Create: `docs/parity/README.md`
- Create: `tests/test_parity_matrix_evidence.py`
- Modify: `docs/parity/state-matrix.md` (regenerated)

**Interfaces:**
- Produces: the event names of D §4.4. Each event has `dir`, `surface`, `says`, `evidence`, optional `facts` (payload facts kept) and `count_stable` (default true). Part B's extractors map raw frames onto exactly these names.
- Produces: `PARITY_ORIGINAL_WORKSHOP_TREE` / `PARITY_ORIGINAL_INTERVIEW_TREE` environment variables, read only by the evidence test.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_matrix_evidence.py
"""Every original:<path>:<line> in the matrix points at an existing line of the original.
Runs only where the original trees are present (private hosts); skips elsewhere."""
import os
from pathlib import Path

import pytest

from tools.parity import matrix

DOC = matrix.load()
TREES = {"workshop": "PARITY_ORIGINAL_WORKSHOP_TREE", "interview": "PARITY_ORIGINAL_INTERVIEW_TREE"}
EVENTS_REQUIRED = {"ev.seat.hello", "ev.seat.refused", "ev.view.assign", "ev.step.changed", "ev.turn.state",
                   "ev.mic.permission", "ev.mic.off", "ev.room.mode", "ev.cue.index", "ev.desk.state",
                   "ev.desk.control", "ev.speech.final", "ev.chat.message", "ev.interview.mode",
                   "ev.ticker.entry"}


def _citations():
    for kind in ("facts", "events"):
        for name, item in DOC[kind].items():
            origin = DOC["surfaces"][item["surface"]]["origin"]
            for ev in item["evidence"]:
                yield origin, f"{kind}:{name}", ev
    for row in DOC["rows"]:
        origin = DOC["surfaces"][row["surface"]]["origin"]
        for ev in row["evidence"]:
            yield origin, row["id"], ev


def test_required_events_declared():
    assert EVENTS_REQUIRED - set(DOC["events"]) == set()


@pytest.mark.parametrize("origin", sorted(TREES))
def test_every_cited_line_exists(origin):
    root = os.environ.get(TREES[origin])
    if not root:
        pytest.skip(f"{TREES[origin]} not set (the original is not on this host)")
    bad = []
    for o, where, ev in _citations():
        if o != origin:
            continue
        _, path, lines = ev.split(":", 2)
        last = int(lines.split("-")[-1])
        f = Path(root) / path
        if not f.is_file() or last > len(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            bad.append(f"{where} {ev}")
    assert bad == []
```

The `interview` citations are written as `original:interview_theater/<file>`, so `PARITY_ORIGINAL_INTERVIEW_TREE` points at the build's root, the directory that contains `interview_theater/`. `PARITY_ORIGINAL_WORKSHOP_TREE` points at the workshop build's root, the directory that contains `workshop/`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_matrix_evidence.py`
Expected: `test_required_events_declared` FAILS (no events yet); the two line tests SKIP.

- [ ] **Step 3: Append the events to the head**

```toml
# docs/parity/state-matrix.toml (appended)
[events."ev.seat.hello"]
dir = "c2s"
surface = "phone"
says = "a phone claims a seat"
evidence = ["original:workshop/hub.py:1969"]

[events."ev.seat.assigned"]
dir = "s2c"
surface = "phone"
says = "seat list / seat assignment sent to the table"
evidence = ["original:workshop/hub.py:1969"]
count_stable = false

[events."ev.seat.refused"]
dir = "s2c"
surface = "phone"
says = "seat claim refused (seat taken); payload fact reason"
evidence = ["original:workshop/hub.py:1969", "original:workshop/hub.py:1994", "original:workshop/hub.py:4657"]
facts = ["reason"]

[events."ev.seat.released"]
dir = "c2s"
surface = "odesk"
says = "desk releases a seat"
evidence = ["original:workshop/hub.py:4657"]

[events."ev.view.assign"]
dir = "s2c"
surface = "phone"
says = "view_state for this socket (view, mic)"
evidence = ["original:workshop/static/table-state.js:1123"]
count_stable = false

[events."ev.step.changed"]
dir = "s2c"
surface = "phone"
says = "step message"
evidence = ["original:workshop/static/table-state.js:1088"]
count_stable = false

[events."ev.turn.state"]
dir = "s2c"
surface = "phone"
says = "turn state message"
evidence = ["original:workshop/hub.py:1082"]
count_stable = false

[events."ev.turn.picked"]
dir = "s2c"
surface = "phone"
says = "a question card was picked"
evidence = ["original:workshop/hub.py:2360"]

[events."ev.speak.queue"]
dir = "s2c"
surface = "phone"
says = "speaking queue update"
evidence = ["original:workshop/static/table-state.js:190-200"]
count_stable = false

[events."ev.speak.request"]
dir = "c2s"
surface = "phone"
says = "phone asks to speak"
evidence = ["original:workshop/static/table-state.js:190-200"]

[events."ev.speak.done"]
dir = "c2s"
surface = "phone"
says = "phone finishes speaking"
evidence = ["original:workshop/static/table-state.js:190-200"]

[events."ev.mic.permission"]
dir = "c2s"
surface = "phone"
says = "phone reports its mic permission"
evidence = ["original:workshop/login_gate.py:34-38"]

[events."ev.mic.off"]
dir = "s2c"
surface = "phone"
says = "hub switches mics off after the poster"
evidence = ["original:workshop/mic_off.py:95-109"]

[events."ev.intro.state"]
dir = "s2c"
surface = "phone"
says = "intro round state"
evidence = ["original:workshop/static/table.js:1962"]
count_stable = false

[events."ev.questions"]
dir = "s2c"
surface = "phone"
says = "question cards sent"
evidence = ["original:workshop/hub.py:2360"]

[events."ev.release"]
dir = "s2c"
surface = "phone"
says = "prologue release state"
evidence = ["original:workshop/static/table.js:3321-3335"]
count_stable = false

[events."ev.goodbye"]
dir = "s2c"
surface = "phone"
says = "goodbye switched"
evidence = ["original:workshop/static/table.js:825-827"]

[events."ev.room.mode"]
dir = "s2c"
surface = "phone"
says = "room mode broadcast"
evidence = ["original:workshop/static/table.js:1473-1475"]

[events."ev.feedback.mode"]
dir = "s2c"
surface = "phone"
says = "feedback mode broadcast"
evidence = ["original:workshop/static/table-state.js:1290-1295"]

[events."ev.speech.final"]
dir = "s2c"
surface = "phone"
says = "a final transcript line reached the table (payload fact sha8 of the text)"
evidence = ["original:workshop/hub.py:2340"]
facts = ["text_sha8"]

[events."ev.cue.index"]
dir = "poll"
surface = "odesk"
says = "room cue index changed"
evidence = ["original:workshop/static/gp-desk.js:2011"]

[events."ev.desk.state"]
dir = "s2c"
surface = "odesk"
says = "desk state message"
evidence = ["original:workshop/hub.py:4930-4932"]
count_stable = false

[events."ev.desk.control"]
dir = "c2s"
surface = "odesk"
says = "desk control action; payload fact action"
evidence = ["original:workshop/hub.py:3736", "original:workshop/hub.py:3762"]
facts = ["action"]

[events."ev.desk.result"]
dir = "s2c"
surface = "odesk"
says = "result of a desk control action; payload fact ok"
evidence = ["original:workshop/hub.py:4693"]
facts = ["ok"]

[events."ev.poster.state"]
dir = "poll"
surface = "wall"
says = "poster state changed"
evidence = ["original:workshop/static/wall.js:2816"]

[events."ev.wall.state"]
dir = "poll"
surface = "wall"
says = "wall state JSON changed"
evidence = ["original:workshop/wall.py:3286"]
count_stable = false

[events."ev.floor.seats"]
dir = "poll"
surface = "floor"
says = "floor seats JSON changed"
evidence = ["original:workshop/wall.py:3352"]
count_stable = false

[events."ev.qr.gate"]
dir = "poll"
surface = "floor"
says = "seat QR gate changed"
evidence = ["original:workshop/wall.py:3324"]

[events."ev.chat.message"]
dir = "s2c"
surface = "group"
says = "chat message streamed to the group page"
evidence = ["original:interview_theater/web_vereint.py:2855"]
count_stable = false

[events."ev.chat.phase"]
dir = "c2s"
surface = "group"
says = "phase change requested"
evidence = ["original:interview_theater/web_vereint.py:2896"]

[events."ev.chat.stream"]
dir = "s2c"
surface = "group"
says = "stream (re)opened"
evidence = ["original:interview_theater/web_vereint.py:2855"]
count_stable = false

[events."ev.interview.mode"]
dir = "s2c"
surface = "group"
says = "interview mode switched"
evidence = ["original:interview_theater/web_daten.py:2435"]

[events."ev.ticker.entry"]
dir = "poll"
surface = "ticker"
says = "ticker entry added"
evidence = ["original:interview_theater/web.py:2550"]
count_stable = false
```

Add this rule to `tools/parity/matrix.py:validate`, inside the event loop, before `seen` (a rule with its own test case):

```python
        if "count_stable" in e and not isinstance(e["count_stable"], bool):
            failed.add("R-event-dir")
```

Do not add it under a new rule id. A non-bool flag is a malformed event header, so it shares `R-event-dir`. Its mutant case goes into `CASES` of `tests/test_parity_matrix.py`:

```python
    ("R-event-dir", broken(lambda d: d["events"]["ev.seat.hello"].update(count_stable="yes"))),
```

Since a parametrize id may repeat, change the `ids=` to `ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)]`.

```markdown
<!-- docs/parity/README.md -->
# Parity matrix

The parity harness (issue #384) compares the original build and the port in one vocabulary:

- **rows** (`M-<surface>-<slug>`): a visible state of one surface. `when` gives the facts that
  identify it; `trigger` and `evidence` (`original:<path>:<line>`) give the code branch;
  `pinned_by` names the original tests that pin it.
- **facts** (`<surface>.<name>`): what an extractor reads from a page. Types: `enum`, `bool`,
  `count`, `text` (text is reduced to `present`/`absent` or `sha8:<hex>`, never copied).
- **events** (`ev.<topic>.<what>`, direction `s2c`/`c2s`/`poll`): what goes between server and
  surface. A frame that maps to no event is reported as `ev.unmapped`.

Files: `state-matrix.toml` (head), `matrix/<surface>.toml` (facts and rows per surface),
`state-matrix.md` (generated, `python3 -m tools.parity matrix-md`), `original-test-modules.txt`.

Citing a row from a port chain: write the id in backticks, for example `M-phone-mic-resume-suspended`.
Ids are never renumbered; a wrong row gets `retired = "<reason>"`.

Checks: `python3 -m tools.parity matrix-check` and `python3 -m pytest -q tests/test_parity_matrix*.py`.
On a host with the original trees, set `PARITY_ORIGINAL_WORKSHOP_TREE` and
`PARITY_ORIGINAL_INTERVIEW_TREE` and the evidence test checks every cited line.
```

- [ ] **Step 4: Run**

Run: `python3 -m tools.parity matrix-md`
Expected: `wrote state-matrix.md`

Run: `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py tests/test_parity_matrix_evidence.py`
Expected: all pass except two skips (`2 skipped`).

Run, on the host that has the original (paths outside this repository, set inline):
`env PARITY_ORIGINAL_WORKSHOP_TREE=<original checkout> PARITY_ORIGINAL_INTERVIEW_TREE=<interview checkout> python3 -m pytest -q tests/test_parity_matrix_evidence.py`
Expected: `3 passed`. If any citation is listed, fix its line number in the matrix file and run again.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 202 rows, 106 facts, 33 events, 11 surfaces`

- [ ] **Step 5: Commit**

```bash
git add docs/parity tools/parity/matrix.py tests/test_parity_matrix.py tests/test_parity_matrix_evidence.py
git commit -s -m "feat(parity): event vocabulary, matrix README and the evidence-line check" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task A9: Part A hygiene and PR

**Files:** none new.

- [ ] **Step 1: Hygiene grep over the new files**

Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve' -- docs/parity tools/parity tests/test_parity_matrix.py tests/test_parity_matrix_rows.py tests/test_parity_matrix_evidence.py`
Expected: no output, exit 1.

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0 with its clean summary line. Any hit is fixed by rewording the file. The branch is then rebased (no hit may stay in the history).

- [ ] **Step 3: Full suite once**

Run: `python3 -m pytest -q`
Expected: no failures. The new evidence tests skip.

- [ ] **Step 4: PR text** (the calling shell opens the PR as a draft and marks it ready)

Title: `Parity state matrix (part of #384)`

Body:

```markdown
Adds the state matrix of the parity harness (issue #384, item 1): every visible state of the
seat phone, table desk, overview desk, wall, floor, room, results and feedback recorder, plus
the InScribe Production group page, monitor and ticker (for #358/#359).

- `docs/parity/state-matrix.toml` + `docs/parity/matrix/<surface>.toml`: 202 rows, 106 facts,
  33 events; each row has the trigger condition, `original:<path>:<line>` evidence from the
  original's code branches and the original test(s) that pin it.
- `docs/parity/state-matrix.md`: the generated, human-readable twin.
- `tools/parity/matrix.py` + `python3 -m tools.parity matrix-check`: schema rules, each with
  its own failing-first test.

The port chains (#381, #382, #383, #358, #359) can cite row ids (`M-...`) from here now; the
runner and diff follow in a separate PR. Needs the maintainer's review of the rows.

Part of #384.
```

---

# Part A0: decision record (own branch, own PR, parallel)

Start: `git switch -c 384-adr-parity-harness origin/main`. Nothing else waits for this PR. Its merge needs the maintainer's explicit go (AGENTS.md rule 4).

### Task A0.1: ADR 0034

**Files:**
- Create: `docs/adr/0034-parity-harness-vocabulary-and-private-original.md`
- Modify: `docs/adr/README.md` (one index row after the 0033 row)

**Interfaces:** none (a document).

- [ ] **Step 1: Check the number is still free**

Run: `git ls-files docs/adr | grep -c 0034`
Expected: `0`. If it prints `1` or an open PR uses 0034, take the next free number and use it everywhere in this task.

- [ ] **Step 2: Write the ADR**

```markdown
<!-- docs/adr/0034-parity-harness-vocabulary-and-private-original.md -->
# ADR 0034: The parity harness compares in the state matrix's vocabulary; the original runs as a private plugin

- **Status:** proposed
- **Date:** 2026-12-09

## Context

Issue #384 asks for a harness that drives one scenario against the original build and the port
and diffs behaviour. The port's DOM and wire shapes differ from the original's by design, the
original build and its content are private, and five port chains (#381, #382, #383, #358, #359)
need one acceptance mechanism. Design: `docs/superpowers/specs/2026-12-09-parity-harness-design.md`.

## Decision

Both builds are compared in one vocabulary, the state matrix in `docs/parity/` (row ids
`M-<surface>-<slug>`, facts `<surface>.<name>`, events `ev.<topic>.<what>`); each target maps its
own DOM and frames to it. Each target runs a scenario in its own process and writes a snapshot;
an offline diff compares two snapshots. The original targets are a plugin in the private instance
repository, loaded only by an explicit path; the public repository never needs it.

## Consequences

- A fact the port cannot express is a diff row, not a skip.
- Public reports carry structure only (ids, booleans, counts, hashes).
- Adding a fact or event means a matrix change, reviewed like code.

## Rejected options

- Raw DOM / raw frame diff: the port's shapes differ by design; every difference would be noise.
- Replaying recorded original output into the port: never exercises the port's server side.
- Both builds in one process: couples the public runner to the private build at import time.
```

Add to `docs/adr/README.md`, after the 0033 row:

```markdown
| [0034](0034-parity-harness-vocabulary-and-private-original.md) | Parity harness: one vocabulary, the original as a private plugin | proposed |
```

- [ ] **Step 3: Run the ADR guard**

Run: `python3 scripts/check_adr_immutable.py`
Expected: exit 0 (a new ADR is allowed; no accepted ADR changed).

- [ ] **Step 4: Commit**

```bash
git add docs/adr/0034-parity-harness-vocabulary-and-private-original.md docs/adr/README.md
git commit -s -m "docs(adr): 0034 parity harness vocabulary and private original" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

PR title: `ADR 0034: parity harness compares in one vocabulary; the original is a private plugin`. Body: the ADR's Decision paragraph plus `Part of #384.`

---

# Part B: runner, fakes, port target, diff and report

Start after Part A is merged: `git fetch origin` then `git switch -c 384-parity-runner origin/main`.

### Task B1: scenario format, loader and rules

**Files:**
- Create: `tools/parity/scenario.py`
- Create: `tools/parity/fixtures/speech.toml`
- Test: `tests/test_parity_scenario.py`

**Interfaces:**
- Consumes: `tools.parity.matrix.SURFACES`.
- Produces: `Step(id: str, do: str, args: Mapping, expect: Mapping[str, tuple[str, ...]])`, `Scenario(id, title, domain, tables: tuple[str, ...], browser_seats: Mapping[str, tuple[int, ...]], surfaces: tuple[str, ...], steps: tuple[Step, ...], path: Path | None)`, `parse(doc, path=None) -> Scenario`, `load(path) -> Scenario`, `load_all(directory=SCENARIO_DIR) -> list[Scenario]`, `speech_lines(path=SPEECH) -> dict[str, str]`, `validate(doc, *, stem, rows: Mapping[str, str], lines: set[str]) -> set[str]`. Constants `ACTIONS`, `MIC_JOIN`, `MIC_STATES`, `WAITS`, `CONTROLS`, `DESK_ACTIONS`, `STT_EVENTS`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_scenario.py
"""Scenario rules (design section 5): each rule fails alone."""
import copy

import pytest

from tools.parity import scenario

ROWS = {"M-odesk-mic-gate-dash": "odesk", "M-phone-login-mic-allowed": "phone", "M-wall-empty": "wall"}
LINES = {"intro-short-1"}


def minimal() -> dict:
    return {"schema": scenario.SCHEMA, "id": "demo", "title": "t", "domain": "workshop",
            "tables": ["01"], "browser_seats": {"01": [1]}, "surfaces": ["phone", "odesk"],
            "steps": [
                {"id": "open", "do": "cue", "cue": "0b", "expect": {"odesk": ["M-odesk-mic-gate-dash"]}},
                {"id": "p1", "do": "join", "table": "01", "seat": 1, "mic": "allowed",
                 "expect": {"phone": ["M-phone-login-mic-allowed"]}},
                {"id": "s1", "do": "say", "table": "01", "seat": 1, "line": "intro-short-1"},
                {"id": "w", "do": "wait", "until": "settle"}]}


def check(doc, stem="demo"):
    return scenario.validate(doc, stem=stem, rows=ROWS, lines=LINES)


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


CASES = [
    ("S-schema", broken(lambda d: d.update(schema="x/1"))),
    ("S-id-file", broken(lambda d: d.update(id="other"))),
    ("S-domain", broken(lambda d: d.update(domain="theatre"))),
    ("S-surfaces", broken(lambda d: d["surfaces"].append("kitchen"))),
    ("S-tables", broken(lambda d: d.update(browser_seats={"02": [1]}))),
    ("S-step-id-unique", broken(lambda d: d["steps"][1].update(id="open"))),
    ("S-action-known", broken(lambda d: d["steps"][3].update(do="phase"))),
    ("S-action-fields", broken(lambda d: d["steps"][1].pop("mic"))),
    ("S-value", broken(lambda d: d["steps"][1].update(mic="maybe"))),
    ("S-line-known", broken(lambda d: d["steps"][2].update(line="nope"))),
    ("S-expect-surface", broken(lambda d: d["steps"][0].update(expect={"wall": ["M-wall-empty"]}))),
    ("S-expect-row", broken(lambda d: d["steps"][0].update(expect={"odesk": ["M-nope"]}))),
]


def test_minimal_is_valid():
    assert check(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert check(make()) == {rule}


def test_parse_keeps_args_and_expect():
    s = scenario.parse(minimal())
    assert s.steps[1].do == "join" and s.steps[1].args == {"table": "01", "seat": 1, "mic": "allowed"}
    assert s.steps[0].expect == {"odesk": ("M-odesk-mic-gate-dash",)}
    assert s.browser_seats == {"01": (1,)}


def test_wait_needs_seconds_or_known_until():
    doc = minimal()
    doc["steps"][3] = {"id": "w", "do": "wait", "seconds": 2}
    assert check(doc) == set()
    doc["steps"][3] = {"id": "w", "do": "wait", "until": "forever"}
    assert check(doc) == {"S-value"}


def test_speech_fixture_has_the_keys_scenarios_use():
    lines = scenario.speech_lines()
    assert {"intro-short-1", "answer-short-1", "unknown-voice-1"} <= set(lines)
    assert all(isinstance(v, str) and v for v in lines.values())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_scenario.py`
Expected: collection error `ImportError: cannot import name 'scenario'`.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/scenario.py
"""Scenario files of the parity harness (design section 5): one script, both builds."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from tools.parity.matrix import SURFACES

SCHEMA = "cothinker-parity-scenario/1"
HERE = Path(__file__).resolve().parent
SCENARIO_DIR = HERE / "scenarios"
SPEECH = HERE / "fixtures" / "speech.toml"
DOMAINS = ("workshop", "production")
ACTIONS: dict[str, tuple[str, ...]] = {
    "cue": ("cue",), "join": ("table", "seat", "mic"), "leave": ("table", "seat"),
    "reconnect": ("table", "seat"), "mic": ("table", "seat", "state"),
    "say": ("table", "seat", "line"), "tap": ("table", "seat", "control"), "desk": ("action",),
    "stt": ("table", "event"), "wait": (), "checkpoint": (), "macro": ("name",),
    "phase": ("phase",), "chat": ("group", "line"),
}
DOMAIN_ACTIONS = {
    "workshop": frozenset(ACTIONS) - {"phase", "chat"},
    "production": frozenset({"phase", "chat", "wait", "checkpoint", "macro"}),
}
MIC_JOIN = ("allowed", "blocked", "busy", "hang")
MIC_STATES = MIC_JOIN + ("suspended", "resume")
WAITS = ("turn-timeout", "dead-seat-skip", "mic-amber", "settle")
STT_EVENTS = ("drop", "restore")
CONTROLS = ("pick", "speak", "done", "enroll", "start", "queue")
DESK_ACTIONS = ("skip_roles", "pass_turn", "next_step", "back", "room_transition", "force_start",
                "release_seat")
_NOT_ARGS = ("id", "do", "expect")


@dataclass(frozen=True)
class Step:
    id: str
    do: str
    args: Mapping
    expect: Mapping


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    domain: str
    tables: tuple
    browser_seats: Mapping
    surfaces: tuple
    steps: tuple
    path: Path | None


def parse(doc: dict, path: Path | None = None) -> Scenario:
    steps = tuple(Step(id=s["id"], do=s["do"], args={k: v for k, v in s.items() if k not in _NOT_ARGS},
                       expect={k: tuple(v) for k, v in (s.get("expect") or {}).items()})
                  for s in doc.get("steps", []))
    return Scenario(id=doc["id"], title=doc.get("title", ""), domain=doc["domain"],
                    tables=tuple(str(t) for t in doc.get("tables", [])),
                    browser_seats={str(k): tuple(v) for k, v in (doc.get("browser_seats") or {}).items()},
                    surfaces=tuple(doc.get("surfaces", [])), steps=steps, path=path)


def load(path: Path) -> Scenario:
    path = Path(path)
    return parse(tomllib.loads(path.read_text(encoding="utf-8")), path)


def load_all(directory: Path = SCENARIO_DIR) -> list[Scenario]:
    return [load(p) for p in sorted(Path(directory).glob("*.toml"))]


def speech_lines(path: Path = SPEECH) -> dict[str, str]:
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("lines", {}))


def _seat_ok(st: dict) -> bool:
    return "seat" not in st or (isinstance(st["seat"], int) and 1 <= st["seat"] <= 5)


def _values_ok(do: str, st: dict) -> bool:
    if not _seat_ok(st):
        return False
    if do == "join":
        return st["mic"] in MIC_JOIN
    if do == "mic":
        return st["state"] in MIC_STATES
    if do == "tap":
        return st["control"] in CONTROLS
    if do == "desk":
        return st["action"] in DESK_ACTIONS
    if do == "stt":
        return st["event"] in STT_EVENTS
    if do == "say":
        return st.get("speaker", "known") in ("known", "unknown")
    if do == "wait":
        sec = st.get("seconds")
        return (isinstance(sec, (int, float)) and sec > 0) or st.get("until") in WAITS
    return True


def validate(doc: dict, *, stem: str | None, rows: Mapping[str, str], lines: set[str]) -> set[str]:
    failed: set[str] = set()
    if doc.get("schema") != SCHEMA:
        failed.add("S-schema")
    if stem is not None and doc.get("id") != stem:
        failed.add("S-id-file")
    domain = doc.get("domain")
    if domain in DOMAINS:
        allowed = DOMAIN_ACTIONS[domain]
    else:
        failed.add("S-domain")
        allowed = frozenset(ACTIONS)
    surfaces = list(doc.get("surfaces", []))
    if not surfaces or any(s not in SURFACES for s in surfaces):
        failed.add("S-surfaces")
    tables = [str(t) for t in doc.get("tables", [])]
    for nn, seats in (doc.get("browser_seats") or {}).items():
        if str(nn) not in tables or any(not isinstance(s, int) or not 1 <= s <= 5 for s in seats):
            failed.add("S-tables")
    seen: set[str] = set()
    for st in doc.get("steps", []):
        sid = st.get("id")
        if not sid or sid in seen:
            failed.add("S-step-id-unique")
        seen.add(sid)
        do = st.get("do")
        if do not in allowed:
            failed.add("S-action-known")
            continue
        if any(f not in st for f in ACTIONS[do]):
            failed.add("S-action-fields")
            continue
        if "table" in st and str(st["table"]) not in tables:
            failed.add("S-tables")
        if not _values_ok(do, st):
            failed.add("S-value")
        if do in ("say", "chat") and st.get("line") not in lines:
            failed.add("S-line-known")
        for surf, ids in (st.get("expect") or {}).items():
            if surf not in surfaces:
                failed.add("S-expect-surface")
            for rid in ids:
                if rows.get(rid) != surf:
                    failed.add("S-expect-row")
    return failed
```

```toml
# tools/parity/fixtures/speech.toml
# Invented English lines for the parity scenarios. Keys are what scenarios cite; the same key is
# spoken on both builds. No original content.
[lines]
intro-short-1 = "Hello, I am the first person at this table and I like long walks by the river."
intro-short-2 = "Hi, I am the second person, I build small wooden boats in my spare time."
intro-short-3 = "Good evening, I am the third person and I collect old maps of harbour towns."
intro-short-4 = "Hello everyone, I am the fourth person and I bake bread every Sunday morning."
intro-short-5 = "Hi, I am the fifth person and I sing in a choir on Thursday evenings."
answer-short-1 = "I think the lantern by the window tells us who is still awake in the house."
answer-short-2 = "The old bridge matters because everyone crosses it on the way to the market."
answer-short-3 = "A wool blanket on the bench means somebody expects a guest tonight."
answer-short-4 = "The glasshouse keeps the oranges alive through the cold winter months."
answer-short-5 = "Hammocks between the trees show that summer is the slow season here."
discussion-1 = "I would like to add that the bridge and the market belong together in our story."
discussion-2 = "Maybe the lantern is a signal for the boats coming back late at night."
feedback-1 = "The best moment was when we found a shared word for the harbour."
unknown-voice-1 = "Sorry to interrupt, I am just passing by and wanted to say hello to everyone."
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_scenario.py`
Expected: `16 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/scenario.py tools/parity/fixtures/speech.toml tests/test_parity_scenario.py
git commit -s -m "feat(parity): scenario format, loader and rules" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B2: vocabulary helpers and row evaluation

**Files:**
- Create: `tools/parity/vocab.py`, `tools/parity/rows.py`
- Test: `tests/test_parity_rows.py`

**Interfaces:**
- Produces: `vocab.UNEXPRESSIBLE = "<unexpressible>"`, `vocab.sha8(text: str) -> str` (returns `"sha8:" + 8 hex` of the whitespace-normalised text), `vocab.IDENT` (compiled regex `^(sha8:[0-9a-f]{8}|[a-z][a-z0-9_.:-]{0,40})$`).
- Produces: `rows.holds(fact: dict, predicate, value) -> bool`, `rows.reached(doc: dict, surface: str, facts: Mapping) -> list[str]` (live row ids, matrix order).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_rows.py
from tools.parity import rows, vocab

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"},
                 "wall.groups": {"surface": "wall", "type": "count"},
                 "wall.title": {"surface": "wall", "type": "text"}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}},
                {"id": "M-phone-goodbye", "surface": "phone", "when": {"phone.goodbye": True}},
                {"id": "M-phone-old", "surface": "phone", "when": {"phone.panel": "now"}, "retired": "wrong"},
                {"id": "M-wall-groups", "surface": "wall", "when": {"wall.groups": ">=2", "wall.title": "present"}}]}


def test_enum_bool_count_text():
    f = DOC["facts"]
    assert rows.holds(f["phone.panel"], "board", "board") and not rows.holds(f["phone.panel"], "board", "now")
    assert rows.holds(f["phone.goodbye"], True, True) and not rows.holds(f["phone.goodbye"], True, False)
    assert rows.holds(f["wall.groups"], ">=2", 3) and not rows.holds(f["wall.groups"], ">=2", 1)
    assert rows.holds(f["wall.groups"], "==0", 0) and not rows.holds(f["wall.groups"], "==0", 2)
    assert rows.holds(f["wall.title"], "present", "sha8:0123abcd") and rows.holds(f["wall.title"], "absent", "absent")


def test_unexpressible_never_holds():
    f = DOC["facts"]
    assert not rows.holds(f["phone.panel"], "board", vocab.UNEXPRESSIBLE)
    assert not rows.holds(f["wall.groups"], "==0", vocab.UNEXPRESSIBLE)


def test_reached_skips_retired_and_other_surfaces():
    assert rows.reached(DOC, "phone", {"phone.panel": "now", "phone.goodbye": True}) == ["M-phone-goodbye"]
    assert rows.reached(DOC, "wall", {"wall.groups": 2, "wall.title": "sha8:00000000"}) == ["M-wall-groups"]


def test_sha8_is_whitespace_insensitive_and_short():
    assert vocab.sha8(" a  b\n") == vocab.sha8("a b")
    assert vocab.IDENT.match(vocab.sha8("x"))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_rows.py`
Expected: collection error (`cannot import name 'rows'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/vocab.py
"""Shared vocabulary helpers: the unexpressible marker and text hashing (text never leaves an extractor)."""
from __future__ import annotations

import hashlib
import re

UNEXPRESSIBLE = "<unexpressible>"
IDENT = re.compile(r"^(sha8:[0-9a-f]{8}|[a-z][a-z0-9_.:-]{0,40})$")


def sha8(text: str) -> str:
    norm = " ".join(str(text).split())
    return "sha8:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()[:8]
```

```python
# tools/parity/rows.py
"""Which matrix rows a surface's facts reach (the `when` predicates, design section 4.2)."""
from __future__ import annotations

from typing import Mapping

from tools.parity.vocab import UNEXPRESSIBLE


def holds(fact: dict, predicate, value) -> bool:
    if value is None or value == UNEXPRESSIBLE:
        return False
    kind = fact.get("type")
    if kind == "enum":
        return value == predicate
    if kind == "bool":
        return value is predicate
    if kind == "count":
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        op, n = predicate[:2], int(predicate[2:])
        return value >= n if op == ">=" else value == n
    if kind == "text":
        return value == "absent" if predicate == "absent" else value != "absent"
    return False


def reached(doc: dict, surface: str, facts: Mapping) -> list[str]:
    out = []
    for row in doc["rows"]:
        if row["surface"] != surface or row.get("retired"):
            continue
        if all(holds(doc["facts"][name], pred, facts.get(name)) for name, pred in row["when"].items()):
            out.append(row["id"])
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_rows.py`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/vocab.py tools/parity/rows.py tests/test_parity_rows.py
git commit -s -m "feat(parity): row evaluation over extracted facts" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B3: target interface and plugin loading (safety rule N3)

**Files:**
- Create: `tools/parity/target.py`, `tools/parity/plugins.py`
- Test: `tests/test_parity_plugins.py`

**Interfaces:**
- Produces: `SurfaceView(surface: str, variant: str, source: str)` (frozen), `RawCapture(view: SurfaceView, dom: Mapping | None, frames: tuple, png: Path | None, settle_ok: bool)`, `UnsupportedAction(Exception)`, `StepFailed(Exception)`, protocols `Target` and `Extractor`. The exact methods are those of design §7.1, with `capture(step_id: str, png_dir: Path) -> Sequence[RawCapture]`.
- Produces: `plugins.ENV = "PARITY_PLUGIN_PATH"`, `plugins.BUILTIN: dict[str, str]`, `plugins.plugin_dir(given: str | None) -> Path | None`, `plugins.load_plugin(directory: Path) -> dict[str, type]`, `plugins.resolve(name: str, given: str | None) -> tuple[type | None, str | None]` (class, or the reason it is unavailable).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_plugins.py
"""N3: the original target is reachable only through an explicit plugin path."""
from tools.parity import plugins


def test_no_path_no_plugin_even_with_a_plugin_in_cwd(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("TARGETS = {'original': object}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(plugins.ENV, raising=False)
    assert plugins.plugin_dir(None) is None
    cls, why = plugins.resolve("original", None)
    assert cls is None and why == "plugin not found"


def test_env_path_loads_targets(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("class T:\n    name = 'original'\nTARGETS = {'original': T}\n",
                                               encoding="utf-8")
    monkeypatch.setenv(plugins.ENV, str(tmp_path))
    cls, why = plugins.resolve("original", None)
    assert why is None and cls.name == "original"


def test_given_path_wins_over_env(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "parity_plugin.py").write_text("TARGETS = {'original': 'A'}\n", encoding="utf-8")
    (b / "parity_plugin.py").write_text("TARGETS = {'original': 'B'}\n", encoding="utf-8")
    monkeypatch.setenv(plugins.ENV, str(b))
    assert plugins.resolve("original", str(a)) == ("A", None)


def test_missing_plugin_file_is_a_reason_not_an_error(tmp_path):
    assert plugins.resolve("original", str(tmp_path)) == (None, "plugin not found")


def test_builtin_names_never_need_a_plugin(monkeypatch):
    monkeypatch.delenv(plugins.ENV, raising=False)
    assert set(plugins.BUILTIN) == {"port", "port-production"}


def test_importing_the_harness_loads_no_plugin():
    import os
    import subprocess
    import sys
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    code = ("import sys, tools.parity.plugins, tools.parity.target; "
            "print(sorted(m for m in sys.modules if m.startswith('parity_plugin')))")
    env = {k: v for k, v in os.environ.items() if k != plugins.ENV}
    out = subprocess.run([sys.executable, "-c", code], cwd=repo, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_plugins.py`
Expected: collection error (`cannot import name 'plugins'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/target.py
"""What a parity target is (design section 7.1). Targets drive one build; extractors map its
raw DOM probes and frames onto the matrix vocabulary."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence


@dataclass(frozen=True)
class SurfaceView:
    surface: str
    variant: str
    source: str          # "dom" | "wire" | "poll"


@dataclass
class RawCapture:
    view: SurfaceView
    dom: Mapping | None
    frames: tuple        # ({"dir": "s2c"|"c2s"|"poll", "json": {...}}, ...) since the previous capture
    png: Path | None
    settle_ok: bool


class UnsupportedAction(Exception):
    """The target cannot perform this step kind (recorded, never fatal)."""


class StepFailed(Exception):
    """The step was attempted and did not reach its effect (recorded as failed)."""


class Extractor(Protocol):
    def facts(self, cap: RawCapture, doc: dict) -> dict: ...
    def events(self, cap: RawCapture, doc: dict) -> list: ...


class Target(Protocol):
    name: str
    extractor: Extractor

    def available(self) -> str | None: ...
    def start(self, scenario, out: Path) -> None: ...
    def views(self) -> Sequence[SurfaceView]: ...
    def act(self, step) -> None: ...
    def settle(self) -> bool: ...
    def capture(self, step_id: str, png_dir: Path) -> Sequence[RawCapture]: ...
    def stop(self) -> None: ...
```

```python
# tools/parity/plugins.py
"""Finding targets. Built-in targets are the port's; the original targets live in a plugin
directory that must be named explicitly (--plugin PATH or PARITY_PLUGIN_PATH). There is no
default location (safety rule N3): without a path, the original simply is not available."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import os
from pathlib import Path

ENV = "PARITY_PLUGIN_PATH"
BUILTIN = {"port": "tools.parity.targets.port:PortTarget",
           "port-production": "tools.parity.targets.port_production:PortProductionTarget"}


def plugin_dir(given: str | None) -> Path | None:
    raw = given or os.environ.get(ENV) or ""
    return Path(raw) if raw else None


def load_plugin(directory: Path) -> dict:
    file = Path(directory) / "parity_plugin.py"
    if not file.is_file():
        return {}
    name = "parity_plugin_" + hashlib.sha256(str(file.resolve()).encode()).hexdigest()[:8]
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "TARGETS", {}))


def resolve(name: str, given: str | None):
    if name in BUILTIN:
        mod, _, attr = BUILTIN[name].partition(":")
        return getattr(importlib.import_module(mod), attr), None
    directory = plugin_dir(given)
    found = load_plugin(directory) if directory else {}
    if name not in found:
        return None, "plugin not found"
    return found[name], None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_plugins.py`
Expected: `6 passed`

Mutant check (N3, do it by hand once and revert): make `plugin_dir` fall back to `Path.cwd()` when nothing is given. Then `test_no_path_no_plugin_even_with_a_plugin_in_cwd` must fail, and only that test.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/target.py tools/parity/plugins.py tests/test_parity_plugins.py
git commit -s -m "feat(parity): target interface and explicit plugin loading" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B4: net guard for the port target (safety rule N1)

**Files:**
- Create: `tools/parity/netguard.py`
- Test: `tests/test_parity_netguard.py`

**Interfaces:**
- Produces: `NetGuard()` with `allow(port: int)`, `install()`, `uninstall()`, `refused: list[tuple[str, int]]`, and context manager use. The port target installs it in `start()` and removes it in `stop()`.

No maintained tool covers this: `pytest-socket` only works inside pytest, and the runner is a CLI.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_netguard.py
"""N1, one test per clause: remote refused, unopened loopback port refused, opened port and AF_UNIX allowed."""
import socket

import pytest

from tools.parity.netguard import NetGuard


def _listener():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    return s


def test_remote_address_is_refused():
    with NetGuard() as g:
        g.allow(80)                      # the port is allowed; only the host clause can refuse it
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("192.0.2.1", 80), timeout=0.5)
    assert g.refused == [("192.0.2.1", 80)]


def test_loopback_port_not_allowed_is_refused():
    srv = _listener()
    port = srv.getsockname()[1]
    try:
        with NetGuard() as g:
            with pytest.raises(ConnectionRefusedError):
                socket.create_connection(("127.0.0.1", port), timeout=0.5)
        assert g.refused == [("127.0.0.1", port)]
    finally:
        srv.close()


def test_allowed_loopback_port_connects():
    srv = _listener()
    port = srv.getsockname()[1]
    try:
        with NetGuard() as g:
            g.allow(port)
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        assert g.refused == []
    finally:
        srv.close()


def test_unix_sockets_pass(tmp_path):
    path = str(tmp_path / "s")
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(path)
    srv.listen()
    try:
        with NetGuard() as g:
            c = socket.socket(socket.AF_UNIX)
            c.connect(path)
            c.close()
        assert g.refused == []
    finally:
        srv.close()


def test_uninstall_restores_connect():
    before = socket.socket.connect
    with NetGuard():
        assert socket.socket.connect is not before
    assert socket.socket.connect is before
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_netguard.py`
Expected: collection error (`No module named 'tools.parity.netguard'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/netguard.py
"""Refuse every outgoing connection of this process except loopback ports the run opened itself
(safety rule N1). Same technique as the reference rig's guard; the port target needs its own copy
because that one is private."""
from __future__ import annotations

import socket
import threading

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetGuard:
    def __init__(self) -> None:
        self.allowed: set[int] = set()
        self.refused: list[tuple[str, int]] = []
        self._lock = threading.Lock()
        self._orig = None

    def allow(self, port: int) -> None:
        self.allowed.add(int(port))

    def _check(self, sock: socket.socket, address) -> None:
        if sock.family == getattr(socket, "AF_UNIX", None):
            return
        host, port = address[0], int(address[1])
        if host in _LOOPBACK and port in self.allowed:
            return
        with self._lock:
            self.refused.append((host, port))
        raise ConnectionRefusedError(f"parity net guard: {host}:{port} refused")

    def install(self) -> "NetGuard":
        orig_connect, orig_connect_ex = socket.socket.connect, socket.socket.connect_ex
        guard = self

        def connect(sock, address):
            guard._check(sock, address)
            return orig_connect(sock, address)

        def connect_ex(sock, address):
            guard._check(sock, address)
            return orig_connect_ex(sock, address)

        self._orig = (orig_connect, orig_connect_ex)
        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
        return self

    def uninstall(self) -> None:
        if self._orig is not None:
            socket.socket.connect, socket.socket.connect_ex = self._orig
            self._orig = None

    def __enter__(self) -> "NetGuard":
        return self.install()

    def __exit__(self, *exc) -> None:
        self.uninstall()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_netguard.py`
Expected: `5 passed`

Mutants, one at a time, reverting each afterwards:
- Drop the `port in self.allowed` clause, so any loopback port is allowed. Only `test_loopback_port_not_allowed_is_refused` fails.
- Drop the AF_UNIX early return. Only `test_unix_sockets_pass` fails.
- Drop the `host in _LOOPBACK` clause, so allowed ports are accepted on any host. Only `test_remote_address_is_refused` fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/netguard.py tests/test_parity_netguard.py
git commit -s -m "feat(parity): net guard for the port target" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B5: extractor contract checks

**Files:**
- Create: `tools/parity/extract.py`
- Test: `tests/test_parity_extract.py`

**Interfaces:**
- Consumes: `vocab.UNEXPRESSIBLE`, `vocab.IDENT`.
- Produces: `extract.check_extracted(surface: str, facts: Mapping, events: Sequence[Mapping], doc: dict) -> set[str]`, with rule ids `E-declared`, `E-complete`, `E-typed`, `E-event-known`, `E-no-text`. Also `extract.declared_facts(doc, surface) -> dict[str, dict]` and `extract.blank(doc, surface) -> dict` (every declared fact set to `UNEXPRESSIBLE`; extractors start from it).

Event dicts are `{"name": str, "dir": str, "n": int, <payload fact>: value, ...}`. An unmapped frame is `{"name": "ev.unmapped", "dir": ..., "n": ..., "raw_type": "<identifier>"}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_extract.py
import copy

import pytest

from tools.parity import extract
from tools.parity.vocab import UNEXPRESSIBLE

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"},
                 "phone.rings": {"surface": "phone", "type": "count"}},
       "events": {"ev.seat.refused": {"surface": "phone", "dir": "s2c", "facts": ["reason"],
                                      "reason": ["busy", "reclaimed"]},
                  "ev.desk.control": {"surface": "odesk", "dir": "c2s", "facts": ["action"]}}}
FACTS = {"phone.panel": "board", "phone.goodbye": False, "phone.rings": 2}
EVENTS = [{"name": "ev.seat.refused", "dir": "s2c", "n": 1, "reason": "busy"},
          {"name": "ev.unmapped", "dir": "s2c", "n": 3, "raw_type": "seat_status"}]


def case(facts=None, events=None):
    return extract.check_extracted("phone", FACTS if facts is None else facts,
                                   EVENTS if events is None else events, DOC)


def test_good_extraction():
    assert case() == set()
    assert case(facts={**FACTS, "phone.rings": UNEXPRESSIBLE}) == set()


CASES = [
    ("E-declared", lambda: case(facts={**FACTS, "phone.extra": "x"})),
    ("E-complete", lambda: case(facts={k: v for k, v in FACTS.items() if k != "phone.goodbye"})),
    ("E-typed", lambda: case(facts={**FACTS, "phone.panel": "zzz"})),
    ("E-event-known", lambda: case(events=[{"name": "ev.nope", "dir": "s2c", "n": 1}])),
    ("E-no-text", lambda: case(events=[{"name": "ev.seat.refused", "dir": "s2c", "n": 1,
                                        "reason": "Somebody Else Has It"}])),
]


@pytest.mark.parametrize("rule, run", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, run):
    assert run() == {rule}


def test_unmapped_needs_identifier_raw_type():
    assert case(events=[{"name": "ev.unmapped", "dir": "s2c", "n": 1, "raw_type": "Free Text"}]) == {"E-no-text"}


def test_blank_has_every_declared_fact():
    assert extract.blank(DOC, "phone") == {k: UNEXPRESSIBLE for k in FACTS}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_extract.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/extract.py
"""The extractor contract (design section 7.2): what an extractor may return."""
from __future__ import annotations

from typing import Mapping, Sequence

from tools.parity.vocab import IDENT, UNEXPRESSIBLE

_EVENT_KEYS = ("name", "dir", "n")


def declared_facts(doc: dict, surface: str) -> dict:
    return {n: f for n, f in doc["facts"].items() if f["surface"] == surface}


def blank(doc: dict, surface: str) -> dict:
    return {n: UNEXPRESSIBLE for n in declared_facts(doc, surface)}


def _typed(fact: dict, value) -> bool:
    if value == UNEXPRESSIBLE:
        return True
    kind = fact["type"]
    if kind == "enum":
        return value in fact.get("values", [])
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "count":
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
    if kind == "text":
        return value in ("present", "absent") or (isinstance(value, str) and value.startswith("sha8:")
                                                   and bool(IDENT.match(value)))
    return False


def check_extracted(surface: str, facts: Mapping, events: Sequence[Mapping], doc: dict) -> set[str]:
    failed: set[str] = set()
    declared = declared_facts(doc, surface)
    if any(n not in declared for n in facts):
        failed.add("E-declared")
    if any(n not in facts for n in declared):
        failed.add("E-complete")
    if any(n in declared and not _typed(declared[n], v) for n, v in facts.items()):
        failed.add("E-typed")
    for ev in events:
        name = ev.get("name")
        spec = doc["events"].get(name)
        if spec is None and name != "ev.unmapped":
            failed.add("E-event-known")
            continue
        for key, value in ev.items():
            if key in _EVENT_KEYS:
                continue
            if isinstance(value, (bool, int)):
                continue
            allowed = (spec or {}).get(key)
            if not isinstance(value, str) or not IDENT.match(value) or (isinstance(allowed, list) and value not in allowed):
                failed.add("E-no-text")
    return failed
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_extract.py`
Expected: `8 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/extract.py tests/test_parity_extract.py
git commit -s -m "feat(parity): extractor contract checks" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B6: the runner (safety rules N2 out-dir marker, N4 no leaked thread)

**Files:**
- Create: `tools/parity/runner.py`
- Modify: `tools/parity/__main__.py` (add the `run` subcommand)
- Test: `tests/test_parity_runner.py`

**Interfaces:**
- Consumes: `scenario.Scenario`, `target.*`, `plugins.resolve`, `extract.check_extracted`, `rows.reached`, `matrix.load`.
- Produces: `runner.MARKER = ".parity-out"`, `OutDirRefused`, `ThreadLeak`, `ExtractorBroken`; `prepare_out(out: Path) -> None`; `run_scenario(target, scen, doc, out_t: Path, write) -> bool`; `run(target, scenarios, doc, out: Path) -> int` (0 all steps ran; 1 any step failed or a leak).
- Snapshot row kinds in `<out>/<target.name>/snapshot.jsonl`, schema `parity-snapshot/1`:
  - `{"kind": "step", "target", "scenario", "step", "step_index", "do", "status": "ok"|"unsupported"|"failed", "reason": <identifier or "">}`
  - `{"kind": "view", "target", "scenario", "step", "step_index", "surface", "variant", "source", "facts", "events", "rows", "png", "png_size", "settle_ok"}`
- CLI: `python3 -m tools.parity run --target NAME --scenario ID [--scenario ID ...] --out DIR [--plugin PATH]`. Exit 2 with `target unavailable: <name> (<reason>)` when `resolve` gives a reason.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_runner.py
import json
import threading
import time

import pytest

from tools.parity import runner, scenario
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]}},
       "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s"}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}}]}
SCEN = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                       "surfaces": ["phone"], "steps": [
                           {"id": "a", "do": "checkpoint"}, {"id": "b", "do": "macro", "name": "nope"},
                           {"id": "c", "do": "cue", "cue": "9"}]})


class FakeExtractor:
    def __init__(self, facts=None):
        self._facts = facts

    def facts(self, cap, doc):
        return self._facts if self._facts is not None else {"phone.panel": "board"}

    def events(self, cap, doc):
        return [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}]


class FakeTarget:
    name = "fake"

    def __init__(self, leak=False, facts=None):
        self.extractor = FakeExtractor(facts)
        self.leak, self._stop = leak, threading.Event()

    def available(self):
        return None

    def start(self, scen, out):
        if self.leak:
            threading.Thread(target=self._stop.wait, daemon=True).start()

    def views(self):
        return [SurfaceView("phone", "seat1", "dom")]

    def act(self, step):
        if step.do == "macro":
            raise UnsupportedAction(step.do)
        if step.do == "cue":
            raise StepFailed("cue_not_reached")

    def settle(self):
        return True

    def capture(self, step_id, png_dir):
        return [RawCapture(SurfaceView("phone", "seat1", "dom"), {}, (), None, True)]

    def stop(self):
        pass


def _rows(out):
    return [json.loads(l) for l in (out / "fake" / "snapshot.jsonl").read_text().splitlines()]


def test_steps_views_and_statuses(tmp_path):
    rc = runner.run(FakeTarget(), [SCEN], DOC, tmp_path / "out")
    rows = _rows(tmp_path / "out")
    steps = [(r["step"], r["status"], r["reason"]) for r in rows if r["kind"] == "step"]
    assert steps == [("a", "ok", ""), ("b", "unsupported", "macro"), ("c", "failed", "cue_not_reached")]
    views = [r for r in rows if r["kind"] == "view"]
    assert len(views) == 3 and views[0]["rows"] == ["M-phone-panel-board"]
    assert rc == 1


def test_out_dir_without_marker_is_refused(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    with pytest.raises(runner.OutDirRefused):
        runner.prepare_out(tmp_path)
    assert (tmp_path / "keep.txt").exists()


def test_out_dir_with_marker_is_cleared(tmp_path):
    runner.prepare_out(tmp_path / "o")
    (tmp_path / "o" / "old.txt").write_text("x")
    runner.prepare_out(tmp_path / "o")
    assert not (tmp_path / "o" / "old.txt").exists() and (tmp_path / "o" / runner.MARKER).exists()


def test_leaked_thread_fails_the_run(tmp_path):
    t = FakeTarget(leak=True)
    try:
        with pytest.raises(runner.ThreadLeak):
            runner.run(t, [SCEN], DOC, tmp_path / "out", grace_s=0.2)
    finally:
        t._stop.set()
        time.sleep(0.05)


def test_broken_extractor_stops_the_run(tmp_path):
    with pytest.raises(runner.ExtractorBroken) as e:
        runner.run(FakeTarget(facts={"phone.panel": "zzz"}), [SCEN], DOC, tmp_path / "out")
    assert "E-typed" in str(e.value)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_runner.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/runner.py
"""Run scenarios against one target and write its vocabulary snapshot (design section 3)."""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path

from tools.parity import extract, rows
from tools.parity.target import StepFailed, UnsupportedAction

MARKER = ".parity-out"
SNAPSHOT_SCHEMA = "parity-snapshot/1"


class OutDirRefused(Exception):
    pass


class ThreadLeak(Exception):
    pass


class ExtractorBroken(Exception):
    pass


def prepare_out(out: Path) -> None:
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        if not (out / MARKER).exists():
            raise OutDirRefused(f"{out} is not empty and has no {MARKER} marker; refusing to clear it")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("parity harness output\n", encoding="utf-8")


def _png_size(path: Path | None):
    if path is None or not Path(path).exists():
        return None
    from PIL import Image
    with Image.open(path) as im:
        return list(im.size)


def run_scenario(target, scen, doc: dict, out_t: Path, write) -> bool:
    ok = True
    base = {"schema": SNAPSHOT_SCHEMA, "target": target.name, "scenario": scen.id}
    target.start(scen, out_t)
    try:
        for i, step in enumerate(scen.steps):
            status, reason = "ok", ""
            try:
                target.act(step)
            except UnsupportedAction as e:
                status, reason = "unsupported", str(e) or step.do
            except StepFailed as e:
                status, reason, ok = "failed", str(e) or "failed", False
            write({**base, "kind": "step", "step": step.id, "step_index": i, "do": step.do,
                   "status": status, "reason": reason})
            settled = target.settle()
            png_dir = out_t / "png" / scen.id / f"{i:02d}-{step.id}"
            for cap in target.capture(step.id, png_dir):
                surface = cap.view.surface
                facts = target.extractor.facts(cap, doc)
                events = target.extractor.events(cap, doc)
                broken = extract.check_extracted(surface, facts, events, doc)
                if broken:
                    raise ExtractorBroken(f"{target.name} {scen.id}/{step.id}/{surface}: {sorted(broken)}")
                png = str(Path(cap.png).relative_to(out_t)) if cap.png else None
                write({**base, "kind": "view", "step": step.id, "step_index": i, "surface": surface,
                       "variant": cap.view.variant, "source": cap.view.source, "facts": facts,
                       "events": events, "rows": rows.reached(doc, surface, facts), "png": png,
                       "png_size": _png_size(cap.png), "settle_ok": bool(settled and cap.settle_ok)})
    finally:
        target.stop()
    return ok


def run(target, scenarios, doc: dict, out: Path, *, grace_s: float = 3.0) -> int:
    out_t = Path(out) / target.name
    out_t.mkdir(parents=True, exist_ok=True)
    all_ok = True
    with open(out_t / "snapshot.jsonl", "w", encoding="utf-8") as fh:
        def write(row: dict) -> None:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
        for scen in scenarios:
            before = {t.ident for t in threading.enumerate()}
            all_ok &= run_scenario(target, scen, doc, out_t, write)
            deadline = time.monotonic() + grace_s
            while True:
                leaked = [t.name for t in threading.enumerate() if t.ident not in before and t.is_alive()]
                if not leaked or time.monotonic() > deadline:
                    break
                time.sleep(0.05)
            if leaked:
                raise ThreadLeak(f"{target.name} left threads running after {scen.id}: {leaked}")
    return 0 if all_ok else 1
```

Add to `tools/parity/__main__.py`. This block, and every later `(added)` block for this file, goes between the `SUBCOMMANDS` dict and `def main`, so the registration runs before `main()` does:

```python
# tools/parity/__main__.py (added)
def _run(argv: list[str]) -> int:
    from tools.parity import plugins, runner, scenario
    ap = argparse.ArgumentParser(prog="tools.parity run")
    ap.add_argument("--target", required=True)
    ap.add_argument("--scenario", action="append", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--plugin")
    a = ap.parse_args(argv)
    cls, why = plugins.resolve(a.target, a.plugin)
    if cls is None:
        print(f"target unavailable: {a.target} ({why})")
        return 2
    target = cls()
    reason = target.available()
    if reason:
        print(f"target unavailable: {a.target} ({reason})")
        return 2
    by_id = {s.id: s for s in scenario.load_all()}
    extra = getattr(target, "scenario_dir", None)
    if extra:
        by_id.update({s.id: s for s in scenario.load_all(Path(extra))})
    missing = [s for s in a.scenario if s not in by_id]
    if missing:
        print(f"unknown scenario: {', '.join(missing)}")
        return 2
    runner.prepare_out(a.out)
    rc = runner.run(target, [by_id[s] for s in a.scenario], matrix.load(), a.out)
    print(f"run {a.target}: {len(a.scenario)} scenario(s), exit {rc}")
    return rc


SUBCOMMANDS["run"] = _run
```

`scenario_dir` lets a plugin target bring its own private scenarios, such as `reference-run`. Public scenarios come from `tools/parity/scenarios/`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_runner.py`
Expected: `5 passed`

Run: `python3 -m tools.parity run --target original --scenario full-day-five --out /tmp/parity-x`
Expected: `target unavailable: original (plugin not found)`, exit 2. (`/tmp` is outside the repository; nothing is written because resolve fails first.)

Mutants (by hand, revert each): if `prepare_out` loses the marker check, only `test_out_dir_without_marker_is_refused` fails. If `run` loses the leak check, only `test_leaked_thread_fails_the_run` fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/runner.py tools/parity/__main__.py tests/test_parity_runner.py
git commit -s -m "feat(parity): runner writes vocabulary snapshots per target" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B7: mic shim

**Files:**
- Create: `tools/parity/fakes/mic_shim.js`
- Create: `tests/test_parity_mic_shim.py`

**Interfaces:**
- Produces: browser globals `window.__parityMic(mode)`, where `mode` is one of `allowed|blocked|busy|hang|suspended|resume`. `suspended` is an event that stops live tracks and suspends contexts; it leaves the mode unchanged. `resume` sets `allowed` and resumes contexts. Also `window.__parityMicState() -> {mode, liveTracks, contexts: [state...], lastError}`. Both targets add the file with `context.add_init_script(path=...)`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_mic_shim.py
"""Mic shim modes in a real Chromium page (skips without Playwright/Chromium)."""
import http.server
import threading
from pathlib import Path

import pytest

SHIM = Path(__file__).resolve().parents[1] / "tools" / "parity" / "fakes" / "mic_shim.js"
ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
OPEN = """async () => { try { const s = await navigator.mediaDevices.getUserMedia({audio: true});
  window.__ac = new AudioContext(); return "ok:" + s.getAudioTracks().length; }
  catch (e) { return "err:" + e.name; } }"""


@pytest.fixture(scope="module")
def page():
    pw_api = pytest.importorskip("playwright.sync_api")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pw = pw_api.sync_playwright().start()
        browser = pw.chromium.launch(args=ARGS)
    except Exception as exc:  # noqa: BLE001
        srv.shutdown()
        pytest.skip(f"chromium unavailable: {exc}")
    ctx = browser.new_context()
    ctx.add_init_script(path=str(SHIM))
    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    yield pg
    browser.close()
    pw.stop()
    srv.shutdown()


def test_allowed_opens(page):
    page.evaluate("m => window.__parityMic(m)", "allowed")
    assert page.evaluate(OPEN) == "ok:1"


def test_blocked_rejects_not_allowed(page):
    page.evaluate("m => window.__parityMic(m)", "blocked")
    assert page.evaluate(OPEN) == "err:NotAllowedError"


def test_busy_rejects_not_readable(page):
    page.evaluate("m => window.__parityMic(m)", "busy")
    assert page.evaluate(OPEN) == "err:NotReadableError"


def test_hang_never_settles(page):
    page.evaluate("m => window.__parityMic(m)", "hang")
    got = page.evaluate("""async () => Promise.race([navigator.mediaDevices.getUserMedia({audio: true})
        .then(() => "settled", () => "settled"), new Promise(r => setTimeout(() => r("pending"), 300))])""")
    assert got == "pending"


def test_suspended_stops_tracks_and_contexts(page):
    page.evaluate("m => window.__parityMic(m)", "allowed")
    assert page.evaluate(OPEN) == "ok:1"
    page.evaluate("m => window.__parityMic(m)", "suspended")
    page.wait_for_timeout(100)
    st = page.evaluate("() => window.__parityMicState()")
    assert st["liveTracks"] == 0 and "suspended" in st["contexts"] and st["mode"] == "allowed"


def test_resume_allows_again(page):
    page.evaluate("m => window.__parityMic(m)", "resume")
    assert page.evaluate(OPEN) == "ok:1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_mic_shim.py`
Expected: FAIL. The init script file is missing (`ENOENT`, or `__parityMic is not a function`). On a host without Chromium: `6 skipped`.

- [ ] **Step 3: Write the shim**

```javascript
// tools/parity/fakes/mic_shim.js
// Parity harness mic shim (issue #384, design section 6.1). Added as an init script to every
// phone page of both builds, so the browser-level mic behaviour is identical by construction.
(() => {
  const md = navigator.mediaDevices;
  if (!md || window.__parityMic) return;
  const realGUM = md.getUserMedia.bind(md);
  const tracks = new Set();
  const contexts = new Set();
  let mode = "allowed";
  let lastError = null;
  for (const name of ["AudioContext", "webkitAudioContext"]) {
    const Real = window[name];
    if (!Real) continue;
    window[name] = class extends Real {
      constructor(...args) { super(...args); contexts.add(this); }
    };
  }
  md.getUserMedia = async (constraints) => {
    if (mode === "blocked") { lastError = "blocked"; throw new DOMException("parity: blocked", "NotAllowedError"); }
    if (mode === "busy") { lastError = "busy"; throw new DOMException("parity: busy", "NotReadableError"); }
    if (mode === "hang") { lastError = "hang"; return new Promise(() => {}); }
    const stream = await realGUM(constraints);
    stream.getAudioTracks().forEach((t) => tracks.add(t));
    lastError = null;
    return stream;
  };
  if (navigator.permissions && navigator.permissions.query) {
    const realQuery = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = async (desc) => {
      if (desc && desc.name === "microphone") {
        const state = mode === "blocked" ? "denied" : mode === "allowed" ? "granted" : "prompt";
        return { state, name: "microphone", onchange: null, addEventListener() {}, removeEventListener() {} };
      }
      return realQuery(desc);
    };
  }
  window.__parityMic = (m) => {
    if (m === "suspended") {
      tracks.forEach((t) => { t.stop(); t.dispatchEvent(new Event("ended")); });
      tracks.clear();
      contexts.forEach((c) => { if (c.state === "running") c.suspend(); });
    } else if (m === "resume") {
      mode = "allowed";
      contexts.forEach((c) => { if (c.state === "suspended") c.resume(); });
    } else {
      mode = m;
    }
    return mode;
  };
  window.__parityMicState = () => ({
    mode,
    lastError,
    liveTracks: [...tracks].filter((t) => t.readyState === "live").length,
    contexts: [...contexts].map((c) => c.state),
  });
})();
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_mic_shim.py`
Expected: `6 passed` (or `6 skipped` without Chromium).

- [ ] **Step 5: Commit**

```bash
git add tools/parity/fakes/mic_shim.js tests/test_parity_mic_shim.py
git commit -s -m "feat(parity): mic shim for allowed, blocked, busy, hanging and suspended mics" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B8: scripted STT session for the port

**Files:**
- Create: `tools/parity/fakes/__init__.py` (empty docstring module), `tools/parity/fakes/scripted_stt.py`
- Test: `tests/test_parity_scripted_stt.py`

**Interfaces:**
- Consumes: `shared.stt.SttConfig`, `shared.stt.TranscriptEvent`, `shared.stt.run_stages`.
- Produces: `ScriptedSession(cfg, nn: str, *, word_s=0.22, bytes_per_s=32000)` implementing `SttAudioSession`: `state`, `send_pcm`, `flush`, `events`, `close`. Also `say(text, *, speaker=None, turn_id)`, `drop()` (events end with `ConnectionError`) and `restore()`. `ScriptedStt(tables: Sequence[str], **kw)` has `.open(cfg) -> ScriptedSession`, which binds tables in the order the `Room` opens them, plus `.by_table: dict[str, ScriptedSession]` and `.say(nn, text, speaker=None)`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_scripted_stt.py
import threading

import pytest

from shared.stt import SttConfig
from tools.parity.fakes.scripted_stt import ScriptedStt

CFG = SttConfig(transport="inprocess", url="", language="en")
SECOND = b"\x00\x00" * 16000          # 1 s of s16le mono 16 kHz


def _collect(sess, out):
    try:
        for ev in sess.events():
            out.append(ev)
    except ConnectionError:
        out.append("dropped")


def test_words_only_come_with_pcm():
    stt = ScriptedStt(["01"], word_s=0.5)
    sess = stt.open(CFG)
    got = []
    t = threading.Thread(target=_collect, args=(sess, got), daemon=True)
    t.start()
    stt.say("01", "one two three four")
    assert sess.pending_words() == 4                  # nothing released without PCM
    sess.send_pcm(SECOND)                             # 2 words worth
    assert sess.pending_words() == 2
    sess.send_pcm(SECOND)                             # rest -> final
    sess.close()
    t.join(2)
    finals = [e for e in got if e != "dropped" and e.type == "final"]
    assert [f.text for f in finals] == ["one two three four"]


def test_tables_bind_in_open_order():
    stt = ScriptedStt(["01", "02"])
    a, b = stt.open(CFG), stt.open(CFG)
    assert stt.by_table == {"01": a, "02": b}
    with pytest.raises(RuntimeError):
        stt.open(CFG)


def test_flush_forces_the_open_utterance():
    stt = ScriptedStt(["01"], word_s=10)
    sess = stt.open(CFG)
    stt.say("01", "never enough pcm")
    finals = sess.flush()
    assert [f.text for f in finals] == ["never enough pcm"] and sess.pending_words() == 0


def test_unknown_speaker_label_is_kept():
    stt = ScriptedStt(["01"], word_s=0.01)
    sess = stt.open(CFG)
    stt.say("01", "hello", speaker="unknown")
    assert sess.flush()[0].speaker == "unknown"


def test_drop_ends_events_with_connection_error():
    stt = ScriptedStt(["01"])
    sess = stt.open(CFG)
    got = []
    t = threading.Thread(target=_collect, args=(sess, got), daemon=True)
    t.start()
    sess.drop()
    t.join(2)
    assert got == ["dropped"] and sess.state == "degraded"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_scripted_stt.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/fakes/__init__.py
"""Client fakes of the parity harness: mic shim, scripted STT, wire seats."""
```

```python
# tools/parity/fakes/scripted_stt.py
"""A scripted in-process STT session for the port (design section 6.2). Like the reference rig's
fake STT server it releases words only as PCM actually arrives, so a blocked or suspended mic
yields no words on either build."""
from __future__ import annotations

import itertools
import queue
import threading
import time
from collections import deque
from dataclasses import replace
from typing import Sequence

from shared.stt import SttConfig, TranscriptEvent, run_stages

_END = object()
_turns = itertools.count(1)


class ScriptedSession:
    def __init__(self, cfg: SttConfig, nn: str, *, word_s: float = 0.22, bytes_per_s: int = 32000) -> None:
        self.state = "ok"
        self.nn = nn
        self._cfg = cfg
        self._word_bytes = max(1, int(word_s * bytes_per_s))
        self._q: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._utter: deque = deque()    # [words_left(list), words_done(list), speaker, turn_id, t0]
        self._pcm = 0
        self._failed = False
        self._log = lambda m: None

    def say(self, text: str, *, speaker: str | None = None, turn_id: str | None = None) -> None:
        with self._lock:
            self._utter.append([text.split(), [], speaker, turn_id or f"p{next(_turns)}", time.time()])

    def pending_words(self) -> int:
        with self._lock:
            return sum(len(u[0]) for u in self._utter)

    def _final(self, u) -> TranscriptEvent:
        ev = TranscriptEvent(type="final", text=" ".join(u[1]), speaker=u[2], turn_id=u[3],
                             t_start=u[4], t_end=time.time(), timestamp=time.time(),
                             recognizer_id=self._cfg.recognizer_id)
        return ev

    def _staged(self, ev: TranscriptEvent) -> list:
        return run_stages(self._cfg.stages, ev, self._log)

    def send_pcm(self, pcm16k: bytes) -> None:
        out = []
        with self._lock:
            self._pcm += len(pcm16k)
            while self._utter and self._pcm >= self._word_bytes:
                u = self._utter[0]
                if u[0]:
                    u[1].append(u[0].pop(0))
                    self._pcm -= self._word_bytes
                if not u[0]:
                    self._utter.popleft()
                    out.append(self._final(u))
        for ev in out:
            for staged in self._staged(ev):
                self._q.put(staged)

    def flush(self, timeout_s: float = 2.0) -> list:
        with self._lock:
            pending, self._utter = list(self._utter), deque()
        finals = []
        for u in pending:
            u[1].extend(u[0])
            u[0] = []
            finals.extend(self._staged(self._final(u)))
        return finals

    def events(self):
        while True:
            item = self._q.get()
            if item is _END:
                if self._failed:
                    raise ConnectionError("parity: scripted STT stream dropped")
                return
            yield item

    def drop(self) -> None:
        self.state, self._failed = "degraded", True
        self._q.put(_END)

    def restore(self) -> None:
        self.state, self._failed = "ok", False

    def close(self) -> None:
        self.state = "closed"
        self._q.put(_END)


class ScriptedStt:
    """`Room(open_stt=stt.open, stt_config=...)`: binds one session per table in open order."""

    def __init__(self, tables: Sequence[str], **kw) -> None:
        self._tables = [str(t) for t in tables]
        self._kw = kw
        self.by_table: dict[str, ScriptedSession] = {}

    def open(self, cfg: SttConfig) -> ScriptedSession:
        if len(self.by_table) >= len(self._tables):
            raise RuntimeError("more STT sessions opened than tables declared")
        nn = self._tables[len(self.by_table)]
        sess = ScriptedSession(replace(cfg), nn, **self._kw)
        self.by_table[nn] = sess
        return sess

    def say(self, nn: str, text: str, speaker: str | None = None) -> None:
        self.by_table[nn].say(text, speaker=speaker)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_scripted_stt.py`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/fakes/__init__.py tools/parity/fakes/scripted_stt.py tests/test_parity_scripted_stt.py
git commit -s -m "feat(parity): scripted STT session paced by received PCM" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B9: port wire seats and desk client

**Files:**
- Create: `tools/parity/fakes/port_seat.py`
- Create: `tools/parity/targets/__init__.py`, `tools/parity/targets/port_stack.py`
- Test: `tests/test_parity_port_seat.py`

**Interfaces:**
- Produces: `PortSeat(url: str, seat: int, device: str)` with `start(mic_allowed: bool)`, `frames() -> list[dict]` (drains `{dir, json}`), `send(obj: dict)`, `close()`. It streams real-time silence PCM while the mic is allowed. `PortDesk(url: str)` has `control(action: str, **kw) -> dict | None` (waits up to 5 s for `desk_control_result`) and `frames()`, `close()`.
- Produces: `port_stack.PortStack(tables: Sequence[str], run_dir: Path, stt: ScriptedStt | None)` with `start() -> str` (base URL), `room`, `port`, `token_for(nn)`, `seat_url(nn, seat)`, `ws_url(nn)`, `desk_url(nn)`, `overview_url()`, `display_url(kind)` where kind is wall|floor|room, and `stop()`. It wraps the same calls as `tools/design_gate/render_inscribe_workshop.py:77-137`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_port_seat.py
"""Wire seats against the real port stack, no browser."""
import time

import pytest

from tools.parity.fakes.port_seat import PortDesk, PortSeat
from tools.parity.targets.port_stack import PortStack


@pytest.fixture()
def stack(tmp_path):
    s = PortStack(["01"], tmp_path / "run", stt=None)
    s.start()
    yield s
    s.stop()


def _types(frames, d):
    return {f["json"].get("type") for f in frames if f["dir"] == d and isinstance(f["json"], dict)}


def test_seat_hello_is_answered(stack):
    seat = PortSeat(stack.ws_url("01"), 1, "parity-seat-1")
    seat.start(mic_allowed=True)
    time.sleep(1.0)
    frames = seat.frames()
    seat.close()
    assert "hello" in _types(frames, "c2s") and "mic_permission" in _types(frames, "c2s")
    assert "view_state" in _types(frames, "s2c")


def test_second_device_on_same_seat_is_refused(stack):
    a = PortSeat(stack.ws_url("01"), 2, "dev-a")
    b = PortSeat(stack.ws_url("01"), 2, "dev-b")
    a.start(mic_allowed=True)
    time.sleep(0.5)
    b.start(mic_allowed=True)
    time.sleep(1.0)
    views = [f["json"] for f in b.frames() if f["dir"] == "s2c" and f["json"].get("type") == "view_state"]
    a.close()
    b.close()
    assert any(v.get("view") == "seat_taken" for v in views)


def test_desk_cue_advance(stack):
    desk = PortDesk(stack.ws_url("01"))
    before = stack.room.current_phase()
    result = desk.control("cue_advance")
    desk.close()
    assert result is not None and stack.room.current_phase() != before
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_port_seat.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/targets/__init__.py
"""Built-in parity targets (the port)."""
```

```python
# tools/parity/targets/port_stack.py
"""The port as one workshop stack in this process: Room + the inscribe_workshop app (phone, table
desk, overview desk, wall, floor, room) on uvicorn in a thread. Mirrors
tools/design_gate/render_inscribe_workshop.py:77-137."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Sequence

REPO = Path(__file__).resolve().parents[3]
INSTANCE = REPO / "instances" / "example-workshop"
TOKEN = "parity-token"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class PortStack:
    def __init__(self, tables: Sequence[str], run_dir: Path, stt=None) -> None:
        self.tables = [str(t) for t in tables]
        self.run_dir = Path(run_dir)
        self.stt = stt
        self.room = None
        self.port = 0
        self.base = ""
        self._server = None
        self._thread = None

    def start(self) -> str:
        import uvicorn

        from shared import instance as instance_mod
        from shared.stt import SttConfig
        from shared.templates import load_template
        from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME
        from surfaces.inscribe_workshop.app import create_app
        from surfaces.inscribe_workshop.room import Room

        self.run_dir.mkdir(parents=True, exist_ok=True)
        template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        kw = {}
        if self.stt is not None:
            kw = {"stt_config": SttConfig(transport="inprocess", url="", language="en"),
                  "open_stt": self.stt.open}
        self.room = Room(template=template, run_dir=self.run_dir, tables=self.tables,
                         instance=instance_mod.load(INSTANCE), token=TOKEN, base_url=self.base,
                         log=lambda line: None, **kw)
        self.room.start()
        self._server = uvicorn.Server(uvicorn.Config(create_app(self.room), host="127.0.0.1",
                                                     port=self.port, log_level="warning"))
        self._thread = threading.Thread(target=self._server.run, name="parity-port-uvicorn", daemon=True)
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started:
            if time.monotonic() > deadline:
                raise RuntimeError("port server did not start")
            time.sleep(0.05)
        return self.base

    def token_for(self, nn: str) -> str:
        return self.room.token_for(nn)

    def seat_url(self, nn: str, seat: int) -> str:
        from surfaces.inscribe_workshop.links import seat_url
        return seat_url(self.base, nn, self.token_for(nn), seat)

    def ws_url(self, nn: str) -> str:
        return f"ws://127.0.0.1:{self.port}/table/{nn}/ws?t={self.token_for(nn)}"

    def desk_url(self, nn: str) -> str:
        return f"{self.base}/table/{nn}/desk?t={self.token_for(nn)}"

    def overview_url(self) -> str:
        nn = self.tables[0]
        fragment = "&".join(f"{n}={self.token_for(n)}" for n in self.tables)
        return f"{self.base}/desk?t={self.token_for(nn)}#{fragment}"

    def display_url(self, kind: str) -> str:
        return f"{self.base}/{kind}?t={TOKEN}"

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(10)
        if self.room is not None:
            self.room.stop()
        if self.stt is not None:
            for sess in self.stt.by_table.values():
                sess.close()
```

```python
# tools/parity/fakes/port_seat.py
"""Wire clients for the port's websocket (design section 6.1): seats without a browser and the
desk's own desk_control frames."""
from __future__ import annotations

import json
import threading
import time

from websockets.sync.client import connect

SILENCE_20MS = b"\x00\x00" * 320


class _Wire:
    def __init__(self, url: str) -> None:
        self._ws = connect(url, open_timeout=5)
        self._frames: list[dict] = []
        self._lock = threading.Lock()
        self._closed = threading.Event()
        self._reader = threading.Thread(target=self._read, name="parity-wire-read", daemon=True)
        self._reader.start()

    def _read(self) -> None:
        try:
            for raw in self._ws:
                if isinstance(raw, bytes):
                    continue
                try:
                    obj = json.loads(raw)
                except ValueError:
                    obj = None
                with self._lock:
                    self._frames.append({"dir": "s2c", "json": obj})
        except Exception:  # noqa: BLE001 -- a closed socket ends the reader
            pass

    def send(self, obj: dict) -> None:
        with self._lock:
            self._frames.append({"dir": "c2s", "json": obj})
        self._ws.send(json.dumps(obj))

    def frames(self) -> list[dict]:
        with self._lock:
            out, self._frames = self._frames, []
        return out

    def close(self) -> None:
        self._closed.set()
        try:
            self._ws.close()
        finally:
            self._reader.join(5)


class PortSeat(_Wire):
    def __init__(self, url: str, seat: int, device: str) -> None:
        self._url, self.seat, self.device = url, seat, device
        self._pcm: threading.Thread | None = None
        self._mic = False

    def start(self, mic_allowed: bool) -> None:
        super().__init__(self._url)
        self.send({"type": "hello", "seat": self.seat, "device": self.device})
        self.set_mic(mic_allowed)

    def set_mic(self, allowed: bool) -> None:
        self._mic = allowed
        self.send({"type": "mic_permission", "allowed": allowed})
        if allowed and self._pcm is None:
            self._pcm = threading.Thread(target=self._stream, name="parity-seat-pcm", daemon=True)
            self._pcm.start()

    def _stream(self) -> None:
        while not self._closed.is_set():
            if self._mic:
                try:
                    self._ws.send(SILENCE_20MS)
                except Exception:  # noqa: BLE001
                    return
            time.sleep(0.02)

    def close(self) -> None:
        super().close()
        if self._pcm is not None:
            self._pcm.join(5)


class PortDesk(_Wire):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.send({"type": "hello", "client": "desk"})
        self._n = 0

    def control(self, action: str, **kw) -> dict | None:
        self._n += 1
        cid = f"parity-{self._n}"
        self.send({"type": "desk_control", "action": action, "id": cid, **kw})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with self._lock:
                for f in self._frames:
                    j = f["json"] or {}
                    if j.get("type") == "desk_control_result" and j.get("id") == cid:
                        return j
            time.sleep(0.05)
        return None
```

If the port's hello for a desk client or the `desk_control` reply uses other key names than `client` and `id`, read `surfaces/inscribe_workshop/room.py:226-258` and `surfaces/inscribe_workshop/desk.py:226` and use their names. The test pins the behaviour, not the key names.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_port_seat.py`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/fakes/port_seat.py tools/parity/targets tests/test_parity_port_seat.py
git commit -s -m "feat(parity): port stack, wire seats and desk client" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B10: shared phone probe and the port extractor

**Files:**
- Create: `tools/parity/probes.py` (probe JS shared by both targets: the phone's body dataset names are identical in both builds, M §5 and `original:workshop/static/table.js:1956-1964`)
- Create: `tools/parity/extract_common.py` (DOM-probe -> facts mapping shared by both extractors where the DOM is the same)
- Create: `tools/parity/extract_port.py`
- Test: `tests/test_parity_extract_port.py`

**Interfaces:**
- Produces: `probes.PHONE_JS` (JS function `(last) => {...}`; `last` is the last `turn` frame payload the target saw), `probes.TDESK_JS`, `probes.ODESK_JS`, `probes.WALL_JS`, `probes.FLOOR_JS`, `probes.ROOM_JS`. Each returns a flat dict of raw values.
- Produces: `extract_common.phone_facts(dom: dict, doc: dict, resume_kinds: Mapping[str, str]) -> dict`. `resume_kinds` maps `sha8(text)` to `busy|blocked|tap`, built by each target from its own strings file. Also `extract_common.map_events(frames, table: Mapping[str, str], doc) -> list[dict]`.
- Produces: `extract_port.PORT_EVENTS: dict[str, str]` (port wire type -> event name), `extract_port.PortExtractor(resume_kinds)` implementing `Extractor`, and `extract_port.port_resume_kinds() -> dict[str, str]` (reads `surfaces/inscribe_workshop/static/strings.en.js`).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_extract_port.py
from tools.parity import extract, extract_common, matrix
from tools.parity.extract_port import PORT_EVENTS, PortExtractor, port_resume_kinds
from tools.parity.target import RawCapture, SurfaceView
from tools.parity.vocab import UNEXPRESSIBLE, sha8

DOC = matrix.load()
KINDS = port_resume_kinds()


def phone_cap(**dom):
    base = {"panel": "board", "step": "interview", "mic": "granted", "micOff": "", "feedbackMode": "",
            "roomMode": "", "goodbye": "", "audio": "on", "sceneState": "", "micResumeVisible": False,
            "micResumeText": "", "loginMic": "allowed", "seatTakenReason": "", "controlLocked": False,
            "turnState": "ready", "micButton": "start", "micStatus": "not_yet"}
    base.update(dom)
    return RawCapture(SurfaceView("phone", "seat1", "dom"), base, (), None, True)


def test_resume_kinds_cover_three_texts():
    assert sorted(KINDS.values()) == ["blocked", "busy", "tap"]


def test_phone_facts_pass_the_contract():
    ex = PortExtractor(KINDS)
    facts = ex.facts(phone_cap(), DOC)
    assert extract.check_extracted("phone", facts, [], DOC) == set()
    assert facts["phone.panel"] == "board" and facts["phone.login_mic"] == "allowed"


def test_mic_resume_kind_from_its_text_hash():
    ex = PortExtractor(KINDS)
    busy = next(h for h, k in KINDS.items() if k == "busy")
    facts = extract_common.phone_facts({"micResumeVisible": True, "micResumeTextSha": busy}, DOC, KINDS)
    assert facts["phone.mic_resume"] == "busy"
    assert ex.facts(phone_cap(micResumeVisible=True, micResumeTextSha="sha8:00000000"), DOC)[
        "phone.mic_resume"] == UNEXPRESSIBLE


def test_unknown_panel_is_unexpressible_not_an_error():
    facts = PortExtractor(KINDS).facts(phone_cap(panel="something-new"), DOC)
    assert facts["phone.panel"] == UNEXPRESSIBLE


def test_unmapped_frame_type_is_reported():
    frames = ({"dir": "s2c", "json": {"type": "brand_new"}}, {"dir": "s2c", "json": {"type": "turn"}},
              {"dir": "s2c", "json": {"type": "turn"}})
    cap = RawCapture(SurfaceView("phone", "seat1", "dom"), {}, frames, None, True)
    events = PortExtractor(KINDS).events(cap, DOC)
    assert {"name": "ev.unmapped", "dir": "s2c", "n": 1, "raw_type": "brand_new"} in events
    assert {"name": "ev.turn.state", "dir": "s2c", "n": 2} in events
    assert extract.check_extracted("phone", extract.blank(DOC, "phone"), events, DOC) == set()


def test_every_mapped_event_is_declared():
    assert set(PORT_EVENTS.values()) - set(DOC["events"]) == set()
```

The test passes the hash directly as `micResumeTextSha` because the probe hashes the text in the page and returns only the hash (Step 3).

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_extract_port.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/probes.py
"""Page probes. The phone probe runs on both builds: they set the same body dataset names
(original:workshop/static/table.js:1956-1964 and surfaces/inscribe_workshop/static/table.js:1960-1961).
Text never leaves a probe in clear: the probe hashes it in the page (SubtleCrypto) and returns
`...Sha` values; the extractor compares hashes."""

SHA8_JS = """async (t) => { const d = new TextEncoder().encode(String(t || '').split(/\\s+/).filter(Boolean).join(' '));
  const h = await crypto.subtle.digest('SHA-256', d);
  return 'sha8:' + [...new Uint8Array(h)].slice(0, 4).map(b => b.toString(16).padStart(2, '0')).join(''); }"""

PHONE_JS = """async (last) => {
  const sha8 = """ + SHA8_JS + """;
  const b = document.body.dataset, el = (id) => document.getElementById(id);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const mr = el('mic-resume');
  let micButton = '', micStatus = '';
  try {
    const src = [...document.scripts].map(s => s.src).find(u => /\\/table\\.js(\\?|$)/.test(u));
    if (src && last) {
      const ts = await import(new URL('table-state.js', src).href);
      micButton = ts.micButton ? (ts.micButton(last) || {}).mode || String(ts.micButton(last) || '') : '';
      micStatus = ts.micStatusMode ? String(ts.micStatusMode(last) || '') : '';
    }
  } catch (e) { micButton = ''; micStatus = ''; }
  return {
    panel: b.panel || '', step: b.step || '', mic: b.mic || '', micOff: b.micOff || '',
    feedbackMode: b.feedbackMode || '', roomMode: b.roomMode || '', goodbye: b.goodbye || '',
    audio: b.audio || '', sceneState: b.sceneState || '',
    micResumeVisible: vis(mr), micResumeTextSha: vis(mr) ? await sha8(mr.textContent) : '',
    loginMic: vis(el('login-mic-allowed')) ? 'allowed' : vis(el('login-mic-blocked')) ? 'blocked'
      : vis(el('login-mic-allow')) ? 'pending' : 'hidden',
    seatTakenReason: vis(el('panel-seat-taken')) ? (el('panel-seat-taken').dataset.reason || '') : '',
    controlLocked: !!document.querySelector('[data-locked="1"], [data-locked="true"]'),
    turnState: last ? String(last.state || '') : '', micButton, micStatus,
  };
}"""

TDESK_JS = """() => { const q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const bar = q('#phase-bar'), stt = q('[data-stt]');
  return { seats: document.querySelectorAll('iframe').length, wide: innerWidth >= 900,
    phaseBar: vis(bar), phaseMode: bar ? (bar.dataset.mode || '') : '', over: !!q('.over'),
    pending: !!q('.due'), demo: vis(q('#demo-banner')), solo: vis(q('#next-question')),
    stt: stt ? (stt.disabled ? 'disabled' : (stt.dataset.stt || '')) : '' }; }"""

ODESK_JS = """() => { const g = window.__gpDesk || null; return { hook: !!g,
  tiles: [...document.querySelectorAll('[data-tile-status]')].map(t => t.dataset.tileStatus),
  micGate: (document.querySelector('[data-mic-gate]') || {dataset: {}}).dataset.micGate || '',
  forceStart: !!document.querySelector('[data-action="force_start"]:not([hidden])'),
  micOk: document.querySelectorAll('.op-mic-ok').length, micMissing: document.querySelectorAll('.op-mic-missing').length,
  offline: !!document.querySelector('.offline:not([hidden])'), goDue: !!document.querySelector('.op-cue-go.due'),
  alerts: [...document.querySelectorAll('[data-alert]')].map(a => [a.dataset.alert, a.dataset.level || '']) }; }"""

WALL_JS = """() => { const b = document.body.dataset;
  return { roomMode: !!document.querySelector('#room-mode-overlay:not([hidden])'),
    empty: b.wallEmpty === '1', step: b.wallStep || '',
    emptyGroups: document.querySelectorAll('.group-point-empty').length,
    groups: document.querySelectorAll('[data-wall="group"], .group-point').length,
    posters: document.querySelectorAll('.wall-poster, [data-wall="poster"]').length,
    goodbye: document.querySelectorAll('[data-goodbye-qr]').length > 0 }; }"""

FLOOR_JS = """() => { const f = window.floorDebug || null; return { hook: !!f,
  qr: document.querySelectorAll('[data-seat-mode="qr"]').length,
  marker: document.querySelectorAll('[data-seat-mode="marker"]').length }; }"""

ROOM_JS = """() => ({ projection: new URLSearchParams(location.search).get('mode') === 'projection',
  frames: document.querySelectorAll('iframe').length })"""
```

```python
# tools/parity/extract_common.py
"""Probe -> fact mapping for DOM both builds share (the phone), and frame -> event mapping."""
from __future__ import annotations

from collections import Counter
from typing import Mapping, Sequence

from tools.parity.extract import blank
from tools.parity.vocab import IDENT, UNEXPRESSIBLE


def _enum(doc: dict, name: str, value):
    return value if value in doc["facts"][name].get("values", []) else UNEXPRESSIBLE


def phone_facts(dom: Mapping, doc: dict, resume_kinds: Mapping[str, str]) -> dict:
    f = blank(doc, "phone")
    if not dom:
        return f
    f["phone.panel"] = _enum(doc, "phone.panel", dom.get("panel"))
    f["phone.step"] = _enum(doc, "phone.step", dom.get("step"))
    f["phone.turn_state"] = _enum(doc, "phone.turn_state", dom.get("turnState") or "none")
    f["phone.mic_button"] = _enum(doc, "phone.mic_button", dom.get("micButton"))
    f["phone.mic_status"] = _enum(doc, "phone.mic_status", dom.get("micStatus"))
    f["phone.control"] = "locked" if dom.get("controlLocked") else "unlocked"
    f["phone.mic"] = {"granted": "granted", "refused": "refused", "none": "pending", "": "pending"}.get(
        dom.get("mic", ""), UNEXPRESSIBLE)
    f["phone.login_mic"] = _enum(doc, "phone.login_mic", dom.get("loginMic"))
    if not dom.get("micResumeVisible"):
        f["phone.mic_resume"] = "hidden"
    else:
        f["phone.mic_resume"] = resume_kinds.get(dom.get("micResumeTextSha", ""), UNEXPRESSIBLE)
    f["phone.seat_taken"] = _enum(doc, "phone.seat_taken", dom.get("seatTakenReason") or "none") \
        if dom.get("panel") == "seat-taken" else "none"
    f["phone.room_mode"] = dom.get("roomMode") == "transition"
    f["phone.goodbye"] = dom.get("goodbye") == "1"
    f["phone.feedback_mode"] = _enum(doc, "phone.feedback_mode", dom.get("feedbackMode") or "off")
    f["phone.audio"] = _enum(doc, "phone.audio", dom.get("audio") or "off")
    f["phone.mic_off"] = dom.get("micOff") == "1"
    f["phone.scene"] = _enum(doc, "phone.scene", dom.get("sceneState") or "none")
    return f


def map_events(frames: Sequence[Mapping], table: Mapping[str, str], doc: dict) -> list[dict]:
    counts: Counter = Counter()
    for fr in frames:
        j = fr.get("json")
        raw = j.get("type") if isinstance(j, dict) else None
        if not raw:
            continue
        name = table.get(raw)
        if name is None:
            raw_id = raw if IDENT.match(str(raw)) else "unparseable"
            counts[("ev.unmapped", fr.get("dir", "s2c"), raw_id)] += 1
        else:
            counts[(name, fr.get("dir", doc["events"][name]["dir"]), None)] += 1
    out = []
    for (name, d, raw), n in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
        ev = {"name": name, "dir": d, "n": n}
        if raw is not None:
            ev["raw_type"] = raw
        out.append(ev)
    return out
```

```python
# tools/parity/extract_port.py
"""Port extractor: the port's DOM probes and wire frames -> matrix vocabulary."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from tools.parity import extract_common
from tools.parity.extract import blank
from tools.parity.vocab import UNEXPRESSIBLE, sha8

STRINGS = Path(__file__).resolve().parents[2] / "surfaces" / "inscribe_workshop" / "static" / "strings.en.js"
PORT_EVENTS = {
    "hello": "ev.seat.hello", "seats": "ev.seat.assigned", "view_state": "ev.view.assign",
    "step": "ev.step.changed", "turn": "ev.turn.state", "picked": "ev.turn.picked",
    "speak_queue": "ev.speak.queue", "speak_request": "ev.speak.request", "speak_done": "ev.speak.done",
    "mic_permission": "ev.mic.permission", "mic_off": "ev.mic.off", "vorstellen": "ev.intro.state",
    "questions": "ev.questions", "release": "ev.release", "goodbye": "ev.goodbye",
    "room_mode": "ev.room.mode", "desk_state": "ev.desk.state", "desk_control": "ev.desk.control",
    "desk_control_result": "ev.desk.result",
}


def port_resume_kinds(path: Path = STRINGS) -> dict[str, str]:
    text = Path(path).read_text(encoding="utf-8")
    out = {}
    for key, kind in (("micBusy", "busy"), ("micBlocked", "blocked"), ("micResumeTap", "tap")):
        m = re.search(key + r'\s*:\s*"([^"]*)"', text)
        if m:
            out[sha8(m.group(1))] = kind
    return out


class PortExtractor:
    def __init__(self, resume_kinds: Mapping[str, str]) -> None:
        self.resume_kinds = dict(resume_kinds)

    def facts(self, cap, doc: dict) -> dict:
        s, dom = cap.view.surface, cap.dom or {}
        if s == "phone":
            return extract_common.phone_facts(dom, doc, self.resume_kinds)
        f = blank(doc, s)
        if s == "wall" and dom:
            f["wall.room_mode"] = "transition" if dom.get("roomMode") else "work"
            f["wall.empty"] = bool(dom.get("empty"))
            f["wall.empty_groups"] = int(dom.get("emptyGroups", 0))
            f["wall.groups"] = int(dom.get("groups", 0))
            f["wall.posters"] = int(dom.get("posters", 0))
            f["wall.goodbye"] = bool(dom.get("goodbye"))
            f["wall.steps_band"] = bool(dom.get("step"))
        elif s == "floor" and dom:
            f["floor.seat_qr"] = int(dom.get("qr", 0))
            f["floor.seat_marker"] = int(dom.get("marker", 0))
        elif s == "room" and dom:
            f["room.mode"] = "projection" if dom.get("projection") else "fit"
            f["room.frames"] = int(dom.get("frames", 0))
        elif s == "odesk" and dom:
            f["odesk.ring_mic_ok"] = int(dom.get("micOk", 0))
            f["odesk.ring_mic_missing"] = int(dom.get("micMissing", 0))
            f["odesk.offline"] = bool(dom.get("offline"))
            f["odesk.go_due"] = bool(dom.get("goDue"))
            f["odesk.force_start"] = bool(dom.get("forceStart"))
            gate = dom.get("micGate", "")
            f["odesk.mic_gate_line"] = gate if gate in ("dash", "ok", "blocked", "override") else UNEXPRESSIBLE
        elif s == "tdesk" and dom:
            f["tdesk.layout"] = "seats" if dom.get("seats", 0) else "views"
            f["tdesk.size"] = "big" if dom.get("wide") else "phone"
            f["tdesk.phase_bar"] = (dom.get("phaseMode") or UNEXPRESSIBLE) if dom.get("phaseBar") else "hidden"
            if f["tdesk.phase_bar"] not in ("hidden", "manual", "auto"):
                f["tdesk.phase_bar"] = UNEXPRESSIBLE
            f["tdesk.timer_over"] = bool(dom.get("over"))
            f["tdesk.pending"] = bool(dom.get("pending"))
            f["tdesk.demo"] = bool(dom.get("demo"))
            f["tdesk.solo"] = bool(dom.get("solo"))
            f["tdesk.stt"] = dom.get("stt") if dom.get("stt") in ("live", "fallback", "disabled") else UNEXPRESSIBLE
        return f

    def events(self, cap, doc: dict) -> list:
        return extract_common.map_events(cap.frames, PORT_EVENTS, doc)
```

Facts that a probe does not read stay `UNEXPRESSIBLE` (`blank`). The diff lists each one as `fact-unexpressible`, which is the D3 rule. To make a fact expressible, the probe and the extractor of the surface's chain are extended. #383 owns phone/desk/overview, #382 owns wall/floor/room. Each such change is a one-line mapping plus a probe selector.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_extract_port.py`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/probes.py tools/parity/extract_common.py tools/parity/extract_port.py tests/test_parity_extract_port.py
git commit -s -m "feat(parity): shared phone probe and the port extractor" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B11: the port target (workshop)

**Files:**
- Create: `tools/parity/targets/port.py`
- Test: `tests/test_parity_port_target.py`

**Interfaces:**
- Consumes: `PortStack`, `PortSeat`, `PortDesk`, `ScriptedStt`, `NetGuard`, `probes.*`, `PortExtractor`, `port_resume_kinds`, `scenario.speech_lines`.
- Produces: `PortTarget` (`name = "port"`) implementing `Target`. `PORT_CONTROLS: dict[str, tuple[str, object]]` maps a scenario control to `("click", selector)` or `("send", message)`. `WAIT_S: dict[str, float]` maps named waits to seconds: `turn-timeout` and `dead-seat-skip` 17, `mic-amber` 22, `settle` 2.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_port_target.py
"""The port target runs a short scenario in Chromium (skips without Playwright/Chromium)."""
import json
import re
from pathlib import Path

import pytest

from tools.parity import matrix, runner, scenario
from tools.parity.targets.port import PORT_CONTROLS, PortTarget

REPO = Path(__file__).resolve().parents[1]
SMOKE = scenario.parse({"schema": scenario.SCHEMA, "id": "port-smoke", "domain": "workshop",
                        "tables": ["01"], "browser_seats": {"01": [1]},
                        "surfaces": ["phone", "odesk", "wall", "floor"],
                        "steps": [{"id": "open", "do": "cue", "cue": "0b"},
                                  {"id": "p1", "do": "join", "table": "01", "seat": 1, "mic": "allowed"},
                                  {"id": "p2", "do": "join", "table": "01", "seat": 2, "mic": "blocked"}]})


def test_controls_exist_in_the_port():
    html = (REPO / "surfaces/inscribe_workshop/static/table.html").read_text(encoding="utf-8")
    room = (REPO / "surfaces/inscribe_workshop/room.py").read_text(encoding="utf-8")
    for control, (how, what) in PORT_CONTROLS.items():
        if how == "click":
            assert re.search(r'id="%s"' % re.escape(what.split()[0].lstrip("#")), html), control
        else:
            assert what["type"] in room, control


def test_smoke_scenario(tmp_path):
    pytest.importorskip("playwright.sync_api")
    t = PortTarget()
    if t.available():
        pytest.skip(t.available())
    runner.prepare_out(tmp_path)
    rc = runner.run(t, [SMOKE], matrix.load(), tmp_path)
    rows = [json.loads(l) for l in (tmp_path / "port" / "snapshot.jsonl").read_text().splitlines()]
    steps = {r["step"]: r["status"] for r in rows if r["kind"] == "step"}
    assert rc == 0 and steps == {"open": "ok", "p1": "ok", "p2": "ok"}
    phone = [r for r in rows if r["kind"] == "view" and r["surface"] == "phone" and r["step"] == "p2"]
    assert {r["variant"] for r in phone} == {"seat1"}
    assert all(Path(tmp_path / "port" / r["png"]).exists() for r in rows if r["kind"] == "view" and r["png"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_port_target.py`
Expected: collection error (`No module named 'tools.parity.targets.port'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/targets/port.py
"""The port as a parity target (design section 5.2, port column)."""
from __future__ import annotations

import json
import tempfile
import time
import urllib.request
from pathlib import Path

from tools.parity import probes
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.fakes.port_seat import PortDesk, PortSeat
from tools.parity.fakes.scripted_stt import ScriptedStt
from tools.parity.netguard import NetGuard
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction
from tools.parity.targets.port_stack import PortStack

SHIM = Path(__file__).resolve().parents[1] / "fakes" / "mic_shim.js"
CHROMIUM_ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
PHONE_VIEWPORT = {"width": 390, "height": 844}
DESK_VIEWPORT = {"width": 1440, "height": 900}
OVERVIEW_VIEWPORT = {"width": 1920, "height": 1080}
WALL_VIEWPORT = {"width": 1920, "height": 1080}
PORT_CONTROLS = {
    "enroll": ("click", "#enroll-done"),
    "speak": ("click", "#vorstellen-speak"),
    "pick": ("click", "#questions button"),
    "start": ("send", {"type": "speak_request"}),
    "queue": ("send", {"type": "speak_request"}),
    "done": ("send", {"type": "speak_done"}),
}
WAIT_S = {"turn-timeout": 17.0, "dead-seat-skip": 17.0, "mic-amber": 22.0, "settle": 2.0}
POLLS = {"wall": ("/wall/state.json", "/wall/room_mode.json", "/wall/cue.json"),
         "floor": ("/floor/seats.json",)}
SETTLE_JS = """() => document.getAnimations().filter(a => a.playState === 'running'
  && isFinite(a.effect.getTiming().iterations)).length === 0"""


class PortTarget:
    name = "port"

    def __init__(self) -> None:
        self.extractor = PortExtractor(port_resume_kinds())
        self._pw = self._browser = None
        self._pages: dict[tuple[str, str], object] = {}
        self._frames: dict[tuple[str, str], list] = {}
        self._last_turn: dict[tuple[str, str], dict] = {}
        self._wire: dict[tuple[str, int], PortSeat] = {}
        self._desks: dict[str, PortDesk] = {}
        self._polls: dict[str, object] = {}
        self._tmp = None

    def available(self) -> str | None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch(args=CHROMIUM_ARGS).close()
        except Exception as exc:  # noqa: BLE001
            return f"chromium unavailable: {type(exc).__name__}"
        return None

    # --- lifecycle --------------------------------------------------------
    def start(self, scen, out: Path) -> None:
        from playwright.sync_api import sync_playwright
        self.scen = scen
        self.lines = speech_lines()
        self.guard = NetGuard().install()
        self._tmp = tempfile.TemporaryDirectory(prefix="parity-port-run-")
        tables = list(dict.fromkeys(list(scen.tables) or ["01"]))
        self.stt = ScriptedStt(tables)
        self.stack = PortStack(tables, Path(self._tmp.name), stt=self.stt)
        self._start_stack_guarded()
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(args=CHROMIUM_ARGS)
        for surface in scen.surfaces:
            if surface == "tdesk":
                self._open(("tdesk", "tisch-" + tables[0]), self.stack.desk_url(tables[0]), DESK_VIEWPORT)
            elif surface == "odesk":
                self._open(("odesk", "base"), self.stack.overview_url(), OVERVIEW_VIEWPORT)
            elif surface in ("wall", "floor", "room"):
                self._open((surface, "full"), self.stack.display_url(surface), WALL_VIEWPORT)
        self._desks[tables[0]] = PortDesk(self.stack.ws_url(tables[0]))

    def _start_stack_guarded(self) -> None:
        # The guard must allow the port before uvicorn binds and before any client connects;
        # PortStack picks a free port in start(), so allow it from inside a tiny wrapper.
        from tools.parity.targets import port_stack
        real_free_port = port_stack.free_port

        def allowed_free_port() -> int:
            p = real_free_port()
            self.guard.allow(p)
            return p
        port_stack.free_port = allowed_free_port
        try:
            self.stack.start()
        finally:
            port_stack.free_port = real_free_port

    def stop(self) -> None:
        for seat in self._wire.values():
            seat.close()
        for desk in self._desks.values():
            desk.close()
        if self._browser is not None:
            self._browser.close()
        if self._pw is not None:
            self._pw.stop()
        self.stack.stop()
        self.guard.uninstall()
        if self._tmp is not None:
            self._tmp.cleanup()
        self._pages.clear()
        self._wire.clear()
        self._desks.clear()

    # --- pages ------------------------------------------------------------
    def _open(self, key, url, viewport, phone=False):
        ctx = self._browser.new_context(viewport=viewport, device_scale_factor=2 if phone else 1)
        if phone:
            ctx.add_init_script(path=str(SHIM))
        page = ctx.new_page()
        self._frames[key] = []

        def on_ws(ws, key=key):
            def got(payload, d):
                try:
                    j = json.loads(payload) if isinstance(payload, str) else None
                except ValueError:
                    j = None
                if j is not None:
                    self._frames[key].append({"dir": d, "json": j})
                    if d == "s2c" and j.get("type") == "turn":
                        self._last_turn[key] = j
            ws.on("framereceived", lambda p: got(p, "s2c"))
            ws.on("framesent", lambda p: got(p, "c2s"))
        page.on("websocket", on_ws)
        page.goto(url)
        self._pages[key] = page
        return page

    def views(self):
        return [SurfaceView(k[0], k[1], "dom") for k in self._pages]

    # --- actions ----------------------------------------------------------
    def act(self, step) -> None:
        a = step.args
        handler = getattr(self, "_do_" + step.do, None)
        if handler is None:
            raise UnsupportedAction(step.do)
        handler(a)

    def _browser_seat(self, nn: str, seat: int) -> bool:
        return seat in self.scen.browser_seats.get(nn, ())

    def _do_checkpoint(self, a) -> None:
        return None

    def _do_cue(self, a) -> None:
        nn = self.scen.tables[0] if self.scen.tables else "01"
        for _ in range(16):
            if self.stack.room.current_phase() == a["cue"]:
                return
            if self._desks[nn].control("cue_advance") is None:
                break
        if self.stack.room.current_phase() != a["cue"]:
            raise StepFailed("cue_not_reached")

    def _do_join(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        if self._browser_seat(nn, seat):
            page = self._open(("phone", f"seat{seat}"), self.stack.seat_url(nn, seat), PHONE_VIEWPORT, phone=True)
            page.evaluate("m => window.__parityMic(m)", a["mic"])
            if page.locator("#login-mic-allow").is_visible():
                page.click("#login-mic-allow")
        else:
            s = PortSeat(self.stack.ws_url(nn), seat, f"parity-{nn}-{seat}")
            s.start(mic_allowed=a["mic"] == "allowed")
            self._wire[(nn, seat)] = s

    def _do_leave(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            self._pages.pop(key).context.close()
        elif (nn, seat) in self._wire:
            self._wire.pop((nn, seat)).close()

    def _do_reconnect(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            page = self._pages[key]
            time.sleep(float(a.get("after_s", 1)))
            page.reload()
        elif (nn, seat) in self._wire:
            old = self._wire.pop((nn, seat))
            old.close()
            time.sleep(float(a.get("after_s", 1)))
            s = PortSeat(self.stack.ws_url(nn), seat, old.device)
            s.start(mic_allowed=True)
            self._wire[(nn, seat)] = s
        else:
            raise StepFailed("seat_not_joined")

    def _do_mic(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            self._pages[key].evaluate("m => window.__parityMic(m)", a["state"])
            if a["state"] == "resume" and self._pages[key].locator("#mic-resume").is_visible():
                self._pages[key].click("#mic-resume")
        elif (nn, seat) in self._wire:
            self._wire[(nn, seat)].set_mic(a["state"] in ("allowed", "resume"))
        else:
            raise StepFailed("seat_not_joined")

    def _do_say(self, a) -> None:
        speaker = "unknown" if a.get("speaker") == "unknown" else None
        self.stt.say(str(a["table"]), self.lines[a["line"]], speaker=speaker)
        words = len(self.lines[a["line"]].split())
        time.sleep(2.0 + 0.22 * words)

    def _do_tap(self, a) -> None:
        how, what = PORT_CONTROLS[a["control"]]
        key = ("phone", f"seat{int(a['seat'])}")
        if key not in self._pages:
            raise UnsupportedAction("tap_on_wire_seat")
        page = self._pages[key]
        if how == "click":
            page.locator(what).first.click(timeout=5000)
        else:
            page.evaluate("m => window.__sendControl(m)", what)

    def _do_desk(self, a) -> None:
        nn = self.scen.tables[0] if self.scen.tables else "01"
        result = self._desks[nn].control(a["action"])
        if result is None:
            raise StepFailed("desk_no_reply")
        if result.get("ok") is False or result.get("error"):
            raise UnsupportedAction("desk_" + a["action"])

    def _do_stt(self, a) -> None:
        sess = self.stt.by_table[str(a["table"])]
        sess.drop() if a["event"] == "drop" else sess.restore()

    def _do_wait(self, a) -> None:
        time.sleep(float(a.get("seconds") or WAIT_S[a["until"]]))

    # --- observation ------------------------------------------------------
    def settle(self) -> bool:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if all(p.evaluate(SETTLE_JS) for p in self._pages.values()):
                time.sleep(0.3)
                return True
            time.sleep(0.2)
        return False

    def _poll(self, surface: str) -> list:
        out = []
        for path in POLLS.get(surface, ()):
            url = f"{self.stack.base}{path}?t=parity-token"
            try:
                with urllib.request.urlopen(url, timeout=5) as r:
                    data = json.loads(r.read().decode("utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if self._polls.get(path) != data:
                self._polls[path] = data
                kind = {"/wall/state.json": "wall_state", "/wall/room_mode.json": "room_mode",
                        "/wall/cue.json": "cue_index", "/floor/seats.json": "floor_seats"}[path]
                out.append({"dir": "poll", "json": {"type": kind}})
        return out

    def capture(self, step_id: str, png_dir: Path):
        png_dir.mkdir(parents=True, exist_ok=True)
        caps = []
        js = {"phone": probes.PHONE_JS, "tdesk": probes.TDESK_JS, "odesk": probes.ODESK_JS,
              "wall": probes.WALL_JS, "floor": probes.FLOOR_JS, "room": probes.ROOM_JS}
        for key, page in list(self._pages.items()):
            surface, variant = key
            try:
                dom = page.evaluate(js[surface], self._last_turn.get(key)) if surface == "phone" \
                    else page.evaluate(js[surface])
                ok = True
            except Exception:  # noqa: BLE001
                dom, ok = None, False
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png), full_page=surface == "phone")
            frames, self._frames[key] = self._frames[key], []
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), dom,
                                   tuple(frames) + tuple(self._poll(surface)), png, ok))
        for (nn, seat), s in self._wire.items():
            caps.append(RawCapture(SurfaceView("phone", f"wire-{nn}-{seat}", "wire"), None,
                                   tuple(s.frames()), None, True))
        return caps
```

`_start_stack_guarded` allows the server port in the net guard before uvicorn binds it. The poll event kinds (`wall_state`, `room_mode`, `cue_index`, `floor_seats`) become events through `PORT_EVENTS`. Add these four entries to `tools/parity/extract_port.py:PORT_EVENTS`: `"wall_state": "ev.wall.state"`, `"room_mode": "ev.room.mode"`, `"cue_index": "ev.cue.index"`, `"floor_seats": "ev.floor.seats"`. Each poll frame keeps `dir = "poll"`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_port_target.py tests/test_parity_extract_port.py`
Expected: `8 passed` (with Chromium), or `7 passed, 1 skipped` without.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/targets/port.py tools/parity/extract_port.py tests/test_parity_port_target.py
git commit -s -m "feat(parity): the port as a parity target" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B12: port-production target (group page, monitor, ticker)

**Files:**
- Create: `tools/parity/targets/port_production.py`
- Modify: `tools/parity/probes.py` (add `GROUP_JS`, `MONITOR_JS`, `TICKER_JS`), `tools/parity/extract_port.py` (production surfaces)
- Test: `tests/test_parity_port_production.py`

**Interfaces:**
- Consumes: `surfaces.inscribe_production.design_gate.Gate` (`__enter__`, `group_url`, `monitor_url`, `_at(group_id, token, phase)`, `TOKEN`), and the template phase order.
- Produces: `PortProductionTarget` (`name = "port-production"`) with views `group/laptop`, `monitor/laptop`, `ticker/laptop`. Actions: `phase` (template phase id or `pre`/`post`), `chat` (POST `chat/send` with the fixture line), `wait`, `checkpoint`. `PHASE_NUMBER: dict[str, str]` maps template phase id -> matrix value `1`..`7`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_port_production.py
import pytest

from tools.parity import extract, matrix
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.target import RawCapture, SurfaceView
from tools.parity.targets.port_production import PHASE_NUMBER

DOC = matrix.load()


def test_phase_numbers_follow_the_template_order():
    assert list(PHASE_NUMBER.values()) == ["1", "2", "3", "4", "5", "6", "7"]


@pytest.mark.parametrize("surface, dom", [
    ("group", {"phase": "frame", "tab": "chat", "cothinker": True, "chat": True, "interview": False,
               "stepper": 7}),
    ("monitor", {"cards": 2, "interviewBadges": 1, "attention": 0}),
    ("ticker", {"entries": 3, "newest": True, "aged": 1}),
])
def test_production_facts_pass_the_contract(surface, dom):
    cap = RawCapture(SurfaceView(surface, "laptop", "dom"), dom, (), None, True)
    facts = PortExtractor(port_resume_kinds()).facts(cap, DOC)
    assert extract.check_extracted(surface, facts, [], DOC) == set()


def test_group_phase_maps_to_matrix_number():
    cap = RawCapture(SurfaceView("group", "laptop", "dom"), {"phase": "frame", "tab": "chat"}, (), None, True)
    assert PortExtractor(port_resume_kinds()).facts(cap, DOC)["group.phase"] == "4"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_port_production.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/targets/port_production.py
"""The InScribe Production port as a parity target: the design gate's fixture servers
(surfaces/inscribe_production/design_gate.py:94-142) driven phase by phase."""
from __future__ import annotations

import json
import tempfile
import time
import urllib.request
from pathlib import Path

from tools.parity import probes
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.netguard import NetGuard
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, SurfaceView, UnsupportedAction

PHASE_NUMBER = {"terms": "1", "questions": "2", "interviews": "3", "frame": "4", "selection": "5",
                "cards": "6", "script": "7"}
LAPTOP = {"width": 1280, "height": 800}


class PortProductionTarget:
    name = "port-production"

    def __init__(self) -> None:
        self.extractor = PortExtractor(port_resume_kinds())
        self._pages: dict = {}

    def available(self) -> str | None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch().close()
        except Exception as exc:  # noqa: BLE001
            return f"chromium unavailable: {type(exc).__name__}"
        return None

    def start(self, scen, out: Path) -> None:
        from playwright.sync_api import sync_playwright

        from surfaces.contract import check
        from surfaces.inscribe_production.design_gate import Gate
        self.scen, self.lines = scen, speech_lines()
        self.guard = NetGuard().install()
        real_start = check._ServerThread.start
        guard = self.guard

        def start_and_allow(server_self):
            base = real_start(server_self)
            guard.allow(int(base.rsplit(":", 1)[1].split("/")[0]))
            return base
        check._ServerThread.start = start_and_allow
        self._tmp = tempfile.TemporaryDirectory(prefix="parity-production-")
        try:
            self.gate = Gate(self._tmp.name).__enter__()
        finally:
            check._ServerThread.start = real_start
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        urls = {"group": self.gate.group_url, "monitor": self.gate.monitor_url,
                "ticker": self.gate.monitor_url + "/ticker"}
        for surface in scen.surfaces:
            page = self._browser.new_context(viewport=LAPTOP).new_page()
            page.goto(urls[surface])
            self._pages[(surface, "laptop")] = page

    def stop(self) -> None:
        self._browser.close()
        self._pw.stop()
        self.gate.__exit__(None, None, None)
        self.guard.uninstall()
        self._tmp.cleanup()
        self._pages.clear()

    def views(self):
        return [SurfaceView(s, v, "dom") for s, v in self._pages]

    def act(self, step) -> None:
        from surfaces.inscribe_production.design_gate import TOKEN
        a = step.args
        if step.do == "phase":
            if a["phase"] in PHASE_NUMBER:
                self.gate._at("group-a", TOKEN, a["phase"])
            else:
                raise UnsupportedAction("phase_" + a["phase"])
        elif step.do == "chat":
            self.gate._post(TOKEN, "chat/send", {"text": self.lines[a["line"]]})
        elif step.do == "wait":
            time.sleep(float(a.get("seconds") or 2))
        elif step.do != "checkpoint":
            raise UnsupportedAction(step.do)
        for page in self._pages.values():
            page.reload()

    def settle(self) -> bool:
        time.sleep(1.0)
        return True

    def capture(self, step_id: str, png_dir: Path):
        png_dir.mkdir(parents=True, exist_ok=True)
        js = {"group": probes.GROUP_JS, "monitor": probes.MONITOR_JS, "ticker": probes.TICKER_JS}
        caps = []
        for (surface, variant), page in self._pages.items():
            dom = page.evaluate(js[surface])
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png))
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), dom, (), png, True))
        return caps
```

`pre` and `post` have no port equivalent in the design gate. They are recorded as `unsupported` (a visible diff row), not silently mapped. The `chat/send` body key: read `surfaces/inscribe_production/app.py` `ROUTES` (`:74-89`) and use the field name the chat send handler reads. The test pins only the facts.

Append to `tools/parity/probes.py`:

```python
# tools/parity/probes.py (appended)
GROUP_JS = """() => { const b = document.body.dataset, q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const cur = q('[data-phase][aria-current="step"], [data-phase].current');
  return { phase: cur ? cur.dataset.phase : '', tab: b.tab || '',
    cothinker: vis(q('[data-tab="buehne"]')), chat: !!q('[data-tab="chat"]'),
    interview: !!q('[data-interview="on"], .interview-on'), stepper: document.querySelectorAll('[data-phase]').length }; }"""

MONITOR_JS = """() => ({ cards: document.querySelectorAll('[data-group]').length,
  interviewBadges: document.querySelectorAll('[data-group] .interview-badge, [data-interview="on"]').length,
  attention: document.querySelectorAll('[data-group] .attention, [data-attention]').length })"""

TICKER_JS = """() => { const items = [...document.querySelectorAll('[data-key]')];
  return { entries: items.length, newest: items.length > 0 && items[0].classList.contains('new'),
    aged: items.filter(i => i.querySelector('[data-age], .age')).length }; }"""
```

Extend `PortExtractor.facts` in `tools/parity/extract_port.py` with these branches, before `return f`:

```python
# tools/parity/extract_port.py (inside PortExtractor.facts, added branches)
        elif s == "group" and dom:
            from tools.parity.targets.port_production import PHASE_NUMBER
            f["group.phase"] = PHASE_NUMBER.get(dom.get("phase", ""), UNEXPRESSIBLE)
            tab = {"chat": "chat", "workbench": "stand", "script": "textbuch", "cothinker": "buehne",
                   "buehne": "buehne"}.get(dom.get("tab", ""))
            f["group.tab"] = tab or UNEXPRESSIBLE
            f["group.tab_cothinker"] = bool(dom.get("cothinker"))
            f["group.chat"] = bool(dom.get("chat"))
            f["group.interview_mode"] = bool(dom.get("interview"))
            f["group.stepper"] = int(dom.get("stepper", 0))
        elif s == "monitor" and dom:
            f["monitor.groups"] = int(dom.get("cards", 0))
            f["monitor.interview_badge"] = int(dom.get("interviewBadges", 0))
            f["monitor.attention"] = int(dom.get("attention", 0))
        elif s == "ticker" and dom:
            f["ticker.entries"] = int(dom.get("entries", 0))
            f["ticker.newest"] = bool(dom.get("newest"))
            f["ticker.aged"] = int(dom.get("aged", 0))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_port_production.py`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/parity/targets/port_production.py tools/parity/probes.py tools/parity/extract_port.py tests/test_parity_port_production.py
git commit -s -m "feat(parity): InScribe Production port target for group page, monitor and ticker" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B13: normaliser, diff and accepted differences (rules A-stale, A-reviewed)

**Files:**
- Create: `tools/parity/normalise.py`, `tools/parity/diff.py`
- Create: `docs/parity/accepted.toml`
- Test: `tests/test_parity_diff.py`

**Interfaces:**
- Produces: `normalise.view_key(row) -> tuple[str, str, str, str]` (scenario, step, surface, variant). `normalise.events_for_diff(events, doc) -> dict[(name, dir), int | bool]` gives counts, or presence for events declared `count_stable = false`.
- Produces: `diff.read_snapshot(path) -> list[dict]`. `diff.diff(orig_rows, port_rows, doc) -> list[dict]`, where each diff row is `{"key", "class", "scenario", "step", "surface", "variant", "what", "original", "port"}` and `class` is one of `step-missing`, `step-status`, `view-missing`, `fact-differs`, `fact-unexpressible`, `event-missing`, `event-extra`, `row-differs`, `settle-failed`, `pixel-info`. `diff.load_accepted(path) -> list[dict]`. `diff.apply_accepted(rows, accepted, *, full: bool) -> tuple[list[dict], set[str]]` returns rows with `accepted: issue|None` and the failed rule ids (`A-stale`, `A-reviewed`).
- CLI (wired in Task B14, once `report.py` exists): `python3 -m tools.parity diff ORIGINAL_DIR PORT_DIR --out DIR [--surfaces a,b] [--full] [--private DIR]`. It writes the report and exits 0 iff no unaccepted non-info row is left and no A-rule failed.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_diff.py
import pytest

from tools.parity import diff

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"}},
       "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s"},
                  "ev.turn.state": {"surface": "phone", "dir": "s2c", "count_stable": False}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}}]}


def view(target, panel="board", goodbye=False, events=None, rows=None, step="a", variant="seat1", settle=True):
    return {"kind": "view", "target": target, "scenario": "s", "step": step, "step_index": 0, "surface": "phone",
            "variant": variant, "source": "dom", "facts": {"phone.panel": panel, "phone.goodbye": goodbye},
            "events": events if events is not None else [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}],
            "rows": rows if rows is not None else (["M-phone-panel-board"] if panel == "board" else []),
            "png": None, "png_size": None, "settle_ok": settle}


def step(target, status="ok", s="a"):
    return {"kind": "step", "target": target, "scenario": "s", "step": s, "step_index": 0, "do": "cue",
            "status": status, "reason": ""}


def classes(rows):
    return sorted(r["class"] for r in rows if r["class"] != "pixel-info")


def test_identical_sides_have_no_rows():
    o, p = [step("original"), view("original")], [step("port"), view("port")]
    assert classes(diff.diff(o, p, DOC)) == []


def test_fact_and_row_difference():
    o, p = [step("original"), view("original")], [step("port"), view("port", panel="now")]
    assert classes(diff.diff(o, p, DOC)) == ["fact-differs", "row-differs"]


def test_unexpressible_is_its_own_class():
    o, p = [step("original"), view("original")], [step("port"), view("port", panel="<unexpressible>", rows=[])]
    assert classes(diff.diff(o, p, DOC)) == ["fact-unexpressible", "row-differs"]


def test_event_counts_and_presence():
    hello2 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 2}]
    o, p = [step("original"), view("original")], [step("port"), view("port", events=hello2)]
    assert classes(diff.diff(o, p, DOC)) == ["event-extra"]
    t1 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}, {"name": "ev.turn.state", "dir": "s2c", "n": 1}]
    t5 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}, {"name": "ev.turn.state", "dir": "s2c", "n": 5}]
    assert classes(diff.diff([step("original"), view("original", events=t1)],
                             [step("port"), view("port", events=t5)], DOC)) == []


def test_missing_view_step_status_and_settle():
    o = [step("original"), view("original"), view("original", variant="seat2")]
    p = [step("port", status="unsupported"), view("port", settle=False)]
    assert classes(diff.diff(o, p, DOC)) == ["settle-failed", "step-status", "view-missing"]


def test_accepted_rows_and_rules():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs")
    acc = [{"key": key, "reason": "port shows the now job first", "issue": "#383"}]
    out, failed = diff.apply_accepted(rows, acc, full=True)
    assert failed == set()
    assert {r["class"]: r["accepted"] for r in out}["fact-differs"] == "#383"
    assert diff.apply_accepted(rows, [dict(acc[0], issue="")], full=True)[1] == {"A-reviewed"}
    stale = acc + [{"key": "s/zz/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1"}]
    assert diff.apply_accepted(rows, stale, full=True)[1] == {"A-stale"}
    assert diff.apply_accepted(rows, stale, full=False)[1] == set()


def test_variant_glob_only():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs").replace("/seat1/", "/seat*/")
    out, _ = diff.apply_accepted(rows, [{"key": key, "reason": "r", "issue": "#1"}], full=False)
    assert any(r["accepted"] == "#1" for r in out)
    bad = "*/" + key.split("/", 1)[1]          # a glob in the scenario part must not match
    out, _ = diff.apply_accepted(rows, [{"key": bad, "reason": "r", "issue": "#1"}], full=False)
    assert not any(r["accepted"] for r in out)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_diff.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/normalise.py
"""Snapshot rows are already in the vocabulary; normalising only fixes event comparison."""
from __future__ import annotations


def view_key(row: dict) -> tuple:
    return (row["scenario"], row["step"], row["surface"], row["variant"])


def events_for_diff(events, doc: dict) -> dict:
    out: dict = {}
    for ev in events:
        k = (ev["name"], ev["dir"]) if ev["name"] != "ev.unmapped" else (f"ev.unmapped:{ev.get('raw_type')}", ev["dir"])
        stable = doc["events"].get(ev["name"], {}).get("count_stable", True)
        out[k] = (out.get(k, 0) + ev.get("n", 1)) if stable else True
    return out
```

```python
# tools/parity/diff.py
"""Behaviour diff between two snapshots in the matrix vocabulary (design section 8)."""
from __future__ import annotations

import fnmatch
import json
import tomllib
from pathlib import Path

from tools.parity.normalise import events_for_diff, view_key
from tools.parity.vocab import UNEXPRESSIBLE

ACCEPTED = Path(__file__).resolve().parents[2] / "docs" / "parity" / "accepted.toml"
INFO = {"pixel-info"}


def read_snapshot(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def _row(cls, scenario, step, surface, variant, what, original, port) -> dict:
    return {"key": f"{scenario}/{step}/{surface}/{variant}/{cls}/{what}", "class": cls, "scenario": scenario,
            "step": step, "surface": surface, "variant": variant, "what": what,
            "original": original, "port": port}


def diff(orig: list[dict], port: list[dict], doc: dict, *, surfaces: set[str] | None = None,
         base_dirs: tuple[Path, Path] | None = None) -> list[dict]:
    out: list[dict] = []
    so = {(r["scenario"], r["step"]): r for r in orig if r["kind"] == "step"}
    sp = {(r["scenario"], r["step"]): r for r in port if r["kind"] == "step"}
    for k in sorted(set(so) | set(sp)):
        a, b = so.get(k), sp.get(k)
        if a is None or b is None:
            out.append(_row("step-missing", k[0], k[1], "-", "-", "step", a is not None, b is not None))
        elif a["status"] != b["status"]:
            out.append(_row("step-status", k[0], k[1], "-", "-", "status", a["status"], b["status"]))
    vo = {view_key(r): r for r in orig if r["kind"] == "view" and (not surfaces or r["surface"] in surfaces)}
    vp = {view_key(r): r for r in port if r["kind"] == "view" and (not surfaces or r["surface"] in surfaces)}
    for k in sorted(set(vo) | set(vp)):
        a, b = vo.get(k), vp.get(k)
        if a is None or b is None:
            out.append(_row("view-missing", *k, "view", a is not None, b is not None))
            continue
        for name in sorted(set(a["facts"]) | set(b["facts"])):
            x, y = a["facts"].get(name, UNEXPRESSIBLE), b["facts"].get(name, UNEXPRESSIBLE)
            if x == y:
                continue
            cls = "fact-unexpressible" if UNEXPRESSIBLE in (x, y) else "fact-differs"
            out.append(_row(cls, *k, name, x, y))
        ea, eb = events_for_diff(a["events"], doc), events_for_diff(b["events"], doc)
        for ev in sorted(set(ea) | set(eb)):
            x, y = ea.get(ev), eb.get(ev)
            if x == y:
                continue
            what = f"{ev[0]}@{ev[1]}"
            if x is None:
                out.append(_row("event-extra", *k, what, None, y))
            elif y is None:
                out.append(_row("event-missing", *k, what, x, None))
            else:
                out.append(_row("event-extra" if y > x else "event-missing", *k, what, x, y))
        if sorted(a["rows"]) != sorted(b["rows"]):
            out.append(_row("row-differs", *k, "rows", sorted(a["rows"]), sorted(b["rows"])))
        if not (a["settle_ok"] and b["settle_ok"]):
            out.append(_row("settle-failed", *k, "settle", a["settle_ok"], b["settle_ok"]))
        if base_dirs and a.get("png") and b.get("png") and a.get("png_size") == b.get("png_size"):
            from tools.design_gate.reference_diff import diff_images
            r = diff_images(base_dirs[0] / a["png"], base_dirs[1] / b["png"])
            out.append(_row("pixel-info", *k, "pixels", None, round(r.ratio, 4)))
    return out


def load_accepted(path: Path = ACCEPTED) -> list[dict]:
    if not Path(path).exists():
        return []
    return list(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("accepted", []))


def _matches(pattern: str, key: str) -> bool:
    pp, kp = pattern.split("/"), key.split("/")
    if len(pp) != len(kp):
        return False
    return all(p == k or (i == 3 and fnmatch.fnmatchcase(k, p)) for i, (p, k) in enumerate(zip(pp, kp)))


def apply_accepted(rows: list[dict], accepted: list[dict], *, full: bool) -> tuple[list[dict], set[str]]:
    failed: set[str] = set()
    if any(not str(a.get("issue", "")).strip() for a in accepted):
        failed.add("A-reviewed")
    used = set()
    out = []
    for r in rows:
        hit = next((i for i, a in enumerate(accepted) if _matches(a["key"], r["key"])), None)
        if hit is not None:
            used.add(hit)
        out.append({**r, "accepted": accepted[hit].get("issue") if hit is not None else None})
    if full and any(i not in used for i in range(len(accepted))):
        failed.add("A-stale")
    return out, failed
```

```toml
# docs/parity/accepted.toml
# Differences between the original and the port that the maintainer accepted (issue #384, design
# section 8.3). One [[accepted]] per difference: key (glob allowed only in the variant part),
# reason (no original text), issue (where the maintainer accepted it).
accepted = []
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_diff.py`
Expected: `7 passed`

Mutants (by hand, revert each): remove the `A-reviewed` check and only `test_accepted_rows_and_rules` fails (its second assertion). Remove the `full and ...` stale check and it fails at the third assertion. Let `_matches` glob every part and only `test_variant_glob_only` fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/normalise.py tools/parity/diff.py docs/parity/accepted.toml tests/test_parity_diff.py
git commit -s -m "feat(parity): behaviour diff in the matrix vocabulary with reviewed acceptances" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B14: public-safe report

**Files:**
- Create: `tools/parity/report.py`
- Modify: `tools/parity/__main__.py` (subcommand `diff`, specified in Task B13)
- Test: `tests/test_parity_report.py`

**Interfaces:**
- Consumes: `diff.diff`, `diff.apply_accepted`, `diff.load_accepted`, `diff.read_snapshot`, `diff.INFO` (Task B13).
- Produces: `report.assert_public_safe(rows: list[dict], doc: dict) -> None` raises `UnsafeReport`. `report.write(out: Path, rows, failed: set[str], doc, *, private: Path | None = None, base_dirs=None) -> str` writes `report.json` (`parity-report/1`) and `report.md`, and returns the summary line `diff: <n> rows, <a> accepted, <u> unaccepted, <i> info`. With `private`, it also writes into that directory `report-full.json` and `side-by-side/<scenario>/<step>/<surface>__<variant>.png` (Pillow, original left | port right). `private` must lie outside the public repository; the caller passes a path in the private instance repository's output area.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_report.py
import json

import pytest

from tools.parity import report

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]}},
       "events": {}, "rows": [{"id": "M-phone-panel-board"}]}


def row(original, port, cls="fact-differs", accepted=None):
    return {"key": "s/a/phone/seat1/%s/phone.panel" % cls, "class": cls, "scenario": "s", "step": "a",
            "surface": "phone", "variant": "seat1", "what": "phone.panel", "original": original, "port": port,
            "accepted": accepted}


def test_vocabulary_values_are_safe():
    report.assert_public_safe([row("board", "now"), row(["M-phone-panel-board"], [], cls="row-differs"),
                               row(3, 5, cls="event-extra"), row(True, False, cls="settle-failed"),
                               row(None, 0.0123, cls="pixel-info"), row("sha8:0123abcd", "absent")], DOC)


@pytest.mark.parametrize("bad", ["The lantern speaks", "Hello world", "/some/path.png", "a" * 60])
def test_free_text_is_refused(bad):
    with pytest.raises(report.UnsafeReport):
        report.assert_public_safe([row("board", bad)], DOC)


def test_write_report(tmp_path):
    summary = report.write(tmp_path, [row("board", "now"), row("board", "now", accepted="#383"),
                                      row(None, 0.01, cls="pixel-info")], set(), DOC)
    assert summary == "diff: 3 rows, 1 accepted, 1 unaccepted, 1 info"
    data = json.loads((tmp_path / "report.json").read_text())
    assert data["schema"] == "parity-report/1" and len(data["rows"]) == 3
    md = (tmp_path / "report.md").read_text()
    assert "## s" in md and "| a | phone | seat1 | fact-differs | `phone.panel` | `board` | `now` |" in md
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_report.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/report.py
"""Reports of a parity diff (design section 9). The public report carries structure only; the
private one (side-by-side images, raw values) is written only when asked for."""
from __future__ import annotations

import json
import re
from pathlib import Path

from tools.parity.vocab import IDENT, UNEXPRESSIBLE

SCHEMA = "parity-report/1"
_ID = re.compile(r"^M-[a-z]+(-[a-z0-9]+)+$|^ev\.[a-z_.:]+(@(s2c|c2s|poll))?$")


class UnsafeReport(Exception):
    pass


def _vocab_values(doc: dict) -> set[str]:
    vals: set[str] = {UNEXPRESSIBLE, "present", "absent", "ok", "unsupported", "failed"}
    for f in doc["facts"].values():
        vals.update(v for v in f.get("values", []) if isinstance(v, str))
    for e in doc["events"].values():
        for k, v in e.items():
            if isinstance(v, list):
                vals.update(x for x in v if isinstance(x, str))
    return vals


def _safe(value, vocab: set[str]) -> bool:
    if value is None or isinstance(value, (bool, int, float)):
        return True
    if isinstance(value, list):
        return all(_safe(v, vocab) for v in value)
    if isinstance(value, str):
        return value in vocab or bool(_ID.match(value)) or (value.startswith("sha8:") and bool(IDENT.match(value)))
    return False


def assert_public_safe(rows: list[dict], doc: dict) -> None:
    vocab = _vocab_values(doc)
    for r in rows:
        for key in ("original", "port"):
            if not _safe(r.get(key), vocab):
                raise UnsafeReport(f"{r['key']}: {key} value is not structure-only")


def _cell(v) -> str:
    if isinstance(v, list):
        return ", ".join(f"`{x}`" for x in v) or "-"
    return "-" if v is None else f"`{v}`"


def write(out: Path, rows: list[dict], failed: set[str], doc: dict, *, private: Path | None = None,
          base_dirs=None) -> str:
    assert_public_safe(rows, doc)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    info = [r for r in rows if r["class"] == "pixel-info"]
    accepted = [r for r in rows if r["class"] != "pixel-info" and r.get("accepted")]
    unaccepted = [r for r in rows if r["class"] != "pixel-info" and not r.get("accepted")]
    summary = f"diff: {len(rows)} rows, {len(accepted)} accepted, {len(unaccepted)} unaccepted, {len(info)} info"
    (out / "report.json").write_text(json.dumps({"schema": SCHEMA, "summary": summary, "failed_rules": sorted(failed),
                                                 "rows": rows}, indent=1, sort_keys=True), encoding="utf-8")
    md = ["# Parity diff report", "", summary, ""]
    if failed:
        md += [f"Failed acceptance rules: {', '.join(sorted(failed))}", ""]
    for scen in sorted({r["scenario"] for r in rows}):
        md += [f"## {scen}", "", "| step | surface | variant | class | what | original | port | accepted |",
               "|---|---|---|---|---|---|---|---|"]
        for r in [x for x in rows if x["scenario"] == scen]:
            md.append(f"| {r['step']} | {r['surface']} | {r['variant']} | {r['class']} | `{r['what']}` | "
                      f"{_cell(r['original'])} | {_cell(r['port'])} | {r.get('accepted') or '-'} |")
        md.append("")
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")
    if private is not None:
        _write_private(Path(private), rows, base_dirs)
    return summary


def _write_private(dest: Path, rows: list[dict], base_dirs) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "report-full.json").write_text(json.dumps(rows, indent=1, sort_keys=True), encoding="utf-8")
    if not base_dirs:
        return
    from PIL import Image
    for r in rows:
        if r["class"] != "pixel-info":
            continue
        rel = Path("png") / r["scenario"]
        hits = [sorted((d / rel).glob(f"*-{r['step']}/{r['surface']}__{r['variant']}.png")) for d in base_dirs]
        if not all(hits):
            continue
        a, b = Image.open(hits[0][0]), Image.open(hits[1][0])
        sheet = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), "white")
        sheet.paste(a, (0, 0))
        sheet.paste(b, (a.width, 0))
        target = dest / "side-by-side" / r["scenario"] / r["step"] / f"{r['surface']}__{r['variant']}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(target)
```

Wire the `diff` subcommand (interface in Task B13):

```python
# tools/parity/__main__.py (added)
def _diff(argv: list[str]) -> int:
    from tools.parity import diff, report
    ap = argparse.ArgumentParser(prog="tools.parity diff")
    ap.add_argument("original", type=Path)
    ap.add_argument("port", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--surfaces", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--private", type=Path)
    a = ap.parse_args(argv)
    doc = matrix.load()
    surfaces = set(filter(None, a.surfaces.split(","))) or None
    rows = diff.diff(diff.read_snapshot(a.original / "snapshot.jsonl"), diff.read_snapshot(a.port / "snapshot.jsonl"),
                     doc, surfaces=surfaces, base_dirs=(a.original, a.port))
    rows, failed = diff.apply_accepted(rows, diff.load_accepted(), full=a.full)
    summary = report.write(a.out, rows, failed, doc, private=a.private, base_dirs=(a.original, a.port))
    print(summary)
    unaccepted = [r for r in rows if r["class"] not in diff.INFO and not r["accepted"]]
    return 0 if not failed and not unaccepted else 1


SUBCOMMANDS["diff"] = _diff
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_report.py tests/test_parity_diff.py`
Expected: `13 passed`

Run: `python3 -m tools.parity diff --help`
Expected: argparse usage starting `usage: tools.parity diff [-h]`, exit 0.

Mutant: make `_safe` return `True` for every `str`. Then only `test_free_text_is_refused` fails (4 cases).

- [ ] **Step 5: Commit**

```bash
git add tools/parity/report.py tools/parity/__main__.py tests/test_parity_report.py
git commit -s -m "feat(parity): public-safe diff report and private side-by-side sheets" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B15: the scenario set and the coverage rule (D7)

**Files:**
- Create: `tools/parity/scenarios/*.toml` (the 21 files listed below)
- Create: `tools/parity/coverage.py`
- Modify: `tools/parity/__main__.py` (subcommand `coverage`)
- Test: `tests/test_parity_coverage.py`

**Interfaces:**
- Produces: `coverage.uncovered(doc, scenarios) -> list[str]` (live row ids that no step expects), `coverage.unknown(doc, scenarios) -> list[str]` (`<scenario>/<step>/<row>` naming no live row), and `coverage.check(doc, scenarios) -> set[str]` with rule ids `C-uncovered` and `C-unknown-row`. CLI `python3 -m tools.parity coverage` prints `coverage ok: <rows> rows, <scenarios> scenarios, <steps> steps`, or one line per uncovered row, prefixed `UNCOVERED`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_coverage.py
"""D7: every matrix row has a scenario step that expects it; every scenario is valid."""
import pytest

from tools.parity import coverage, matrix, scenario

DOC = matrix.load()
ROWS = {r["id"]: r["surface"] for r in DOC["rows"] if not r.get("retired")}
SCENARIOS = scenario.load_all()
LINES = set(scenario.speech_lines())
REQUIRED = {"full-day-five", "small-table-1", "small-table-2", "small-table-3", "small-table-4",
            "late-join-small-table", "reconnect-mid-answer", "seat-taken", "skip-roles", "pass-turn",
            "turn-timeout", "mic-gate", "mic-suspended", "mic-off", "unknown-voice", "stt-reconnect",
            "wall-empty-groups", "results-release", "feedback-recorder", "production-phases",
            "production-interview"}


def test_the_issue_variants_exist():
    assert REQUIRED - {s.id for s in SCENARIOS} == set()


@pytest.mark.parametrize("path", sorted(scenario.SCENARIO_DIR.glob("*.toml")), ids=lambda p: p.stem)
def test_scenario_is_valid(path):
    import tomllib
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    assert scenario.validate(doc, stem=path.stem, rows=ROWS, lines=LINES) == set()


def test_every_row_is_expected_somewhere():
    assert coverage.uncovered(DOC, SCENARIOS) == []


def test_rules_fail_alone():
    one = scenario.parse({"schema": scenario.SCHEMA, "id": "x", "domain": "workshop", "tables": ["01"],
                          "surfaces": ["phone"], "steps": [{"id": "a", "do": "checkpoint",
                                                            "expect": {"phone": ["M-phone-panel-board"]}}]})
    small = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"},
                      {"id": "M-phone-goodbye", "surface": "phone"}]}
    assert coverage.check(small, [one]) == {"C-uncovered"}
    small2 = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"}]}
    bad = scenario.parse({**{"schema": scenario.SCHEMA, "id": "y", "domain": "workshop", "tables": ["01"],
                             "surfaces": ["phone"]}, "steps": [{"id": "a", "do": "checkpoint",
                                                                 "expect": {"phone": ["M-phone-panel-board", "M-phone-old"]}}]})
    assert coverage.check(small2, [bad]) == {"C-unknown-row"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_coverage.py`
Expected: collection error (`cannot import name 'coverage'`).

- [ ] **Step 3: Write `coverage.py` and the scenarios**

```python
# tools/parity/coverage.py
"""D7: every live matrix row is expected by at least one scenario step (design section 5.4)."""
from __future__ import annotations


def _expected(scenarios) -> set[str]:
    return {rid for s in scenarios for st in s.steps for ids in st.expect.values() for rid in ids}


def uncovered(doc: dict, scenarios) -> list[str]:
    want = _expected(scenarios)
    return [r["id"] for r in doc["rows"] if not r.get("retired") and r["id"] not in want]


def unknown(doc: dict, scenarios) -> list[str]:
    live = {r["id"] for r in doc["rows"] if not r.get("retired")}
    return [f"{s.id}/{st.id}/{rid}" for s in scenarios for st in s.steps
            for ids in st.expect.values() for rid in ids if rid not in live]


def check(doc: dict, scenarios) -> set[str]:
    failed = set()
    if uncovered(doc, scenarios):
        failed.add("C-uncovered")
    if unknown(doc, scenarios):
        failed.add("C-unknown-row")
    return failed
```

```python
# tools/parity/__main__.py (added)
def _coverage(argv: list[str]) -> int:
    from tools.parity import coverage, scenario
    doc, scenarios = matrix.load(), scenario.load_all()
    missing, unknown = coverage.uncovered(doc, scenarios), coverage.unknown(doc, scenarios)
    for rid in missing:
        print(f"UNCOVERED {rid}")
    for where in unknown:
        print(f"UNKNOWN {where}")
    if missing or unknown:
        return 1
    print(f"coverage ok: {len(doc['rows'])} rows, {len(scenarios)} scenarios, "
          f"{sum(len(s.steps) for s in scenarios)} steps")
    return 0


SUBCOMMANDS["coverage"] = _coverage
```

Write the 21 scenario files. Each follows the complete example below, the one from design §5.1. Each step names in `expect` the rows the step makes visible. The list after the example gives, per file, its tables and browser seats, its step sequence and the rows it must expect. Together these rows are every live row of the matrix. Re-run `python3 -m tools.parity coverage` after each file and keep going until it prints `coverage ok`.

```toml
# tools/parity/scenarios/late-join-small-table.toml
schema = "cothinker-parity-scenario/1"
id = "late-join-small-table"
title = "two people start at table 01, a third joins late during the intro round"
domain = "workshop"
tables = ["01"]
browser_seats = { "01" = [1, 2, 3] }
surfaces = ["phone", "tdesk", "odesk", "wall", "floor"]

[[steps]]
id = "open"
do = "cue"
cue = "0b"
expect = { odesk = ["M-odesk-mic-gate-dash"], floor = ["M-floor-seat-qr", "M-floor-qr-gate-closed"], tdesk = ["M-tdesk-phase-bar-hidden"] }

[[steps]]
id = "p1-join"
do = "join"
table = "01"
seat = 1
mic = "allowed"
expect = { phone = ["M-phone-login-mic-allowed", "M-phone-panel-board"], floor = ["M-floor-seat-marker", "M-floor-mic-badge"] }

[[steps]]
id = "p2-join-blocked"
do = "join"
table = "01"
seat = 2
mic = "blocked"
expect = { phone = ["M-phone-login-mic-allowed"], odesk = ["M-odesk-mic-gate-blocked", "M-odesk-ring-mic-missing", "M-odesk-force-start"] }

[[steps]]
id = "intro"
do = "cue"
cue = "1b"
expect = { phone = ["M-phone-panel-vorstellen"], odesk = ["M-odesk-status-vorstellen", "M-odesk-vorstellen-skip"], wall = ["M-wall-hint-introduce"] }

[[steps]]
id = "p1-intro"
do = "say"
table = "01"
seat = 1
line = "intro-short-1"
expect = { wall = ["M-wall-hint-none-speaking"] }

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
expect = { odesk = ["M-odesk-mic-gate-blocked"] }

[[steps]]
id = "wait-amber"
do = "wait"
until = "mic-amber"
expect = { odesk = ["M-odesk-alert-mic-missing-amber", "M-odesk-tile-amber"] }
```

The remaining 20 files, with the rows each must expect at the step named:

| file | tables / browser seats | steps (do) | rows expected (at the named step) |
|---|---|---|---|
| `full-day-five.toml` | 01 / 1-5, plus 02 with wire seats 1-5 | cue `0`, join x5 allowed, cue `0b`, `1`, `1b`, intro say x5, cue `2`, `3`, tap start/pick/done with say answer x5, cue `4`, `5`, say discussion x2, cue `6`, wait 30, cue `7`, `8`, say feedback, cue `9` | all `M-phone-panel-*` except `seat-taken`/`pick`/`combined`/`all` (they are in their own files); `M-phone-turn-ready/listening/detected/answering/pass-on`; `M-phone-mic-button-*`; `M-phone-mic-status-*`; `M-phone-control-*`; `M-phone-mic-granted`; `M-phone-login-mic-pending`; `M-phone-room-mode`; `M-phone-goodbye`; `M-phone-feedback-live`; `M-phone-feedback-audio`; `M-phone-scene-waiting/ready`; every `M-wall-hint-*`; every `M-wall-transition-*`; `M-wall-room-mode-work`; `M-wall-terms`; `M-wall-posters`; `M-wall-feedback`; `M-wall-goodbye`; `M-wall-steps-band`; `M-wall-legend`; `M-wall-empty`; `M-floor-grid-faded`; `M-floor-table-complete`; `M-floor-no-seat-qr`; every `M-odesk-status-*`, `M-odesk-prologue-*`, `M-odesk-room-chip-*`, `M-odesk-tile-idle/ok`, `M-odesk-mic-gate-ok`, `M-odesk-ring-all-mic-ok`, `M-odesk-next-due`, `M-odesk-go-due`, `M-odesk-q0-ready`, `M-odesk-qr-gate-open`; `M-tdesk-phase-bar-auto`, `M-tdesk-pending`, `M-tdesk-timer-over`, `M-tdesk-layout-seats`, `M-tdesk-size-big`, `M-tdesk-stt-live`; `M-room-fit` |
| `small-table-1.toml` .. `small-table-4.toml` | 01 / 1..n | cue `0b`, join n, cue `1b`, say intros, cue `3`, turns | `M-phone-panel-board`, `M-phone-panel-vorstellen`, `M-phone-turn-ready`, `M-odesk-alert-seats-missing-amber` (n < 5), `M-phone-login-mic-hidden` (n = 1, the ring is empty) |
| `reconnect-mid-answer.toml` | 01 / 1-3 | cue `3`, tap start, say answer half, reconnect seat 1, mic resume | `M-phone-mic-resume-suspended`, `M-phone-seat-taken-reclaimed`, `M-odesk-alert-reconnects`, `M-phone-audio-off` |
| `seat-taken.toml` | 01 / 1, plus wire seat 1 (second device) | join browser seat 1, join wire seat 1, desk `release_seat` | `M-phone-panel-seat-taken`, `M-phone-seat-taken-busy`, `M-phone-seat-taken-released`, `M-odesk-alert-seat-conflict`, `M-phone-mic-refused` |
| `skip-roles.toml` | 01 / 1-3 | cue `1b`, say intro seat 1, desk `skip_roles` | `M-phone-panel-role-finding`, `M-odesk-vorstellen-skip` |
| `pass-turn.toml` | 01 / 1-3 | cue `3`, tap start, desk `pass_turn` (lap 1), again in lap 2, desk `pass_turn` with nobody speaking | `M-phone-turn-pass-on`, `M-odesk-pass-due`, `M-odesk-alert-turn-stuck` |
| `turn-timeout.toml` | 01 / 1-2, plus wire seat 3 | cue `3`, leave seat 3, wait `dead-seat-skip` | `M-phone-turn-pass-on`, `M-odesk-alert-turn-no-ack` |
| `mic-gate.toml` | 01 / 1-4 | join allowed/blocked/busy/hang, desk `force_start` | `M-phone-login-mic-allowed/blocked/busy/pending`, `M-odesk-mic-gate-blocked`, `M-odesk-mic-gate-override`, `M-odesk-force-start`, `M-odesk-tile-red`, `M-odesk-alert-mic-speaking-red` |
| `mic-suspended.toml` | 01 / 1-2 | cue `3`, tap start, mic suspended, mic resume, then mic busy + resume, then mic blocked + resume | `M-phone-mic-resume-suspended`, `M-phone-mic-resume-busy`, `M-phone-mic-resume-blocked`, `M-phone-mic-status-recording` |
| `mic-off.toml` | 01 / 1-2 | cue `6`, wait 30 (poster), cue `8` | `M-phone-mic-off`, `M-phone-audio-off`, `M-odesk-retry-poster` |
| `unknown-voice.toml` | 01 / 1-2 | cue `3`, tap start, say `unknown-voice-1` with `speaker = "unknown"` | `M-phone-turn-not-recognised`, `M-odesk-alert-not-recognised` |
| `stt-reconnect.toml` | 01 / 1-2 | cue `3`, stt drop, say answer, stt restore, say answer | `M-tdesk-stt-fallback`, `M-tdesk-stt-disabled`, `M-odesk-not-live`, `M-odesk-offline` |
| `wall-empty-groups.toml` | 01, 02, 03 / none (wire seats) | cue `3`, answers at 01 only, cue `8` | `M-wall-empty-groups`, `M-wall-no-empty-groups`, `M-floor-qr-gate-open`, `M-floor-blackout`, `M-floor-testgrid`, `M-floor-feedback-circle`, `M-room-projection` |
| `results-release.toml` | 01, 02 / none | cue `6`, wait 30, cue `8`, `9` | every `M-results-*` row |
| `feedback-recorder.toml` | 01 / 1 | cue `8`, mic allowed, mic blocked, `macro` `feedback-upload-fail` | every `M-feedback-*` row |
| `production-phases.toml` | domain `production` | phase `terms` .. `script`, then `pre`/`post` (unsupported on the port, a diff row) | every `M-group-phase-*`, `M-group-tab-*`, `M-group-workbench-*`, `M-group-no-chat`, `M-monitor-*` |
| `production-interview.toml` | domain `production` | phase `interviews`, macro `interview-on`, chat x3, wait, macro `interview-off` | `M-group-interview-mode`, `M-group-interview-button`, `M-group-discussion-button`, every `M-ticker-*`, `M-monitor-interview-badge`, `M-monitor-attention` |

Some rows need a surface page variant that the scenario's `surfaces` list does not open by default. Use these extra settings and add them to the file's top level:
- `M-phone-panel-pick` and `M-phone-panel-combined`: `tap` with control `pick` on a listener seat. The `combined` panel is a listener seat's default under the port's `passive_view = "combined"` (`surfaces/inscribe_workshop/room.py:337`). Add both to `full-day-five.toml` at the step where seat 2 listens.
- `M-phone-panel-all`, `M-tdesk-layout-views`, `M-tdesk-size-phone`, `M-tdesk-solo`, `M-tdesk-demo`, `M-tdesk-stt-live`: put them in `full-day-five.toml`. The table desk then needs a second view, opened with `?seats=0` at 390 px. In the port target, a surface name with a suffix (`"tdesk:views"`) opens a second variant. Add that to `PortTarget.start`: `elif surface.startswith("tdesk:"): self._open(("tdesk", "views"), self.stack.desk_url(tables[0]) + "&seats=0", {"width": 390, "height": 844})`. Also extend `scenario.validate`'s `S-surfaces` check to accept `<surface>:<variant>` (split on `:`), and add a test case for it in `tests/test_parity_scenario.py`.
- `M-floor-blackout`, `M-floor-testgrid`, `M-floor-feedback-circle`, `M-room-projection`: these are operator toggles. Add the steps `macro` `floor-blackout`, `floor-testgrid`, `floor-feedback-circle`, `room-projection`. Neither target needs to support them for coverage. The port reports `unsupported` until #382 wires them, which is a visible diff row.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m tools.parity coverage`
Expected: `coverage ok: 202 rows, 21 scenarios, <n> steps`

Run: `python3 -m pytest -q tests/test_parity_coverage.py tests/test_parity_scenario.py`
Expected: all pass (21 scenario-validity cases among them).

Mutant: remove one `expect` entry that is the only expectation of its row. Then `test_every_row_is_expected_somewhere` fails and names exactly that row.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/scenarios tools/parity/coverage.py tools/parity/__main__.py tools/parity/targets/port.py tools/parity/scenario.py tests/test_parity_coverage.py tests/test_parity_scenario.py
git commit -s -m "feat(parity): scenario set covering every matrix row" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B16: `conform`, `accept <chain>` and the chain profiles

**Files:**
- Create: `tools/parity/accept.py`, `docs/parity/chains.toml`
- Modify: `tools/parity/__main__.py` (subcommands `conform`, `accept`)
- Test: `tests/test_parity_accept.py`

**Interfaces:**
- Produces: `accept.conform(rows: list[dict], scenarios, *, surfaces: set[str] | None) -> list[dict]`. Each failure is `{"scenario", "step", "surface", "row", "why": "not-reached" | "no-view" | "step-not-ok"}`. Also `accept.chains(path=CHAINS) -> dict[str, dict]` and `accept.accept(chain: str, out: Path, original: Path | None, plugin: str | None) -> int`.
- CLI: `python3 -m tools.parity conform SNAPSHOT_DIR [--surfaces ...]` prints `conform ok: <n> expectations` or one line per failure. `python3 -m tools.parity accept <chain> --out DIR [--original DIR]` prints `accept <chain>: conform ok|<k> failures, diff <u> unaccepted` (the diff part only with `--original`).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_accept.py
from tools.parity import accept, scenario

SCEN = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                       "surfaces": ["phone", "wall"], "steps": [
                           {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-phone-panel-board"],
                                                                     "wall": ["M-wall-empty"]}}]})


def rows(phone_rows, wall=True, status="ok"):
    out = [{"kind": "step", "scenario": "s", "step": "a", "status": status},
           {"kind": "view", "scenario": "s", "step": "a", "surface": "phone", "variant": "seat1", "rows": phone_rows}]
    if wall:
        out.append({"kind": "view", "scenario": "s", "step": "a", "surface": "wall", "variant": "full",
                    "rows": ["M-wall-empty"]})
    return out


def test_conform_ok():
    assert accept.conform(rows(["M-phone-panel-board"]), [SCEN], surfaces=None) == []


def test_not_reached_no_view_step_not_ok():
    assert [f["why"] for f in accept.conform(rows([]), [SCEN], surfaces=None)] == ["not-reached"]
    assert [f["why"] for f in accept.conform(rows(["M-phone-panel-board"], wall=False), [SCEN], surfaces=None)] == ["no-view"]
    assert {f["why"] for f in accept.conform(rows(["M-phone-panel-board"], status="failed"), [SCEN], surfaces=None)} == {"step-not-ok"}


def test_surface_filter():
    assert accept.conform(rows([], wall=True), [SCEN], surfaces={"wall"}) == []


def test_chain_profiles():
    c = accept.chains()
    assert set(c) == {"381", "382", "383", "358", "359"}
    assert c["383"]["surfaces"] == ["phone", "tdesk", "odesk"] and c["358"]["target"] == "port-production"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_accept.py`
Expected: collection error.

- [ ] **Step 3: Write the implementation**

```toml
# docs/parity/chains.toml
# How each port chain uses the parity harness (design section 13).
[chain.383]
title = "InScribe Workshop: seat phone, table desk, overview desk"
surfaces = ["phone", "tdesk", "odesk"]
target = "port"
original_target = "original"
scenarios = "workshop"
visual = "the chain's own original|new sheets and the design gate references"

[chain.382]
title = "External display: wall, floor, room"
surfaces = ["wall", "floor", "room"]
target = "port"
original_target = "original"
scenarios = "workshop"
visual = "the chain's replay sheets (graph layout, term placement, colours)"

[chain.381]
title = "Guest view: results pages and feedback recorder"
surfaces = ["results", "feedback"]
target = "port"
original_target = "original"
scenarios = ["results-release", "feedback-recorder"]
visual = "the chain's side-by-side sheets"

[chain.358]
title = "InScribe Production group page"
surfaces = ["group"]
target = "port-production"
original_target = "original-interview"
scenarios = "production"
visual = "the chain's 68-row comparison table"

[chain.359]
title = "InScribe Production monitor and ticker"
surfaces = ["monitor", "ticker"]
target = "port-production"
original_target = "original-interview"
scenarios = "production"
visual = "the chain's 16-row comparison table"
```

```python
# tools/parity/accept.py
"""Port-chain acceptance: conform (the port reaches every expected row) and, with an original
snapshot, the behaviour diff (design section 13)."""
from __future__ import annotations

import tomllib
from pathlib import Path

CHAINS = Path(__file__).resolve().parents[2] / "docs" / "parity" / "chains.toml"


def chains(path: Path = CHAINS) -> dict:
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8"))["chain"])


def conform(rows: list[dict], scenarios, *, surfaces: set[str] | None) -> list[dict]:
    fails = []
    status = {(r["scenario"], r["step"]): r["status"] for r in rows if r["kind"] == "step"}
    views: dict = {}
    for r in rows:
        if r["kind"] == "view":
            views.setdefault((r["scenario"], r["step"], r["surface"]), set()).update(r["rows"])
    for s in scenarios:
        for st in s.steps:
            for surface, ids in st.expect.items():
                if surfaces and surface not in surfaces:
                    continue
                if status.get((s.id, st.id)) != "ok":
                    fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                               "why": "step-not-ok"} for rid in ids]
                    continue
                got = views.get((s.id, st.id, surface))
                if got is None:
                    fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                               "why": "no-view"} for rid in ids]
                    continue
                fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                           "why": "not-reached"} for rid in ids if rid not in got]
    return fails


def chain_scenarios(spec: dict, all_scenarios) -> list:
    sel = spec["scenarios"]
    if isinstance(sel, str):
        return [s for s in all_scenarios if s.domain == sel]
    return [s for s in all_scenarios if s.id in sel]


def accept(chain: str, out: Path, original: Path | None, plugin: str | None) -> int:
    from tools.parity import diff, matrix, plugins, report, runner, scenario
    spec = chains()[chain]
    scens = chain_scenarios(spec, scenario.load_all())
    cls, why = plugins.resolve(spec["target"], plugin)
    if cls is None or cls().available():
        print(f"accept {chain}: target unavailable ({why or cls().available()})")
        return 2
    runner.prepare_out(out)
    doc = matrix.load()
    runner.run(cls(), scens, doc, out)
    port_dir = Path(out) / spec["target"]
    rows = diff.read_snapshot(port_dir / "snapshot.jsonl")
    fails = conform(rows, scens, surfaces=set(spec["surfaces"]))
    for f in fails:
        print(f"CONFORM {f['scenario']}/{f['step']}/{f['surface']} {f['row']} {f['why']}")
    line = f"accept {chain}: " + ("conform ok" if not fails else f"conform {len(fails)} failures")
    rc = 1 if fails else 0
    if original is not None:
        d = diff.diff(diff.read_snapshot(Path(original) / "snapshot.jsonl"), rows, doc,
                      surfaces=set(spec["surfaces"]), base_dirs=(Path(original), port_dir))
        d, failed = diff.apply_accepted(d, diff.load_accepted(), full=False)
        report.write(Path(out) / "report", d, failed, doc)
        unaccepted = [r for r in d if r["class"] not in diff.INFO and not r["accepted"]]
        line += f", diff {len(unaccepted)} unaccepted"
        rc = rc or (1 if unaccepted or failed else 0)
    print(line)
    return rc
```

```python
# tools/parity/__main__.py (added)
def _conform(argv: list[str]) -> int:
    from tools.parity import accept, diff, scenario
    ap = argparse.ArgumentParser(prog="tools.parity conform")
    ap.add_argument("snapshot", type=Path)
    ap.add_argument("--surfaces", default="")
    a = ap.parse_args(argv)
    rows = diff.read_snapshot(a.snapshot / "snapshot.jsonl")
    ran = {r["scenario"] for r in rows}
    scens = [s for s in scenario.load_all() if s.id in ran]
    fails = accept.conform(rows, scens, surfaces=set(filter(None, a.surfaces.split(","))) or None)
    for f in fails:
        print(f"CONFORM {f['scenario']}/{f['step']}/{f['surface']} {f['row']} {f['why']}")
    if not fails:
        print(f"conform ok: {sum(len(ids) for s in scens for st in s.steps for ids in st.expect.values())} expectations")
    return 1 if fails else 0


def _accept(argv: list[str]) -> int:
    from tools.parity import accept
    ap = argparse.ArgumentParser(prog="tools.parity accept")
    ap.add_argument("chain")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--original", type=Path)
    ap.add_argument("--plugin")
    a = ap.parse_args(argv)
    return accept.accept(a.chain, a.out, a.original, a.plugin)


SUBCOMMANDS["conform"] = _conform
SUBCOMMANDS["accept"] = _accept
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_accept.py`
Expected: `4 passed`

Run (with Chromium): `python3 -m tools.parity accept 383 --out /tmp/parity-383`
Expected: the last line starts with `accept 383: conform`. Exit 0 means the port already reaches every phone/desk/overview row. Exit 1 lists `CONFORM ...` lines, and these lines are #383's work list. Record the count in the PR body.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/accept.py docs/parity/chains.toml tools/parity/__main__.py tests/test_parity_accept.py
git commit -s -m "feat(parity): conform and per-chain acceptance command" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B17: Part B hygiene and PR

- [ ] **Step 1:** Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve' -- tools/parity docs/parity tests/test_parity_*.py`
Expected: no output.
- [ ] **Step 2:** Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0.
- [ ] **Step 3:** Run: `python3 -m pytest -q`
Expected: no failures. Browser tests skip only where Chromium is missing.
- [ ] **Step 4:** PR title `Parity runner, port target and behaviour diff (part of #384)`. Body: what each command does (the design §3 table), the `accept 383` conform count from B16, and this sentence: "The original target is a private plugin; without it, `run --target original` exits 2 with `plugin not found` and the public tests skip." End the body with `Part of #384.`

---

# Part C-public: recorded-run check and test-port list (this repository)

Start after Part B is merged: `git fetch origin` then `git switch -c 384-parity-test-port origin/main`.

### Task C1: generic recorded-run check with a closed tolerance list (D5)

**Files:**
- Create: `tools/parity/reproduce.py`
- Modify: `tools/parity/__main__.py` (subcommand `reproduce`)
- Test: `tests/test_parity_reproduce.py`

**Interfaces:**
- Produces: `TOLERANCES: dict[str, dict]` with exactly `T1`..`T5`. Each entry has `label` (`loopback-port`, `list-order`, `clock`, `phase_t0`, `device`), `rule`, `reason` and `measured` (the M §2.4 line it came from).
- Produces: `canon(value, tol: set[str])`, `load_normaliser(spec: str) -> Callable[[dict], dict]` (spec `DIR:module.function`), `compare(reference: list[dict], run: list[dict], normalise, tol: set[str]) -> Result`. `Result` is a frozen dataclass with fields `checkpoints_equal: int`, `checkpoints: int`, `rows_equal: int`, `rows: int`, `lines: list[str]`.
- CLI: `python3 -m tools.parity reproduce --reference FILE --run FILE --normaliser DIR:module.function --tolerances T1,T2,...`. It prints `reproduce: <ce>/<c> checkpoints, <re>/<r> rows equal`, then `tolerances: T1 loopback-port, ...`, and exits 0 iff every checkpoint is equal. On a mismatch it prints one line per surplus row first: `<checkpoint> <source> <kind> missing|extra keys=<k1,k2|no-partner|data>`, with key names only, never values.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_reproduce.py
"""D5: the recorded-run comparison and its closed tolerance list, on synthetic rows."""
import copy
import json

import pytest

from tools.parity import reproduce
from tools.parity.__main__ import main

ALL = {"T1", "T2", "T3", "T4", "T5"}


def row(cp="0", **data):
    return {"schema": "x/1", "checkpoint": cp, "cue": "0", "source": "s", "kind": "probe", "t_ms": 0, "data": data}


PAIRS = {
    "T1": (row(url="http://127.0.0.1:5001/x"), row(url="http://127.0.0.1:5002/x")),
    "T2": (row(items=[1, 2, 3]), row(items=[3, 1, 2])),
    "T3": (row(frames=[{"json": {"type": "hello", "clock": 1}}]), row(frames=[{"json": {"type": "hello", "clock": 9}}])),
    "T4": (row(frames=[{"json": {"phase_t0": 10}}]), row(frames=[{"json": {"phase_t0": 99}}])),
    "T5": (row(frames=[{"json": {"device": "a1"}}]), row(frames=[{"json": {"device": "b2"}}])),
}


def same(a, b, tol):
    return reproduce.compare([a], [b], lambda r: r, tol).rows_equal == 1


def test_the_tolerance_list_is_closed():
    assert set(reproduce.TOLERANCES) == ALL
    assert [reproduce.TOLERANCES[t]["label"] for t in sorted(ALL)] == [
        "loopback-port", "list-order", "clock", "phase_t0", "device"]
    assert all(reproduce.TOLERANCES[t]["reason"] and reproduce.TOLERANCES[t]["measured"] for t in ALL)


@pytest.mark.parametrize("tol", sorted(PAIRS))
def test_each_tolerance_is_needed_and_enough(tol):
    a, b = PAIRS[tol]
    assert same(a, b, ALL)
    assert not same(a, b, ALL - {tol})


def test_real_differences_stay_differences():
    assert not same(row(groups=2), row(groups=3), ALL)


def test_mismatch_lines_name_keys_never_values():
    r = reproduce.compare([row(groups=2, hint="secret words")], [row(groups=3, hint="secret words")], lambda r: r, ALL)
    assert r.checkpoints_equal == 0
    assert r.lines == ["0 s probe missing keys=groups", "0 s probe extra keys=groups"]
    assert "secret" not in "".join(r.lines)


def test_rows_count_per_checkpoint_max_side():
    ref = [row("0", a=1), row("0", a=2), row("1", a=1)]
    run = [row("0", a=1), row("1", a=1)]
    r = reproduce.compare(ref, run, lambda r: r, ALL)
    assert (r.checkpoints_equal, r.checkpoints, r.rows_equal, r.rows) == (1, 2, 2, 3)


def test_normaliser_is_loaded_from_an_explicit_dir(tmp_path):
    (tmp_path / "norm_mod.py").write_text("def strip(r):\n    return {k: v for k, v in r.items() if k != 't_ms'}\n")
    fn = reproduce.load_normaliser(f"{tmp_path}:norm_mod.strip")
    assert fn({"t_ms": 1, "a": 2}) == {"a": 2}


def test_cli_output(tmp_path, capsys):
    ref, run = tmp_path / "ref.jsonl", tmp_path / "run.jsonl"
    rows_a = [PAIRS[t][0] for t in sorted(PAIRS)]
    rows_b = [PAIRS[t][1] for t in sorted(PAIRS)]
    ref.write_text("\n".join(json.dumps(r) for r in rows_a) + "\n")
    run.write_text("\n".join(json.dumps(r) for r in rows_b) + "\n")
    (tmp_path / "ident.py").write_text("def same(r):\n    return r\n")
    rc = main(["reproduce", "--reference", str(ref), "--run", str(run),
               "--normaliser", f"{tmp_path}:ident.same", "--tolerances", "T1,T2,T3,T4,T5"])
    assert rc == 0
    assert capsys.readouterr().out.splitlines() == [
        "reproduce: 1/1 checkpoints, 5/5 rows equal",
        "tolerances: T1 loopback-port, T2 list-order, T3 clock, T4 phase_t0, T5 device"]


def test_unknown_tolerance_is_refused(tmp_path, capsys):
    f = tmp_path / "x.jsonl"
    f.write_text(json.dumps(row()) + "\n")
    (tmp_path / "ident.py").write_text("def same(r):\n    return r\n")
    assert main(["reproduce", "--reference", str(f), "--run", str(f), "--normaliser",
                 f"{tmp_path}:ident.same", "--tolerances", "T1,T9"]) == 2
    assert "unknown tolerance: T9" in capsys.readouterr().out
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_reproduce.py`
Expected: collection error (`cannot import name 'reproduce'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/reproduce.py
"""Recorded-run check (design section 10): a raw behaviour log of the original target against a
recorded run, per checkpoint, as multisets of normalised rows. The normaliser comes from the
private rig by explicit path; the tolerance list is closed and every entry carries its
measurement."""
from __future__ import annotations

import collections
import importlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

TOLERANCES = {
    "T1": {"label": "loopback-port", "rule": "127.0.0.1:<n> -> 127.0.0.1:PORT in strings",
           "reason": "every run picks free ports", "measured": "floor probe seatQrUrl, 4 rows (M section 2.4)"},
    "T2": {"label": "list-order", "rule": "list items sorted by canonical JSON",
           "reason": "iteration and network interleaving",
           "measured": "wall probe persons/rendered, ws frame lists (M section 2.4)"},
    "T3": {"label": "clock", "rule": "drop key clock at any depth", "reason": "wall clock",
           "measured": "ws hello frames (M section 2.4)"},
    "T4": {"label": "phase_t0", "rule": "drop key phase_t0 at any depth", "reason": "wall clock",
           "measured": "ws desk_state frames (M section 2.4)"},
    "T5": {"label": "device", "rule": "drop key device at any depth",
           "reason": "a fresh browser context gets a fresh device id", "measured": "phone hello frames (M section 2.4)"},
}
_PORT = re.compile(r"127\.0\.0\.1:\d+")
_DROP = {"T3": "clock", "T4": "phase_t0", "T5": "device"}


def _key(v) -> str:
    return json.dumps(v, sort_keys=True)


def canon(value, tol: set[str]):
    drop = {_DROP[t] for t in tol if t in _DROP}

    def walk(v):
        if isinstance(v, dict):
            return {k: walk(w) for k, w in v.items() if k not in drop}
        if isinstance(v, list):
            items = [walk(w) for w in v]
            return sorted(items, key=_key) if "T2" in tol else items
        if isinstance(v, str) and "T1" in tol:
            return _PORT.sub("127.0.0.1:PORT", v)
        return v
    return walk(value)


def load_normaliser(spec: str):
    directory, _, target = spec.rpartition(":")
    module, _, attr = target.rpartition(".")
    sys.path.insert(0, directory)
    try:
        return getattr(importlib.import_module(module), attr)
    finally:
        sys.path.remove(directory)


@dataclass(frozen=True)
class Result:
    checkpoints_equal: int
    checkpoints: int
    rows_equal: int
    rows: int
    lines: list


def _diff_keys(a: dict, partner: dict | None) -> str:
    if partner is None:
        return "no-partner"
    da, db = a.get("data"), partner.get("data")
    if isinstance(da, dict) and isinstance(db, dict):
        return ",".join(sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))) or "-"
    return "data"


def compare(reference: list, run: list, normalise, tol: set[str]) -> Result:
    order: list[str] = []
    for r in list(reference) + list(run):
        if r["checkpoint"] not in order:
            order.append(r["checkpoint"])
    ce = rows_equal = total = 0
    lines: list[str] = []
    for cp in order:
        a = collections.Counter(_key(canon(normalise(r), tol)) for r in reference if r["checkpoint"] == cp)
        b = collections.Counter(_key(canon(normalise(r), tol)) for r in run if r["checkpoint"] == cp)
        eq = sum((a & b).values())
        rows_equal += eq
        total += max(sum(a.values()), sum(b.values()))
        if a == b:
            ce += 1
            continue
        missing, extra = [json.loads(s) for s in (a - b).elements()], [json.loads(s) for s in (b - a).elements()]
        for mine, other, word in ((missing, extra, "missing"), (extra, missing, "extra")):
            for r in mine:
                partner = next((o for o in other if o["source"] == r["source"] and o["kind"] == r["kind"]), None)
                lines.append(f"{cp} {r['source']} {r['kind']} {word} keys={_diff_keys(r, partner)}")
    return Result(ce, len(order), rows_equal, total, lines)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
```

```python
# tools/parity/__main__.py (added)
def _reproduce(argv: list[str]) -> int:
    from tools.parity import reproduce
    ap = argparse.ArgumentParser(prog="tools.parity reproduce")
    ap.add_argument("--reference", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--normaliser", required=True)
    ap.add_argument("--tolerances", default="")
    a = ap.parse_args(argv)
    tol = set(filter(None, a.tolerances.split(",")))
    unknown = sorted(tol - set(reproduce.TOLERANCES))
    if unknown:
        print(f"unknown tolerance: {', '.join(unknown)}")
        return 2
    r = reproduce.compare(reproduce.read_jsonl(a.reference), reproduce.read_jsonl(a.run),
                          reproduce.load_normaliser(a.normaliser), tol)
    for line in r.lines:
        print(line)
    print(f"reproduce: {r.checkpoints_equal}/{r.checkpoints} checkpoints, {r.rows_equal}/{r.rows} rows equal")
    print("tolerances: " + ", ".join(f"{t} {reproduce.TOLERANCES[t]['label']}" for t in sorted(tol)))
    return 0 if r.checkpoints_equal == r.checkpoints else 1


SUBCOMMANDS["reproduce"] = _reproduce
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q tests/test_parity_reproduce.py`
Expected: `12 passed`

Mutants (by hand, revert each): turn a tolerance off inside `canon`, for example by deleting `"T4": "phase_t0"` from `_DROP`. Then only `test_each_tolerance_is_needed_and_enough[T4]` fails, and the same holds for each of T1..T5. Add a sixth entry to `TOLERANCES` and only `test_the_tolerance_list_is_closed` fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/reproduce.py tools/parity/__main__.py tests/test_parity_reproduce.py
git commit -s -m "feat(parity): recorded-run check with a closed tolerance list" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task C2: test-port list format, rules and generated twin (D8)

**Files:**
- Create: `tools/parity/test_port.py`
- Modify: `tools/parity/__main__.py` (subcommands `test-port-check`, `test-port-draft`, `test-port-md`)
- Test: `tests/test_parity_test_port.py`

**Interfaces:**
- Consumes: `matrix.read_modules()` (workshop names bare, interview names prefixed `interview:`), `matrix.load()` (rows with `pinned_by`), `scenario.load_all()`.
- Produces: `SCHEMA = "cothinker-parity-test-port/1"`, `VERDICTS = ("ported", "covered", "not-applicable")`, `TEST_PORT = docs/parity/test-port.toml`. `load(path=TEST_PORT) -> dict[str, dict]` flattens the file to `{"<name>" or "interview:<name>": entry}`. Also `check(entries, *, modules: set[str], scenarios: set[str], rows: set[str], repo: Path) -> set[str]` with rule ids `T-complete`, `T-one-verdict`, `T-target-exists`, `T-rows-exist`, `T-reason`, plus `draft(doc, modules) -> str` (TOML text) and `render_md(entries) -> str`.
- A `ported` target is `scenario:<id>` or a test node id `tests/<path>.py::<name>`. The node exists when the file exists and contains `def <name>(`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_test_port.py
"""D8: every original test module has exactly one verdict."""
import copy

import pytest

from tools.parity import matrix, scenario, test_port

MODULES = {"hub_pass_turn", "hub_config", "wall_hint_timer", "interview:web_ticker"}
SCEN = {"pass-turn", "production-interview"}
ROWS = {"M-wall-hint-interview", "M-wall-hint-prologue"}
GOOD = {
    "hub_pass_turn": {"verdict": "ported", "to": ["scenario:pass-turn"]},
    "hub_config": {"verdict": "not-applicable", "reason": "module absent at the original commit"},
    "wall_hint_timer": {"verdict": "covered", "rows": ["M-wall-hint-interview", "M-wall-hint-prologue"]},
    "interview:web_ticker": {"verdict": "ported", "to": ["tests/test_parity_test_port.py::test_good_list"]},
}


def check(entries):
    from pathlib import Path
    return test_port.check(entries, modules=MODULES, scenarios=SCEN, rows=ROWS,
                           repo=Path(__file__).resolve().parents[1])


def test_good_list():
    assert check(GOOD) == set()


def broken(fn):
    def make():
        e = copy.deepcopy(GOOD)
        fn(e)
        return e
    return make


CASES = [
    ("T-complete", broken(lambda e: e.pop("hub_config"))),
    ("T-one-verdict", broken(lambda e: e["hub_pass_turn"].update(verdict="maybe"))),
    ("T-target-exists", broken(lambda e: e["hub_pass_turn"].update(to=["scenario:nope"]))),
    ("T-rows-exist", broken(lambda e: e["wall_hint_timer"].update(rows=["M-wall-nope"]))),
    ("T-reason", broken(lambda e: e["hub_config"].update(reason=" "))),
]


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert check(make()) == {rule}


def test_unknown_module_is_not_complete():
    e = dict(GOOD, not_in_list={"verdict": "not-applicable", "reason": "x"})
    assert check(e) == {"T-complete"}


def test_missing_node_id_is_reported():
    e = copy.deepcopy(GOOD)
    e["interview:web_ticker"]["to"] = ["tests/test_parity_test_port.py::no_such_test"]
    assert check(e) == {"T-target-exists"}


def test_draft_marks_pinned_modules_covered_and_the_rest_unclassified():
    doc = {"rows": [{"id": "M-wall-hint-interview", "pinned_by": ["wall_hint_timer"]}]}
    text = test_port.draft(doc, {"wall_hint_timer", "hub_config", "interview:web_ticker"})
    entries = test_port.parse(text)
    assert entries["wall_hint_timer"] == {"verdict": "covered", "rows": ["M-wall-hint-interview"]}
    assert entries["hub_config"]["verdict"] == "unclassified"
    assert entries["interview:web_ticker"]["verdict"] == "unclassified"


def test_the_committed_list_is_complete_and_valid():
    from pathlib import Path
    doc = matrix.load()
    rows = {r["id"] for r in doc["rows"] if not r.get("retired")}
    got = test_port.check(test_port.load(), modules=matrix.read_modules(),
                          scenarios={s.id for s in scenario.load_all()}, rows=rows,
                          repo=Path(__file__).resolve().parents[1])
    assert got == set()


def test_the_seven_absent_modules_are_not_applicable():
    e = test_port.load()
    absent = {"hub_config", "hub_feedback_keywords_reset", "wall_q8_cross_table_merge", "wall_q8_open_page_sync",
              "wall_term_growth_367", "workshop_hub_echo_pairs", "workshop_login_line_gate_browser"}
    assert {n for n in absent if e[n] == {"verdict": "not-applicable",
                                          "reason": "module absent at the original commit"}} == absent
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_test_port.py`
Expected: collection error (`cannot import name 'test_port'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/test_port.py
"""The test-port list (design section 11): one verdict per original test module."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SCHEMA = "cothinker-parity-test-port/1"
VERDICTS = ("ported", "covered", "not-applicable")
TEST_PORT = Path(__file__).resolve().parents[2] / "docs" / "parity" / "test-port.toml"
_NODE = re.compile(r"^(tests/[A-Za-z0-9_/]+\.py)::([A-Za-z_][A-Za-z0-9_]*)$")


def parse(text: str) -> dict[str, dict]:
    doc = tomllib.loads(text)
    out = {name: dict(e) for name, e in doc.get("workshop", {}).items()}
    out.update({f"interview:{name}": dict(e) for name, e in doc.get("interview", {}).items()})
    return out


def load(path: Path = TEST_PORT) -> dict[str, dict]:
    return parse(Path(path).read_text(encoding="utf-8"))


def _target_ok(t: str, scenarios: set[str], repo: Path) -> bool:
    if t.startswith("scenario:"):
        return t.split(":", 1)[1] in scenarios
    m = _NODE.match(t)
    if not m or not (repo / m.group(1)).is_file():
        return False
    return f"def {m.group(2)}(" in (repo / m.group(1)).read_text(encoding="utf-8")


def check(entries: dict, *, modules: set[str], scenarios: set[str], rows: set[str], repo: Path) -> set[str]:
    failed: set[str] = set()
    if set(entries) != set(modules):
        failed.add("T-complete")
    for e in entries.values():
        v = e.get("verdict")
        if v not in VERDICTS:
            failed.add("T-one-verdict")
            continue
        others = {"ported": ("rows", "reason"), "covered": ("to", "reason"), "not-applicable": ("to", "rows")}[v]
        if any(k in e for k in others):
            failed.add("T-one-verdict")
        if v == "ported" and (not e.get("to") or not all(_target_ok(t, scenarios, repo) for t in e["to"])):
            failed.add("T-target-exists")
        if v == "covered" and (not e.get("rows") or any(r not in rows for r in e["rows"])):
            failed.add("T-rows-exist")
        if v == "not-applicable" and not str(e.get("reason", "")).strip():
            failed.add("T-reason")
    return failed


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def draft(doc: dict, modules: set[str]) -> str:
    pins: dict[str, list[str]] = {}
    for r in doc["rows"]:
        for m in r.get("pinned_by", []):
            pins.setdefault(m, []).append(r["id"])
    lines = [f'schema = "{SCHEMA}"', ""]
    for name in sorted(modules, key=lambda n: (n.startswith("interview:"), n)):
        section, _, bare = name.rpartition(":")
        lines.append(f"[{section or 'workshop'}.{bare}]")
        if name in pins:
            lines += ['verdict = "covered"', "rows = [" + ", ".join(_q(r) for r in pins[name]) + "]"]
        else:
            lines.append('verdict = "unclassified"')
        lines.append("")
    return "\n".join(lines)


def render_md(entries: dict) -> str:
    out = ["# Test-port list", "", "Generated from `docs/parity/test-port.toml`; do not edit by hand.", "",
           "| module | verdict | where |", "|---|---|---|"]
    for name in sorted(entries, key=lambda n: (n.startswith("interview:"), n)):
        e = entries[name]
        where = ", ".join(e.get("to", []) or e.get("rows", [])) or e.get("reason", "")
        out.append(f"| `{name}` | {e['verdict']} | {where} |")
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in VERDICTS}
    out += ["", "Totals: " + ", ".join(f"{v} {n}" for v, n in counts.items()), ""]
    return "\n".join(out)
```

`schema` is a top-level key and not a section, so `parse` ignores it. `check` is called with `modules=matrix.read_modules()`, and that set has exactly the flattened names.

```python
# tools/parity/__main__.py (added)
def _test_port_check(argv: list[str]) -> int:
    from tools.parity import scenario, test_port
    doc = matrix.load()
    rows = {r["id"] for r in doc["rows"] if not r.get("retired")}
    entries = test_port.load()
    failed = test_port.check(entries, modules=matrix.read_modules(), scenarios={s.id for s in scenario.load_all()},
                             rows=rows, repo=Path(__file__).resolve().parents[2])
    for rule in sorted(failed):
        print(f"FAIL {rule}")
    if failed:
        return 1
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in test_port.VERDICTS}
    print(f"test-port ok: {len(entries)} modules, " + ", ".join(f"{v} {n}" for v, n in counts.items()))
    return 0


def _test_port_draft(argv: list[str]) -> int:
    from tools.parity import test_port
    print(test_port.draft(matrix.load(), matrix.read_modules()))
    return 0


def _test_port_md(argv: list[str]) -> int:
    from tools.parity import test_port
    target = test_port.TEST_PORT.with_suffix(".md")
    target.write_text(test_port.render_md(test_port.load()), encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS["test-port-check"] = _test_port_check
SUBCOMMANDS["test-port-draft"] = _test_port_draft
SUBCOMMANDS["test-port-md"] = _test_port_md
```

- [ ] **Step 4: Run the unit tests (the two tests on the committed list still fail)**

Run: `python3 -m pytest -q tests/test_parity_test_port.py -k "not committed and not seven"`
Expected: `9 passed, 2 deselected`

Mutants (by hand, revert each): drop one rule's `failed.add(...)` line and only that rule's `test_each_rule_fails_alone[...]` case fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/test_port.py tools/parity/__main__.py tests/test_parity_test_port.py
git commit -s -m "feat(parity): test-port list format and rules" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task C3: one verdict for each of the 306 modules

**Files:**
- Create: `docs/parity/test-port.toml`, `docs/parity/test-port.md` (generated)

This task needs read access to a checkout of the original at `2da3bf02` and, for the interview modules, of the interview-theater build at `a4485ce7`. It reads test files only and never runs them. Only names, verdicts, scenario ids, row ids and the fixed reasons below reach the committed file.

- [ ] **Step 1: Draft the list**

Run: `python3 -m tools.parity test-port-draft`
Expected: TOML on stdout that starts with `schema = "cothinker-parity-test-port/1"` and has 306 sections. Modules pinned by a matrix row come out `covered`; every other module comes out `unclassified`. Copy the output into `docs/parity/test-port.toml` with the Write tool.

- [ ] **Step 2: Classify every `unclassified` entry**

For each one, open `<original>/tests/test_<name>.py`, or for interview modules the interview build's file. Apply the first row of this table that matches:

| the module ... | verdict | fields |
|---|---|---|
| is one of the 7 absent at `2da3bf02` (M §4) | `not-applicable` | `reason = "module absent at the original commit"` |
| drives the meeting consumer, not a workshop or production surface | `not-applicable` | `reason = "tests the meeting consumer, not a workshop surface"` |
| checks a deploy script, systemd unit, nginx or install step | `not-applicable` | `reason = "tests a deployment script / systemd unit"` |
| checks a model prompt or model output text | `not-applicable` | `reason = "tests a paid model prompt, not visible behaviour"` |
| checks the original content (wording, story, a named instance) | `not-applicable` | `reason = "tests original-only content"` |
| checks a visible state a matrix row describes (fact value or `trigger`) | `covered` | `rows = [...]` |
| checks a behaviour across steps (an order of events, a timeout, a reconnect) that a public scenario performs | `ported` | `to = ["scenario:<id>"]` |
| checks a pure function that this repository already tests | `ported` | `to = ["tests/<file>.py::<test>"]`, found with `git grep -n "def test_" tests surfaces` |

If none of these rows matches, the module checks behaviour that is missing from the matrix. Add a row to the surface's matrix file under the Part A rules (evidence, trigger, `pinned_by` = this module). Re-run `python3 -m tools.parity matrix-check` and `python3 -m tools.parity coverage`. If coverage now reports `UNCOVERED`, add that row to the `expect` of the scenario step that reaches it. Then mark the module `covered`.

- [ ] **Step 3: Validate and generate the twin**

Run: `python3 -m tools.parity test-port-check`
Expected: `test-port ok: 306 modules, ported <p>, covered <c>, not-applicable <n>` with p + c + n = 306 and n ≥ 7.

Run: `python3 -m tools.parity test-port-md`
Expected: `wrote test-port.md`

Run: `python3 -m pytest -q tests/test_parity_test_port.py`
Expected: `11 passed`

- [ ] **Step 4: Commit**

```bash
git add docs/parity/test-port.toml docs/parity/test-port.md
git commit -s -m "docs(parity): one verdict for every original test module" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

If Step 2 added matrix rows, also add `docs/parity/matrix/<surface>.toml`, `docs/parity/state-matrix.md` (regenerate it with `python3 -m tools.parity matrix-md`) and the touched scenario files to this commit.

### Task C4: Part C-public hygiene and PR

- [ ] **Step 1:** Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve' -- tools/parity docs/parity tests/test_parity_*.py`
Expected: no output.
- [ ] **Step 2:** Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0.
- [ ] **Step 3:** Run: `python3 -m pytest -q`
Expected: no failures.
- [ ] **Step 4:** PR title `Parity test-port list and recorded-run check (part of #384)`. The body gives the `test-port-check` totals line and the tolerance table T1..T5, and says the recorded-run comparison itself runs in the private instance repository (Part C-private). It ends with `Part of #384.` The issue closes when the maintainer has the C-private report (Task P5).

---

# Part C-private: the original targets (the private instance repository)

**Every task in this part is done in the private instance repository, never in this one.** Start there with `git switch -c parity-original-target` from the head of its rig v2 branch. Nothing from this part is committed publicly; nothing in it is pushed or opened as a PR by an agent.

Environment for every command in this part:
- The rig's two environment variables (named in the rig's `show_bootstrap.py`) point at a checkout of the original at `2da3bf02`.
- `PARITY_PUBLIC_REPO` points at a checkout of the public repository with Part B merged. The private tests skip with `PARITY_PUBLIC_REPO unset` when it is missing.
- Test command: `python3.11 -m pytest -q reference-rig/tests`. Before this part: `109 passed` (M §2.3).

### Task P1: rig access and the normaliser wrapper

**Files (private instance repository):**
- Create: `reference-rig/parity/__init__.py`, `reference-rig/parity/rig.py`, `reference-rig/parity/rig_normalise.py`
- Test: `reference-rig/tests/test_parity_original.py`

**Interfaces:**
- Produces: `rig.RIG_DIR`, `rig.package()`. `package()` returns the rig's Python package after `show_bootstrap.install()`. The package is found as the one directory under `RIG_DIR` that holds both `common.py` and `stack.py`, so no committed file has to spell its name. `rig.module(name)` returns one rig submodule.
- Produces: `rig_normalise.normalise(row) -> dict`, which delegates to the rig's `common.normalise` (M §2.1). This is the `--normaliser reference-rig/parity:rig_normalise.normalise` that C1 loads.

- [ ] **Step 1: Write the failing test**

```python
# reference-rig/tests/test_parity_original.py
"""Parity plugin of the private instance repository (public issue #384, Part C-private)."""
import json
import os
import sys
from pathlib import Path

import pytest

PARITY_DIR = Path(__file__).resolve().parents[1] / "parity"
PUBLIC = os.environ.get("PARITY_PUBLIC_REPO", "")
pytestmark = pytest.mark.skipif(not PUBLIC, reason="PARITY_PUBLIC_REPO unset")
if PUBLIC:
    sys.path[:0] = [PUBLIC, str(PARITY_DIR.parent)]


def test_rig_package_is_found_without_its_name():
    from parity import rig
    pkg = rig.package()
    assert (Path(pkg.__file__).parent / "common.py").exists()


def test_normaliser_matches_the_rig():
    from parity import rig, rig_normalise
    common = rig.module("common")
    row = {"schema": "x", "checkpoint": "0", "cue": "0", "source": "s", "kind": "probe", "t_ms": 5,
           "data": {"clock": 1, "a": 2}}
    assert rig_normalise.normalise(row) == common.normalise(row)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py`
Expected: `ModuleNotFoundError: No module named 'parity'` (2 errors), or `2 skipped` when `PARITY_PUBLIC_REPO` is unset.

- [ ] **Step 3: Write the implementation**

```python
# reference-rig/parity/__init__.py
"""Parity harness plugin: the original build as parity targets (public issue #384)."""
```

```python
# reference-rig/parity/rig.py
"""Access to rig v2 from the parity plugin, without spelling the rig package's name."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

RIG_DIR = Path(__file__).resolve().parents[1]
_pkg = None


def _package_dir() -> Path:
    hits = sorted(p.parent for p in RIG_DIR.glob("*/common.py") if (p.parent / "stack.py").exists())
    if len(hits) != 1:
        raise RuntimeError(f"expected one rig package under {RIG_DIR}, found {len(hits)}")
    return hits[0]


def package():
    global _pkg
    if _pkg is None:
        pkg_dir = _package_dir()
        for p in (str(RIG_DIR), str(pkg_dir.parent)):
            if p not in sys.path:
                sys.path.insert(0, p)
        importlib.import_module("show_bootstrap").install()
        _pkg = importlib.import_module(pkg_dir.name)
    return _pkg


def module(name: str):
    return importlib.import_module(f"{package().__name__}.{name}")
```

```python
# reference-rig/parity/rig_normalise.py
"""`--normaliser reference-rig/parity:rig_normalise.normalise` for `tools.parity reproduce`."""
from parity import rig


def normalise(row: dict) -> dict:
    return rig.module("common").normalise(row)
```

`show_bootstrap` must be importable as a top-level module, just as `reference-rig/tests/conftest.py` imports it. If the conftest imports it from elsewhere, copy its import line into `package()`. In that case the test above is what proves the change.

`rig_normalise` imports `parity.rig`, so the reproduce command runs with `PYTHONPATH=reference-rig`. C1's `load_normaliser` only puts `reference-rig/parity` on the path. Task P3's command sets both.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py`
Expected: `2 passed`

- [ ] **Step 5: Commit** (private repository, same identity and trailer rules as the public part)

```bash
git add reference-rig/parity reference-rig/tests/test_parity_original.py
git commit -s -m "feat(parity): rig access and normaliser for the parity plugin" -m "Reason: public issue #384 (parity harness)"
```

### Task P2: the original workshop target and its extractor

**Files (private instance repository):**
- Create: `reference-rig/parity/original_target.py`, `reference-rig/parity/extract_original.py`, `reference-rig/parity/parity_plugin.py`
- Modify: `reference-rig/tests/test_parity_original.py`

**Interfaces:**
- Consumes (public): `tools.parity.target` (`RawCapture`, `SurfaceView`, `UnsupportedAction`, `StepFailed`), `tools.parity.probes.PHONE_JS`, `tools.parity.extract_common`, `tools.parity.extract.blank`, `tools.parity.vocab`, `tools.parity.scenario.speech_lines`, `tools.parity.fakes/mic_shim.js`.
- Consumes (rig, M §2.1): `stack.start_stack(run, out)`, `Stack.stop()`, `drive.go_to(room, cue_ids, target)`, `drive.Capturer(room, stack, out, behaviour)` with `checkpoint(...)`, `conductor.Conductor(cap, room, stack, behaviour, tables, seat_phones)`, `seat_phone.SeatPhones(hub_port, tokens)`, `fake_stt.ReactiveSttServers(tables)`, `common.BehaviourLog`, `probes.WALL_PROBE_JS`, `probes.FLOOR_PROBE_JS`, `netguard.NetGuard`.
- Produces: `parity_plugin.TARGETS = {"original": OriginalTarget, "original-interview": InterviewTarget}` (the interview target follows in P4; until then the key maps to a class whose `available()` returns `"not built yet"`). `OriginalTarget` implements the public `Target` protocol, with `scenario_dir = reference-rig/parity/scenarios` and `raw_log = <out>/raw/behaviour.jsonl`. `OriginalExtractor(resume_kinds)` and `original_resume_kinds(tree: Path) -> dict[str, str]`.

Step-to-rig mapping. The rig drives table 01 only (M §2.2). A scenario step for another table is `UnsupportedAction("rig_table_01_only")`.

| scenario step | rig call |
|---|---|
| `cue` | `drive.go_to(room, [cue], target)`, the Go-button path |
| `join` (browser seat) | the rig's phone page for that seat (the same browser context set-up `render_all.py` uses), plus `page.add_init_script(path=mic_shim.js)` and `__parityMic(mic)` before the login tap |
| `join` (wire seat) | `SeatPhones.connect(seat)`, then `allow_mic(seat)` if `mic == "allowed"` |
| `mic` | browser: `__parityMic(state)`. Wire: `set_mic(seat, allowed)` |
| `say` | `Conductor.say(seat, text)`, where the text comes from the public `speech.toml` key, or `label="unknown"` for `speaker = "unknown"` |
| `tap` | `pick` -> `tap_pick`, `enroll` -> `tap_enroll`, `queue` -> `tap_speak_queue`, `start`/`done`/`speak` -> `Conductor.send` with the same message the port target sends |
| `desk` | `Conductor.send` with the desk's own control message (`gp-desk.js:2301-2315`) |
| `stt` | `ReactiveSttServers` drop/restore of table 01's server |
| `wait` | `time.sleep` with the public `WAIT_S` values |
| `macro` | `q3-round` -> `q3_round`, `q5-discussion` -> `q5_discussion`, `q8-feedback` -> `q8_feedback`, `prologue-release` and `poster` -> the matching rig helper in `drive.run_sequence`; anything else is `UnsupportedAction` |
| `checkpoint` | `Capturer.checkpoint(name)`, which writes the rig's own behaviour rows to `raw_log` |

Capture uses the public `probes.PHONE_JS` for phone pages, the same probe the port runs, plus the rig's `WALL_PROBE_JS` and `FLOOR_PROBE_JS` for wall and floor (they read the original's `wallDebug`/`floorDebug` hooks). Frames are the ws frames the rig records since the last capture.

- [ ] **Step 1: Write the failing tests** (append to `reference-rig/tests/test_parity_original.py`)

```python
# reference-rig/tests/test_parity_original.py (appended)
def _recorded_rows(kind, source_prefix):
    path = os.environ.get("PARITY_RECORDED_RUN", "")
    if not path:
        pytest.skip("PARITY_RECORDED_RUN unset")
    rows = [json.loads(l) for l in Path(path, "behaviour.jsonl").read_text().splitlines() if l.strip()]
    return [r for r in rows if r["kind"] == kind and r["source"].startswith(source_prefix)]


def test_plugin_exposes_both_targets():
    from parity import parity_plugin
    assert set(parity_plugin.TARGETS) == {"original", "original-interview"}


def test_resume_kinds_cover_three_texts():
    from parity.extract_original import original_resume_kinds
    tree = Path(os.environ["PARITY_ORIGINAL_WORKSHOP_TREE"])
    assert sorted(original_resume_kinds(tree).values()) == ["blocked", "busy", "tap"]


@pytest.mark.parametrize("surface, prefix", [("wall", "wall"), ("floor", "floor")])
def test_recorded_probes_pass_the_extractor_contract(surface, prefix):
    from tools.parity import extract, matrix
    from tools.parity.target import RawCapture, SurfaceView
    from parity.extract_original import OriginalExtractor
    doc = matrix.load()
    ex = OriginalExtractor({})
    rows = _recorded_rows("probe", prefix)
    assert rows
    for r in rows:
        cap = RawCapture(SurfaceView(surface, "full", "dom"), r["data"], (), None, True)
        assert extract.check_extracted(surface, ex.facts(cap, doc), [], doc) == set(), r["checkpoint"]


def test_recorded_frames_map_to_declared_events():
    from tools.parity import extract, matrix
    from tools.parity.target import RawCapture, SurfaceView
    from parity.extract_original import OriginalExtractor
    doc = matrix.load()
    for r in _recorded_rows("ws", "phone-01-"):
        frames = OriginalExtractor.frames_from_rig(r["data"])
        cap = RawCapture(SurfaceView("phone", "seat1", "wire"), None, frames, None, True)
        events = OriginalExtractor({}).events(cap, doc)
        assert extract.check_extracted("phone", extract.blank(doc, "phone"), events, doc) == set()
        assert {e["dir"] for e in events} <= {"s2c", "c2s"}
```

`PARITY_RECORDED_RUN` names the recorded run's directory (M §1) and `PARITY_ORIGINAL_WORKSHOP_TREE` the original checkout (the variable the A8 evidence test already uses). These tests read recorded rows only; they never start the original.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py`
Expected: 4 new failures with `No module named 'parity.parity_plugin'` / `'parity.extract_original'`; the 2 P1 tests pass.

- [ ] **Step 3: Write the implementation**

```python
# reference-rig/parity/extract_original.py
"""Original extractor: rig probe values and original ws frames -> the public matrix vocabulary."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from tools.parity import extract_common
from tools.parity.extract import blank
from tools.parity.vocab import UNEXPRESSIBLE, sha8

# original wire type -> public event name (same code lineage as the port's PORT_EVENTS)
ORIGINAL_EVENTS = {
    "hello": "ev.seat.hello", "seats": "ev.seat.assigned", "seat_taken": "ev.seat.refused",
    "seat_released": "ev.seat.released", "view": "ev.view.assign", "step": "ev.step.changed",
    "turn": "ev.turn.state", "picked": "ev.turn.picked", "speak_queue": "ev.speak.queue",
    "speak_request": "ev.speak.request", "speak_done": "ev.speak.done", "mic_permission": "ev.mic.permission",
    "mic_off": "ev.mic.off", "vorstellen": "ev.intro.state", "questions": "ev.questions",
    "release": "ev.release", "goodbye": "ev.goodbye", "room_mode": "ev.room.mode",
    "feedback_mode": "ev.feedback.mode", "final": "ev.speech.final", "desk_state": "ev.desk.state",
    "desk_control": "ev.desk.control", "desk_control_result": "ev.desk.result", "poster": "ev.poster.state",
}


def original_resume_kinds(tree: Path) -> dict[str, str]:
    static = Path(tree) / "workshop" / "static"
    text = "".join(p.read_text(encoding="utf-8") for p in sorted(static.glob("strings*.js")))
    out = {}
    for key, kind in (("micBusy", "busy"), ("micBlocked", "blocked"), ("micResumeTap", "tap")):
        m = re.search(key + r'\s*:\s*"([^"]*)"', text)
        if m:
            out[sha8(m.group(1))] = kind
    return out


def _n(v) -> int:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int):
        return v
    if isinstance(v, (list, dict)):
        return len(v)
    return 0


class OriginalExtractor:
    # the rig records frames as {dir, t_ms, raw, json} (M section 1); its dir words -> public dirs
    RIG_DIRS = {"s2c": "s2c", "c2s": "c2s", "in": "s2c", "out": "c2s", "recv": "s2c", "sent": "c2s"}

    def __init__(self, resume_kinds: Mapping[str, str]) -> None:
        self.resume_kinds = dict(resume_kinds)

    @classmethod
    def frames_from_rig(cls, data) -> tuple:
        """Unknown dir words raise KeyError, so a new rig spelling fails the test, not the diff."""
        return tuple({"dir": cls.RIG_DIRS[f["dir"]], "json": f.get("json")} for f in data)

    def facts(self, cap, doc: dict) -> dict:
        s, d = cap.view.surface, cap.dom or {}
        if s == "phone":
            return extract_common.phone_facts(d, doc, self.resume_kinds)
        f = blank(doc, s)
        if s == "wall" and d:
            f["wall.room_mode"] = "transition" if d.get("roomModeOn") else "work"
            hint = d.get("hint")
            f["wall.hint"] = hint if hint in doc["facts"]["wall.hint"]["values"] else (
                "none" if not hint else UNEXPRESSIBLE)
            f["wall.groups"] = _n(d.get("groups"))
            f["wall.posters"] = _n(d.get("posters"))
            f["wall.feedback"] = bool(d.get("feedback"))
            f["wall.goodbye"] = _n(d.get("goodbyeItems")) > 0
            f["wall.terms"] = _n(d.get("rendered")) if "rendered" in d else UNEXPRESSIBLE
        elif s == "floor" and d:
            modes = d.get("seatMode") if isinstance(d.get("seatMode"), list) else []
            f["floor.seat_qr"] = sum(1 for m in modes if m == "qr")
            f["floor.seat_marker"] = sum(1 for m in modes if m == "marker")
            f["floor.qr_gate"] = bool(d.get("seatQrGateOpen"))
            f["floor.feedback_circle"] = bool(d.get("feedbackCircleOn"))
        return f

    def events(self, cap, doc: dict) -> list:
        return extract_common.map_events(cap.frames, ORIGINAL_EVENTS, doc)
```

The wire type names in `ORIGINAL_EVENTS` come from the same lineage as the port. `test_recorded_frames_map_to_declared_events` passes even for an unknown type, because that type becomes `ev.unmapped`. To find mapping gaps, run `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py -k frames` with a temporary `print(events)`, then add every `ev.unmapped` raw type that names a declared event. A raw type with no declared event stays unmapped, and the diff shows it.

The wall probe values `hint` and `seatMode` are whatever the rig's probes return (M §1 lists the keys). If `test_recorded_probes_pass_the_extractor_contract` reports `E-typed` for one of them, print the recorded value once and fix the mapping. Never widen the matrix values to fit.

```python
# reference-rig/parity/original_target.py
"""The original workshop build as a parity target: rig v2 behind the public Target protocol."""
from __future__ import annotations

import os
import time
from pathlib import Path

from tools.parity import probes
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction

from parity import rig
from parity.extract_original import OriginalExtractor, original_resume_kinds

HERE = Path(__file__).resolve().parent
NN = "01"
WAIT_S = {"turn-timeout": 17.0, "dead-seat-skip": 17.0, "mic-amber": 22.0, "settle": 2.0}
MACROS = {"q3-round": "q3_round", "q5-discussion": "q5_discussion", "q8-feedback": "q8_feedback"}
TAPS = {"pick": "tap_pick", "enroll": "tap_enroll", "queue": "tap_speak_queue"}
SENDS = {"start": {"type": "speak_request"}, "done": {"type": "speak_done"}, "speak": {"type": "vorstellen_speak"}}


class OriginalTarget:
    name = "original"
    scenario_dir = HERE / "scenarios"

    def __init__(self) -> None:
        tree = os.environ.get("PARITY_ORIGINAL_WORKSHOP_TREE", "")
        self.extractor = OriginalExtractor(original_resume_kinds(Path(tree)) if tree else {})

    def available(self) -> str | None:
        try:
            rig.package()
        except Exception as exc:  # noqa: BLE001
            return f"rig unavailable: {type(exc).__name__}"
        return None

    def start(self, scen, out: Path) -> None:
        self.scen, self.lines = scen, speech_lines()
        common, stack, drive, conductor = (rig.module(m) for m in ("common", "stack", "drive", "conductor"))
        (out / "raw").mkdir(parents=True, exist_ok=True)
        self.raw_log = out / "raw" / "behaviour.jsonl"
        self.behaviour = common.BehaviourLog(self.raw_log)
        self.run, self.stack = self._boot(stack, out)
        self.cap = drive.Capturer(self.run.room, self.stack, out / "rig", self.behaviour)
        self.cond = conductor.Conductor(self.cap, self.run.room, self.stack, self.behaviour, [NN],
                                        self.stack.seat_phones)
        self.drive = drive

    def _boot(self, stack, out: Path):
        """Build the run object exactly as the rig's render_all.py does before start_stack,
        then start the stack; return (run, stack)."""
        render_all = rig.module("render_all")
        run = render_all.make_run(out / "rig")
        return run, stack.start_stack(run, out / "rig")

    def views(self):
        return [SurfaceView(s, v, "dom") for s, v in self.cap.views()]

    def act(self, step) -> None:
        a = step.args
        if "table" in a and str(a["table"]) != NN:
            raise UnsupportedAction("rig_table_01_only")
        if step.do == "cue":
            self.drive.go_to(self.run.room, [a["cue"]], a["cue"])
        elif step.do == "say":
            label = "unknown" if a.get("speaker") == "unknown" else None
            self.cond.say(int(a["seat"]), self.lines[a["line"]], label=label)
        elif step.do == "tap":
            if a["control"] in TAPS:
                getattr(self.cond, TAPS[a["control"]])(int(a["seat"]))
            else:
                self.cond.send(int(a["seat"]), SENDS[a["control"]])
        elif step.do == "macro":
            if a["name"] not in MACROS:
                raise UnsupportedAction("macro_" + a["name"])
            getattr(self.cond, MACROS[a["name"]])()
        elif step.do == "wait":
            time.sleep(float(a.get("seconds") or WAIT_S[a["until"]]))
        elif step.do == "checkpoint":
            self.cap.checkpoint(step.id)
        elif step.do in ("join", "leave", "reconnect", "mic", "desk", "stt"):
            getattr(self, "_" + step.do)(a)
        else:
            raise UnsupportedAction(step.do)

    def _join(self, a) -> None:
        seat = int(a["seat"])
        if seat in self.scen.browser_seats.get(NN, ()):
            page = self.cap.open_phone(seat, init_script=str(probes_shim()))
            page.evaluate("m => window.__parityMic(m)", a["mic"])
        else:
            self.stack.seat_phones.connect(seat)
            if a["mic"] == "allowed":
                self.stack.seat_phones.allow_mic(seat)

    def _leave(self, a) -> None:
        self.stack.seat_phones.close(int(a["seat"]))

    def _reconnect(self, a) -> None:
        seat = int(a["seat"])
        self.stack.seat_phones.close(seat)
        time.sleep(float(a.get("after_s", 1)))
        self.stack.seat_phones.connect(seat)

    def _mic(self, a) -> None:
        seat = int(a["seat"])
        page = self.cap.phone_page(seat)
        if page is not None:
            page.evaluate("m => window.__parityMic(m)", a["state"])
        else:
            self.stack.seat_phones.set_mic(seat, a["state"] in ("allowed", "resume"))

    def _desk(self, a) -> None:
        reply = self.cond.send(None, {"type": "desk_control", "action": a["action"]})
        if reply is None:
            raise StepFailed("desk_no_reply")

    def _stt(self, a) -> None:
        servers = self.stack.stt_servers
        servers.drop(NN) if a["event"] == "drop" else servers.restore(NN)

    def settle(self) -> bool:
        return bool(self.cap._settle())

    def capture(self, step_id: str, png_dir: Path):
        wall_js, floor_js = rig.module("probes").WALL_PROBE_JS, rig.module("probes").FLOOR_PROBE_JS
        js = {"phone": probes.PHONE_JS, "wall": wall_js, "floor": floor_js}
        caps = []
        png_dir.mkdir(parents=True, exist_ok=True)
        for (surface, variant), page in self.cap.pages().items():
            dom = None
            if surface in js:
                dom = page.evaluate(js[surface], self.cap.last_turn(variant)) if surface == "phone" \
                    else page.evaluate(js[surface])
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png), full_page=surface == "phone")
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), dom,
                                   self.extractor.frames_from_rig(self.cap.frames_since(variant)), png, True))
        return caps

    def stop(self) -> None:
        self.stack.stop()


def probes_shim() -> Path:
    import tools.parity.fakes as fakes
    return Path(fakes.__file__).resolve().parent / "mic_shim.js"
```

`OriginalTarget` assumes some small helpers on the rig's `Capturer` and `SeatPhones`: `views()`, `pages()`, `open_phone(seat, init_script)`, `phone_page(seat)`, `last_turn(variant)`, `frames_since(variant)`, `render_all.make_run(out)`, `stack.seat_phones`, `stack.stt_servers`, plus `drop`/`restore` on `ReactiveSttServers`. Where the rig already has an equivalent under another name (M §2.1 gives the line numbers to read), call that instead. Where it has none, add a thin method to the rig module in this same task. Each such method wraps code the rig already runs: `checkpoint` (`drive.py:415`) already opens the pages and records frames, `run_sequence` (`drive.py:772`) already builds the run, and `ReactiveStt` (`fake_stt.py:51`) already owns the server socket that `drop` closes. Every rig change gets a test in `reference-rig/tests/`. All 109 earlier rig tests must stay green, because they pin the recorded-run behaviour.

Steps for a table other than 01 are refused one by one in `act()`, so a mixed scenario still runs its table-01 steps.

```python
# reference-rig/parity/parity_plugin.py
"""Entry point the public runner loads with --plugin reference-rig/parity (public design section 7)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parity.original_target import OriginalTarget  # noqa: E402


class InterviewTarget:
    name = "original-interview"

    def available(self):
        return "not built yet"


TARGETS = {"original": OriginalTarget, "original-interview": InterviewTarget}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py`
Expected: `7 passed` with all four environment variables set.

Run: `python3.11 -m pytest -q reference-rig/tests`
Expected: `116 passed` (the 109 earlier tests plus 7), plus one test for each rig helper added in Step 3.

- [ ] **Step 5: Commit**

```bash
git add reference-rig/parity reference-rig/tests
git commit -s -m "feat(parity): original workshop target and extractor over rig v2" -m "Reason: public issue #384 (parity harness)"
```

### Task P3: recorded-run reproduction (D5)

**Files (private instance repository):**
- Create: `reference-rig/parity/scenarios/reference-run.toml`
- Create: `reference-rig/tests/test_parity_reproduce_smoke.py`

**Interfaces:**
- Consumes: the public `tools.parity run` / `reproduce` CLIs, `OriginalTarget.raw_log`, `rig_normalise.normalise`.
- Produces: `reference-run.toml`, a `domain = "workshop"` scenario (schema `cothinker-parity-scenario/1`). Its steps are, in this order, the rig's `run_sequence` (`drive.py:772`): `cue` steps for `0, 0b, 1, 1b, 2, 3, 4, 5, 6, 7, 8, 9`, the `macro` steps `q3-round`, `q5-discussion`, `q8-feedback`, `prologue-release`, `poster` at the cues where `run_sequence` calls them, and one `checkpoint` step per recorded checkpoint, 63 in total. Each `checkpoint` step's `id` is exactly the recorded checkpoint name, so `Capturer.checkpoint(step.id)` writes rows under that name (M §1 lists the names, for example `0b-open`, `3-turn1`, `8-turn9-live`). The file carries no speech text: the macros use the rig's own fixtures.

- [ ] **Step 1: Write the scenario**

Write `reference-rig/parity/scenarios/reference-run.toml` with the steps above. Check the checkpoint names against the recorded run:

Run: `python3.11 -c "import json,sys,tomllib; r=[json.loads(l)['checkpoint'] for l in open(sys.argv[1]) if l.strip()]; s=[x['id'] for x in tomllib.load(open(sys.argv[2],'rb'))['steps'] if x['do']=='checkpoint']; print(list(dict.fromkeys(r))==s, len(s))" <recorded run>/behaviour.jsonl reference-rig/parity/scenarios/reference-run.toml`
Expected: `True 63`

- [ ] **Step 2: Write the smoke test (prefix 0..0b, the measured part)**

```python
# reference-rig/tests/test_parity_reproduce_smoke.py
"""The original target reproduces the recorded run's prefix 0..0b (92 rows, M section 2.4)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

PUBLIC = os.environ.get("PARITY_PUBLIC_REPO", "")
RECORDED = os.environ.get("PARITY_RECORDED_RUN", "")
RIG = Path(__file__).resolve().parents[1]


@pytest.mark.smoke
@pytest.mark.skipif(not (PUBLIC and RECORDED), reason="PARITY_PUBLIC_REPO or PARITY_RECORDED_RUN unset")
def test_prefix_reproduces(tmp_path):
    env = dict(os.environ, PYTHONPATH=f"{PUBLIC}:{RIG}", PARITY_REFERENCE_UNTIL="0b")
    run = subprocess.run([sys.executable, "-m", "tools.parity", "run", "--target", "original", "--plugin",
                          str(RIG / "parity"), "--scenario", "reference-run", "--out", str(tmp_path / "o")],
                         cwd=PUBLIC, env=env, capture_output=True, text=True, timeout=900)
    assert run.returncode == 0, run.stdout + run.stderr
    rep = subprocess.run([sys.executable, "-m", "tools.parity", "reproduce",
                          "--reference", str(Path(RECORDED) / "behaviour.jsonl"),
                          "--run", str(tmp_path / "o" / "original" / "raw" / "behaviour.jsonl"),
                          "--normaliser", f"{RIG / 'parity'}:rig_normalise.normalise",
                          "--tolerances", "T1,T2,T3,T4,T5"],
                         cwd=PUBLIC, env=env, capture_output=True, text=True, timeout=120)
    lines = rep.stdout.splitlines()
    assert lines[-2] == "reproduce: 4/63 checkpoints, 92/871 rows equal"
```

The recorded run holds 63 checkpoints, but the prefix run produces only the four of `0`..`0b`. So 4 checkpoints are equal, and the 92 equal rows are exactly the measured D5 prototype (M §2.4). The other 59 checkpoints count as missing.

`PARITY_REFERENCE_UNTIL` stops the scenario after the given cue. Add it to `OriginalTarget` in this task:

```python
# reference-rig/parity/original_target.py (changed: start() and act())
CUE_ORDER = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]

    # in start(), after speech_lines():
        until = os.environ.get("PARITY_REFERENCE_UNTIL", "")
        self.until = CUE_ORDER.index(until) if until else None
        self.stopped = False

    # first lines of act():
        if self.stopped:
            raise UnsupportedAction("until")
        if step.do == "cue" and self.until is not None and CUE_ORDER.index(step.args["cue"]) > self.until:
            self.stopped = True
            raise UnsupportedAction("until")
```

Steps refused as `unsupported` do not fail the run (`runner.run` exits 0 on `unsupported`), so the smoke test's `run` still exits 0.

- [ ] **Step 3: Run the smoke test**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_reproduce_smoke.py`
Expected: `1 passed` (about 2 minutes).

- [ ] **Step 4: Run the full reproduction**

Run (in the public checkout, with `PYTHONPATH=<public checkout>:<private>/reference-rig` and timeout 1200000 ms): `python3.11 -m tools.parity run --target original --plugin <private>/reference-rig/parity --scenario reference-run --out <private>/out/parity-reference`
Expected: `run original: 1 scenario(s), exit 0` (about 15 minutes, M §2.4).

Run: `python3.11 -m tools.parity reproduce --reference <recorded run>/behaviour.jsonl --run <private>/out/parity-reference/original/raw/behaviour.jsonl --normaliser <private>/reference-rig/parity:rig_normalise.normalise --tolerances T1,T2,T3,T4,T5`
Expected (exit 0):
```
reproduce: 63/63 checkpoints, 871/871 rows equal
tolerances: T1 loopback-port, T2 list-order, T3 clock, T4 phase_t0, T5 device
```

If a later checkpoint differs, the output names the checkpoint, the source, the kind and the differing keys. Find the cause in the rig run, not in the comparison. Only a measured volatile key may become T6, and only through the public C1 rules: a new `TOLERANCES` entry with its measurement, in a public PR the maintainer reviews. The private task stops there with `FRAGE:` to the maintainer.

- [ ] **Step 5: Commit**

```bash
git add reference-rig/parity/scenarios/reference-run.toml reference-rig/parity/original_target.py reference-rig/tests/test_parity_reproduce_smoke.py
git commit -s -m "feat(parity): reference-run scenario reproduces the recorded run" -m "Reason: public issue #384 (parity harness)"
```

### Task P4: the interview-theater original target (group page, monitor, ticker)

**Files (private instance repository):**
- Create: `reference-rig/parity/interview_target.py`, `reference-rig/parity/rig_interview.py`
- Modify: `reference-rig/parity/parity_plugin.py` (replace the placeholder `InterviewTarget`)
- Modify: `reference-rig/tests/test_parity_original.py`

**Interfaces:**
- Consumes: the interview-theater build at `a4485ce7`, found through `PARITY_ORIGINAL_INTERVIEW_TREE`, and that build's own rig, which boots it in-process (D §15, an assumption). It also uses the public `PHASE_NUMBER`, `probes.GROUP_JS`, `probes.MONITOR_JS` and `probes.TICKER_JS`.
- Produces: `InterviewTarget` (`name = "original-interview"`), with `available()` returning `"PARITY_ORIGINAL_INTERVIEW_TREE unset"` when the variable is missing. It has the views `group/laptop`, `monitor/laptop` and `ticker/laptop`, and the actions `phase` (all nine values `pre`, `1`..`7`, `post`; the public phase ids map through the inverse of `PHASE_NUMBER`), `chat`, `macro` (`interview-on`, `interview-off`), `wait` and `checkpoint`. Its extractor is `InterviewExtractor`. It maps the original's `data-phase`/`data-tab` DOM (`web_vereint.py:2649-2652`, `:2635`, `:2631`) and the monitor and ticker DOM (`web.py:2398-2405`, `:2413`, `:2550-2627`, `:2768`, `:2790`) onto the same facts that `PortExtractor` fills for `group`, `monitor` and `ticker`.

- [ ] **Step 1: Write the failing test** (append)

```python
# reference-rig/tests/test_parity_original.py (appended)
def test_interview_target_reports_missing_tree(monkeypatch):
    from parity.interview_target import InterviewTarget
    monkeypatch.delenv("PARITY_ORIGINAL_INTERVIEW_TREE", raising=False)
    assert InterviewTarget().available() == "PARITY_ORIGINAL_INTERVIEW_TREE unset"


@pytest.mark.parametrize("surface, dom", [
    ("group", {"phase": "4", "tab": "chat", "cothinker": True, "chat": True, "interview": False, "stepper": 9}),
    ("monitor", {"cards": 2, "interviewBadges": 1, "attention": 0}),
    ("ticker", {"entries": 3, "newest": True, "aged": 1}),
])
def test_interview_facts_pass_the_contract(surface, dom):
    from tools.parity import extract, matrix
    from tools.parity.target import RawCapture, SurfaceView
    from parity.interview_target import InterviewExtractor
    doc = matrix.load()
    cap = RawCapture(SurfaceView(surface, "laptop", "dom"), dom, (), None, True)
    assert extract.check_extracted(surface, InterviewExtractor().facts(cap, doc), [], doc) == set()
```

- [ ] **Step 2: Run to verify it fails**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py -k interview`
Expected: 4 errors, `No module named 'parity.interview_target'`.

- [ ] **Step 3: Write the implementation**

```python
# reference-rig/parity/interview_target.py
"""The interview-theater original as a parity target for group page, monitor and ticker."""
from __future__ import annotations

import importlib
import os
import sys
import time
from pathlib import Path

from tools.parity import probes
from tools.parity.extract import blank
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, SurfaceView, UnsupportedAction
from tools.parity.targets.port_production import PHASE_NUMBER
from tools.parity.vocab import UNEXPRESSIBLE

ENV = "PARITY_ORIGINAL_INTERVIEW_TREE"
LAPTOP = {"width": 1280, "height": 800}
TAB = {"chat": "chat", "stand": "stand", "textbuch": "textbuch", "buehne": "buehne"}


class InterviewExtractor:
    def facts(self, cap, doc: dict) -> dict:
        s, d = cap.view.surface, cap.dom or {}
        f = blank(doc, s)
        if s == "group" and d:
            ph = str(d.get("phase", ""))
            f["group.phase"] = ph if ph in doc["facts"]["group.phase"]["values"] else UNEXPRESSIBLE
            f["group.tab"] = TAB.get(d.get("tab", ""), UNEXPRESSIBLE)
            f["group.tab_cothinker"] = bool(d.get("cothinker"))
            f["group.chat"] = bool(d.get("chat"))
            f["group.interview_mode"] = bool(d.get("interview"))
            f["group.stepper"] = int(d.get("stepper", 0))
        elif s == "monitor" and d:
            f["monitor.groups"] = int(d.get("cards", 0))
            f["monitor.interview_badge"] = int(d.get("interviewBadges", 0))
            f["monitor.attention"] = int(d.get("attention", 0))
        elif s == "ticker" and d:
            f["ticker.entries"] = int(d.get("entries", 0))
            f["ticker.newest"] = bool(d.get("newest"))
            f["ticker.aged"] = int(d.get("aged", 0))
        return f

    def events(self, cap, doc: dict) -> list:
        return []


class InterviewTarget:
    name = "original-interview"

    def __init__(self) -> None:
        self.extractor = InterviewExtractor()
        self._pages: dict = {}

    def available(self) -> str | None:
        tree = os.environ.get(ENV, "")
        if not tree:
            return f"{ENV} unset"
        return None if Path(tree).is_dir() else f"{ENV} is not a directory"

    def start(self, scen, out: Path) -> None:
        from playwright.sync_api import sync_playwright
        tree = Path(os.environ[ENV])
        sys.path.insert(0, str(tree))
        self.lines = speech_lines()
        self.irig = importlib.import_module("parity.rig_interview")   # adapter over that build's own rig
        self.server = self.irig.start(out / "interview")
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        urls = {"group": self.server.group_url, "monitor": self.server.monitor_url,
                "ticker": self.server.ticker_url}
        for surface in scen.surfaces:
            page = self._browser.new_context(viewport=LAPTOP).new_page()
            page.goto(urls[surface])
            self._pages[(surface, "laptop")] = page

    def views(self):
        return [SurfaceView(s, v, "dom") for s, v in self._pages]

    def act(self, step) -> None:
        a = step.args
        if step.do == "phase":
            # scenarios name the port template's phase ids; the original counts pre, 1..7, post
            self.server.set_phase(PHASE_NUMBER.get(a["phase"], a["phase"]))
        elif step.do == "chat":
            self.server.chat(self.lines[a["line"]])
        elif step.do == "macro" and a["name"] in ("interview-on", "interview-off"):
            self.server.interview(a["name"] == "interview-on")
        elif step.do == "wait":
            time.sleep(float(a.get("seconds") or 2))
        elif step.do != "checkpoint":
            raise UnsupportedAction(step.do)
        for page in self._pages.values():
            page.reload()

    def settle(self) -> bool:
        time.sleep(1.0)
        return True

    def capture(self, step_id: str, png_dir: Path):
        png_dir.mkdir(parents=True, exist_ok=True)
        js = {"group": probes.GROUP_JS, "monitor": probes.MONITOR_JS, "ticker": probes.TICKER_JS}
        caps = []
        for (surface, variant), page in self._pages.items():
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png))
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), page.evaluate(js[surface]), (), png, True))
        return caps

    def stop(self) -> None:
        self._browser.close()
        self._pw.stop()
        self.server.stop()
```

The public `GROUP_JS` reads `data-phase` and `data-tab`. The original sets both on the same elements (M §5, DOM hooks: production `data-phase`/`data-tab` came over from the original). Where the original's markup differs, add a private probe next to this file and use it here only. The public probes never change for the original.

`parity.rig_interview` is this target's contract with the interview build's own rig. Write it in this task as `reference-rig/parity/rig_interview.py`: `start(out) -> server`, where `server` has `set_phase(value)` (value `pre`, `1`..`7` or `post`), `chat(text)`, `interview(on: bool)`, `stop()` and the attributes `group_url`, `monitor_url` and `ticker_url`. It wraps what that rig provides, namely its state list `pre, 1..7, post` and its 21 surfaces (M §3). Add it to the Files list and give it one test that `start` + `stop` leave no thread running. If that rig cannot boot the build in-process, stop with `FRAGE:` to the maintainer (the assumption of D §15).

In `parity_plugin.py`, replace the placeholder class with `from parity.interview_target import InterviewTarget  # noqa: E402`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3.11 -m pytest -q reference-rig/tests/test_parity_original.py`
Expected: `12 passed` with `PARITY_ORIGINAL_INTERVIEW_TREE` set (the 11 tests above plus the `rig_interview` start/stop test); without it, `11 passed, 1 skipped`.

- [ ] **Step 5: Commit**

```bash
git add reference-rig/parity reference-rig/tests/test_parity_original.py
git commit -s -m "feat(parity): interview-theater original target for group page, monitor and ticker" -m "Reason: public issue #384 (parity harness)"
```

### Task P5: original snapshots, the first diff and the public report

**Files:** none committed. All outputs go to `<private>/out/parity/`. Run every command in the public checkout with `PYTHONPATH=<public checkout>:<private>/reference-rig` and a timeout of 1200000 ms.

- [ ] **Step 1: Original snapshots for all public scenarios**

Run: `python3.11 -m tools.parity run --target original --plugin <private>/reference-rig/parity --scenario <id> ... --out <private>/out/parity/original-workshop`, passing every `domain = "workshop"` scenario id from `tools/parity/scenarios/`.
Expected: `run original: 19 scenario(s), exit 0`, or exit 1 with `failed` step rows. A failed step on the original is a defect in the original target and is fixed in P2. It is never accepted.

Run: `python3.11 -m tools.parity run --target original-interview --plugin <private>/reference-rig/parity --scenario production-phases --scenario production-interview --out <private>/out/parity/original-interview`
Expected: `run original-interview: 2 scenario(s), exit 0`.

- [ ] **Step 2: Port snapshots for the same scenarios**

Run the same two commands with `--target port` and `--target port-production` and the outputs `<private>/out/parity/port-workshop` and `<private>/out/parity/port-production`.
Expected: `run port: 19 scenario(s), exit 0|1` and `run port-production: 2 scenario(s), exit 0|1`. Unsupported or failed steps on the port are expected at this point: they are what the chains still have to build.

- [ ] **Step 3: Diff with the public report and private side-by-side sheets**

Run: `python3.11 -m tools.parity diff <private>/out/parity/original-workshop/original <private>/out/parity/port-workshop/port --out <private>/out/parity/report-workshop --full --private <private>/out/parity/report-workshop-private`
Expected: a last line `diff: <n> rows, 0 accepted, <u> unaccepted, <i> info` and exit 1. This is the first baseline: nothing is accepted yet.

Run the same for the interview pair into `report-production`.

- [ ] **Step 4: Check the public report is structure-only**

Run: `python3.11 -c "import json,sys; from tools.parity import matrix, report; report.assert_public_safe(json.load(open(sys.argv[1]))['rows'], matrix.load()); print('public-safe')" <private>/out/parity/report-workshop/report.json`
Expected: `public-safe`. Run the same for `report-production/report.json`. `report.write` already refused anything unsafe when it wrote the file (B14). This re-check is on the file as it will be handed over. Any `UnsafeReport` is a public bug in `assert_public_safe`; fix it in a public PR before anything is attached.

- [ ] **Step 5: Hand the reports to the maintainer**

The maintainer attaches `report-workshop/report.md`, `report-production/report.md`, the reproduce output of P3 Step 4 and the public `docs/parity/test-port.md` to #384. Attaching publishes them; an agent only prepares the files and states their paths. The `*-private` directories never leave the private instance repository.

---

# Chain split

One row per pull request or private branch, in dependency order. The sizes are S (under a day), M (one to three days) and L (more than three days).

| # | title | size | repository | depends on | test command |
|---|---|---|---|---|---|
| 1 | ADR 0034: parity harness vocabulary and private original (A0) | S | public | — | `python3 scripts/check_adr_immutable.py` |
| 2 | Parity state matrix (A1..A9) | L | public | — | `python3 -m pytest -q tests/test_parity_matrix.py tests/test_parity_matrix_rows.py tests/test_parity_matrix_evidence.py` and `python3 -m tools.parity matrix-check` |
| 3 | Parity runner core: scenario, rows, target, plugins, net guard, extractor contract, runner (B1..B6) | M | public | 2 | `python3 -m pytest -q tests/test_parity_scenario.py tests/test_parity_rows.py tests/test_parity_plugins.py tests/test_parity_netguard.py tests/test_parity_extract.py tests/test_parity_runner.py` |
| 4 | Parity fakes and port targets (B7..B12) | L | public | 3 | `python3 -m pytest -q tests/test_parity_mic_shim.py tests/test_parity_scripted_stt.py tests/test_parity_port_seat.py tests/test_parity_extract_port.py tests/test_parity_port_target.py tests/test_parity_port_production.py` |
| 5 | Parity diff, report, scenarios, coverage and chain acceptance (B13..B17) | L | public | 4 | `python3 -m pytest -q tests/test_parity_diff.py tests/test_parity_report.py tests/test_parity_coverage.py tests/test_parity_accept.py` and `python3 -m tools.parity coverage` |
| 6 | Parity recorded-run check and test-port list (C1..C4) | M | public | 5 | `python3 -m pytest -q tests/test_parity_reproduce.py tests/test_parity_test_port.py` and `python3 -m tools.parity test-port-check` |
| 7 | Original workshop target over rig v2 (P1, P2) | L | the private instance repository | 5 | `python3.11 -m pytest -q reference-rig/tests` (rig variables, `PARITY_PUBLIC_REPO`, `PARITY_RECORDED_RUN`, `PARITY_ORIGINAL_WORKSHOP_TREE` set) |
| 8 | Recorded-run reproduction (P3) | M | the private instance repository | 6, 7 | `python3.11 -m pytest -q reference-rig/tests` plus the P3 Step 4 `reproduce` command, expected `reproduce: 63/63 checkpoints, 871/871 rows equal` |
| 9 | Interview-theater original target (P4) | M | the private instance repository | 5, 7 | `python3.11 -m pytest -q reference-rig/tests` (plus `PARITY_ORIGINAL_INTERVIEW_TREE`) |
| 10 | First original/port reports for #384 (P5) | S | the private instance repository (outputs only) | 8, 9 | the P5 `run` and `diff` commands; public report checked by P5 Step 4 |

Rows 3, 4 and 5 are the three review slices of Part B. When they go as one branch (`384-parity-runner`, one PR, as in the parts table), the PR's test command is the union of their three commands. Each of the five chains (#381, #382, #383, #358, #359) needs only row 5 to start, using `python3 -m tools.parity accept <chain> --out <dir>`. It gets the diff with `--original` once row 10 exists.

---

# Final task: hygiene of this plan's own branch

This runs on the branch that holds the design, the measurements and this plan, before it is handed over.

- [ ] **Step 1: Forbidden patterns**

Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve' -- docs/superpowers/specs/2026-12-09-parity-harness-measurements.md docs/superpowers/specs/2026-12-09-parity-harness-design.md docs/superpowers/plans/2026-12-09-parity-harness.md`
Expected: no output, exit 1.

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0, no finding.

- [ ] **Step 3: Commit** (if Steps 1–2 needed a fix)

```bash
git add docs/superpowers
git commit -s -m "docs(parity): hygiene fixes in the parity plan" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```
