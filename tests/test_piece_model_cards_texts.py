# CoThinker — tests for blocks/piece_model cards, texts and follow-up (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_piece_model_cards_texts.py"""
from __future__ import annotations

import json
from pathlib import Path

from blocks.piece_model.cards import confirm_scene_card, write_scene_card
from blocks.piece_model.store import PieceStore
from blocks.piece_model.texts import save_scene_text
from blocks.piece_model.tools_structure import revise_scene
from shared.modules import StateStore

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "blocks" / "piece_model" / "golden"


class FakeLlm:
    def __init__(self, reply: str) -> None:
        self.reply = reply

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        return self.reply


def make_store(tmp_path):
    return PieceStore(StateStore(tmp_path / "piece"))


def fill_basic_scene(piece):
    piece["cast"] = [{"id": 1, "name": "Alice", "role": "lead"}]
    piece["scenes"] = [
        {"id": 1, "order": 1, "phase": "setup", "title": "Kitchen Fight",
         "what_happens": "Alice and Bob argue about the missing key.",
         "place": "The Pantry", "cast_ids": [1], "form": "dialogue",
         "text": {}, "removed": False,
         "quotes_verified": ["Where is the key?", "I never had it."]},
    ]


def test_card_meta_follows_script_change(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    store.update("confirm", "agent", lambda p: p["scenes"][0].update(
        card_about="Alice confronts Bob.", card_confirmed=True))

    result = revise_scene(store, scene=1, what_happens="Alice finds the key herself.")
    assert result["ok"] is True

    scene = store.read()["scenes"][0]
    assert scene["card_confirmed"] is False
    assert scene["stale"] is True


def test_save_text_new_version_per_language(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)

    first = save_scene_text(store, scene=1, language="en", text="Draft one.", source="agent")
    assert first["ok"] is True
    second = save_scene_text(store, scene=1, language="en", text="Draft two.", source="agent")
    assert second["ok"] is True

    scene = store.read()["scenes"][0]
    assert [v["text"] for v in scene["text_versions"]["en"]] == ["Draft one.", "Draft two."]
    assert [v["source"] for v in scene["text_versions"]["en"]] == ["agent", "agent"]
    assert scene["text"]["en"] == "Draft two."


def test_mixed_languages_in_one_field_warns(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)

    result = save_scene_text(
        store, scene=1, language="de",
        text="We decided today that the project will not be continued in the old format.",
        source="agent")
    assert result["ok"] is True
    assert any("mixed_language" in w for w in result["warnings"])


def test_text_write_while_busy_refused(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    store.set_busy(True)

    result = save_scene_text(store, scene=1, language="en", text="Draft.", source="agent")
    assert result["ok"] is False
    assert result["error"] == "busy"

    scene = store.read()["scenes"][0]
    assert "text_versions" not in scene


def test_structure_change_after_text_marks_stale(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    store.update("make_stale", "agent", lambda p: p["scenes"][0].update(stale=True))

    saved = save_scene_text(store, scene=1, language="en", text="Fresh text.", source="agent")
    assert saved["ok"] is True
    assert store.read()["scenes"][0]["stale"] is False

    revised = revise_scene(store, scene=1, place="Garage")
    assert revised["ok"] is True
    assert store.read()["scenes"][0]["stale"] is True


def test_scene_card_matches_golden(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    golden = json.loads((GOLDEN_DIR / "scene_card.json").read_text(encoding="utf-8"))

    result = write_scene_card(store, FakeLlm(golden["reply"]), scene=1, language="en")
    assert result["ok"] is True

    scene = result["data"]["scene"]
    assert scene["card_about"] == golden["expected"]["card_about"]
    assert scene["points"] == golden["expected"]["points"]
    assert scene["card_quotes"] == golden["expected"]["card_quotes"]
    assert scene["card_confirmed"] is False


def test_card_quotes_only_from_verified_pool(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    reply = json.dumps({
        "card_about": "Alice confronts Bob.",
        "points": ["Alice accuses Bob."],
        "quotes": ["Where is the key?", "An invented line nobody said."],
    })

    result = write_scene_card(store, FakeLlm(reply), scene=1, language="en")
    assert result["ok"] is True
    assert result["data"]["scene"]["card_quotes"] == ["Where is the key?"]


def test_confirm_card_sets_confirmed(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)

    refused = confirm_scene_card(store, scene=1)
    assert refused["ok"] is False
    assert refused["error"] == "no_card"

    reply = json.dumps({"card_about": "Alice confronts Bob.", "points": [], "quotes": []})
    write_scene_card(store, FakeLlm(reply), scene=1, language="en")

    confirmed = confirm_scene_card(store, scene=1)
    assert confirmed["ok"] is True
    assert confirmed["data"]["scene"]["card_confirmed"] is True
