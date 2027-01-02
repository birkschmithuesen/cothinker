# CoThinker — plugins/characters/figures.py: character sheet tools (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`character_sheet`, `set_speaking_style`, `set_figure_source`: the only
tools through which the agent reads or changes a figure's character-sheet
data. Figure CREATION stays with piece-model's `add_figure`; this block
only attaches sheet data to a figure name the group already uses there --
ported from the logic half of the previous long-format application's
figure module (its button/UI half belongs to a surface, not here)."""
from __future__ import annotations

from typing import Sequence

from shared.modules import ToolSpec

from . import manner
from .store import CharactersStore


def _ok(data: dict, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "rev": None, "error": None}


def character_sheet(store: CharactersStore, figure: str) -> dict:
    return _ok(dict(store.entry(figure)))


def set_speaking_style(store: CharactersStore, figure: str, text: str,
                        scenes: list[int] | None = None) -> dict:
    changed = {}

    def mutate(entry: dict) -> None:
        if scenes:
            manner.note_scenes(entry, scenes)
        changed["did"] = manner.set_style(entry, text)

    entry = store.update_entry(figure, mutate)
    warnings = [] if changed["did"] else ["speaking style unchanged"]
    return _ok(dict(entry), warnings)


def set_figure_source(store: CharactersStore, figure: str, source: str) -> dict:
    def mutate(entry: dict) -> None:
        entry["source"] = (source or "").strip()

    entry = store.update_entry(figure, mutate)
    return _ok(dict(entry))


def make_tools(store: CharactersStore) -> Sequence[ToolSpec]:
    return [
        ToolSpec(
            "character_sheet",
            "A figure's character sheet: source, speaking style, language profile.",
            {"type": "object", "properties": {"figure": {"type": "string"}},
             "required": ["figure"]},
            lambda figure: character_sheet(store, figure),
            read_only=True),
        ToolSpec(
            "set_speaking_style",
            "Set a figure's speaking style; a real change marks its known scenes "
            "stale, never rewrites their text.",
            {"type": "object", "properties": {
                "figure": {"type": "string"},
                "text": {"type": "string"},
                "scenes": {"type": "array", "items": {"type": "integer"}}},
             "required": ["figure", "text"]},
            lambda figure, text, scenes=None: set_speaking_style(store, figure, text, scenes)),
        ToolSpec(
            "set_figure_source",
            "Set a figure's source, e.g. which interview or person it draws on.",
            {"type": "object", "properties": {
                "figure": {"type": "string"}, "source": {"type": "string"}},
             "required": ["figure", "source"]},
            lambda figure, source: set_figure_source(store, figure, source)),
    ]
