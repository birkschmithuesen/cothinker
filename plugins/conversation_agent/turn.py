# CoThinker — plugins/conversation_agent/turn.py: one turn over the Agent API
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Runs one turn against an open agent session: streams `text_delta` into
one `prompt` view intent (`chat:<turn>`), then returns the `agent_reply`
CoreEvent (ADR 0008 block output) the block hands to its caller.

A reply whose text carries a `shared.agent.FAILURE_MARKERS` marker counts
as failed even when the port's own terminal event was `done` -- the port
checks this too (`HermesApiAgentPort`), but `FakeAgentPort` does not, so
the check is repeated here rather than trusted to the port alone.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from shared.agent import FAILURE_MARKERS
from shared.modules import CoreEvent
from shared.surface import ViewIntent


@dataclass(frozen=True)
class TurnResult:
    event: CoreEvent
    duration_s: float


def run_turn(*, agent, session, text: str, turn_id: str, block_id: str,
             emit: Callable[[ViewIntent], None], clock: Callable[[], float]) -> TurnResult:
    started_at = clock()
    parts: list[str] = []
    failed = False

    def chat(done: bool) -> None:
        emit(ViewIntent(
            id=f"chat:{turn_id}", block=block_id, kind="prompt", audience="room",
            payload={"role": "agent", "text": "".join(parts), "done": done}))

    for event in agent.send_turn(session, text):
        if event.kind == "text_delta":
            parts.append(event.text)
            chat(done=False)
        elif event.kind == "failed":
            failed = True

    reply_text = "".join(parts)
    if any(marker in reply_text for marker in FAILURE_MARKERS):
        failed = True
    chat(done=True)
    return TurnResult(
        event=CoreEvent("agent_reply", {
            "turn": turn_id, "text": reply_text, "started_at": started_at, "failed": failed}),
        duration_s=clock() - started_at)
