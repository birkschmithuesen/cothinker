# tests/test_parity_port_seat.py
"""Wire seats against the real port stack, no browser."""
import time

import pytest

from tools.parity.fakes.port_seat import PortDesk, PortSeat
from tools.parity.targets.port_stack import PortStack


@pytest.fixture()
def stack(tmp_path):
    s = PortStack(["01"], tmp_path / "run", stt=None)
    s.start()
    yield s
    s.stop()


def _types(frames, d):
    return {f["json"].get("type") for f in frames if f["dir"] == d and isinstance(f["json"], dict)}


def test_seat_hello_is_answered(stack):
    seat = PortSeat(stack.ws_url("01"), 1, "parity-seat-1")
    seat.start(mic_allowed=True)
    time.sleep(1.0)
    frames = seat.frames()
    seat.close()
    assert "hello" in _types(frames, "c2s") and "mic_permission" in _types(frames, "c2s")
    assert "view_state" in _types(frames, "s2c")


def test_second_device_on_same_seat_is_refused(stack):
    a = PortSeat(stack.ws_url("01"), 2, "dev-a")
    b = PortSeat(stack.ws_url("01"), 2, "dev-b")
    a.start(mic_allowed=True)
    time.sleep(0.5)
    b.start(mic_allowed=True)
    time.sleep(1.0)
    views = [f["json"] for f in b.frames() if f["dir"] == "s2c" and f["json"].get("type") == "view_state"]
    a.close()
    b.close()
    assert any(v.get("view") == "seat_taken" for v in views)


def test_desk_cue_advance(stack):
    desk = PortDesk(stack.ws_url("01"))
    before = stack.room.current_phase()
    result = desk.control("cue_advance")
    desk.close()
    assert result is not None and stack.room.current_phase() != before


def test_stack_serves_results_and_feedback(tmp_path):
    import urllib.request
    stack = PortStack(["01"], tmp_path)
    stack.start()
    try:
        with urllib.request.urlopen(stack.feedback_url("01", 1), timeout=5) as r:
            assert r.status == 200
        with urllib.request.urlopen(stack.results_url(), timeout=5) as r:
            assert r.status == 200
    finally:
        stack.stop()
