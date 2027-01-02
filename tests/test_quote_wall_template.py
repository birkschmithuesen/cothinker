# CoThinker — level 3: the quote-wall template runs (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_template.py

Templates hold no Python (tests/test_import_boundaries.py), so the
template's own run lives here."""
from __future__ import annotations

from pathlib import Path

from shared.results_store import ResultsStore
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.surface import UserAction
from shared.templates import load_template

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates" / "quote-wall"
LAKE = "We met here every summer as children. The lake should stay open for everyone."


class Instance:
    def __init__(self, blocks):
        self._blocks = blocks

    def plugin_config(self, block_id):
        return self._blocks.get(block_id, {})


def run(tmp_path, instance=None):
    intents, outputs = [], []
    runtime = SessionRuntime(RuntimeConfig(
        template=load_template(TEMPLATE_DIR / "template.toml"), session_dir=tmp_path / "station",
        instance=instance, language="en", sink=intents.append, clock=lambda: 1765280000.0, log=lambda m: None,
        block_configs={"release": {"store": str(tmp_path / "results.sqlite3")}}))
    runtime.on_output(outputs.append)
    runtime.start()
    return runtime, intents, outputs


def act(runtime, intent_id, kind, payload):
    runtime.act(UserAction(intent_id=intent_id, kind=kind, person="station", payload=payload, at=1765280000.0))


def test_the_template_has_the_five_station_phases():
    template = load_template(TEMPLATE_DIR / "template.toml")
    assert [p.id for p in template.phases] == ["choose", "name", "speak", "poster", "done"]


def test_every_block_is_active_in_every_phase():
    template = load_template(TEMPLATE_DIR / "template.toml")
    assert all(set(p.blocks) == {"quote-station", "quote-pick", "release"} for p in template.phases)


def test_every_block_of_the_template_has_a_package(tmp_path):
    runtime, _, _ = run(tmp_path)
    assert runtime.missing_blocks == ()


def test_the_default_criteria_are_not_empty():
    template = load_template(TEMPLATE_DIR / "template.toml")
    (pick,) = [b for b in template.blocks if b.id == "quote-pick"]
    assert len(pick.config["criteria"]) >= 1


def test_a_station_run_publishes_the_picked_quote(tmp_path):
    runtime, _, outputs = run(tmp_path)
    act(runtime, "station:question", "choose", {"option": "q1"})
    act(runtime, "station:crew", "edit", {"text": "Blue Herons"})
    act(runtime, "station:record", "tap", {"op": "start"})
    (start,) = [o["recording"] for o in outputs if "recording" in o]
    runtime.dispatch("block_output", {"from": "quote-wall-host", "contribution_ready": {
        "contribution_id": start["contribution_id"], "question_id": "q1", "question": start["question"],
        "crew": "Blue Herons", "language": "en", "transcript": LAKE, "late": False}})
    item = ResultsStore(tmp_path / "results.sqlite3").get(f"quote-{start['contribution_id']}")
    assert (item["active"], item["payload"]["quote"]) == (True, LAKE)


def test_an_instance_overrides_the_questions(tmp_path):
    _, intents, _ = run(tmp_path, Instance({"quote-station": {"questions": [{"id": "x1", "text": "Why?"}]}}))
    (state,) = [i for i in intents if i.id == "station:state"][-1:]
    assert [q["id"] for q in state.payload["questions"]] == ["x1"]


def test_the_template_holds_no_python():
    assert list(TEMPLATE_DIR.rglob("*.py")) == []
