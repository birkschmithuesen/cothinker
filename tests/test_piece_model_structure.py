# CoThinker — tests for plugins/piece_model structure tools (issue #70)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_piece_model_structure.py"""
from __future__ import annotations

from plugins.piece_model.store import PieceStore, live
from plugins.piece_model.tools_structure import (
    add_figure,
    add_scene,
    remove_item,
    reorder_scenes,
    revise_scene,
    set_frame,
    undo_last_change,
)
from shared.modules import StateStore


def make_store(tmp_path):
    return PieceStore(StateStore(tmp_path / "piece"))


def fill_sequence(piece):
    piece["cast"] = [{"id": 1, "name": "Alice", "role": "lead"}]
    piece["scenes"] = [
        {"id": 1, "order": 1, "phase": "setup", "title": "Kitchen Fight",
         "place": "The Pantry", "cast_ids": [1], "text": {"en": "They argue in The Pantry."}},
        {"id": 2, "order": 2, "phase": "development", "title": "Garden Talk",
         "place": "Garden", "cast_ids": [], "text": {"en": "She still thinks about The Pantry fight."}},
        {"id": 3, "order": 3, "phase": "resolution", "title": "Final Bow",
         "place": "Attic", "cast_ids": [], "text": {"en": "Nothing happens here at all."}},
    ]


def test_same_place_again_is_no_event(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)
    rev_before = store.read()["rev"]

    first = revise_scene(store, scene=1, place="The Pantry")
    assert first["ok"] is True
    assert first["rev"] == rev_before

    second = revise_scene(store, scene=1, place="the   pantry")
    assert second["ok"] is True
    assert second["rev"] == rev_before
    assert second["warnings"]


def test_place_change_marks_own_and_mentioning_scenes_stale_never_rewrites(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)
    before = store.read()
    text_before = {s["id"]: dict(s["text"]) for s in before["scenes"]}

    result = revise_scene(store, scene=1, place="Garage")
    assert result["ok"] is True
    assert result["rev"] > before["rev"]

    after = store.read()
    by_id = {s["id"]: s for s in after["scenes"]}
    assert by_id[1]["stale"] is True
    assert by_id[2]["stale"] is True
    assert "stale" not in by_id[3] or by_id[3]["stale"] is False
    for scene in after["scenes"]:
        assert scene["text"] == text_before[scene["id"]]


def test_cast_accepts_only_known_figures(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)

    added = add_scene(store, title="Brand New Twist", cast=["Nobody Known"])
    assert added["ok"] is False
    assert added["error"].startswith("unknown_figure: ")

    revised = revise_scene(store, scene=1, cast_extra=["Also Unknown"])
    assert revised["ok"] is False
    assert revised["error"].startswith("unknown_figure: ")


def test_add_figure_never_overwrites_description(tmp_path):
    store = make_store(tmp_path)

    first = add_figure(store, name="Bob", description="first description")
    assert first["ok"] is True

    second = add_figure(store, name="  bob  ", description="second description")
    assert second["ok"] is True

    piece = store.read()
    bob = next(c for c in piece["cast"] if c["name"].strip().lower() == "bob")
    assert bob["description"] == "first description"


def test_new_sequence_is_reconciled_not_replaced(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)

    updated = add_scene(store, title="The Kitchen Fight", what_happens="updated details")
    assert updated["ok"] is True
    assert updated["data"]["scene"]["id"] == 1
    assert updated["data"]["scene"]["what_happens"] == "updated details"

    added = add_scene(store, title="Brand New Twist")
    assert added["ok"] is True
    assert added["data"]["scene"]["title"] == "Brand New Twist"

    piece = store.read()
    titles = {s["title"] for s in live(piece)}
    assert "Garden Talk" in titles
    assert "Brand New Twist" in titles
    assert len(piece["scenes"]) == 4


def test_near_duplicate_scene_returns_existing_with_warning(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)

    result = add_scene(store, title="The Kitchen Fight")
    assert result["ok"] is True
    assert result["data"]["scene"]["id"] == 1
    assert result["warnings"]
    assert len(store.read()["scenes"]) == 3


def test_reorder_marks_header_stale(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)
    assert store.read().get("header_stale", False) is False

    result = reorder_scenes(store, order=[2, 1, 3])
    assert result["ok"] is True
    assert store.read()["header_stale"] is True


def test_frame_reset_replaces_and_is_recorded(tmp_path):
    store = make_store(tmp_path)

    set_result = set_frame(store, field="title", value="A Working Title")
    assert set_result["ok"] is True
    rev_after_set = set_result["rev"]

    reset_result = set_frame(store, field="title", value="")
    assert reset_result["ok"] is True
    assert reset_result["rev"] > rev_after_set

    piece = store.read()
    assert piece["frame"]["title"] == ""
    assert store.history_revs()


def test_undo_last_change_restores(tmp_path):
    store = make_store(tmp_path)
    set_frame(store, field="title", value="Alpha")
    rev_before_second = store.read()["rev"]
    set_frame(store, field="title", value="Beta")

    result = undo_last_change(store)
    assert result["ok"] is True
    assert result["rev"] > rev_before_second + 1
    assert store.read()["frame"]["title"] == "Alpha"


def test_remove_item_soft_deletes(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_sequence)

    result = remove_item(store, kind="scene", id=2)
    assert result["ok"] is True

    raw = store.read()
    assert any(s["id"] == 2 for s in raw["scenes"])
    assert 2 not in {s["id"] for s in live(raw)}

    again = remove_item(store, kind="scene", id=2)
    assert again["ok"] is True
    assert again["rev"] == result["rev"]
