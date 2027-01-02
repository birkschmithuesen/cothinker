# CoThinker — plugins/piece_model/tools_final.py: finalise a scene text (issue #87)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`finalize_version(scene, language)` cleans the current text of a language
deterministically (write-text's `finalize_text`, no model) and stores it as the
group's own final version; `final_text_check(scene, language)` is read-only and
returns the counters of what a final text must not carry (all 0 when it is clean).
The pure clean-up functions come from write-text (the one allowed exception in
`tests/test_import_boundaries.py`); `scene` is the scene id, as for `save_scene_text`."""
from __future__ import annotations

from plugins.write_text.long.finalize import finalize_text, text_counters
from shared.modules import ToolSpec

from .store import PieceStore
from .structure import scene_by_id
from .texts import final_version


def final_text_check(store: PieceStore, scene: int, language: str) -> dict:
    piece = store.read()
    row = scene_by_id(piece, scene)
    rev = piece.get("rev", 0)
    if row is None:
        return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": f"unknown_scene: {scene}"}
    counters = text_counters((row.get("text") or {}).get(language) or "")
    return {"ok": True, "data": {"counters": counters, "clean": not any(counters.values())},
            "warnings": [], "rev": rev, "error": None}


def finalize_scene_text(store: PieceStore, scene: int, language: str) -> dict:
    """The deterministic final version of one scene text (the tool and the surface's Finalise
    action share it)."""
    return final_version(store, scene, language, finalize_text)


def make_tools(store: PieceStore) -> list[ToolSpec]:
    params = {"type": "object", "properties": {"scene": {"type": "integer"},
                                               "language": {"type": "string"}},
              "required": ["scene", "language"]}
    return [
        ToolSpec(
            "finalize_version",
            "Clean the current text of one language for the final version (no open markers, quote "
            "boxes or interview numbers as plain text, no numbered beats or header blocks) and "
            "mark it final.",
            params,
            lambda scene, language: finalize_scene_text(store, scene, language)),
        ToolSpec(
            "final_text_check",
            "Count what a final text must not carry (open markers, quote boxes, interview "
            "numbers, numbered beats, header blocks); read-only.",
            params,
            lambda scene, language: final_text_check(store, scene, language),
            read_only=True),
    ]
