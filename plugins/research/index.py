# CoThinker — plugins/research/index.py: the research material (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The block's one state file (`state.json` in the block's state folder):

    {"rev": int,
     "cards": [{"question", "url", "title", "claim", "evidence"}, ...]}

Every card already passed the verbatim check (`core_claims.select_claims`)
before it reaches `add_cards`; this module only stores it, with its source."""
from __future__ import annotations

from typing import Callable

from shared.modules import StateStore

STATE_FILE = "state.json"


def empty_state() -> dict:
    return {"rev": 0, "cards": []}


class Index:
    def __init__(self, state: StateStore) -> None:
        self._state = state

    def read(self) -> dict:
        data = self._state.read(STATE_FILE)
        return data if data else empty_state()

    def update(self, fn: Callable[[dict], object]) -> dict:
        """Read-modify-write under the store lock; `fn` mutates the state in
        place, `rev` goes up by one afterwards unless `fn` returns False
        (nothing changed)."""
        def mutate(current: dict) -> dict:
            state = current if current else empty_state()
            if fn(state) is not False:
                state["rev"] = state.get("rev", 0) + 1
            return state

        return self._state.update(STATE_FILE, mutate)

    def add_cards(self, question: str, cards: list) -> dict:
        """Stores `cards` (each already carrying its source `url`) as
        material of `question`. A call with no cards is a no-op revision."""
        def change(state: dict) -> bool:
            for card in cards:
                state["cards"].append({"question": question, **card})
            return bool(cards)

        return self.update(change)
