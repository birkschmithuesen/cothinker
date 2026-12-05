# CoThinker — tests for the call lane's continuous mode (issue #312)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Level 1/2 (ADR 0022): with the continuous mode on, the call lane keeps ONE
agent session for the whole meeting and every turn carries only the
transcript lines newer than the previous turn, followed by the order.

Real: `CallLane`, `agent_lane.SeamLane`/`SeamRunner` (the session reuse is
the seam's own switch), `gateway.raw_transcript.read_raw_lines`.
Fake: the agent port (records opens and prompts), the stage writer.

    python3 -m pytest -q tests/test_call_lane_continuous.py
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))
import call_lane as call_lane_mod  # noqa: E402
from agent_lane import SeamLane, SeamRunner  # noqa: E402
from stage_state import StageState  # noqa: E402

from gateway.raw_transcript import MinutesFile, read_raw_lines  # noqa: E402
from shared.agent import Event, FakeAgentPort  # noqa: E402


class RecordingPort(FakeAgentPort):
    """Answers every turn with a fixed text and keeps every prompt."""

    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    def send_turn(self, session, text, attachments=None, model=None):
        self.prompts.append(text)
        yield Event(kind="text_delta", text="An answer.")
        yield Event(kind="done")


class FailingOncePort(RecordingPort):
    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False

    def send_turn(self, session, text, attachments=None, model=None):
        if self.fail_next:
            self.fail_next = False
            self.prompts.append(text)
            yield Event(kind="failed", reason="boom")
            return
        yield from super().send_turn(session, text, attachments, model)


class NullWriter:
    def write(self) -> bool:
        return True


class Record:
    """A protocol file with a raw section, written the way the host does."""

    def __init__(self, tmp_path: Path) -> None:
        self.path = tmp_path / "protokoll.md"
        self.path.write_text("# T\n\n## Rohtranskript\n", encoding="utf-8")
        self.file = MinutesFile(self.path, threading.RLock())

    def say(self, speaker: str, text: str) -> None:
        self.file.append_raw(text, speaker)


def make(tmp_path, port, **kw):
    record = Record(tmp_path)
    logs: list = []

    def factory(session_id, *, on_result, on_dropped=None, merge=None):
        runner = SeamRunner(port, context_id=session_id, turns_per_session=1)
        return SeamLane(runner, on_result=on_result, on_dropped=on_dropped,
                        merge=merge)

    lane = call_lane_mod.CallLane(
        call_command=[], call_session_id="cont", project_agenda="PROJECT-PREFIX",
        state=StageState(), writer=NullWriter(), call_lane_factory=factory,
        continuous=True, transcript_lines=lambda: read_raw_lines(record.path),
        log=lambda *a: logs.append(" ".join(map(str, a))), **kw)
    lane.start()
    return lane, record, logs


def wait_for(cond, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def order(lane, record, port, speaker, text, order_text):
    """One chat order: the host records the line, then asks."""
    n = len(port.prompts)
    record.say(speaker, text)
    lane.handle_chat("c", speaker, order_text)
    assert wait_for(lambda: len(port.prompts) > n and not lane.call_lane.running())


def test_three_orders_reuse_one_session_and_carry_only_the_delta(tmp_path):
    port = RecordingPort()
    lane, record, _ = make(tmp_path, port)
    record.say("Ana", "OLD-1 we talked about budgets")
    record.say("Ben", "OLD-2 and about the venue")
    order(lane, record, port, "Ana (Chat)", "NEW-A first order", "first order")
    record.say("Ben", "MID-B spoken between turns")
    order(lane, record, port, "Ben (Chat)", "NEW-C second order", "second order")
    order(lane, record, port, "Ana (Chat)", "NEW-D third order", "third order")
    lane.stop()

    assert len(port.opened) == 1, "one session id for the whole meeting"
    first, second, third = port.prompts
    assert "OLD-1" in first and "OLD-2" in first and "NEW-A" in first
    # Named mutation: sending the full window again turns these red.
    for later in (second, third):
        assert "OLD-1" not in later and "OLD-2" not in later
        assert "NEW-A" not in later
    assert "MID-B" in second and "NEW-C" in second and "second order" in second
    assert "MID-B" not in third and "NEW-C" not in third
    assert "NEW-D" in third and "third order" in third


def test_the_stable_prefix_goes_out_once_with_the_first_turn(tmp_path):
    port = RecordingPort()
    lane, record, _ = make(tmp_path, port)
    order(lane, record, port, "Ana (Chat)", "one", "one")
    order(lane, record, port, "Ana (Chat)", "two", "two")
    lane.stop()
    assert "PROJECT-PREFIX" in port.prompts[0]
    assert "PROJECT-PREFIX" not in port.prompts[1]
    assert "Neu gesprochen seit deiner letzten Runde" in port.prompts[1]


def test_an_updated_prefix_reaches_only_a_session_that_has_not_started(tmp_path):
    """Documented limit (gateway/README.md): enrolled names installed by
    `update_stable_prefix()` are sent only if no turn went out yet."""
    port = RecordingPort()
    lane, record, _ = make(tmp_path, port)
    lane.update_stable_prefix("EARLY-NAMES")
    order(lane, record, port, "Ana (Chat)", "one", "one")
    lane.update_stable_prefix("LATE-NAMES")
    order(lane, record, port, "Ana (Chat)", "two", "two")
    lane.stop()
    assert "EARLY-NAMES" in port.prompts[0]
    assert "LATE-NAMES" not in port.prompts[1]


def test_a_window_roll_never_opens_a_new_session(tmp_path):
    port = RecordingPort()
    lane, record, logs = make(tmp_path, port, window_size=2, roll_every=1)
    for i in range(6):
        order(lane, record, port, "Ana (Chat)", f"line {i}", f"order {i}")
    lane.stop()
    assert any("window rolled" in line for line in logs), "the window did roll"
    assert len(port.opened) == 1
    assert port.closed == []


def test_orders_merged_while_busy_carry_each_line_once(tmp_path):
    port = RecordingPort()
    lane, record, _ = make(tmp_path, port)
    record.say("Ana", "SPOKEN-1")
    # Build two jobs the way handle_chat does, without running the lane.
    c1 = [{"text": "order one", "intent": "generic", "ack": "", "at": 0.0}]
    j1 = lane._make_job("chat", c1)
    record.say("Ben", "SPOKEN-2")
    c2 = [{"text": "order two", "intent": "generic", "ack": "", "at": 0.0}]
    j2 = lane._make_job("chat", c2)
    assert j1.prompt == "" and j2.prompt == "", "built when the job runs"
    merged = lane._merge_calls(j1, j2)
    merged.prompt = merged.build_prompt()
    lane.stop()
    assert call_lane_mod.CALL_MERGED_HEADER in merged.prompt
    assert merged.prompt.count("SPOKEN-1") == 1
    assert merged.prompt.count("SPOKEN-2") == 1
    assert merged.prompt.count("PROJECT-PREFIX") == 1


def test_a_failed_turn_resends_prefix_and_transcript_to_the_fresh_session(tmp_path):
    port = FailingOncePort()
    lane, record, _ = make(tmp_path, port)
    order(lane, record, port, "Ana (Chat)", "EARLY line", "one")
    port.fail_next = True
    order(lane, record, port, "Ana (Chat)", "LOST turn", "two")
    assert wait_for(lambda: not lane.call_lane.running())
    order(lane, record, port, "Ana (Chat)", "AFTER", "three")
    lane.stop()
    assert len(port.opened) == 2, "the failure dropped the session"
    third = port.prompts[2]
    assert "PROJECT-PREFIX" in third and "EARLY" in third and "LOST" in third


class GatedFailPort(RecordingPort):
    """Turn 1 blocks on `gate` and then fails; later turns answer."""

    def __init__(self) -> None:
        super().__init__()
        self.gate = threading.Event()
        self.turns = 0

    def send_turn(self, session, text, attachments=None, model=None):
        self.turns += 1
        if self.turns == 1:
            self.prompts.append(text)
            self.gate.wait(5)
            yield Event(kind="failed", reason="boom")
            return
        yield from super().send_turn(session, text, attachments, model)


def test_a_queued_order_after_a_failed_turn_is_not_blind(tmp_path):
    """Order 2 waits while order 1 runs; order 1 fails, the seam drops the
    session. Order 2 runs in the FRESH session and must carry the prefix and
    the whole transcript, not just the delta it was queued with."""
    port = GatedFailPort()
    lane, record, _ = make(tmp_path, port)
    record.say("Ana", "EARLY-LINE")
    record.say("Ana (Chat)", "order1")
    lane.handle_chat("c1", "Ana", "order1")
    assert wait_for(lambda: len(port.prompts) == 1)
    record.say("Ben", "LATER-LINE")
    record.say("Ben (Chat)", "order2")
    lane.handle_chat("c2", "Ben", "order2")          # waits behind order 1
    port.gate.set()                                   # order 1 fails
    assert wait_for(lambda: len(port.prompts) == 2
                    and not lane.call_lane.running())
    lane.stop()
    second = port.prompts[1]
    assert len(port.opened) == 2, "the failure dropped the session"
    assert "PROJECT-PREFIX" in second
    assert "EARLY-LINE" in second and "LATER-LINE" in second


def test_a_queued_order_after_a_good_turn_still_sends_only_the_delta(tmp_path):
    port = GatedFailPort()
    port.turns = 1                                    # every turn answers
    lane, record, _ = make(tmp_path, port)
    order(lane, record, port, "Ana (Chat)", "EARLY-LINE", "one")
    record.say("Ben", "LATER-LINE")
    order(lane, record, port, "Ben (Chat)", "ASK", "two")
    lane.stop()
    assert len(port.opened) == 1
    assert "EARLY-LINE" not in port.prompts[1] and "LATER-LINE" in port.prompts[1]


def test_default_mode_is_the_rolling_window(tmp_path):
    lane = call_lane_mod.CallLane(
        call_command=[], call_session_id="d", project_agenda="P",
        state=StageState(), writer=NullWriter(),
        call_lane_factory=lambda sid, **kw: _Inert())
    assert lane.continuous is False


def test_the_env_setting_selects_the_mode():
    assert call_lane_mod.continuous_from_env("1") is True
    assert call_lane_mod.continuous_from_env("true") is True
    assert call_lane_mod.continuous_from_env("") is False
    assert call_lane_mod.continuous_from_env("0") is False
    assert call_lane_mod.CONTINUOUS_ENV == "COTHINKER_CALL_LANE_CONTINUOUS"


class _Inert:
    def start(self): return True
    def stop(self): pass
