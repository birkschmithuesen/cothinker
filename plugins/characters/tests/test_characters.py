# CoThinker — tests for plugins/characters (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/characters/tests/test_characters.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.characters import profile, speakers
from plugins.characters.figures import character_sheet, set_figure_source, set_speaking_style
from plugins.characters.store import CharactersStore
from shared.modules import StateStore

GOLDEN_DIR = Path(__file__).resolve().parents[3] / "tests" / "golden" / "characters"


def make_store(tmp_path):
    return CharactersStore(StateStore(tmp_path / "characters"))


def load_golden(case: str) -> tuple[dict, dict]:
    input_data = json.loads((GOLDEN_DIR / f"{case}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN_DIR / f"{case}.expected.json").read_text(encoding="utf-8"))
    return input_data, expected


def test_character_sheet_combines_source_style_and_profile(tmp_path):
    store = make_store(tmp_path)

    set_figure_source(store, "Ada", "from the second interview")
    set_speaking_style(store, "Ada", "short, clipped sentences; trails off")

    def mutate(entry):
        entry["language_profile"] = {
            "profile": "trails off mid-thought",
            "quotes": ["I never finished anything I started."],
            "status": "ok",
        }
    store.update_entry("Ada", mutate)

    result = character_sheet(store, "Ada")
    assert result["ok"] is True
    assert result["data"]["name"] == "Ada"
    assert result["data"]["source"] == "from the second interview"
    assert result["data"]["speaking_style"] == "short, clipped sentences; trails off"
    assert result["data"]["language_profile"]["status"] == "ok"

    unknown = character_sheet(store, "Nobody")
    assert unknown["ok"] is True
    assert unknown["data"]["source"] == ""
    assert unknown["data"]["speaking_style"] == ""


def test_setting_speaking_style_marks_known_scenes_stale_without_rewriting_text(tmp_path):
    store = make_store(tmp_path)

    first = set_speaking_style(store, "Ben", "flat, factual, short replies", scenes=[1, 2, 3])
    assert first["ok"] is True
    assert first["data"]["stale_scenes"] == [1, 2, 3]
    assert "text" not in first["data"]
    assert "scene_text" not in first["data"]

    repeat = set_speaking_style(store, "Ben", "flat, factual, short replies")
    assert repeat["ok"] is True
    assert repeat["warnings"] == ["speaking style unchanged"]
    assert repeat["data"]["stale_scenes"] == [1, 2, 3]

    changed = set_speaking_style(store, "Ben", "warmer, longer sentences")
    assert changed["ok"] is True
    assert changed["warnings"] == []
    assert changed["data"]["stale_scenes"] == [1, 2, 3]
    assert changed["data"]["scenes"] == [1, 2, 3]


def test_figure_source_can_be_set_and_updated(tmp_path):
    store = make_store(tmp_path)

    first = set_figure_source(store, "Cleo", "interview 1")
    assert first["ok"] is True
    assert first["data"]["source"] == "interview 1"

    second = set_figure_source(store, "  cleo  ", "interview 3, reassigned by the group")
    assert second["ok"] is True
    assert second["data"]["source"] == "interview 3, reassigned by the group"
    assert character_sheet(store, "Cleo")["data"]["source"] == "interview 3, reassigned by the group"


def test_speaker_detection_matches_recorded_golden():
    input_data, expected = load_golden("speaker_detection")
    names = {n.lower() for n in input_data["names"]}
    result = speakers.count_scene(input_data["full_text"], names)
    assert result == expected


def test_language_profile_matches_recorded_golden():
    input_data, expected = load_golden("language_profile")
    result = profile.build_language_profile(input_data["transcript"], input_data["reply"])
    assert result == expected
