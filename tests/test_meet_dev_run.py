# CoThinker — level-3 template run test: Meet Dev stays silent without an order
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""ADR 0022 level 3 for the Meet Dev template (ADR 0031, issue #376): the
recorded Reflect meeting (`tests/fixtures/reflect_meeting.jsonl`, an invented
meeting) runs through the real block host built from `templates/meet-dev`
and the production block registry.

Without an order nothing acts: no agent lane is asked for, no turn is
submitted, the minutes carry only the raw transcript, and the only blocks
that put anything on the stage are the ones the template lists. Then a chat
message and a spoken wake order are answered by the continuous call lane,
each with the transcript lines since the previous turn.

Real: block host, `meeting-chat` and `screens` blocks, `wire_meeting_chat`,
`CallLane` (continuous), `MinutesFile`. Fake: the agent port, the clock.

    python3 -m pytest -q tests/test_meet_dev_run.py
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))
import call_lane as call_lane_mod  # noqa: E402
from agent_lane import SeamLane, SeamRunner  # noqa: E402
from stage_state import StageState  # noqa: E402

from gateway import block_host_wiring as bhw  # noqa: E402
from gateway.actions_reader import action_payload  # noqa: E402
from gateway.raw_transcript import MinutesFile, read_raw_lines  # noqa: E402
from shared.agent import Event, FakeAgentPort  # noqa: E402
from shared.surface import UserAction  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "reflect_meeting.jsonl"
MEET_DEV = bhw.template_path_for("meet-dev")
LISTED = {"live-transcript", "voice-attribution", "meeting-chat", "status-line", "screens"}
HEADER = "# Werkstatt-Planung\n\n## Rohtranskript\n"
PID = "a1a1a1a1a1a1a1a1"


class RecordingPort(FakeAgentPort):
    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    def send_turn(self, session, text, attachments=None, model=None):
        self.prompts.append(text)
        yield Event(kind="text_delta", text="An answer.")
        yield Event(kind="done")


class NullWriter:
    def write(self) -> bool:
        return True


def _wait_for(cond, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def _replay(tmp_path):
    """The whole fixture through the Meet Dev block host; returns the parts."""
    protocol = tmp_path / "protokoll.md"
    protocol.write_text(HEADER, encoding="utf-8")
    minutes = MinutesFile(protocol, threading.RLock())
    intents: list = []
    outputs: list = []
    asked: list[str] = []                  # agent turns: one entry per submit

    class RecordingLane:
        def __init__(self, block_id: str) -> None:
            self.block_id = block_id

        def submit(self, job_id, prompt, *, on_result, on_dropped) -> None:
            asked.append(f"{self.block_id}:{job_id}")

        def stats(self) -> dict:
            return {}

    def agent_for(block_id: str):          # every block is offered an agent lane
        return RecordingLane(block_id)

    blocks = bhw.build_session_blocks(
        session_dir=tmp_path / "session", sink=intents.append, log=lambda *a: None,
        agent_for=agent_for, template_path=MEET_DEV)
    blocks.on_output(outputs.append)
    lines = [json.loads(x) for x in FIXTURE.read_text(encoding="utf-8").splitlines() if x.strip()]
    for i, line in enumerate(lines, start=1):
        for action in line.get("actions", ()):
            blocks.dispatch("action", {**action, "at": line["t_start"]})
        bhw.feed_utterance(minutes, blocks, line["text"], line["speaker"],
                           {"turn_id": i, "t_start": line["t_start"],
                            "t_end": line["t_end"], "at": line["t_start"]})
        blocks.dispatch("tick", {"at": line["t_end"], "now": line["t_end"],
                                 "components": {"queue_backlog": 0}})
    return blocks, minutes, protocol, intents, outputs, asked, lines


def test_a_replayed_meeting_runs_exactly_the_listed_blocks(tmp_path):
    blocks, *_ = _replay(tmp_path)
    assert {b for b in LISTED if blocks.get(b) is not None} == LISTED
    assert blocks.get("decisions-tasks-questions") is None
    assert blocks.get("mirroring-coach") is None


def test_without_an_order_nothing_acts(tmp_path):
    blocks, minutes, protocol, intents, outputs, asked, lines = _replay(tmp_path)
    assert asked == [], "zero agent turns without an order"
    assert not (tmp_path / "session" / "artefacts").exists(), "no block wrote an artefact"
    # The minutes hold the header and the raw transcript, no entry of any kind.
    text = protocol.read_text(encoding="utf-8")
    head, _, raw = text.partition("## Rohtranskript")
    assert head + "## Rohtranskript\n" == HEADER
    assert len([x for x in raw.splitlines() if x.strip()]) == len(lines)
    # Only listed blocks put anything on the stage or into the block outputs.
    assert {i.block for i in intents} <= LISTED
    assert {o["from"] for o in outputs if hasattr(o, "get") and o.get("from")} <= LISTED
    assert not [i for i in intents if i.kind in ("bullets", "topic", "mirror")]


def test_chat_and_wake_orders_are_answered_with_the_transcript_delta(tmp_path):
    blocks, minutes, protocol, intents, outputs, asked, lines = _replay(tmp_path)
    port = RecordingPort()

    def factory(session_id, *, on_result, on_dropped=None, merge=None):
        return SeamLane(SeamRunner(port, context_id=session_id, turns_per_session=1),
                        on_result=on_result, on_dropped=on_dropped, merge=merge)

    lane = call_lane_mod.CallLane(
        call_command=[], call_session_id="meet-dev", project_agenda="PREFIX",
        state=StageState(), writer=NullWriter(), call_lane_factory=factory,
        continuous=True, transcript_lines=lambda: read_raw_lines(protocol),
        dispatch=blocks.dispatch, log=lambda *a: None)
    bhw.wire_meeting_chat(blocks, record=minutes.append_raw, ask=lane.handle_chat)
    lane.start()

    blocks.dispatch("action", action_payload(UserAction(
        intent_id="chat:room", kind="message", person=PID,
        payload={"text": "Was ist offen?"}, at=1.0)))
    assert _wait_for(lambda: len(port.prompts) == 1 and not lane.call_lane.running())
    first = port.prompts[0]
    assert lines[0]["text"] in first and lines[-1]["text"] in first   # the whole replay
    assert "Was ist offen?" in first

    minutes.append_raw("NEWLINE-SPOKEN between the orders", "Mira")
    assert lane.handle_block("Mira", "Hey Robo, fass zusammen", wake_word=True)
    assert _wait_for(lambda: len(port.prompts) == 2 and not lane.call_lane.running())
    second = port.prompts[1]
    assert "NEWLINE-SPOKEN" in second and "fass zusammen" in second
    assert lines[0]["text"] not in second, "only the delta goes out again"
    lane.stop()

    chats = [i for i in intents if i.kind == "chat"]
    assert chats and chats[-1].payload["messages"][-1]["status"] == "answered"
