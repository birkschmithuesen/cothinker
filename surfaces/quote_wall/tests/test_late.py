# CoThinker — tests for surfaces/quote_wall/late.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_late.py"""
from __future__ import annotations

import queue

import pytest

from shared.stt import TranscriptEvent
from surfaces.quote_wall.chunks import CHUNK_BYTES
from surfaces.quote_wall.late import transcribe_late


class FakeSession:
    """Emits one final per chunk on `events()`, and a tail final on `flush()`."""

    def __init__(self, fail_on: int | None = None):
        self.sent, self.closed, self._q, self._fail_on = [], False, queue.Queue(), fail_on

    def send_pcm(self, pcm):
        if self._fail_on is not None and len(self.sent) == self._fail_on:
            raise RuntimeError("engine down")
        self.sent.append(pcm)
        self._q.put(TranscriptEvent(type="partial", text="ignored"))
        self._q.put(TranscriptEvent(type="final", text=f"Sentence {pcm[0]}."))

    def events(self):
        while (ev := self._q.get()) is not None:
            yield ev

    def flush(self, timeout_s=2.0):
        return [TranscriptEvent(type="final", text="Tail."), TranscriptEvent(type="final", text="  ")]

    def close(self):
        self.closed = True
        self._q.put(None)


def chunk(seq: int) -> bytes:
    return bytes([seq]) * CHUNK_BYTES


def test_chunks_are_sent_in_the_given_order():
    session = FakeSession()
    transcribe_late([chunk(3), chunk(4)], lambda: session, pace=0)
    assert [p[0] for p in session.sent] == [3, 4]


def test_finals_come_back_in_order_with_the_flushed_tail():
    assert transcribe_late([chunk(1), chunk(2)], FakeSession, pace=0) == ["Sentence 1.", "Sentence 2.", "Tail."]


def test_pacing_waits_one_second_per_chunk_between_chunks():
    waits = []
    transcribe_late([chunk(1), chunk(2), chunk(3)], FakeSession, pace=1.0, sleep=waits.append)
    assert waits == [1.0, 1.0]


def test_pace_zero_never_waits():
    waits = []
    transcribe_late([chunk(1), chunk(2)], FakeSession, pace=0, sleep=waits.append)
    assert waits == []


def test_the_session_is_closed_even_when_the_engine_fails():
    session = FakeSession(fail_on=1)
    with pytest.raises(RuntimeError):
        transcribe_late([chunk(1), chunk(2)], lambda: session, pace=0)
    assert session.closed is True


def test_no_chunks_open_no_session():
    opened = []
    assert transcribe_late([], lambda: opened.append(1), pace=0) == [] and opened == []
