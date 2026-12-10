# CoThinker — surfaces/external_display: the display answered from a recorded run (issue #382)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""What `create_router` needs from a display, answered from one checkpoint of a recorded
reference run, so the new pages draw the same data the previous pages drew. Port-only fields
come from the instance layout: `cue_milestones`, the cue's hint line and the grid-fade flag.
The recorded poster route `/wall/plakat/<nn>` becomes `/wall/poster/<nn>`, served as a
placeholder image (the reference posters stay private)."""
from __future__ import annotations

import re

from shared.surface import ViewIntent
from surfaces.external_display import render as rnd
from surfaces.external_display.display import cue_payload
from surfaces.external_display.layout import Layout

WALL_SOURCE = "wand.json"
OLD_POSTER = re.compile(r"^/wall/plakat/")
# The previous server named the introduction round's phase `vorstellen`; the page's timer table
# and the phase ranks know it as `introduce`. Without the mapping cue 1b has no master timer.
OLD_PHASE_KEYS = {"vorstellen": "introduce"}


class ReplayError(Exception):
    """A checkpoint the recording cannot draw."""


def _poster_src(poster):
    if isinstance(poster, dict) and isinstance(poster.get("src"), str):
        return {**poster, "src": OLD_POSTER.sub("/wall/poster/", poster["src"])}
    return poster


class RecordedDisplay:
    def __init__(self, bodies: dict, layout: Layout, *, poster_png: bytes, checkpoint: str = "") -> None:
        if not isinstance(bodies.get(WALL_SOURCE), dict):
            raise ReplayError(f"checkpoint {checkpoint!r}: no recorded wall state")
        self.layout, self._bodies, self._poster = layout, bodies, poster_png
        cue_body = {} if bodies.get("cue.json") is None else bodies["cue.json"]
        if not isinstance(cue_body, dict):
            raise ReplayError(f"checkpoint {checkpoint!r}: the recorded cue is not a JSON object")
        index = cue_body.get("index")
        if index is None:
            index = bodies[WALL_SOURCE].get("room_cue_index")
        if index is None:
            # The desk has written no cue pointer yet (the recorded run's first checkpoint):
            # the previous wall showed the room before the first cue.
            index = 0
        phases = list(layout.cues)
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(phases):
            raise ReplayError(f"checkpoint {checkpoint!r}: cue index {index!r} not in the layout's cue table")
        self._bar = [ViewIntent(id=rnd.PHASE_BAR, block="replay", kind="status", audience="room",
                                payload={"current": phases[index], "phases": [{"id": p} for p in phases]})]

    def wall_state(self) -> dict:
        state = dict(self._bodies[WALL_SOURCE])
        for key in ("phase_key", "master_timer_phase_key"):
            if state.get(key) in OLD_PHASE_KEYS:
                state[key] = OLD_PHASE_KEYS[state[key]]
        state.setdefault("cue_milestones", rnd.cue_state(self._bar, self.layout)["milestones"])
        state["groups"] = [dict(g, poster=_poster_src(g.get("poster"))) if isinstance(g, dict) else g
                           for g in state.get("groups") or []]
        fw = state.get("feedback_wall")
        if isinstance(fw, dict) and isinstance(fw.get("posters"), list):
            state["feedback_wall"] = {**fw, "posters": [_poster_src(p) for p in fw["posters"]]}
        return state

    def page_layout(self) -> dict:
        return self.layout.page_geometry()

    def cue(self) -> dict:
        return cue_payload(self._bar, self.layout)

    def room_mode(self) -> dict:
        body = dict(self._bodies.get("room_mode.json") or {"mode": "work"})
        if rnd.room_mode(self._bar, self.layout).get("grid_fade"):
            body["grid_fade"] = True
        return body

    def projection(self) -> dict:
        return {"timer": None, "graph": None, "status": [], "share": None, "now_ms": 0}

    def floor_seats(self) -> dict:
        return dict(self._bodies.get("seats.json") or {})

    def control(self) -> dict:
        return dict(self._bodies.get("control.json") or {})

    def seat_qr_gate(self) -> dict:
        return dict(self._bodies.get("seat_qr_gate.json") or {})

    def room_look(self) -> dict:
        return dict(self._bodies.get("room-look.json") or {})

    def poster_bytes(self, nn: str):
        return self._poster if re.fullmatch(r"\d{2}", nn or "") else None

    def start(self, person: str = "") -> None:
        return None
