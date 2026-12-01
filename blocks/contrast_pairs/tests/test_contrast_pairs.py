# CoThinker — tests of blocks/contrast_pairs (issue #96)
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

    python3 -m pytest -q blocks/contrast_pairs/tests/test_contrast_pairs.py
"""
from __future__ import annotations

import json
from pathlib import Path

from blocks.contrast_pairs import dossier, sort, sort_themes, wall_themes

GOLDEN = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "contrast_pairs" / "golden"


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
