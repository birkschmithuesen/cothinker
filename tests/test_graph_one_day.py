# CoThinker — tests of plugins/graph's results mode (issue #66)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_graph_one_day.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.graph import GraphPlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).parent / "golden" / "graph"


def _ctx(tmp_path, emitted):
    return PluginContext(
        instance=None, session_dir=tmp_path,
        state=StateStore(tmp_path / ".blocks" / "graph"), agent=None, llm=None,
        language="de", clock=lambda: 0.0, emit=emitted.append,
        artefact=lambda name, text: None)


def _topic_event(title: str) -> CoreEvent:
    return CoreEvent("block_output",
                     {"topic": {"title": title, "set_at": "", "markdown": ""}})


def _terms_event(words: list) -> CoreEvent:
    return CoreEvent("block_output", {"from": "capture-terms",
                     "terms": {"words": words, "confirmed": [], "history": []}})


def test_results_graph_matches_golden(tmp_path) -> None:
    words = json.loads((GOLDEN / "results_terms.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / "results_terms.expected.json").read_text(encoding="utf-8"))
    emitted = []
    block = GraphPlugin()
    block.start(_ctx(tmp_path, emitted), {"mode": "results"})
    block.on_event(_terms_event(words))
    assert len(emitted) == 1
    assert emitted[0].id == "graph:results" and emitted[0].block == "graph"
    assert emitted[0].kind == "graph"
    assert emitted[0].payload == expected


def test_terms_update_graph_incrementally(tmp_path) -> None:
    emitted = []
    block = GraphPlugin()
    block.start(_ctx(tmp_path, emitted), {"mode": "results"})

    block.on_event(_terms_event(
        [{"word": "garden", "mentions": 1, "persons": ["Ada"], "confirmed": False}]))
    assert len(emitted) == 1
    assert [t["label"] for t in emitted[0].payload["terms"]] == ["garden"]

    # unchanged words: no new emission (same dedup rule as the session graph).
    block.on_event(_terms_event(
        [{"word": "garden", "mentions": 1, "persons": ["Ada"], "confirmed": False}]))
    assert len(emitted) == 1

    # a new term: one more emission, with both terms now present.
    block.on_event(_terms_event([
        {"word": "garden", "mentions": 2, "persons": ["Ada", "Ben"], "confirmed": False},
        {"word": "compost bin", "mentions": 1, "persons": ["Cleo"], "confirmed": False},
    ]))
    assert len(emitted) == 2
    assert [t["label"] for t in emitted[1].payload["terms"]] == ["garden", "compost bin"]


def test_session_mode_unchanged(tmp_path) -> None:
    emitted = []
    block = GraphPlugin()
    block.start(_ctx(tmp_path, emitted), {})
    block.on_event(_topic_event("Topic A"))
    assert len(emitted) == 1
    assert emitted[0].id == "graph:session" and emitted[0].block == "graph"
    assert emitted[0].kind == "graph"
    payload = emitted[0].payload
    assert set(payload) == {"seed", "nodes", "edges", "hidden"}
    assert isinstance(payload["nodes"], list) and payload["nodes"]

    block.on_event(_topic_event("Topic A"))
    assert len(emitted) == 1
