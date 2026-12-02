"""The `replay` STT engine (deploy/replay_stt.py, ADR 0028)."""
from __future__ import annotations

import json
import time
import urllib.request

import pytest

from deploy.replay_stt import DEFAULT_MEETING, check_lines, load_meeting, serve_lines
from shared.stt import SttConfig, open_stt

LINES = [
    {"t_start": 0.0, "t_end": 0.2, "speaker": "Ada", "text": "first line"},
    {"t_start": 0.3, "t_end": 0.4, "speaker": "Ben", "text": "second line"},
]


def _finals(url: str, n: int, timeout_s: float = 5.0) -> list:
    source = open_stt(SttConfig(transport="sse", url=url, read_timeout_s=timeout_s))
    out = []
    for ev in source.events():
        out.append(ev)
        if len(out) >= n:
            break
    source.close()
    return out


@pytest.fixture
def server():
    srv = serve_lines(LINES, host="127.0.0.1", port=0, speed=10.0)
    yield srv
    srv.shutdown()
    srv.server_close()


def _url(srv) -> str:
    return f"http://127.0.0.1:{srv.server_address[1]}"


def test_the_shipped_meeting_loads_and_has_two_or_more_speakers():
    lines = load_meeting(DEFAULT_MEETING)
    assert len(lines) >= 10
    assert len({line["speaker"] for line in lines}) >= 2
    assert lines[0]["t_end"] <= 10.0, "the first stage update must come early"


def test_every_line_arrives_as_a_final_with_speaker_and_audio_clock(server):
    events = _finals(_url(server), 2)
    assert [e.type for e in events] == ["final", "final"]
    assert [e.text for e in events] == ["first line", "second line"]
    assert [e.speaker for e in events] == ["Ada", "Ben"]
    assert events[0].t_start == 0.0 and events[0].t_end == 0.2
    assert events[0].recognizer_id == "replay"


def test_a_second_connection_gets_no_line_twice(server):
    _finals(_url(server), 2)
    with urllib.request.urlopen(_url(server) + "/status", timeout=5) as r:
        assert json.loads(r.read()) == {"engine": "replay", "finals_total": 2,
                                        "finals_delivered": 2}
    source = open_stt(SttConfig(transport="sse", url=_url(server), read_timeout_s=1.0))
    got = []
    with pytest.raises(OSError):        # read timeout: only keep-alives, no final
        for ev in source.events():
            got.append(ev)
    assert got == []


def test_lines_are_paced_by_t_end_over_speed():
    srv = serve_lines([{"t_start": 0.0, "t_end": 1.0, "speaker": "Ada", "text": "late"}],
                      host="127.0.0.1", port=0, speed=2.0)
    try:
        t0 = time.monotonic()
        _finals(_url(srv), 1)
        assert time.monotonic() - t0 >= 0.45
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("bad, message", [
    ({"t_start": 1.0, "t_end": 0.5, "speaker": "A", "text": "x"}, "t_start after t_end"),
    ({"t_start": 0.0, "t_end": 1.0, "speaker": "", "text": "x"}, "empty speaker"),
    ({"t_start": 0.0, "t_end": 1.0, "speaker": "A", "text": " "}, "empty text"),
    ({"t_start": "0", "t_end": 1.0, "speaker": "A", "text": "x"}, "t_start/t_end must be numbers"),
])
def test_a_bad_line_is_refused_with_its_number(bad, message):
    with pytest.raises(ValueError, match=rf"^meeting line 1: {message}"):
        check_lines([bad])


def test_a_line_going_back_in_time_is_refused():
    with pytest.raises(ValueError, match=r"^meeting line 2: t_start goes back"):
        check_lines([LINES[1], LINES[0]])
