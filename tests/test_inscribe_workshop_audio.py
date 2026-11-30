# CoThinker — tests for surfaces/inscribe_workshop/audio.py
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_inscribe_workshop_audio.py"""
from __future__ import annotations

import pytest

from shared.stt import SttConfig, TranscriptEvent
from shared.surface import ViewIntent
from stt.pipeline.speaker_labels.mic_holder import MicHolderStage
from surfaces.inscribe_workshop.audio import (feed_finals, final_from_event, flush_table,
                                              open_table_session, seat_status_intent,
                                              wire_mic_holder)


def test_open_table_session_rejects_any_engine_but_speechmatics_eu():
    cfg = SttConfig(transport="inprocess", url="", engine="whisper-rt")
    with pytest.raises(ValueError):
        open_table_session("01", cfg, MicHolderStage())


def test_open_table_session_wires_the_mic_holder_stage_first():
    captured = []

    def stub_open_stt(cfg):
        captured.append(cfg)
        return object()

    stage = MicHolderStage()
    cfg = SttConfig(transport="inprocess", url="", engine="speechmatics-eu", api_key="k")
    open_table_session("01", cfg, stage, open_stt=stub_open_stt)
    seen = captured[0]
    assert seen.stages[0] is stage
    assert seen.engine == "speechmatics-eu"


def test_wire_mic_holder_labels_from_room_and_table_holder_outputs():
    stage = MicHolderStage()

    class _Runtime:
        def __init__(self) -> None:
            self.listeners = []

        def on_output(self, fn) -> None:
            self.listeners.append(fn)

    room_runtime, table_runtime = _Runtime(), _Runtime()
    wire_mic_holder("01", stage, room_runtime=room_runtime, table_runtime=table_runtime)
    assert len(room_runtime.listeners) == 1 and len(table_runtime.listeners) == 1

    # the room's speaker-queue: a table-qualified person entering, then leaving, table 01
    room_runtime.listeners[0]({"holder": {"before": None, "after": "01:P2", "at": 5.0}})
    assert stage.holder_at(5.0) == "P2"
    room_runtime.listeners[0]({"holder": {"before": "01:P2", "after": "02:P1", "at": 6.0}})
    assert stage.holder_at(6.0) is None
    # unrelated room output (not a holder change) is ignored, not an error
    room_runtime.listeners[0]({"from": "speaker-queue", "round_wrapped": {"at": 6.5}})

    # a table-scoped block (e.g. the interview turn) uses bare person ids already
    table_runtime.listeners[0]({"holder": {"before": None, "after": "P3", "at": 7.0}})
    assert stage.holder_at(7.0) == "P3"


def test_vad_message_becomes_a_seat_status_intent():
    intent = seat_status_intent(3, {"type": "vad", "speaking": True, "t": 123.0, "id": "vad-1"})
    assert intent == ViewIntent(id="seat:status", block="audio", kind="status",
                                audience="person:P3", payload={"seat": 3, "speaking": True})
    silent = seat_status_intent(3, {"type": "vad", "speaking": False, "t": 124.0, "id": "vad-2"})
    assert silent.payload == {"seat": 3, "speaking": False}


def test_feed_finals_and_flush_table_route_only_finals_through_feed_final():
    seen: list[tuple[str, dict]] = []

    def feed_final(nn: str, final) -> None:
        seen.append((nn, dict(final)))

    events = [
        TranscriptEvent(type="partial", text="ignored"),
        TranscriptEvent(type="final", text="hello", speaker="P2", turn_id="1-1",
                        t_start=1.0, t_end=2.0, timestamp=100.0),
    ]
    feed_finals(iter(events), "01", feed_final)
    assert seen == [("01", {"text": "hello", "speaker": "P2", "turn_id": "1-1",
                            "t_start": 1.0, "t_end": 2.0, "at": 100.0})]
    assert final_from_event(events[1]) == seen[0][1]

    class _FakeSession:
        def flush(self):
            return [TranscriptEvent(type="final", text="done", speaker="P2", turn_id="1-2",
                                    t_start=2.0, t_end=3.0, timestamp=101.0)]

    seen.clear()
    flush_table(_FakeSession(), "01", feed_final)
    assert seen == [("01", {"text": "done", "speaker": "P2", "turn_id": "1-2",
                            "t_start": 2.0, "t_end": 3.0, "at": 101.0})]
