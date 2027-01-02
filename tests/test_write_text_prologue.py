# CoThinker — tests for the write-text block's prologue mode
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The ported prologue against the golden files under `tests/golden/write_text/`, which were
recorded from the previous implementation's final state on invented input. The scenarios and
the way they are run live in `tests/write_text_cases.py`; this file only names the
implementation under test and compares.

python3 -m pytest -q tests/test_write_text_prologue.py
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import write_text_cases as cases

REPO = Path(__file__).resolve().parents[1]
GOLDEN = Path(__file__).resolve().parent / "golden" / "write_text"


def _namespace() -> SimpleNamespace:
    from plugins.write_text.prologue import (chat, languages, prologue_check, prologue_editor, prologue_fast,
                                            prologue_input, prologue_orchestrator, prologue_premise, prologue_run,
                                            prologue_run_profiles, prologue_seam, prologue_time, scene,
                                            table_files, textfiles)
    return SimpleNamespace(languages=languages, textfiles=textfiles, table_files=table_files, chat=chat,
                           seam=prologue_seam, ptime=prologue_time, pinput=prologue_input, ped=prologue_editor,
                           ppm=prologue_premise, prun=prologue_run, prof=prologue_run_profiles,
                           po=prologue_orchestrator, pfast=prologue_fast, pc=prologue_check, scene=scene)


def _expected(name: str) -> dict:
    return json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8"))


def _assert_matches_golden(case: str, tmp_path: Path, monkeypatch) -> None:
    data = cases.load_case(GOLDEN, case)
    instance = cases.make_instance(tmp_path, REPO, data["instance_files"])
    monkeypatch.setenv("COTHINKER_INSTANCE_DIR", str(instance))
    got = json.loads(json.dumps(cases.run_case(data, _namespace(), tmp_path), sort_keys=True))
    expected = _expected(case)
    assert sorted(got) == sorted(expected)
    for name in expected:
        assert got[name] == expected[name], f"{case}: scenario {name!r} differs from the golden file"


def test_scene_golden_does_not_depend_on_pipeline_thread_speed(tmp_path, monkeypatch):
    """The fast pipeline runs in a worker thread against the scenario's fake clock. A slow thread (a
    loaded machine) must not see a later clock than the one the golden was recorded with: the step's
    `now` is applied once the pumped result has arrived, not while the worker is still reading it."""
    real_start = threading.Thread.start

    def start_and_let_it_run(self):
        real_start(self)
        time.sleep(0.2)                              # the worker reads the clock before the main thread moves on

    monkeypatch.setattr(threading.Thread, "start", start_and_let_it_run)
    data = cases.load_case(GOLDEN, "scene")
    instance = cases.make_instance(tmp_path, REPO, data["instance_files"])
    monkeypatch.setenv("COTHINKER_INSTANCE_DIR", str(instance))
    got = json.loads(json.dumps(cases.run_case(data, _namespace(), tmp_path), sort_keys=True))
    assert got["fast_pipeline"] == _expected("scene")["fast_pipeline"]


def test_orchestrator_matches_golden(tmp_path, monkeypatch):
    _assert_matches_golden("orchestrator", tmp_path, monkeypatch)


def test_run_matches_golden(tmp_path, monkeypatch):
    """The sequencers (legacy run, profile-orchestrated run) and the editor round they drive."""
    _assert_matches_golden("run", tmp_path / "run", monkeypatch)
    _assert_matches_golden("editor", tmp_path / "editor", monkeypatch)


def test_premise_matches_golden(tmp_path, monkeypatch):
    _assert_matches_golden("premise", tmp_path, monkeypatch)


def test_fast_path_matches_golden(tmp_path, monkeypatch):
    _assert_matches_golden("fast_path", tmp_path, monkeypatch)


def test_input_collection_matches_golden(tmp_path, monkeypatch):
    _assert_matches_golden("input_collection", tmp_path, monkeypatch)


def test_time_budget(tmp_path, monkeypatch):
    _assert_matches_golden("time_budget", tmp_path, monkeypatch)
    from plugins.write_text.prologue import prologue_time
    assert prologue_time.DEFAULT_FLOOR_S == 90.0 and prologue_time.START_MARKER == ".prolog-start"


def test_scene_matches_golden(tmp_path, monkeypatch):
    """The scene driver and the form check, then the block that hosts them."""
    _assert_matches_golden("scene", tmp_path / "scene", monkeypatch)
    _assert_matches_golden("check", tmp_path / "check", monkeypatch)
    _drive_the_block(tmp_path / "block", monkeypatch)


# --- the block around the scene driver: events in, view intents out -------------------------
def _wait_for(predicate, timeout: float = 15.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def _block_outputs(files: dict) -> list:
    """What the previous hub kept in the table files, as the `block_output` events that now carry it.
    Mapping: rahmen.json `questions` -> `setting`; stichpunkte.json `final` (id -> {person, bullets})
    -> `condensed` (person -> bullets)."""
    rahmen = json.loads(files["tisch-01/rahmen.json"])
    final = json.loads(files["tisch-01/stichpunkte.json"])["final"]
    return [{"from": "own-question", "setting": rahmen["questions"]},
            {"from": "capture-bullets", "condensed": {v["person"]: v["bullets"] for v in final.values()}}]


def _drive_the_block(tmp_path: Path, monkeypatch) -> None:
    """The block is fed the golden scenario `profiles_agent_one_turn` (input and expected recorded from
    the previous implementation): the same table material arrives as events, the same scripted agent
    turn runs, and the emitted view intents, the table files the block writes and the saved scene are
    compared with what the previous hub pushed (`scene_state` payloads) and kept."""
    from plugins.write_text import WriteTextPlugin, make_plugin, mode
    from shared.plugin_registry import load_plugin
    from shared.kernel import PluginContext
    from shared.modules import CoreEvent, StateStore

    data = cases.load_case(GOLDEN, "scene")
    scenario = next(s for s in data["scenarios"] if s["name"] == "profiles_agent_one_turn")
    golden = _expected("scene")["profiles_agent_one_turn"]
    instance = cases.make_instance(tmp_path, REPO, data["instance_files"])
    monkeypatch.setenv("COTHINKER_INSTANCE_DIR", str(instance))
    for key, value in scenario["env"].items():
        monkeypatch.setenv(key, value)
    assert mode == "prologue" and isinstance(make_plugin(), WriteTextPlugin)
    assert load_plugin("write-text").id == "write-text"

    session = tmp_path / "session"
    intents: list = []
    table_dir = session / "tisch-01"
    agent = cases.FakePort(scenario["port"], table_dir)
    wall_s = 1000.0 / 1000.0                          # the golden's wall clock (ms) at the start
    ctx = PluginContext(instance=None, session_dir=session, state=StateStore(session / ".blocks" / "write-text"),
                       agent=agent, llm=None, language=scenario["language"], clock=lambda: wall_s,
                       emit=intents.append, artefact=lambda name, text: None)
    block = make_plugin()
    block.start(ctx, {"params": {"tick_s": 0.05}})
    try:
        for output in _block_outputs(scenario["files"]):
            block.on_event(CoreEvent("block_output", output))
        # the table material the input builder reads, as the block wrote it
        assert (json.loads((table_dir / "rahmen.json").read_text()) ==
                json.loads(scenario["files"]["tisch-01/rahmen.json"]))
        written = json.loads((table_dir / "stichpunkte.json").read_text())["final"]
        recorded = json.loads(scenario["files"]["tisch-01/stichpunkte.json"])["final"]
        assert list(written.values()) == list(recorded.values())   # the block numbers the ids itself
        assert intents == []                                       # nothing starts outside the phase

        block.on_event(CoreEvent("phase", {"from": "5", "to": "6", "cause": "operator"}))
        assert _wait_for(lambda: any(i.payload.get("state") == "ready" for i in intents))
        pushed = [e["payload"] for e in golden["events"] if e.get("emit") == "scene_state"]
        assert [dict(i.payload) for i in intents] == pushed
        assert all(i.id == "write-text:scene_state" and i.block == "write-text" and i.kind == "status"
                   and i.audience == "room" for i in intents)
        ready = intents[-1]
        assert (table_dir / "szene.v1.md").read_text(encoding="utf-8") == golden["files"]["tisch-01/szene.v1.md"]
        assert (table_dir / "szene.md").read_text(encoding="utf-8") == golden["files"]["tisch-01/szene.md"]
        assert len(agent.turns) == len(golden["turns"])
        from surfaces.inscribe_workshop.wire import TableWire
        assert TableWire("01", ["5", "6"], start_from_desk=False).on_intent(ready) == [
            ("scene_state", dict(ready.payload))]

        # terms land in begriffe.json in the shape the previous hub kept (recorded in the wall_terms scenario)
        block.on_event(CoreEvent("block_output", {"from": "capture-terms", "terms": ["fallback"]}))
        wall = next(s for s in data["scenarios"] if s["name"] == "wall_terms")
        assert (json.loads((table_dir / "begriffe.json").read_text()) ==
                json.loads(wall["setup"]["files"]["tisch-01/begriffe.json"]))

        before = len(intents)
        block.on_event(CoreEvent("action", {"intent_id": "write-text:scene_state", "kind": "tap", "person": "P1",
                                            "payload": {"name": "edit"}, "at": time.time()}))
        block.on_event(CoreEvent("action", {"intent_id": "timer:current", "kind": "tap", "person": "P1",
                                            "payload": {"name": "write_scene"}, "at": time.time()}))
        assert len(intents) == before                                # not a write_scene tap on this block
        block.on_event(CoreEvent("action", {"intent_id": "write-text:scene_state", "kind": "tap", "person": "P1",
                                            "payload": {"name": "write_scene"}, "at": time.time()}))
        assert len(intents) == before + 1 and intents[-1].payload["state"] == "ready"
    finally:
        block.stop()
    with pytest.raises(ValueError):
        make_plugin().start(ctx, {"mode": "story"})


# --- the two read-only tools, called as the session's MCP server calls them -----------------
def _tool_host(tmp_path: Path, instance_files: dict, monkeypatch):
    """The block started inside a `BlockHost` (which validates the arguments and wraps the result)."""
    from plugins.write_text import make_plugin
    from shared.kernel import PluginContext, Kernel
    from shared.modules import StateStore

    from plugins.write_text.prologue import prologue_editor, textfiles

    textfiles.reset()
    for fn in vars(prologue_editor).values():          # the question catalogue is cached per process
        if hasattr(fn, "cache_clear"):
            fn.cache_clear()
    monkeypatch.setenv("COTHINKER_INSTANCE_DIR", str(cases.make_instance(tmp_path, REPO, instance_files)))
    session = tmp_path / "session"

    def ctx_for(block_id: str) -> PluginContext:
        return PluginContext(instance=None, session_dir=session, state=StateStore(session / ".blocks" / block_id),
                            agent=None, llm=None, language="de", clock=time.time,
                            emit=lambda intent: None, artefact=lambda name, text: None)

    host = Kernel([make_plugin()], ctx_for=ctx_for, log=lambda line: None)
    host.start({})
    return host, session / "tisch-01"


def _golden_tool_cases(prefix: str) -> list:
    names = sorted(p.name[:-len(".input.json")] for p in GOLDEN.glob(f"{prefix}.*.input.json"))
    assert names, prefix
    return names


def _assert_envelope(result: dict) -> None:
    assert set(result) == {"ok", "data", "warnings", "rev", "error"}
    assert result["ok"] is True and result["error"] is None and result["warnings"] == [] and result["rev"] is None


def test_collect_answers_tool_matches_old_script_output(tmp_path, monkeypatch):
    for case in _golden_tool_cases("collect_answers"):
        data = json.loads((GOLDEN / f"{case}.input.json").read_text(encoding="utf-8"))
        host, table_dir = _tool_host(tmp_path / case, data["instance_files"], monkeypatch)
        assert {name: spec.read_only for _, spec in host.tools() for name in [spec.name]} == {
            "collect_answers": True, "pick_questions": True}
        (table_dir / data["scene_filename"]).write_text(data["scene_text"], encoding="utf-8")
        result = host.call_tool("collect_answers", {"scene_filename": data["scene_filename"],
                                                    "answers": data["answers"]})
        _assert_envelope(result)
        expected = _expected(case)
        assert expected["returncode"] == 0
        assert result["data"] == expected["stdout"], case

    # a scene the table does not have, and a name that leaves the table folder: errors, never a crash
    missing = host.call_tool("collect_answers", {"scene_filename": "nope.md", "answers": []})
    assert missing["ok"] is False and missing["error"].startswith("scene_not_found: ")
    outside = host.call_tool("collect_answers", {"scene_filename": "../szene.md", "answers": []})
    assert outside["ok"] is False and outside["error"].startswith("bad_args: ")
    # the old script raised TypeError on a non-string quote of a count answer; now it is a bad shape
    (table_dir / "szene.md").write_text("one two three", encoding="utf-8")
    odd = host.call_tool("collect_answers", {"scene_filename": "szene.md", "answers": [
        {"question_id": "c1", "count": 1, "quotes": [7]}]})
    assert odd["ok"] is True
    assert [(a["question_id"], a["status"], a["token"]) for a in odd["data"]["answers"]] == [
        ("c1", "error", "bad_shape")]


def test_pick_questions_tool_matches_old_script_output(tmp_path, monkeypatch):
    for case in _golden_tool_cases("pick_questions"):
        data = json.loads((GOLDEN / f"{case}.input.json").read_text(encoding="utf-8"))
        host, _ = _tool_host(tmp_path / case, data["instance_files"], monkeypatch)
        result = host.call_tool("pick_questions", {"genre": data["genre"]})
        _assert_envelope(result)
        expected = _expected(case)
        assert expected["returncode"] == 0
        assert result["data"]["questions"] == expected["stdout"], case
    bad = host.call_tool("pick_questions", {})
    assert bad["ok"] is False and bad["error"].startswith("bad_args: ")


def test_no_prolog_skill_scripts_left():
    assert not (REPO / "shared" / "profiles" / "skel" / "main" / "skills" / "prolog").exists()
    boundaries = (REPO / "tests" / "test_import_boundaries.py").read_text(encoding="utf-8")
    assert "skills/prolog" not in boundaries
    assert "collect_answers.py" not in boundaries and "pick_questions.py" not in boundaries
