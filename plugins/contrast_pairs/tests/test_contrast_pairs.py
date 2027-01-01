# CoThinker — tests of plugins/contrast_pairs (issue #96)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Golden-recorded ports of the frozen archive's sort.py / sort_themes.py /
dossier.py / wall_themes.py, moved onto the core block contract (issue
#96). Every golden pair under tests/fixtures/contrast_pairs/golden/ was
produced by running the ARCHIVE's own functions against invented input;
these tests check the ported functions reproduce them exactly.

    python3 -m pytest -q plugins/contrast_pairs/tests/test_contrast_pairs.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.contrast_pairs import ContrastPairsPlugin, dossier, sort, sort_themes, wall_themes
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "contrast_pairs" / "golden"
CLOCK_S = 1700000000.0
ECHO = {"from": "capture-bullets", "kind": "echo",
        "text": "Ada suggests sensor alerts for the volunteer rota.", "pair": 1,
        "persons": ["P1", "P2"]}


def _load(name: str, kind: str) -> dict:
    return json.loads((GOLDEN / f"{name}.{kind}.json").read_text(encoding="utf-8"))


def test_pairs_result_matches_golden():
    data = _load("pairs_result", "input")
    expected = _load("pairs_result", "expected")
    material = sort.Material(persons=data["persons"], shared=data["shared"])
    persons = material.speakers()
    params = sort.SortParams(**data["params"])
    text = sort_themes.request_text(material, {}, params.input_max_chars, data["language"])
    index = sort_themes.bullet_index(text)
    result = sort_themes.validate(data["llm_reply"], persons, params, data["language"],
                                  index=index, dossier_entries=[])
    assert {"pairs": [dict(t) for t in result.themes]} == expected


def test_sort_snapshot_matches_golden():
    data = _load("sort_snapshot", "input")
    expected = _load("sort_snapshot", "expected")
    material = sort.Material(persons=data["persons"], shared=data["shared"])
    persons = material.speakers()
    params = sort.SortParams(**data["params"])
    clock_value = data["now_ms"]
    step = sort.SortStep(params, lambda: clock_value)
    step.enter(data["entry_offset"], data["last_answer_id"], data["entered_by"], material, data["language"])
    step.on_settle()
    text = sort_themes.request_text(material, {}, params.input_max_chars, data["language"])
    index = sort_themes.bullet_index(text)
    result = sort_themes.validate(data["llm_reply"], persons, params, data["language"],
                                  index=index, dossier_entries=[])
    step.on_themes(result)
    assert step.snapshot() == expected


def test_sort_themes_matches_golden():
    data = _load("sort_themes", "input")
    expected = _load("sort_themes", "expected")
    material = sort.Material(persons=data["persons"], shared=data["shared"])
    text = sort_themes.request_text(material, {}, data["max_chars"], data["language"])
    index = sort_themes.bullet_index(text)
    trimmed = sort_themes.trim_question(data["long_question"], data["line_max_chars"])
    assert {"text": text, "index": {str(k): v for k, v in index.items()}, "trimmed": trimmed} == expected


def test_wall_themes_matches_golden():
    data = _load("wall_themes", "input")
    expected = _load("wall_themes", "expected")
    terms = tuple(wall_themes.TermIn(wid=t["wid"], label=t["label"], quotes=tuple(t["quotes"]))
                  for t in data["terms"])
    material = wall_themes.Material(terms=terms, language=data["language"], context=data["context"])
    result = wall_themes.validate_round(data["llm_reply"], material, scope=data["scope"],
                                        now_ms=data["now_ms"], nearest=lambda wid, themes: 0)
    assert result.to_json() == expected


def test_dossier_matches_golden(tmp_path):
    data = _load("dossier", "input")
    expected = _load("dossier", "expected")
    for entry in data["entries"]:
        (tmp_path / f"{entry['stem']}.json").write_text(json.dumps(
            {"field": entry["field"], "key_terms": entry["key_terms"], "facts": entry["facts"]}),
            encoding="utf-8")
    entries = dossier.load(tmp_path)
    matches = {q: dossier.match(q, entries) for q in data["queries"]}
    assert {"matches": matches} == expected


def _sort_block(tmp_path: Path) -> tuple[ContrastPairsPlugin, list, StateStore]:
    """A started block that has the golden pairs case's material, not yet in
    the sort step. `emitted` collects every ViewIntent it emits."""
    data = _load("pairs_result", "input")
    emitted: list = []
    state = StateStore(tmp_path / ".blocks" / "contrast-pairs")
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=state, agent=None, llm=None,
                       language="en", clock=lambda: CLOCK_S, emit=emitted.append,
                       artefact=lambda name, text: None)
    block = ContrastPairsPlugin(pairs_call=lambda system, user: json.dumps(data["llm_reply"]))
    block.start(ctx, {})
    block.on_event(CoreEvent("block_output", {
        "from": "merge-terms", "out": {"persons": data["persons"], "shared": data["shared"]}}))
    return block, emitted, state


def _enter(block: ContrastPairsPlugin, to: str = "5") -> list:
    return list(block.on_event(CoreEvent("phase", {"from": "4", "to": to, "cause": "operator"})))


def test_sort_entry_payload_carries_an_empty_echo_list(tmp_path):
    block, emitted, state = _sort_block(tmp_path)
    out = _enter(block)
    sort_intents = [i for i in emitted if i.id == "sort:pairs"]
    assert len(sort_intents) == 1
    payload = sort_intents[0].payload
    assert set(payload) == {"pairs", "state", "reason", "echo"}
    assert payload["echo"] == [] and payload["state"] == "shown" and len(payload["pairs"]) == 2
    assert [o.payload for o in out] == [{"from": "contrast-pairs", "pairs": payload["pairs"]}]
    assert state.read("sortieren.json")["echo"] == []


def test_capture_bullets_echo_is_appended_written_and_re_emitted(tmp_path):
    block, emitted, state = _sort_block(tmp_path)
    _enter(block)
    pairs = emitted[-1].payload["pairs"]
    assert block.on_event(CoreEvent("block_output", dict(ECHO))) == ()
    entry = {"text": ECHO["text"], "persons": ["P1", "P2"], "at": int(CLOCK_S * 1000), "pair": 1}
    last = [i for i in emitted if i.id == "sort:pairs"][-1]
    assert last.payload == {"pairs": pairs, "state": "shown", "reason": None, "echo": [entry]}
    assert state.read("sortieren.json")["echo"] == [entry]


def test_echo_outside_the_sort_step_is_dropped(tmp_path):
    block, emitted, state = _sort_block(tmp_path)
    block.on_event(CoreEvent("block_output", dict(ECHO)))       # before the sort step
    assert emitted == []
    _enter(block)
    _enter(block, to="6")                                         # the sort step is left
    before = len(emitted)
    block.on_event(CoreEvent("block_output", dict(ECHO)))
    assert len(emitted) == before
    assert state.read("sortieren.json")["echo"] == []
    _enter(block)                                                 # back into the sort step
    block.on_event(CoreEvent("block_output", dict(ECHO)))
    assert len(emitted[-1].payload["echo"]) == 1


def test_a_capture_bullets_output_of_another_kind_is_no_echo(tmp_path):
    block, emitted, state = _sort_block(tmp_path)
    _enter(block)
    before = len(emitted)
    # the meeting-mode bullet shape: from capture-bullets, carries `text`, but is no echo
    block.on_event(CoreEvent("block_output", {
        "from": "capture-bullets", "kind": "bullet", "section": "verlauf",
        "text": "The round starts with the budget.", "topic_id": "", "turn": 3}))
    assert len(emitted) == before
    assert state.read("sortieren.json")["echo"] == []


def test_a_boolean_pair_is_stored_as_none(tmp_path):
    block, emitted, state = _sort_block(tmp_path)
    _enter(block)
    block.on_event(CoreEvent("block_output", {**ECHO, "pair": True}))
    assert emitted[-1].payload["echo"][0]["pair"] is None
    assert state.read("sortieren.json")["echo"][0]["pair"] is None
