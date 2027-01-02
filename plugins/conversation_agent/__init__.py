# CoThinker — plugins/conversation_agent: the group's chat turn over the Agent API
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Conversation agent (issue #83): runs a group's conversation with the
agent over the shared Agent API seam (`shared/agent.py`).

One agent session per group: `start()` opens it, briefed with the current
phase's prompt and entry text from the block's own config (`prompt`,
`entry_text`). A typed turn (`action` with `kind="message"`) goes to the
agent one at a time; spoken discussion (`utterance`) is buffered
(`threshold.py`) and only sent once the brainstorm threshold is crossed,
as one labelled turn. A `phase` event's `prompt`/`entry_text` becomes a
new briefing note, folded into the next outgoing turn.

Every turn streams its reply into one `prompt` view intent (`chat:<turn>`)
and ends with an `agent_reply` CoreEvent a later block can audit
(grounding, the next issue) -- that event carries the reply text, the
event trace never does (`shared/events.py`'s no-text promise).

The agent's tools come from the session's MCP server (ADR 0005/E.0.6);
this block declares none of its own.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent

from .threshold import DiscussionBuffer
from .turn import run_turn

BLOCK_ID = "conversation-agent"


def _briefing(config: Mapping[str, object]) -> str:
    prompt = str(config.get("prompt") or "").strip()
    entry_text = str(config.get("entry_text") or "").strip()
    return "\n\n".join(part for part in (prompt, entry_text) if part)


class ConversationAgentPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._session = None
        self._buffer: Optional[DiscussionBuffer] = None
        self._pending_note = ""
        self._turn_n = 0

    # -- block contract ---------------------------------------------------
    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._turn_n = 0
        self._pending_note = ""
        self._buffer = DiscussionBuffer(last_injection_at=ctx.clock())
        if ctx.agent is not None:
            self._session = ctx.agent.open_session(str(ctx.session_dir), _briefing(config))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._ctx is None or self._session is None:
            return ()
        if ev.kind == "action":
            return self._on_action(ev.payload)
        if ev.kind == "utterance":
            return self._on_utterance(ev.payload)
        if ev.kind == "phase":
            self._on_phase(ev.payload)
        return ()

    def stop(self) -> None:
        if self._ctx is None or self._session is None or self._buffer is None:
            return
        if self._buffer.ready_on_close():
            self._run_turn(self._buffer.flush(self._ctx.clock()))
        self._ctx.agent.close(self._session)

    # -- events -------------------------------------------------------------
    def _on_action(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        if payload.get("kind") != "message":
            return ()
        text = str((payload.get("payload") or {}).get("text") or "").strip()
        if not text:
            return ()
        return self._run_turn(text)

    def _on_utterance(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        self._buffer.add(str(payload.get("speaker") or ""), str(payload.get("text") or ""))
        now = self._ctx.clock()
        if not self._buffer.ready(now):
            return ()
        return self._run_turn(self._buffer.flush(now))

    def _on_phase(self, payload: Mapping[str, object]) -> None:
        note = _briefing(payload)
        if note:
            self._pending_note = note

    # -- turns ----------------------------------------------------------------
    def _run_turn(self, text: str) -> Sequence[CoreEvent]:
        if self._pending_note:
            text = f"{self._pending_note}\n\n{text}"
            self._pending_note = ""
        self._turn_n += 1
        turn_id = str(self._turn_n)
        result = run_turn(
            agent=self._ctx.agent, session=self._session, text=text, turn_id=turn_id,
            block_id=self.id, emit=self._ctx.emit, clock=self._ctx.clock)
        self._trace("agent_reply", turn=turn_id,
                    outcome="failed" if result.event.payload["failed"] else "ok",
                    duration_s=result.duration_s, chars=len(result.event.payload["text"]))
        return (result.event,)

    def _trace(self, event: str, **fields: object) -> None:
        trace = self._ctx.trace if self._ctx is not None else None
        if trace is None:
            return
        try:
            trace(event, fields)
        except Exception:                  # noqa: BLE001 -- a trace failure never breaks a turn
            pass


def make_plugin() -> ConversationAgentPlugin:
    return ConversationAgentPlugin()
