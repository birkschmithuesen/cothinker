# CoThinker — tests/test_stt_pause.py: a pause stops the audio reaching the engine
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A paused in-process STT session sends no audio frame to the engine and
holds no engine stream open; resume opens a new stream on the same session
without restarting anything (issue #421)."""
from __future__ import annotations

import asyncio
import time

import pytest

from shared.speechmatics import SttEvent
from shared.stt import SttConfig
from shared.stt_inprocess import InprocessSession

CHUNK = bytes(1280)  # 40 ms of s16le mono 16 kHz


def until(pred, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.005)
    return False


class CountingEngine:
    """A fake engine that counts every frame it is handed."""

    def __init__(self):
        self.frames = 0
        self.closed = False
        self._q: asyncio.Queue = asyncio.Queue()

    async def start(self):
        pass

    async def send_pcm(self, chunk):
        self.frames += 1

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self):
        self.closed = True
        await self._q.put(None)


@pytest.fixture
def session():
    engines: list[CountingEngine] = []

    def factory(speakers):
        eng = CountingEngine()
        engines.append(eng)
        return eng

    s = InprocessSession(SttConfig(transport="inprocess", url=""), factory,
                         retry_s=(0.05,)).start()
    assert until(lambda: s.state == "ok")
    yield s, engines
    s.close()


def total(engines):
    return sum(e.frames for e in engines)


def test_no_frame_reaches_the_engine_while_paused(session):
    s, engines = session
    s.send_pcm(CHUNK)
    assert until(lambda: total(engines) == 1)

    s.pause()
    for _ in range(10):
        s.send_pcm(CHUNK)
    time.sleep(0.2)
    assert total(engines) == 1


def test_pause_closes_the_stream_and_reports_paused(session):
    s, engines = session
    s.pause()
    assert engines[0].closed
    assert s.state == "paused"


def test_resume_restarts_the_stream_and_frames_flow_again(session):
    s, engines = session
    s.pause()
    s.send_pcm(CHUNK)
    s.resume()
    assert until(lambda: s.state == "ok")
    assert len(engines) == 2
    s.send_pcm(CHUNK)
    assert until(lambda: engines[1].frames == 1)
    assert engines[0].frames == 0


def test_frames_queued_before_the_pause_are_delivered(session):
    s, engines = session
    for _ in range(5):
        s.send_pcm(CHUNK)
    s.pause()
    assert engines[0].frames == 5


def test_pause_and_resume_are_idempotent(session):
    s, engines = session
    s.pause()
    s.pause()
    s.resume()
    s.resume()
    assert until(lambda: s.state == "ok")
    assert len(engines) == 2


class AnsweringEngine(CountingEngine):
    """Answers every frame with a final, like a recogniser hearing speech."""

    async def send_pcm(self, chunk):
        await super().send_pcm(chunk)
        await self._q.put(SttEvent(kind="final", text="hi", speaker_label="S1",
                                   start_s=0.0, end_s=0.03, msg_id="m"))


def _final_turn_id(s):
    s.send_pcm(CHUNK)
    assert until(lambda: s.streams_started >= 1)
    finals = []

    def got():
        finals.extend(s.flush())
        return bool(finals)

    assert until(got)
    return finals[0].turn_id


def test_turn_ids_stay_unique_across_pause_and_resume():
    s = InprocessSession(SttConfig(transport="inprocess", url=""),
                         lambda speakers: AnsweringEngine(), retry_s=(0.05,)).start()
    try:
        assert until(lambda: s.state == "ok")
        before = _final_turn_id(s)
        started = s.streams_started
        s.pause()
        s.resume()
        assert until(lambda: s.state == "ok")
        assert s.streams_started == started + 1
        after = _final_turn_id(s)
        assert after != before
    finally:
        s.close()


def test_frames_sent_while_paused_are_not_buffered(session):
    s, engines = session
    s.pause()
    for _ in range(10):
        s.send_pcm(CHUNK)
    time.sleep(0.2)
    assert s._ss._buffer_bytes == 0
