# CoThinker — tests for plugins/piece_model cards, texts and follow-up (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_piece_model_cards_texts.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.piece_model.cards import confirm_scene_card, write_scene_card
from plugins.piece_model.store import PieceStore
from plugins.piece_model.texts import save_scene_text
from plugins.piece_model.tools_structure import revise_scene
from shared.modules import StateStore

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "plugins" / "piece_model" / "golden"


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


# --- texts handed over the event bus by write-text (final review fixes) ------------------------

def _text_event(**body):
    from shared.modules import CoreEvent
    return CoreEvent("block_output", {"from": "write-text", "text": {
        "scene": 1, "language": "en", "source": "write-text", **body}})


def test_final_save_marks_the_stored_version_without_a_duplicate(tmp_path):
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    save_scene_text(store, 1, "en", "ALICE: Where is the key?", "write-text")
    plain = store.read()["scenes"][0]
    assert plain["text_versions"]["en"] == [{"text": "ALICE: Where is the key?", "source": "write-text"}]
    assert "final" not in plain                                    # existing records are unchanged

    result = save_scene_text(store, 1, "en", "ALICE: Where is the key?", "write-text", final=True)
    scene = result["data"]["scene"]
    assert scene["text_versions"]["en"] == [{"text": "ALICE: Where is the key?", "source": "write-text",
                                             "final": True}]
    assert scene["final"] == {"en": True}

    save_scene_text(store, 1, "en", "ALICE: Who has the key?", "write-text")   # a revision opens it again
    scene = store.read()["scenes"][0]
    assert scene["final"] == {"en": False} and len(scene["text_versions"]["en"]) == 2
    assert scene["text_versions"]["en"][0]["final"] is True and "final" not in scene["text_versions"]["en"][1]

    other = save_scene_text(store, 1, "it", "ALICE: Dov'e la chiave?", "write-text", final=True)
    assert other["data"]["scene"]["text_versions"]["it"][0]["final"] is True      # a new final version
    assert other["data"]["scene"]["final"] == {"en": False, "it": True}


def test_piece_events_store_write_text_output(tmp_path):
    from plugins.piece_model.events import PieceEvents
    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    events = PieceEvents(store)

    out = events.on_event(_text_event(text="ALICE: Where is the key?"))
    assert store.read()["scenes"][0]["text"] == {"en": "ALICE: Where is the key?"}
    cards = out[0].payload["scene_cards"]
    assert out[0].payload["from"] == "piece-model" and cards[0]["id"] == 1 and cards[0]["order"] == 1
    events.on_event(_text_event(text="ALICE: Where is the key?", final=True))
    scene = store.read()["scenes"][0]
    assert len(scene["text_versions"]["en"]) == 1 and scene["final"] == {"en": True}

    refused = events.on_event(_text_event(scene=9, text="x"))
    assert refused[0].payload["text_refused"]["error"].startswith("unknown_scene")
    from shared.modules import CoreEvent
    assert events.on_event(CoreEvent("block_output", {"from": "someone-else", "text": {}})) == ()
    assert events.on_event(_text_event(text=3)) == ()                       # malformed: ignored


def test_write_text_output_reaches_the_piece_through_the_block_host(tmp_path):
    from plugins.piece_model.events import PieceEvents, scene_cards_event
    from plugins.write_text import make_plugin
    from shared.kernel import PLUGIN_API_VERSION, PluginContext, Kernel

    store = make_store(tmp_path)
    store.update("fill", "agent", fill_basic_scene)
    store.update("card", "agent", lambda p: p["scenes"][0].update(
        card_type="spoken", card_about="Alice confronts Bob.", points=["the key"], card_confirmed=True))

    class PiecePlugin:
        id, api_version = "piece-model", PLUGIN_API_VERSION

        def start(self, ctx, config): pass

        def stop(self): pass

        def on_event(self, ev):
            return PieceEvents(store).on_event(ev)

    llm = FakeLlm("ALICE: Where is the key?\nBOB: I never had it.")
    ctx = lambda block_id: PluginContext(  # noqa: E731
        instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks" / block_id), agent=None,
        llm=llm, language="en", clock=lambda: 0.0, emit=lambda intent: None, artefact=lambda n, t: None)
    host = Kernel([PiecePlugin(), make_plugin()], ctx_for=ctx)
    host.start({"write-text": {"mode": "long"}})
    host.dispatch(scene_cards_event(store))                       # the piece tells write-text its scenes

    written = host.call_tool("write_scene_text", {"scene": 1})
    assert written["ok"] is True and written["warnings"] == []
    scene = store.read()["scenes"][0]
    assert scene["text"] == {"en": "ALICE: Where is the key?\nBOB: I never had it."}
    assert scene["text_versions"]["en"][0]["source"] == "write-text"

    assert host.call_tool("accept_version", {"scene": 1, "language": "en"})["ok"] is True
    scene = store.read()["scenes"][0]
    assert len(scene["text_versions"]["en"]) == 1 and scene["final"] == {"en": True}   # marked, not duplicated
