# CoThinker — blocks/piece_model/texts.py: scene text versions per language (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`save_scene_text` never overwrites a scene's text: it appends a new
version to `scene["text_versions"][language]`, each carrying its `source`
(the agent, a text run, a person pasting their own draft), and keeps
`scene["text"][language]` as the latest version for the gap list and the
existing structural views to read. A text written in the wrong language
for its field is not refused, only flagged -- `shared.language_guard`
leaves anything it cannot read as undecidable alone.

A save may carry `final=True` (a version a group accepted, per language):
the latest version of that language is then marked `"final": true` and
`scene["final"][language]` is set, without storing the same text twice; a
different text is stored as a new final version. Any later non-final save in
that language clears the scene's flag again. Without `final` nothing changes
for a stored version: its record stays `{"text", "source"}`.

Saving text is what a stale scene was waiting for, so it clears `stale`.
A save IS a text write: it goes through `PieceStore.update` tagged
`TEXT_RUN_SOURCE`, the same guard that already refuses a text run's own
write while another one is busy (`store.py`)."""
from __future__ import annotations

from shared.language_guard import matches_language
from shared.modules import ToolSpec

from .store import Busy, PieceStore, TEXT_RUN_SOURCE
from .structure import scene_by_id


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def save_scene_text(store: PieceStore, scene: int, language: str, text: str, source: str,
                    final: bool = False) -> dict:
    piece = store.read()
    if scene_by_id(piece, scene) is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))

    warnings: list[str] = []
    if not matches_language(text, language):
        warnings.append(f"mixed_language: text does not read as {language!r}")

    captured: dict = {}

    def mutate(working: dict) -> None:
        s = scene_by_id(working, scene)
        versions = s.setdefault("text_versions", {}).setdefault(language, [])
        if final and versions and versions[-1]["text"] == text:
            versions[-1]["final"] = True          # accepting the stored version: no duplicate
        else:
            versions.append({"text": text, "source": source, **({"final": True} if final else {})})
        s.setdefault("text", {})[language] = text
        if final:
            s.setdefault("final", {})[language] = True
        elif "final" in s:
            s["final"][language] = False
        if s.get("stale"):
            s["stale"] = False
        captured["scene"] = s

    try:
        updated = store.update("save_scene_text", TEXT_RUN_SOURCE, mutate)
    except Busy:
        return _refused("busy", piece.get("rev", 0))

    return {"ok": True, "data": {"scene": captured["scene"]}, "warnings": warnings,
            "rev": updated.get("rev", 0), "error": None}


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "save_scene_text",
            "Save a new text version for a scene in one language; refused while a text run is busy.",
            {"type": "object", "properties": {
                "scene": {"type": "integer"},
                "language": {"type": "string"},
                "text": {"type": "string"},
                "source": {"type": "string"},
                "final": {"type": "boolean"}},
             "required": ["scene", "language", "text", "source"]},
            lambda scene, language, text, source, final=False: save_scene_text(
                store, scene, language, text, source, final)),
    ]
