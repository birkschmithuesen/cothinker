# CoThinker — plugins/quote_station/: the station's per-group flow (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `quote-station` (issue #380, blocks 2-3; design spec Q9,
S§4.1, S§4.2, S§4.9).

A state machine over the phases choose -> name -> speak -> poster -> done,
driven by user actions and ticks. It never touches audio: it tells the host
to open a contribution (`recording` start) and to move the template's phase
(`advance`), and shows its state as the `station:state` status intent (shape:
`surfaces/contract/quote_wall.py::StationState`). State lives in memory: a
restart starts at `choose`, which is what a station does after a power cut."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext, PluginError
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from .flow import CREW_MAX_CHARS, check_questions, contribution_id, crew_name

BLOCK_ID = "quote-station"
STATE_INTENT = "station:state"
HOST = "quote-wall-host"
PICK = "quote-pick"


class QuoteStationPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._s: dict = {}
        self._n = 0
        self._since = 0.0
        self._cfg: dict = {}

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        try:
            questions = check_questions(config.get("questions"))
        except ValueError as exc:
            raise PluginError(f"quote-station: {exc}") from None
        self._ctx = ctx
        self._cfg = {"crew_max_chars": int(config.get("crew_max_chars", CREW_MAX_CHARS)),
                     "speak_s": int(config.get("speak_s", 180)),
                     "poster_s": int(config.get("poster_s", 20)),
                     "done_s": int(config.get("done_s", 8))}
        self._s = {"phase": "choose", "questions": questions, "question_id": None, "crew": "",
                   "crew_max_chars": self._cfg["crew_max_chars"], "contribution_id": None,
                   "recording": False, "speak_s": self._cfg["speak_s"], "started_at": None,
                   "paused": False, "paused_reason": None, "poster_state": "none", "poster": None}
        self._since = ctx.clock()
        self._emit()

    def stop(self) -> None:
        pass

    # -- dispatch -------------------------------------------------------------
    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "action":
            out = self._on_action(ev.payload)
        elif ev.kind == "tick":
            out = self._on_tick()
        elif ev.kind == "block_output" and ev.payload.get("from") == HOST:
            out = self._on_host(ev.payload)
        elif ev.kind == "block_output" and ev.payload.get("from") == PICK:
            out = self._on_pick(ev.payload)
        else:
            return ()
        if out is None:
            return ()
        self._emit()
        return tuple(CoreEvent("block_output", {"from": BLOCK_ID, **o}) for o in out)

    # -- actions ----------------------------------------------------------------
    def _on_action(self, a: Mapping) -> Optional[list]:
        intent, kind, payload = a.get("intent_id"), a.get("kind"), a.get("payload") or {}
        phase = self._s["phase"]
        if intent == "station:question" and kind == "choose" and phase == "choose":
            if payload.get("option") not in {q["id"] for q in self._s["questions"]}:
                return None
            self._s["question_id"] = payload["option"]
            return [self._go("name")]
        if intent == "station:crew" and kind == "edit" and phase == "name":
            try:
                self._s["crew"] = crew_name(payload.get("text", ""), self._cfg["crew_max_chars"])
            except ValueError as exc:
                self._trace("station_crew_rejected", reason=str(exc))
                return None
            return [self._go("speak")]
        if intent == "station:record" and kind == "tap" and phase == "speak":
            if payload.get("op") == "start" and not self._s["recording"] and not self._s["paused"]:
                return [self._start_recording()]
            if payload.get("op") == "stop" and self._s["recording"]:
                return self._stop_recording()
            return None
        if intent == "station:next" and kind == "tap" and phase in ("poster", "done"):
            return [self._go("done")] if phase == "poster" else [self._reset()]
        return None

    def _start_recording(self) -> dict:
        self._n += 1
        cid = contribution_id(self._ctx.clock(), self._n)
        question = next(q["text"] for q in self._s["questions"] if q["id"] == self._s["question_id"])
        self._s.update(contribution_id=cid, recording=True, started_at=self._ctx.clock(),
                       poster_state="none", poster=None)
        return {"recording": {"op": "start", "contribution_id": cid, "question_id": self._s["question_id"],
                              "question": question, "crew": self._s["crew"]}}

    def _stop_recording(self) -> list:
        self._s.update(recording=False, poster_state="pending")
        return [{"recording": {"op": "stop", "contribution_id": self._s["contribution_id"]}},
                self._go("poster")]

    # -- time -------------------------------------------------------------------
    def _on_tick(self) -> Optional[list]:
        now, s = self._ctx.clock(), self._s
        if s["phase"] == "speak" and s["recording"] and now - s["started_at"] >= self._cfg["speak_s"]:
            return self._stop_recording()
        if (s["phase"] == "poster" and s["poster_state"] in ("ready", "no_quote")
                and now - self._since >= self._cfg["poster_s"]):
            return [self._go("done")]
        if s["phase"] == "done" and now - self._since >= self._cfg["done_s"]:
            return [self._reset()]
        return None

    # -- host and quote-pick ------------------------------------------------------
    def _on_host(self, p: Mapping) -> Optional[list]:
        if isinstance(p.get("quota"), Mapping):
            if self._s["paused_reason"] == "closed":
                return []
            paused = p["quota"].get("state") == "paused"
            self._s.update(paused=paused, paused_reason="quota" if paused else None)
            return []
        if isinstance(p.get("closed"), Mapping):
            self._s.update(paused=True, paused_reason="closed")
            return []
        closed = p.get("contribution_closed")
        if isinstance(closed, Mapping) and closed.get("contribution_id") == self._s["contribution_id"]:
            return self._stop_recording() if self._s["recording"] else []
        return None

    def _on_pick(self, p: Mapping) -> Optional[list]:
        picked, none = p.get("quote_picked"), p.get("quote_none")
        hit = picked if isinstance(picked, Mapping) else none if isinstance(none, Mapping) else None
        if hit is None or hit.get("contribution_id") != self._s["contribution_id"]:
            return None
        if picked is hit:
            self._s.update(poster_state="ready", poster={"quote": picked.get("quote", ""),
                                                         "crew": picked.get("crew", ""),
                                                         "question": picked.get("question", "")})
        else:
            self._s.update(poster_state="no_quote", poster=None)
        self._since = self._ctx.clock()
        return []

    # -- helpers ----------------------------------------------------------------
    def _go(self, phase: str) -> dict:
        self._s["phase"] = phase
        self._since = self._ctx.clock()
        return {"advance": phase}

    def _reset(self) -> dict:
        self._s.update(question_id=None, crew="", contribution_id=None, recording=False,
                       started_at=None, poster_state="none", poster=None)
        return self._go("choose")

    def _emit(self) -> None:
        self._ctx.emit(ViewIntent(id=STATE_INTENT, block=BLOCK_ID, kind="status", audience="room",
                                  payload=dict(self._s, questions=[dict(q) for q in self._s["questions"]])))

    def _trace(self, event: str, **fields) -> None:
        if self._ctx.trace is not None:
            self._ctx.trace(event, fields)


def make_plugin() -> QuoteStationPlugin:
    return QuoteStationPlugin()
