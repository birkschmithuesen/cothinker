# CoThinker — level-3 test: a wake order never becomes the topic
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""ADR 0022 level 3: a transcript in which a wake order follows a topic
change runs through the real block host, the real decisions block (with a
scripted decider backend) and the real `topics` block, with `titles` ON.

The Reflect template ships `titles = false`; this test switches it on for
its own session only (`block_configs`), so the shipped default is untouched.
The decider here answers "new topic" for EVERY block, as a model does for a
spoken order: the topic feed must still skip the order block and everything
inside an open call window.

    python3 -m pytest -q tests/test_wake_order_not_topic.py
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from plugins.decisions_tasks_questions import BLOCK_ID, DecisionsPlugin
import plugins.decisions_tasks_questions.decide as d
from plugins.topics import TopicsPlugin
from gateway import block_host_wiring as bhw
from gateway import consumer
from gateway import stage_state as ss
from gateway.stage_surface import StageSurface
from shared.plugin_registry import load_from
from shared.events import EventLog

WALL = datetime(2026, 11, 24, 19, 30, 0)
TOPIC_BLOCK = "Wir wechseln jetzt zum Thema Raumkosten und wollen die Miete der Werkstatt klaeren."
ORDER_BLOCK = "Robo schreib bitte eine Zusammenfassung der Raumkosten in das Protokoll."
WAKE_PHRASE = "Robo schreib bitte"


def _always_new_topic(snap, questions=None, *, backend=None):
    answers = [{"question_id": "neues_thema", "p": 0.95, "confidence": 0.9, "ms": 1.0}]
    return d.Result(answers=answers, backend="fake")


class FakeTitler:
    def __init__(self, on_title, on_fail):
        self.requests = []

    def request(self, entry_id, provisional, block, previous=""):
        self.requests.append((entry_id, provisional, block))
        return True

    def stop(self):
        pass


class Session:
    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.titlers: list[FakeTitler] = []
        self.intents: list = []
        state = ss.StageState(now=time.monotonic, clock=lambda: WALL)
        writer = consumer.StageWriter(
            tmp, state, log=lambda *a: None, proposals=tmp / "vorschlag.jsonl",
            events=EventLog(tmp / "stage-events.jsonl"))
        writer.protocol = object()
        surface = StageSurface(writer, state, lambda *a: None)

        def sink(intent) -> None:
            self.intents.append(intent)
            surface.render([intent])

        def make_topics() -> TopicsPlugin:
            def factory(on_title, on_fail):
                self.titlers.append(FakeTitler(on_title, on_fail))
                return self.titlers[-1]
            return TopicsPlugin(titler_factory=factory)

        self.blocks = bhw.build_session_blocks(
            session_dir=tmp, sink=sink, log=lambda s: None, clock=time.time,
            load=load_from({"topics": make_topics, BLOCK_ID: DecisionsPlugin}),
            block_configs={"topics": {"titles": True, "min_topic_age_s": 0.0}})
        self.decisions = self.blocks.get(BLOCK_ID)
        self.decisions.attach(
            writer, decisions_path=tmp / "decisions.jsonl", session_dir=tmp,
            project_dir=tmp, log=lambda *a: None, policy=False, mode="sitzung",
            wants_page=lambda text: False, order_note_for=consumer.order_note_for,
            env={"COTHINKER_DECIDER": "fake"}, decide_fn=_always_new_topic)
        self.decisions.add_result_hook(bhw.topic_feed_hook(self.blocks))
        self.heard = 0

    def hear(self, text: str, *, wake_word: bool = False) -> None:
        self.heard += 1
        self.blocks.dispatch("segment", {
            "id": self.heard, "text": text, "speakers": [], "wake_word": wake_word,
            "reason": "wake" if wake_word else "pause", "chars": len(text),
            "at": datetime.now().astimezone().timestamp()})
        assert self.decisions.wait_for_results(self.heard), "decider never answered"
        self.blocks.dispatch("tick", {"at": time.time(), "components": {}})

    def topic_titles(self) -> list[str]:
        return [str(i.payload.get("title", "")) for i in self.intents
                if i.block == "topics"]

    def titled_texts(self) -> list[str]:
        return [req[1] + " " + req[2] for t in self.titlers for req in t.requests]


def test_wake_order_after_a_topic_change_is_not_a_topic(tmp_path):
    s = Session(tmp_path)
    s.hear(TOPIC_BLOCK)
    assert s.topic_titles(), "the real topic change must still open a topic"
    s.hear(ORDER_BLOCK, wake_word=True)

    assert len(set(i.id for i in s.intents if i.block == "topics")) == 1, \
        "the wake order opened a second topic"
    assert not [t for t in s.topic_titles() if "Robo" in t or "Zusammenfassung" in t]
    assert not [t for t in s.titled_texts() if WAKE_PHRASE in t]


def test_blocks_inside_an_open_call_window_are_not_a_topic(tmp_path):
    s = Session(tmp_path)
    s.hear(TOPIC_BLOCK)
    s.blocks.dispatch("block_output", {"call_window": {
        "state": "listening", "since": 1.0, "opened_by": "wake",
        "closes_in_s": 5.0, "last_close": None}})
    s.hear("Bitte schreib auch noch die Kosten fuer den Strom auf.")
    assert len(set(i.id for i in s.intents if i.block == "topics")) == 1

    s.blocks.dispatch("block_output", {"call_window": {
        "state": "idle", "since": None, "opened_by": None,
        "closes_in_s": None, "last_close": None}})
    s.hear("Jetzt sprechen wir ueber den Gartenzaun und die Nachbarn.")
    assert len(set(i.id for i in s.intents if i.block == "topics")) == 2, \
        "after the window closes, topic detection works again"
