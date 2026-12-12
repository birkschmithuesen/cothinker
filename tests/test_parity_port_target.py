# tests/test_parity_port_target.py
"""The port target runs a short scenario in Chromium (skips without Playwright/Chromium)."""
import json
import re
import types
from pathlib import Path

import pytest

from tools.parity import matrix, runner, scenario
from tools.parity.targets.port import PORT_CONTROLS, PORT_UNHANDLED_TAPS, PortTarget

REPO = Path(__file__).resolve().parents[1]
SMOKE = scenario.parse({"schema": scenario.SCHEMA, "id": "port-smoke", "domain": "workshop",
                        "tables": ["01"], "browser_seats": {"01": [1]},
                        "surfaces": ["phone", "odesk", "wall", "floor"],
                        "steps": [{"id": "open", "do": "cue", "cue": "0b"},
                                  {"id": "p1", "do": "join", "table": "01", "seat": 1, "mic": "allowed"},
                                  {"id": "p2", "do": "join", "table": "01", "seat": 2, "mic": "blocked"}]})


def runner_doc():
    return matrix.load()


def read_rows(directory):
    path = Path(directory) / "snapshot.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def chromium():
    pytest.importorskip("playwright.sync_api")
    t = PortTarget()
    reason = t.available()
    if reason:
        pytest.skip(reason)


def test_controls_exist_in_the_port():
    html = (REPO / "surfaces/inscribe_workshop/static/table.html").read_text(encoding="utf-8")
    room = (REPO / "surfaces/inscribe_workshop/room.py").read_text(encoding="utf-8")
    for control, (how, what) in PORT_CONTROLS.items():
        if how == "click":
            assert re.search(r'id="%s"' % re.escape(what.split()[0].lstrip("#")), html), control
        else:
            assert what["type"] in room, control


def test_unhandled_taps_are_known_controls():
    assert PORT_UNHANDLED_TAPS <= set(PORT_CONTROLS)


def test_unhandled_tap_is_unsupported_not_ok():
    from tools.parity.target import UnsupportedAction
    t = PortTarget()
    step = scenario.parse({"schema": scenario.SCHEMA, "id": "tap", "domain": "workshop", "tables": ["01"],
                           "browser_seats": {"01": [1]}, "surfaces": ["phone"],
                           "steps": [{"id": "t", "do": "tap", "seat": 1, "control": "start"}]}).steps[0]
    with pytest.raises(UnsupportedAction):
        t.act(step)


def test_smoke_scenario(tmp_path, chromium):
    t = PortTarget()
    runner.prepare_out(tmp_path)
    rc = runner.run(t, [SMOKE], runner_doc(), tmp_path)
    rows = read_rows(tmp_path / "port")
    steps = {r["step"]: r["status"] for r in rows if r["kind"] == "step"}
    assert rc == 0 and steps == {"open": "ok", "p1": "ok", "p2": "ok"}
    phone = [r for r in rows if r["kind"] == "view" and r["surface"] == "phone" and r["step"] == "p2"
             and r["source"] == "dom"]
    assert {r["variant"] for r in phone} == {"seat1"}
    assert all(Path(tmp_path / "port" / r["png"]).exists() for r in rows if r["kind"] == "view" and r["png"])


def test_release_macro_opens_the_results(tmp_path, chromium):
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "rel", "domain": "workshop", "tables": ["01"],
                           "surfaces": ["results"], "steps": [
                               {"id": "c9", "do": "cue", "cue": "9"},
                               {"id": "rel", "do": "macro", "name": "release-accept"}]})
    runner.prepare_out(tmp_path / "o")
    runner.run(PortTarget(), [scen], runner_doc(), tmp_path / "o")
    rows = [r for r in read_rows(tmp_path / "o" / "port") if r["kind"] == "view" and r["step"] == "rel"]
    assert rows and rows[0]["facts"]["results.entries"] >= 1


def test_failed_start_leaves_no_socket_patch(tmp_path, monkeypatch):
    import socket
    from tools.parity.targets import port as port_mod
    before = socket.socket.connect

    def boom(self):
        raise RuntimeError("stack start failed")
    monkeypatch.setattr(port_mod.PortStack, "start", boom)
    with pytest.raises(RuntimeError, match="stack start failed"):
        PortTarget().start(SMOKE, tmp_path)
    assert socket.socket.connect is before


def test_stop_releases_everything_when_a_close_raises():
    import socket
    from tools.parity.netguard import NetGuard
    before = socket.socket.connect
    t = PortTarget()
    t.guard = NetGuard().install()
    closed = []

    class Bad:
        def close(self):
            raise OSError("seat close failed")

    class Good:
        def close(self):
            closed.append("desk")
    t._wire[("01", 1)] = Bad()
    t._desks["01"] = Good()
    with pytest.raises(OSError, match="seat close failed"):
        t.stop()
    assert closed == ["desk"]
    assert socket.socket.connect is before


def _dirty(t):
    key = ("phone", "seat1")
    t._frames[key] = [{"dir": "s2c", "json": {"type": "turn"}}]
    t._last_turn[key] = {"type": "turn", "state": "ready"}
    t._http[key] = "200"
    t._seat_reason[key] = "taken"
    t._polls["/wall/room_mode.json"] = {"mode": "work"}
    t.stack, t.stt = types.SimpleNamespace(stop=lambda: None), object()


def _assert_clean(t):
    assert not (t._frames or t._last_turn or t._http or t._seat_reason or t._polls)
    assert t.stack is None and t.stt is None


def test_stop_clears_every_per_scenario_cache():
    t = PortTarget()
    _dirty(t)
    t.stop()
    _assert_clean(t)


def test_a_second_scenario_starts_with_clean_state(monkeypatch):
    pytest.importorskip("playwright.sync_api")
    t = PortTarget()
    _dirty(t)  # what the previous scenario left behind
    seen = {}
    monkeypatch.setattr(t, "_start", lambda *a: seen.update(clean=not (
        t._frames or t._last_turn or t._http or t._seat_reason or t._polls)))
    t.start(SMOKE, Path("."))
    try:
        assert seen == {"clean": True}
        _assert_clean(t)
    finally:
        t.stop()
