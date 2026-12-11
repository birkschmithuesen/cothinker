# CoThinker — surfaces/inscribe_workshop: an instance's scripted speech for design-gate states
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`fixtures/workshop-speech.json` of an instance: per key, an ordered list of entries, each
going through one of the room's own entry points -- `final` through `Room.feed_final` (the
speech path), `intent` through `Room.inject` (what a block's emit does), `block_output` through
`Table.handle_block_output`. Model-made outputs (notes, confirmed terms) are carried as intents or
block outputs, because no model runs in the design gate. Separate from the display surface's
per-cue scenario (`surfaces/external_display/scenario.py`): this is ordered speech, keyed by state."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from shared.surface import ViewIntent

SPEECH = Path("fixtures") / "workshop-speech.json"
ENTRY_POINTS = ("final", "intent", "block_output")


@dataclass(frozen=True)
class SpeechFixture:
    entries: dict

    def play(self, room, key: str) -> None:
        if key not in self.entries:
            raise ValueError(f"speech fixture: no key {key!r}")
        for e in self.entries[key]:
            nn = e["table"]
            if "final" in e:
                room.feed_final(nn, e["final"])
            elif "intent" in e:
                i = e["intent"]
                room.inject(ViewIntent(id=i["id"], block=i.get("block", "fixture"),
                                       kind=i.get("kind", "status"),
                                       audience=i.get("audience", "room"),
                                       payload=i["payload"]), nn)
            else:
                room.table(nn).handle_block_output(e["block_output"])


def parse(data: object) -> SpeechFixture:
    if not isinstance(data, dict):
        raise ValueError("speech fixture: expected an object of key -> entry list")
    for key, entries in data.items():
        if not isinstance(entries, list):
            raise ValueError(f"speech fixture {key!r}: expected a list")
        for i, e in enumerate(entries):
            where = f"speech fixture {key!r}[{i}]"
            if not isinstance(e, dict) or not isinstance(e.get("table"), str):
                raise ValueError(f"{where}: needs a table")
            points = [p for p in ENTRY_POINTS if p in e]
            if len(points) != 1:
                raise ValueError(f"{where}: needs exactly one of {ENTRY_POINTS}")
            body = e[points[0]]
            if not isinstance(body, dict):
                raise ValueError(f"{where}: {points[0]} must be an object")
            if points[0] == "final" and not (isinstance(body.get("speaker"), str)
                                             and isinstance(body.get("text"), str)):
                raise ValueError(f"{where}: a final needs speaker and text")
            if points[0] == "intent" and not (isinstance(body.get("id"), str) and "payload" in body):
                raise ValueError(f"{where}: an intent needs id and payload")
            if points[0] == "block_output" and not isinstance(body.get("from"), str):
                raise ValueError(f"{where}: a block_output needs from")
    return SpeechFixture(entries=dict(data))


def load(instance) -> SpeechFixture | None:
    """None without an instance or without the file; a broken file raises."""
    if instance is None:
        return None
    path = Path(instance.root) / SPEECH
    if not path.is_file():
        return None
    return parse(json.loads(path.read_text(encoding="utf-8")))
