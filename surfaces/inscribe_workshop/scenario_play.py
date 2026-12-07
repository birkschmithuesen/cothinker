# CoThinker — surfaces/inscribe_workshop: play an instance's fixture scenario into a room
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Puts a fixture scenario's intents (`surfaces.external_display.scenario`) up to a cue into a
running `Room`, the way blocks would emit them, and the scenario's poster PNGs where the poster
block writes them (`<run>/tables/<nn>/artefacts/poster-<nn>.png`). For the design gate and tests."""
from __future__ import annotations


def play(room, scen, upto: str) -> None:
    ids = [p.id for p in room.template.phases]
    for nn, intents in scen.table_intents(ids, upto).items():
        if nn not in room.tables:
            continue
        table = room.table(nn)
        for intent in intents:
            if intent.id == f"poster:{nn}":
                data = scen.poster_bytes(nn)
                if data:
                    folder = table.dir / "artefacts"
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / f"poster-{nn}.png").write_bytes(data)
            room.inject(intent, nn)
    for intent in scen.room_intents(ids, upto):
        room.inject(intent)
