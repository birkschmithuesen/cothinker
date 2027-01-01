# CoThinker — tests for the final version of a scene text (issue #87)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_final_version.py"""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

from plugins.piece_model import PieceModelPlugin
from plugins.piece_model.events import PieceEvents
from plugins.piece_model.store import PieceStore
from plugins.piece_model.texts import MANUAL_SOURCE, save_manual_text, save_scene_text
from plugins.piece_model.tools_final import make_tools as final_tools
from plugins.piece_model.tools_read import read_piece
from plugins.write_text.long.finalize import finalize_text, text_counters
from shared.modules import CoreEvent, StateStore

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "golden" / "write_text" / "long"
STATES = REPO / "surfaces" / "inscribe_production" / "states.toml"


def make_store(tmp_path) -> PieceStore:
    store = PieceStore(StateStore(tmp_path / "piece"))
    store.update("fill", "agent", lambda p: p.update(scenes=[
        {"id": 1, "order": 1, "title": "Kitchen", "text": {}, "removed": False}]))
    return store


def scene_of(store: PieceStore) -> dict:
    return store.read()["scenes"][0]


def tool(store: PieceStore, name: str):
    return next(t for t in final_tools(store) if t.name == name).fn


def test_manual_edit_saved_as_group_manual_version_without_model_call(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Model draft.", "text_run")

    result = save_manual_text(store, 1, "en", "Word-exact change by the group.")

    assert result["ok"] is True
    versions = scene_of(store)["text_versions"]["en"]
    assert [v["source"] for v in versions] == ["text_run", MANUAL_SOURCE] == ["text_run", "group-manual"]
    assert scene_of(store)["text"]["en"] == "Word-exact change by the group."


def test_manual_text_never_overwritten_by_translation(tmp_path):
    store = make_store(tmp_path)
    save_manual_text(store, 1, "de", "Von Hand.")

    refused = save_scene_text(store, 1, "de", "Maschinell.", "translation")
    via_event = PieceEvents(store).on_event(CoreEvent("block_output", {
        "from": "write-text",
        "text": {"scene": 1, "language": "de", "text": "Neu vom Modell.", "source": "text_run"}}))

    assert refused["ok"] is False and refused["error"].startswith("manual_version")
    assert via_event[0].payload["text_refused"]["error"].startswith("manual_version")
    assert scene_of(store)["text"]["de"] == "Von Hand."
    assert len(scene_of(store)["text_versions"]["de"]) == 1
    # the group itself may edit again
    assert save_manual_text(store, 1, "de", "Wieder von Hand.")["ok"] is True
    assert scene_of(store)["text"]["de"] == "Wieder von Hand."


def test_edit_while_busy_returns_conflict_note(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Draft.", "text_run")
    store.set_busy(True)

    result = save_manual_text(store, 1, "en", "Typed while the run writes.")

    assert result["ok"] is False
    assert result["error"].startswith("conflict")
    assert result["data"]["note"]
    assert scene_of(store)["text"]["en"] == "Draft."

    store.set_busy(False)
    assert save_manual_text(store, 1, "en", "Typed after the run.")["ok"] is True


def test_agent_reads_manual_version_as_current(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Model draft.", "text_run")
    save_manual_text(store, 1, "en", "The group's own words.")

    block = PieceModelPlugin()
    ctx = type("Ctx", (), {"state": store._state, "instance": None, "language": "en"})()
    block.start(ctx, {})
    names = {t.name for t in block.tools()}
    assert {"finalize_version", "final_text_check"} <= names

    scene = read_piece(store, "full", scene=1)["data"]["scene"]
    assert scene["text"]["en"] == "The group's own words."
    assert scene["text_versions"]["en"][-1]["source"] == "group-manual"
    cards = PieceEvents(store).on_event(CoreEvent("block_output", {
        "from": "write-text",
        "text": {"scene": 1, "language": "de", "text": "Hallo.", "source": "text_run"}}))
    row = cards[0].payload["scene_cards"][0]
    assert row["text"]["en"] == "The group's own words."


def test_finalize_cleanup_matches_golden():
    source = json.loads((GOLDEN / "finalize.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / "finalize.expected.json").read_text(encoding="utf-8"))

    assert finalize_text(source["text"]) == expected["text"]
    assert text_counters(source["text"]) == expected["counters_before"]
    assert finalize_text(finalize_text(source["text"])) == expected["text"]      # idempotent


def test_final_text_check_counters_zero_after_finalize(tmp_path):
    store = make_store(tmp_path)
    dirty = json.loads((GOLDEN / "finalize.input.json").read_text(encoding="utf-8"))["text"]
    save_manual_text(store, 1, "en", dirty)

    before = tool(store, "final_text_check")(scene=1, language="en")
    assert before["ok"] is True and any(before["data"]["counters"].values())
    assert before["data"]["clean"] is False
    rev = store.read()["rev"]
    assert tool(store, "final_text_check")(scene=1, language="en")["rev"] == rev   # read-only

    done = tool(store, "finalize_version")(scene=1, language="en")
    assert done["ok"] is True

    after = tool(store, "final_text_check")(scene=1, language="en")
    assert after["data"]["counters"] == {k: 0 for k in before["data"]["counters"]}
    assert after["data"]["clean"] is True
    assert scene_of(store)["final"]["en"] is True
    assert scene_of(store)["text_versions"]["en"][-1]["source"] == "group-manual"


def test_edit_view_states_declared():
    doc = tomllib.loads(STATES.read_text(encoding="utf-8"))
    for lang in ("de", "en"):
        assert f"script-edit-{lang}" in doc["states"]


def test_scene_cards_query_is_answered_with_the_live_scenes_by_id(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Model draft.", "text_run")

    answer = PieceEvents(store).on_event(CoreEvent("block_output", {"scene_cards_query": {}}))

    assert len(answer) == 1 and answer[0].payload["from"] == "piece-model"
    assert "scene_cards" not in answer[0].payload       # no block may read a query as a change
    [card] = answer[0].payload["scene_rows"]
    assert card["id"] == 1 and card["text"]["en"] == "Model draft."


def _edit_action(payload) -> CoreEvent:
    return CoreEvent("action", {"intent_id": "edit:1:en", "kind": "edit", "payload": payload})


def test_manual_version_after_a_model_version_is_kept_against_a_translation(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Model draft.", "text_run")
    save_manual_text(store, 1, "en", "By hand.")           # the manual version is the second one

    refused = save_scene_text(store, 1, "en", "Machine translation.", "translation")

    assert refused["ok"] is False and refused["error"].startswith("manual_version")
    assert [v["source"] for v in scene_of(store)["text_versions"]["en"]] == ["text_run", MANUAL_SOURCE]
    assert scene_of(store)["text"]["en"] == "By hand."


def test_a_model_version_after_an_older_manual_one_is_the_latest_and_may_be_replaced(tmp_path):
    store = make_store(tmp_path)
    store.update("seed", "agent", lambda p: p["scenes"][0].update(text_versions={"en": [
        {"text": "By hand.", "source": MANUAL_SOURCE}, {"text": "Model later.", "source": "text_run"}]},
        text={"en": "Model later."}))

    saved = save_scene_text(store, 1, "en", "Newer model text.", "translation")

    assert saved["ok"] is True
    assert scene_of(store)["text"]["en"] == "Newer model text."
    assert [v["source"] for v in scene_of(store)["text_versions"]["en"]] == [
        MANUAL_SOURCE, "text_run", "translation"]


def test_edit_action_event_is_stored_as_a_group_manual_version(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Model draft.", "text_run")

    answer = PieceEvents(store).on_event(_edit_action({"scene": 1, "language": "en", "text": "Typed."}))

    assert [e.payload["from"] for e in answer] == ["piece-model"]
    [card] = answer[0].payload["scene_cards"]
    assert card["text"]["en"] == "Typed."
    assert scene_of(store)["text_versions"]["en"][-1] == {"text": "Typed.", "source": MANUAL_SOURCE}


def test_malformed_edit_action_payloads_are_ignored(tmp_path):
    store = make_store(tmp_path)
    rev = store.read()["rev"]
    events = PieceEvents(store)

    for bad in (None, "text", [1, "en", "x"], {"scene": "1", "language": "en", "text": "x"},
                {"scene": True, "language": "en", "text": "x"}, {"scene": 1, "language": 5, "text": "x"},
                {"scene": 1, "language": "en", "text": None}, {"scene": 1, "language": "en"}):
        assert list(events.on_event(_edit_action(bad))) == [], bad
    assert store.read()["rev"] == rev and "text_versions" not in scene_of(store)


def test_refused_edit_event_carries_the_conflict_note_for_a_busy_run(tmp_path):
    store = make_store(tmp_path)
    save_scene_text(store, 1, "en", "Draft.", "text_run")
    store.set_busy(True)

    [answer] = PieceEvents(store).on_event(_edit_action({"scene": 1, "language": "en", "text": "Typed."}))

    refused = answer.payload["text_refused"]
    assert refused["error"].startswith("conflict")
    assert refused["note"] and "text run" in refused["note"]
    assert scene_of(store)["text"]["en"] == "Draft."


def test_finalize_action_stores_the_final_version_with_clean_counters(tmp_path):
    # the production surface's Finalise button: an edit action flagged `finalize` (issue #405)
    store = make_store(tmp_path)
    save_manual_text(store, 1, "en", "1. KITCHEN\nA line.\n")
    events = PieceEvents(store).on_event(CoreEvent("action", {"kind": "edit", "payload": {
        "scene": 1, "language": "en", "finalize": True}}))
    assert [e.payload.get("from") for e in events] == ["piece-model"] and "scene_cards" in events[0].payload
    scene = scene_of(store)
    assert scene["final"]["en"] is True and scene["text_versions"]["en"][-1]["final"] is True
    check = tool(store, "final_text_check")(scene=1, language="en")
    assert check["data"]["clean"] is True and not any(check["data"]["counters"].values())


def test_finalize_action_is_refused_like_a_save_while_a_text_run_is_busy(tmp_path):
    from plugins.piece_model.texts import Busy
    store = make_store(tmp_path)
    save_manual_text(store, 1, "en", "A line.")
    store.update = lambda *a, **k: (_ for _ in ()).throw(Busy())
    events = PieceEvents(store).on_event(CoreEvent("action", {"kind": "edit", "payload": {
        "scene": 1, "language": "en", "finalize": True}}))
    refused = events[0].payload["text_refused"]
    assert refused["error"].startswith("conflict") and refused["note"]


def test_finalize_action_without_a_text_is_refused(tmp_path):
    store = make_store(tmp_path)
    events = PieceEvents(store).on_event(CoreEvent("action", {"kind": "edit", "payload": {
        "scene": 1, "language": "en", "finalize": True}}))
    assert events[0].payload["text_refused"]["error"].startswith("no_text")
