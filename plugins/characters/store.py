# CoThinker — plugins/characters/store.py: CharactersStore (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`CharactersStore`: the characters block's own state, one entry per
figure name. It never holds scene text and never writes the piece: a
figure's canonical cast entry stays with piece-model (`add_figure`); this
store only carries what this block adds alongside it (source, speaking
style, language profile, and which scenes are known to be stale after a
speaking-style change)."""
from __future__ import annotations

from typing import Callable

from shared.modules import StateStore

CHARACTERS_FILE = "characters.json"


def empty_entry(name: str) -> dict:
    return {
        "name": name,
        "source": "",
        "speaking_style": "",
        "language_profile": {"profile": None, "quotes": [], "status": ""},
        "scenes": [],
        "stale_scenes": [],
    }


def _key(name: str) -> str:
    return " ".join(str(name or "").split()).strip().lower()


class CharactersStore:
    def __init__(self, state: StateStore) -> None:
        self._state = state

    def read(self) -> dict:
        data = self._state.read(CHARACTERS_FILE)
        return data if data else {"figures": {}}

    def entry(self, name: str) -> dict:
        figures = self.read().get("figures", {})
        return figures.get(_key(name), empty_entry(name))

    def update_entry(self, name: str, fn: Callable[[dict], None]) -> dict:
        key = _key(name)

        def mutate(current: dict) -> dict:
            data = current if current else {"figures": {}}
            figures = data.setdefault("figures", {})
            entry = figures.get(key) or empty_entry(name)
            fn(entry)
            figures[key] = entry
            return data

        data = self._state.update(CHARACTERS_FILE, mutate)
        return data["figures"][key]
