# CoThinker — tests for the export block (issue #85)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `export` block: the stage script per language (Markdown, plain
text, PDF), the needs list and one transcript per recorded interview,
against the golden files under `tests/golden/export/`.

`script.render` and `needs`/`transcripts` are pure functions of a piece
dict / needs dict / interview dict (no cross-block live read exists yet
for a second-user block to pull the piece's title, cast or frame -- see
`plugins/export/__init__.py`'s module docstring); the golden-matching
tests call them directly with invented input, the way
`tests/test_write_text_long.py` calls `script.final_text` directly. The
block-level tests (artefact emission, PDF disabled) use a harness that
starts the block the way a session would.

python3 -m pytest -q tests/test_export.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.export import make_plugin, needs, pdf, script, transcripts
from gateway.block_host_wiring import _make_artefact
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.surface import ViewIntent

GOLDEN = Path(__file__).resolve().parent / "golden" / "export"


def _load(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


class Harness:
    def __init__(self, tmp_path, **config):
        self.intents: list[ViewIntent] = []
        self.artefacts: dict[str, str] = {}
        ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                           agent=None, llm=None, language="en", clock=lambda: 0.0, emit=self.intents.append,
                           artefact=self.artefacts.__setitem__)
        self.block = make_plugin()
        self.block.start(ctx, config)
        self.tools = {t.name: t.fn for t in self.block.tools()}

    def call(self, name: str, **args) -> dict:
        return self.tools[name](**args)

    def feed(self, **payload) -> None:
        self.block.on_event(CoreEvent("block_output", payload))


# --- 1 -----------------------------------------------------------------------------------------

def test_script_markdown_matches_golden():
    inp, expected = _load("script.input.json"), _load("script_markdown.expected.json")
    assert script.render(inp["piece"], inp["language"], "md") == expected["markdown"]


# --- 2 -----------------------------------------------------------------------------------------

def test_unwritten_scene_shows_placeholder():
    piece = {"title": "", "frame": {}, "cast": [],
             "scenes": [{"order": 1, "title": "Blank", "text": {}}]}
    rendered = script.render(piece, "en", "md")
    assert "## Scene 1: Blank" in rendered
    assert script.PLACEHOLDER in rendered
    piece["scenes"][0]["text"] = {"en": "   "}            # whitespace-only is still unwritten
    assert script.PLACEHOLDER in script.render(piece, "en", "md")


# --- 3 -----------------------------------------------------------------------------------------

def test_txt_matches_golden():
    inp, expected = _load("script.input.json"), _load("script_txt.expected.json")
    assert script.render(inp["piece"], inp["language"], "txt") == expected["text"]


# --- 4 -----------------------------------------------------------------------------------------

def test_pdf_disabled_returns_warning(tmp_path):
    h = Harness(tmp_path)                                  # pdf defaults to False
    result = h.call("export_script", language="en", format="pdf")
    assert result["ok"] is False
    assert result["error"] == "pdf_disabled"
    assert any(w.startswith("pdf_disabled") for w in result["warnings"])
    assert h.artefacts == {}                                # nothing was written


# --- 5 -----------------------------------------------------------------------------------------

def test_artefact_intent_offers_download(tmp_path):
    h = Harness(tmp_path)
    result = h.call("export_script", language="en", format="md")
    assert result["ok"] is True and result["data"]["artefact"] == "script-en.md"
    assert h.artefacts["script-en.md"] == result["data"]["text"]
    offers = [i for i in h.intents if i.kind == "artefact"]
    assert len(offers) == 1
    offer = offers[0]
    assert offer.id == "export:script:en:md" and offer.block == "export" and offer.audience == "room"
    assert offer.payload == {"name": "script-en.md", "artefact": "script-en.md", "kind": "script", "language": "en", "format": "md"}


# --- 6 -----------------------------------------------------------------------------------------

def test_needs_list_edit_and_export_match_golden(tmp_path):
    # a done item survives an edit of its section (the previous application's
    # ersetze_unerledigte_bedarf_punkte): only the unfinished items are replaced
    done_kept = needs.replace_unfinished(
        [{"text": "hammer", "done": True, "order": 0}, {"text": "nails", "done": False, "order": 1}],
        ["nails", "screws"])
    assert done_kept == [{"text": "hammer", "done": True, "order": 0},
                         {"text": "nails", "done": False, "order": 1},
                         {"text": "screws", "done": False, "order": 2}]

    h = Harness(tmp_path)
    added = h.call("set_needs", section="props", items=["rope", "lantern"])
    assert added["ok"] is True
    replaced = h.call("set_needs", section="props", items=["lantern", "flashlight"])
    assert replaced["ok"] is True and [i["text"] for i in replaced["data"]["items"]] == ["lantern", "flashlight"]
    h.call("set_needs", section="set", items=["two chairs"])
    h.call("set_needs", section="costume", items=[])
    bad = h.call("set_needs", section="lighting", items=["a lamp"])
    assert bad["ok"] is False and bad["error"].startswith("unknown_section")

    result = h.call("export_needs", language="en")
    expected = _load("needs.expected.json")
    assert result["ok"] is True and result["data"]["text"] == expected["markdown"]
    assert h.artefacts["needs-en.md"] == expected["markdown"]
    offers = [i for i in h.intents if i.kind == "artefact" and i.id == "export:needs:en"]
    assert len(offers) == 1


# --- 7 -----------------------------------------------------------------------------------------

def test_transcript_per_interview_matches_golden(tmp_path):
    h = Harness(tmp_path)
    h.feed(**{"from": "interview-round", "interview_ended": {
        "id": "iv-1", "name": "Morning chat", "segments": [
            {"speaker": "Ada", "text": "Tell me about the hall."},
            {"speaker": "Ben", "text": "It used to be a school."}]}})
    h.feed(**{"from": "interview-round", "interview_ended": {
        "id": "iv-2", "name": "Evening notes", "segments": [
            {"speaker": "Cleo", "text": "I remember the bells."}]}})

    result = h.call("export_transcripts")
    expected = _load("transcripts.expected.json")
    assert result["ok"] is True
    got = [{"id": t["id"], "name": t["name"], "text": t["text"]} for t in result["data"]["transcripts"]]
    assert got == expected["transcripts"]
    assert h.artefacts["transcript-iv-1.md"] == expected["transcripts"][0]["text"]
    assert h.artefacts["transcript-iv-2.md"] == expected["transcripts"][1]["text"]
    offers = {i.id for i in h.intents if i.kind == "artefact"}
    assert offers == {"export:transcript:iv-1", "export:transcript:iv-2"}

    import inspect
    assert "ctx.llm" not in inspect.getsource(transcripts)
    assert "llm" not in {name for name, _ in inspect.getmembers(transcripts) if not name.startswith("_")}


# --- 8 -----------------------------------------------------------------------------------------

def test_pdf_export_through_the_real_host_writer(tmp_path, monkeypatch):
    """`export_script(format="pdf")` through the real artefact writer wired
    in production (`gateway/block_host_wiring.py`'s `_make_artefact`),
    not the test harness's fake -- its `_ARTEFACT_NAME_RE` is what rejected
    the old hand-rolled name (issue #85 follow-up). `pdf.render_pdf` is
    stubbed so the test does not depend on a headless-Chromium install;
    only the artefact-name + real-writer path is under test here."""
    monkeypatch.setattr(pdf, "render_pdf", lambda title, text, **kw: b"%PDF-fake")

    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                       agent=None, llm=None, language="en", clock=lambda: 0.0, emit=lambda intent: None,
                       artefact=_make_artefact(tmp_path, "export"))
    block = make_plugin()
    block.start(ctx, {"pdf": True})
    tools = {t.name: t.fn for t in block.tools()}

    result = tools["export_script"](language="en", format="pdf")
    assert result["ok"] is True, result
    name = result["data"]["artefact"]
    assert name == "script-en-pdf.md"
    written = tmp_path / "artefacts" / "export" / name
    assert written.exists()
    assert written.read_text(encoding="utf-8") == result["data"]["pdf_base64"]


# --- 9: the live feed (issue #54 re-cut, finding D) -------------------------------------------------

def _scene_cards() -> list[dict]:
    return [
        {"order": 2, "title": "Harbour", "text": {"en": "Gulls cry.", "de": "Moewen schreien."}},
        {"order": 3, "title": "Cut scene", "text": {"en": "SHOULD NOT SHOW"}, "removed": True},
        {"order": 1, "title": "Arrival", "text": {"en": "A ship docks.", "de": "Ein Schiff legt an."}},
    ]


def test_scene_cards_from_piece_model_reach_the_exported_script(tmp_path):
    h = Harness(tmp_path)
    h.feed(**{"from": "piece-model", "scene_cards": _scene_cards()})
    en = h.call("export_script", language="en", format="md")["data"]["text"]
    assert "A ship docks." in en and "Gulls cry." in en
    assert en.index("Arrival") < en.index("Harbour")           # stage order, not feed order
    assert "Cut scene" not in en and "SHOULD NOT SHOW" not in en
    de = h.call("export_script", language="de", format="md")["data"]["text"]
    assert "Ein Schiff legt an." in de and "Moewen schreien." in de
    assert "SHOULD NOT SHOW" not in de
    # events from any other block are ignored
    h.feed(**{"from": "other", "scene_cards": [{"order": 9, "title": "Intruder", "text": {"en": "x"}}]})
    assert "Intruder" not in h.call("export_script", language="en", format="md")["data"]["text"]


def test_removed_scene_is_absent_from_render_and_from_the_stored_piece(tmp_path):
    piece = {"title": "", "frame": {}, "cast": [],
             "scenes": [{"order": 1, "title": "Kept", "text": {"en": "a"}},
                        {"order": 2, "title": "Gone", "text": {"en": "b"}, "removed": True}]}
    assert "Gone" not in script.render(piece, "en", "md")
    h = Harness(tmp_path)
    h.feed(**{"from": "piece-model", "scene_cards": _scene_cards()})
    stored = h.block._ctx.state.read("piece_cache.json")
    assert [s["title"] for s in stored["scenes"]] == ["Harbour", "Arrival"]


def test_needs_edit_action_changes_the_needs_list(tmp_path):
    h = Harness(tmp_path)
    h.block.on_event(CoreEvent("action", {"intent_id": "export:needs", "kind": "edit",
                                          "payload": {"section": "props", "items": ["rope", "lantern"]}}))
    text = h.call("export_needs", language="en")["data"]["text"]
    assert "rope" in text and "lantern" in text


def test_action_for_another_intent_changes_nothing(tmp_path):
    h = Harness(tmp_path)
    h.block.on_event(CoreEvent("action", {"intent_id": "export:other", "kind": "edit",
                                          "payload": {"section": "props", "items": ["rope"]}}))
    assert "rope" not in h.call("export_needs", language="en")["data"]["text"]


# --- 10: the download offer reaches the production surface (finding E) ------------------------------

def test_export_offer_is_a_link_the_production_surface_can_serve(tmp_path):
    """Through the real SessionRuntime writer and `page.artefact_links`: the
    offer lists a name, and the file exists where the surface's `files`
    route and `exists` check look (flat `artefacts/<name>`)."""
    from shared.session_runtime import RuntimeConfig, SessionRuntime
    from shared.templates import load_template
    from surfaces.inscribe_production import page

    template = load_template(Path(__file__).resolve().parents[1] / "templates" / "inscribe" / "template.toml",
                             format="production")
    seen: list[ViewIntent] = []
    rt = SessionRuntime(RuntimeConfig(template=template, session_dir=tmp_path / "session",
                                      group_dir=tmp_path / "group", language="en",
                                      log=lambda m: None, sink=seen.append))
    rt.start()
    block = rt.get("export")
    block.on_event(CoreEvent("block_output", {"from": "piece-model", "scene_cards": _scene_cards()}))
    assert block.export_script("en", "md")["ok"] is True
    assert block.export_needs("en")["ok"] is True

    flat = tmp_path / "session" / "artefacts"
    offers = [i for i in seen if i.kind == "artefact" and i.block == "export"]
    assert {i.id for i in offers} == {"export:script:en:md", "export:needs:en"}
    for offer in offers:
        links = page.artefact_links(offer, lambda n: (flat / n).is_file())
        assert links and (flat / links[0]).is_file(), offer
    assert (flat / "script-en.md").read_text(encoding="utf-8").startswith("# Script")
