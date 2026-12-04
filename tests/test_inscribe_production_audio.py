# CoThinker — tests for InScribe production audio (issue #80)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Connects a group's browser audio to the in-process STT transport and
to `SessionHost.feed_final`, through the FastAPI app's audio routes.

python3 -m pytest -q tests/test_inscribe_production_audio.py

A fake STT engine only, injected the same way `tests/test_stt_inprocess.py`
injects one into `shared.stt.open_stt` -- no network, no Speechmatics key.
"""
from __future__ import annotations

import asyncio
import json
import struct
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import instance as shared_instance  # noqa: E402
from shared.speechmatics import SttEvent  # noqa: E402
from surfaces.inscribe_production import limits  # noqa: E402
from surfaces.inscribe_production.app import create_app  # noqa: E402
from surfaces.inscribe_production.audio import AudioHub  # noqa: E402
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

EXAMPLE_INSTANCE = REPO / "instances" / "example"
TOOL_URL = "http://127.0.0.1:9"


def until(pred, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.005)
    return False


def sttev(kind, text="", label="P1", start=0.0, end=0.03):
    return SttEvent(kind=kind, text=text, speaker_label=label, start_s=start, end_s=end,
                    msg_id="m", volume=None, words=None)


def rms_pcm(target_rms: float, n: int = 200) -> bytes:
    """s16le mono PCM of `n` constant-amplitude samples at `target_rms`."""
    amplitude = max(0, min(32767, round(target_rms * 32768)))
    return struct.pack(f"<{n}h", *([amplitude] * n))


class FakeEngine:
    """In-memory stand-in for a Speechmatics stream, the pattern of
    `tests/test_stt_inprocess.py`'s own `FakeEngine`: starts at once, sends
    never block or fail, events are pushed from the test thread."""

    def __init__(self):
        self.sent: list[bytes] = []
        self.closed = 0
        self._loop = None
        self._q: asyncio.Queue = asyncio.Queue()

    async def start(self):
        self._loop = asyncio.get_running_loop()

    async def send_pcm(self, chunk):
        self.sent.append(chunk)

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self):
        self.closed += 1
        await self._q.put(None)

    def push(self, ev):
        self._loop.call_soon_threadsafe(self._q.put_nowait, ev)


def _client(tmp_path, engine_factory):
    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(EXAMPLE_INSTANCE),
                       tool_url=TOOL_URL, log=lambda m: None)
    group = host.start_group("group-a", "link-token-a", language="en")
    hub = AudioHub(host, engine_factory=engine_factory, log=lambda m: None)
    app = create_app(host, audio_hub=hub, limiter=limits.RateLimiter())
    return TestClient(app), host, group, hub


def test_audio_post_reaches_the_group_stt_session(tmp_path):
    engines = []

    def factory(speakers):
        eng = FakeEngine()
        engines.append(eng)
        return eng

    client, _host, _group, _hub = _client(tmp_path, factory)
    pcm = rms_pcm(0.05, n=100)
    resp = client.post("/g/link-token-a/chat/audio", content=pcm)
    assert resp.status_code == 202
    assert until(lambda: engines and engines[0].sent)
    assert engines[0].sent == [pcm]


def test_buffer_post_appends_in_order(tmp_path):
    client, _host, group, hub = _client(tmp_path, lambda speakers: FakeEngine())
    for i in range(3):
        resp = client.post("/g/link-token-a/chat/buffer",
                           json={"anzahl": i, "haengt": i == 2})
        assert resp.status_code == 202
    reports = hub.buffer_reports(group.group_id)
    assert [r["count"] for r in reports] == [0, 1, 2]
    assert [r["hanging"] for r in reports] == [False, False, True]


def test_final_goes_through_feed_final_raw_first(tmp_path):
    engines = []

    def factory(speakers):
        eng = FakeEngine()
        engines.append(eng)
        return eng

    client, _host, group, _hub = _client(tmp_path, factory)
    resp = client.post("/g/link-token-a/chat/audio", content=rms_pcm(0.01, n=50))
    assert resp.status_code == 202
    assert until(lambda: engines and engines[0]._loop is not None)

    engines[0].push(sttev("final", "hello there", label="P1", start=0.0, end=0.4))
    engines[0].push(sttev("eou", label=None, start=None, end=None))

    assert until(lambda: group.raw_transcript_path.exists()
                 and group.raw_transcript_path.read_text(encoding="utf-8"))
    stored = json.loads(group.raw_transcript_path.read_text(encoding="utf-8").splitlines()[0])
    assert stored["text"] == "hello there" and stored["speaker"] == "P1"


def test_calibration_matches_last_state_thresholds(tmp_path):
    engines = []

    def factory(speakers):
        eng = FakeEngine()
        engines.append(eng)
        return eng

    client, _host, group, hub = _client(tmp_path, factory)
    client.post("/g/link-token-a/chat/audio", content=rms_pcm(0.0, n=10))
    assert until(lambda: hub.session_state(group.group_id) == "ok")

    probe = rms_pcm(0.01, n=200)

    client.post("/g/link-token-a/chat/calibration",
               json={"boden": 0.001, "rede": 0.02, "schwelle": 0.05})
    first = client.post("/g/link-token-a/chat/audio", content=probe)
    assert first.json()["over_threshold"] is False

    client.post("/g/link-token-a/chat/calibration",
               json={"boden": 0.001, "rede": 0.02, "schwelle": 0.005})
    second = client.post("/g/link-token-a/chat/audio", content=probe)
    assert second.json()["over_threshold"] is True


def test_listen_state_and_level_are_status_intents(tmp_path):
    client, _host, group, hub = _client(tmp_path, lambda speakers: FakeEngine())
    client.post("/g/link-token-a/chat/audio", content=rms_pcm(0.0, n=10))
    assert until(lambda: hub.session_state(group.group_id) == "ok")

    quiet = client.post("/g/link-token-a/chat/audio", content=rms_pcm(0.0))
    assert quiet.json() == {"ok": True, "state": "listening", "level": 0, "over_threshold": False}
    intents = [i for i in group.runtime.intents.current() if i.id == "audio:listen"]
    assert len(intents) == 1
    assert intents[0].kind == "status" and intents[0].audience == "room"
    assert intents[0].payload == {"state": "listening", "detail": {"level": 0, "over_threshold": False}}

    loud = client.post("/g/link-token-a/chat/audio", content=rms_pcm(0.2))
    assert loud.json()["state"] == "transcribing"
    intents = [i for i in group.runtime.intents.current() if i.id == "audio:listen"]
    assert len(intents) == 1       # the same id overwrites, never a second entry
    assert intents[0].payload["state"] == "transcribing"
