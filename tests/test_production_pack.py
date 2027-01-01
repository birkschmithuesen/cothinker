# CoThinker — tests for the export block's production pack
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The production pack: a video/sound/light cue list per scene, the consent
text taken only from the instance's content (left out and named as missing
when absent), and a needs list derived from the confirmed scene cards. All
data here is invented.

python3 -m pytest -q tests/test_production_pack.py
"""
from __future__ import annotations

from plugins.export import make_plugin
from plugins.piece_model.events import scene_cards_event
from plugins.piece_model.store import PieceStore
from plugins.piece_model.tools_structure import add_scene, revise_scene
from shared.kernel import PluginContext
from shared.instance import InstanceConfig
from shared.modules import CoreEvent, StateStore
from shared.surface import ViewIntent


def _instance(root):
    return InstanceConfig(name="example", root=root, timezone="UTC", languages=("en",),
                          app_format="", poster_format="")


class Harness:
    def __init__(self, tmp_path, instance=None):
        self.intents: list[ViewIntent] = []
        self.files: dict[str, str] = {}
        ctx = PluginContext(instance=instance, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                           agent=None, llm=None, language="en", clock=lambda: 0.0, emit=self.intents.append,
                           artefact=self.files.__setitem__)
        self.block = make_plugin()
        self.block.start(ctx, {})
        self.tools = {t.name: t.fn for t in self.block.tools()}

    def feed_scenes(self, rows) -> None:
        self.block.on_event(CoreEvent("block_output", {"from": "piece-model", "scene_cards": rows}))


def _row(id, title, **fields):
    return {"id": id, "order": id, "title": title, "text": {}, "card_confirmed": False, **fields}


def test_cues_are_set_per_scene_without_unconfirming_the_card(tmp_path):
    store = PieceStore(StateStore(tmp_path / ".piece"))
    add_scene(store, "Harbour", place="the quay")
    store.update("t", "agent", lambda p: p["scenes"][0].update(card_about="x", card_confirmed=True))
    result = revise_scene(store, 1, cues={"video": "loop of waves", "light": "cold blue"})
    assert result["ok"] and result["data"]["scene"]["cues"] == {"video": "loop of waves", "light": "cold blue"}
    assert store.read()["scenes"][0]["card_confirmed"] is True
    assert not revise_scene(store, 1, cues={"smell": "tar"})["ok"]


def test_scene_cards_event_carries_the_cues(tmp_path):
    store = PieceStore(StateStore(tmp_path / ".piece"))
    add_scene(store, "Harbour", place="the quay")
    revise_scene(store, 1, cues={"sound": "gulls"})
    row = scene_cards_event(store).payload["scene_cards"][0]
    assert row["cues"] == {"sound": "gulls"} and row["place"] == "the quay"


def test_cue_list_has_one_block_per_live_scene_in_order(tmp_path):
    h = Harness(tmp_path)
    h.feed_scenes([_row(2, "Storm", cues={"light": "flash"}), _row(1, "Harbour", cues={"video": "waves", "sound": "gulls"}),
                   {**_row(3, "Cut"), "removed": True}])
    out = h.tools["export_production_pack"](language="en")
    text = h.files["cues-en.md"]
    assert text.index("Harbour") < text.index("Storm") and "Cut" not in text
    assert "- Video: waves" in text and "- Sound: gulls" in text and "- Light: -" in text
    assert "cues-en.md" in out["data"]["artefacts"]


def test_consent_text_comes_only_from_instance_content(tmp_path):
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "consent.en.md").write_text("Invented example consent line.\n", encoding="utf-8")
    h = Harness(tmp_path / "sess", instance=_instance(tmp_path))
    out = h.tools["export_production_pack"](language="en")
    assert h.files["consent-en.md"] == "Invented example consent line.\n"
    assert out["data"]["missing"] == [] and "consent-en.md" in out["data"]["artefacts"]


def test_absent_consent_is_left_out_and_named_as_missing(tmp_path):
    h = Harness(tmp_path / "sess", instance=_instance(tmp_path))
    out = h.tools["export_production_pack"](language="en")
    assert "consent-en.md" not in h.files and "consent-en.md" not in out["data"]["artefacts"]
    assert out["data"]["missing"] == ["consent"]
    assert any("consent" in w for w in out["warnings"])
    assert Harness(tmp_path / "s2").tools["export_production_pack"](language="en")["data"]["missing"] == ["consent"]


def test_needs_are_derived_from_confirmed_cards_only_and_deterministically(tmp_path):
    rows = [_row(2, "Storm", place="the deck", card_confirmed=True, cues={"light": "flash"}),
            _row(1, "Harbour", place="the quay", card_confirmed=True, cues={"video": "waves", "sound": "gulls"}),
            _row(3, "Draft", place="a cellar", cues={"video": "fog"})]
    texts = []
    for name in ("a", "b"):
        h = Harness(tmp_path / name)
        h.tools["set_needs"](section="props", items=["a rope"])
        h.feed_scenes(rows)
        h.feed_scenes(list(reversed(rows)))
        h.tools["export_production_pack"](language="en")
        texts.append(h.files["needs-en.md"])
    assert texts[0] == texts[1]
    text = texts[0]
    assert "a rope" in text and "the quay" in text and "the deck" in text and "a cellar" not in text
    assert "fog" not in text and text.index("the quay") < text.index("the deck")
    assert "Video: waves (Harbour)" in text and "Light: flash (Storm)" in text


def _section(text: str, heading: str) -> str:
    """The body of one `## heading` section of a rendered needs list."""
    body = text.split(f"## {heading}\n", 1)[1]
    return body.split("\n## ", 1)[0]


def test_blank_consent_file_counts_as_absent(tmp_path):
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "consent.en.md").write_text("  \n\t\n", encoding="utf-8")
    h = Harness(tmp_path / "sess", instance=_instance(tmp_path))
    out = h.tools["export_production_pack"](language="en")
    assert out["data"]["missing"] == ["consent"]
    assert "consent-en.md" not in h.files and "consent-en.md" not in out["data"]["artefacts"]


def test_a_place_shared_by_scenes_appears_once_under_set(tmp_path):
    from plugins.export.needs import derive
    rows = [_row(1, "Arrival", place="the quay", card_confirmed=True),
            _row(2, "Departure", place="the quay", card_confirmed=True)]
    assert derive(rows)["set"] == ["the quay"]
    h = Harness(tmp_path)
    h.feed_scenes(rows)
    h.tools["export_production_pack"](language="en")
    assert _section(h.files["needs-en.md"], "Set").count("the quay") == 1


def test_cues_land_under_technology_and_places_under_set(tmp_path):
    h = Harness(tmp_path)
    h.feed_scenes([_row(1, "Harbour", place="the quay", card_confirmed=True,
                        cues={"video": "waves", "sound": "gulls"})])
    h.tools["export_production_pack"](language="en")
    text = h.files["needs-en.md"]
    tech, set_ = _section(text, "Technology"), _section(text, "Set")
    assert "Video: waves (Harbour)" in tech and "Sound: gulls (Harbour)" in tech
    assert "waves" not in set_ and "gulls" not in set_
    assert "the quay" in set_ and "the quay" not in tech


def test_cues_merge_per_kind_and_an_empty_string_clears_one(tmp_path):
    store = PieceStore(StateStore(tmp_path / ".piece"))
    add_scene(store, "Harbour")
    revise_scene(store, 1, cues={"video": "waves"})
    result = revise_scene(store, 1, cues={"sound": "gulls"})
    assert result["data"]["scene"]["cues"] == {"video": "waves", "sound": "gulls"}
    result = revise_scene(store, 1, cues={"video": ""})
    assert result["data"]["scene"]["cues"] == {"sound": "gulls"}
    assert store.read()["scenes"][0]["cues"] == {"sound": "gulls"}


def test_cue_render_skips_removed_scenes_on_its_own():
    from plugins.export import cues
    text = cues.render([_row(1, "Kept"), {**_row(2, "Gone"), "removed": True}], "en")
    assert "Kept" in text and "Gone" not in text


def _piece_and_export(tmp_path):
    """The real path: piece-model block + export block on one BlockHost, no fed scene rows."""
    from plugins.piece_model import make_plugin as make_piece
    from shared.kernel import Kernel
    files: dict[str, str] = {}

    def ctx(block_id):
        return PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / block_id),
                            agent=None, llm=None, language="en", clock=lambda: 0.0,
                            emit=lambda intent: None, artefact=files.__setitem__)

    piece = make_piece()
    host = Kernel([piece, make_plugin()], ctx_for=ctx)
    host.start({})
    return host, piece, files


def test_a_cue_set_after_the_last_text_save_reaches_the_cue_file(tmp_path):
    host, piece, files = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "Harbour", "place": "the quay"})["ok"]
    host.dispatch(scene_cards_event(piece._store))          # as at the last text save
    assert host.call_tool("revise_scene", {"scene": 1, "cues": {"video": "waves"}})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "- Video: waves" in files["cues-en.md"]


def test_a_card_confirmed_after_the_last_text_save_reaches_the_needs_file(tmp_path):
    from plugins.piece_model.cards import confirm_scene_card
    host, piece, files = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "Harbour", "place": "the quay"})["ok"]
    piece._store.update("t", "agent", lambda p: p["scenes"][0].update(card_about="x"))
    host.dispatch(scene_cards_event(piece._store))          # as at the last text save: unconfirmed
    assert confirm_scene_card(piece._store, 1)["ok"]
    # confirm_scene_card is not a registered block tool; announce it the way BlockHost.call_tool does
    host.dispatch(CoreEvent("block_output", {"from": "piece-model",
                                             "tool_call": {"tool": "confirm_scene_card", "rev": 3}}))
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "the quay" in _section(files["needs-en.md"], "Set")


def test_confirming_through_the_registered_tool_refreshes_the_needs_file(tmp_path):
    host, piece, files = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "Harbour", "place": "the quay"})["ok"]
    piece._store.update("t", "agent", lambda p: p["scenes"][0].update(card_about="x"))
    host.dispatch(scene_cards_event(piece._store))          # as at the last text save: unconfirmed
    assert "confirm_scene_card" in {t.name for t in piece.tools()}
    assert host.call_tool("confirm_scene_card", {"scene": 1})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "the quay" in _section(files["needs-en.md"], "Set")


def test_confirm_re_emits_scene_cards_and_a_query_still_gets_scene_rows(tmp_path):
    host, piece, _ = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "Harbour", "place": "the quay"})["ok"]
    piece._store.update("t", "agent", lambda p: p["scenes"][0].update(card_about="x"))
    tool = next(t for t in piece.tools() if t.name == "confirm_scene_card")
    assert tool.fn(scene=1)["ok"]
    out = piece.on_event(CoreEvent("block_output", {"from": "piece-model",
                                                    "tool_call": {"tool": "confirm_scene_card"}}))
    assert out[0].payload["scene_cards"][0]["card_confirmed"] is True
    out = piece.on_event(CoreEvent("block_output", {"from": "surface", "scene_cards_query": True}))
    assert "scene_rows" in out[0].payload and "scene_cards" not in out[0].payload


def _two_scene_pack(tmp_path):
    """Two confirmed scenes with places and video cues, exported once, on the real BlockHost path."""
    host, piece, files = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "First", "place": "the quay"})["ok"]
    assert host.call_tool("add_scene", {"title": "Second", "place": "the square"})["ok"]
    for n in (1, 2):
        piece._store.update("t", "agent", lambda p, n=n: p["scenes"][n - 1].update(card_about="x"))
        assert host.call_tool("confirm_scene_card", {"scene": n})["ok"]
        assert host.call_tool("revise_scene", {"scene": n, "cues": {"video": f"clip {n}"}})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    return host, piece, files


def test_remove_item_refreshes_the_cue_and_needs_files(tmp_path):
    host, piece, files = _two_scene_pack(tmp_path)
    assert "## 2. Second" in files["cues-en.md"]
    assert host.call_tool("remove_item", {"kind": "scene", "id": 2})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "Second" not in files["cues-en.md"]
    assert "the square" not in _section(files["needs-en.md"], "Set")


def test_reorder_scenes_refreshes_the_cue_order(tmp_path):
    host, piece, files = _two_scene_pack(tmp_path)
    assert host.call_tool("reorder_scenes", {"order": [2, 1]})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    cues = files["cues-en.md"]
    assert cues.index("Second") < cues.index("First")


def test_undo_last_change_refreshes_the_cue_file(tmp_path):
    host, piece, files = _two_scene_pack(tmp_path)
    assert host.call_tool("revise_scene", {"scene": 1, "cues": {"video": "waves"}})["ok"]
    assert host.call_tool("undo_last_change", {})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "waves" not in files["cues-en.md"]
    assert "- Video: clip 1" in files["cues-en.md"]


def test_add_scene_alone_reaches_the_cue_file(tmp_path):
    host, piece, files = _piece_and_export(tmp_path)
    assert host.call_tool("add_scene", {"title": "Harbour", "place": "the quay"})["ok"]
    assert host.call_tool("export_production_pack", {"language": "en"})["ok"]
    assert "(no scenes yet)" not in files["cues-en.md"]
    assert "Harbour" in files["cues-en.md"]
