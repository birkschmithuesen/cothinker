# CoThinker — tests for plugins/conversation_agent (issue #83)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/conversation_agent/tests/test_conversation_agent.py"""
from __future__ import annotations

from plugins.conversation_agent import ConversationAgentPlugin
from shared.agent import Event, FAILURE_MARKERS, FakeAgentPort
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore


class Clock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, by: float) -> None:
        self.now += by


class RecordingAgentPort(FakeAgentPort):
    """A `FakeAgentPort` that also records what it was asked to do --
    the briefing an `open_session` got, and the text of every turn."""

    def __init__(self) -> None:
        super().__init__()
        self.briefings: list[tuple[str, str]] = []
        self.turns: list[str] = []

    def open_session(self, context_id, briefing):
        self.briefings.append((context_id, briefing))
        return super().open_session(context_id, briefing)

    def send_turn(self, session, text, attachments=None, model=None):
        self.turns.append(text)
        yield from super().send_turn(session, text, attachments=attachments, model=model)


def make_plugin(tmp_path, config=None, clock=None):
    agent = RecordingAgentPort()
    emitted: list = []
    traced: list = []
    session = tmp_path / "session"
    session.mkdir(exist_ok=True)
    ctx = PluginContext(
        instance=None, session_dir=session,
        state=StateStore(session / ".blocks" / "conversation-agent"),
        agent=agent, llm=None, language="en", clock=clock or Clock(),
        emit=emitted.append, artefact=lambda name, text: None,
        trace=lambda event, fields: traced.append((event, dict(fields))))
    block = ConversationAgentPlugin()
    block.start(ctx, config or {})
    return block, agent, emitted, traced


def message_action(text: str) -> CoreEvent:
    return CoreEvent("action", {
        "intent_id": "chat-input", "kind": "message", "person": "p1",
        "payload": {"text": text}, "at": 0.0})


def utterance(speaker: str, text: str) -> CoreEvent:
    return CoreEvent("utterance", {"text": text, "speaker": speaker})


def test_message_action_sends_one_turn_with_phase_prompt(tmp_path):
    block, agent, _emitted, _traced = make_plugin(
        tmp_path, config={"prompt": "Phase goal: gather the scenes.", "entry_text": "Welcome."})
    assert agent.briefings == [
        (agent.opened[0].context_id, "Phase goal: gather the scenes.\n\nWelcome.")]
    events = block.on_event(message_action("What should we write next?"))
    assert agent.turns == ["What should we write next?"]
    assert len(events) == 1
    assert events[0].kind == "agent_reply"


def test_reply_streams_into_one_chat_intent(tmp_path):
    block, agent, emitted, _traced = make_plugin(tmp_path)
    agent.script("Tell me about the plan.", [
        Event(kind="text_delta", text="Here "),
        Event(kind="text_delta", text="is the plan."),
        Event(kind="done"),
    ])
    block.on_event(message_action("Tell me about the plan."))
    ids = {intent.id for intent in emitted}
    assert ids == {"chat:1"}
    assert emitted[-1].payload == {"role": "agent", "text": "Here is the plan.", "done": True}


def test_agent_reply_event_carries_turn_text_and_start_time(tmp_path):
    clock = Clock(500.0)
    block, agent, _emitted, _traced = make_plugin(tmp_path, clock=clock)
    agent.script("What next?", [Event(kind="text_delta", text="Try this."), Event(kind="done")])
    events = block.on_event(message_action("What next?"))
    assert len(events) == 1
    reply = events[0]
    assert reply.kind == "agent_reply"
    assert reply.payload["turn"] == "1"
    assert reply.payload["text"] == "Try this."
    assert reply.payload["started_at"] == 500.0
    assert reply.payload["failed"] is False


def test_failure_marker_text_counts_as_failed(tmp_path):
    block, agent, _emitted, _traced = make_plugin(tmp_path)
    marker = next(iter(FAILURE_MARKERS))
    agent.script("Do the thing.", [
        Event(kind="text_delta", text=f"Sorry, {marker} happened."),
        Event(kind="done"),
    ])
    events = block.on_event(message_action("Do the thing."))
    assert events[0].payload["failed"] is True


def test_discussion_below_threshold_is_not_sent(tmp_path):
    clock = Clock(1000.0)
    block, agent, emitted, _traced = make_plugin(tmp_path, clock=clock)
    clock.advance(200.0)
    events = block.on_event(utterance("Mia", "Just a short remark."))
    assert events == ()
    assert len(agent.opened) == 1
    assert emitted == []


def test_discussion_over_threshold_becomes_one_labelled_turn(tmp_path):
    clock = Clock(1000.0)
    block, agent, _emitted, _traced = make_plugin(tmp_path, clock=clock)
    clock.advance(100.0)
    long_text = "x" * 1300
    events = block.on_event(utterance("Mia", long_text))
    assert len(events) == 1
    assert events[0].kind == "agent_reply"
    assert "Mia: " in events[0].payload["text"]


def test_close_flushes_with_lower_threshold(tmp_path):
    clock = Clock(1000.0)
    block, agent, emitted, _traced = make_plugin(tmp_path, clock=clock)
    clock.advance(10.0)
    events = block.on_event(utterance("Noah", "x" * 160))
    assert events == ()
    block.stop()
    assert any(intent.payload.get("done") for intent in emitted)


def test_no_conversation_text_in_event_trace(tmp_path):
    secret = "the group's private material should never leak"
    block, agent, _emitted, traced = make_plugin(tmp_path)
    agent.script("say it", [Event(kind="text_delta", text=secret), Event(kind="done")])
    block.on_event(message_action("say it"))
    assert traced
    for event, fields in traced:
        assert secret not in event
        for value in fields.values():
            assert secret not in str(value)
