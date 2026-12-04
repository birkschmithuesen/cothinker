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
`blocks/export/__init__.py`'s module docstring); the golden-matching
tests call them directly with invented input, the way
`tests/test_write_text_long.py` calls `script.final_text` directly. The
block-level tests (artefact emission, PDF disabled) use a harness that
starts the block the way a session would.

python3 -m pytest -q tests/test_export.py
"""
from __future__ import annotations

import json
from pathlib import Path

from blocks.export import make_block, needs, pdf, script, transcripts
from gateway.block_host_wiring import _make_artefact
from shared.blocks import BlockContext
from shared.modules import CoreEvent, StateStore
from shared.surface import ViewIntent

GOLDEN = Path(__file__).resolve().parent / "golden" / "export"


def _load(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


class Harness:
    def __init__(self, tmp_path, **config):
        self.intents: list[ViewIntent] = []
        self.artefacts: dict[str, str] = {}
        ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                           agent=None, llm=None, language="en", clock=lambda: 0.0, emit=self.intents.append,
                           artefact=self.artefacts.__setitem__)
        self.block = make_block()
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
    assert offer.payload == {"artefact": "script-en.md", "kind": "script", "language": "en", "format": "md"}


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

    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                       agent=None, llm=None, language="en", clock=lambda: 0.0, emit=lambda intent: None,
                       artefact=_make_artefact(tmp_path, "export"))
    block = make_block()
    block.start(ctx, {"pdf": True})
    tools = {t.name: t.fn for t in block.tools()}

    result = tools["export_script"](language="en", format="pdf")
    assert result["ok"] is True, result
    name = result["data"]["artefact"]
    assert name == "script-en-pdf.md"
    written = tmp_path / "artefacts" / "export" / name
    assert written.exists()
    assert written.read_text(encoding="utf-8") == result["data"]["pdf_base64"]
