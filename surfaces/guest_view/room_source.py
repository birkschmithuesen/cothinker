# CoThinker — surfaces/guest_view/room_source.py: intents from a running workshop room (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`room_intents(room)`: the room's `phase:bar` and, per table, that table's own
`release:<nn>` record. Duck-typed over a running workshop room (nothing imported
from there), same pattern and lock order as the external display's room source;
a guest view fed this way is not registered in the room runtime's surfaces."""
from __future__ import annotations

import contextlib

from shared.surface import ViewIntent


def _board(runtime) -> list[ViewIntent]:
    if runtime is None:
        return []
    with getattr(runtime, "_lock", None) or contextlib.nullcontext():
        return list(runtime.intents.current())


def room_intents(room) -> list[ViewIntent]:
    out = [i for i in _board(getattr(room, "room_runtime", None)) if i.id == "phase:bar"]
    for nn, table in sorted(room.tables.items()):
        try:
            board = _board(getattr(table, "runtime", None))
        except Exception:  # noqa: BLE001 -- one broken table never blanks the page
            continue
        out.extend(i for i in board if i.id == f"release:{nn}")
    return out
