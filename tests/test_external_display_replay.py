"""The External Display drawn from one recorded checkpoint (#382)."""
from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.external_display import replay
from surfaces.external_display.app import create_app
from surfaces.external_display.layout import Layout
from tools.design_gate import recording
from tools.design_gate import render_external_display as rx

REPO = Path(__file__).resolve().parents[1]
LAYOUT = Layout.from_dict(json.loads(
    (REPO / "instances/example-workshop/content/external-display/layout.json").read_text("utf-8")))
WALL = {"schema": 1, "generated_at": 1765000000.5, "room_cue_index": 4, "groups": [
    {"table": "01", "poster": {"src": "/wall/plakat/01?v=2", "title": "x", "w": 3, "h": 4}}],
    "feedback_wall": {"posters": [{"table": "01", "src": "/wall/plakat/01?v=2"}]}}
BODIES = {"wand.json": WALL, "cue.json": {"at": 1, "index": 4, "schema": 1},
          "room_mode.json": {"mode": "transition", "label_key": "room.crossing", "colour": "#4A3ABF"},
          "seat_qr_gate.json": {"schema": 1, "state": "open"}}


def test_checkpoint_without_wall_state_is_an_error():
    with pytest.raises(replay.ReplayError, match="3"):
        replay.RecordedDisplay({"cue.json": {"index": 5}}, LAYOUT, poster_png=b"png", checkpoint="3")


@pytest.mark.parametrize("body", [[], "x", 5, [{"index": 1}]])
def test_recorded_cue_body_that_is_not_an_object_is_an_error(body):
    # mutant killed: `.get` on a list or string crashing with AttributeError
    bodies = {**BODIES, "cue.json": body}
    with pytest.raises(replay.ReplayError, match="7"):
        replay.RecordedDisplay(bodies, LAYOUT, poster_png=b"png", checkpoint="7")


def test_recorded_display_serves_the_recorded_bodies_through_the_router():
    shown = replay.RecordedDisplay(BODIES, LAYOUT, poster_png=b"\x89PNG", checkpoint="2")
    client = TestClient(create_app(shown, token="tok"))
    state = client.get("/wall/state.json?t=tok").json()
    # mutant killed: the old poster route left in place (every poster a broken image)
    assert state["groups"][0]["poster"]["src"] == "/wall/poster/01?v=2"
    assert state["feedback_wall"]["posters"][0]["src"] == "/wall/poster/01?v=2"
    assert state["cue_milestones"]["grid_hidden"] == list(LAYOUT.cues).index("2")
    cue = client.get("/wall/cue.json?t=tok").json()
    assert cue["index"] == 4 and cue["hint"] == LAYOUT.cue_for("2")["hint"]
    mode = client.get("/wall/room_mode.json?t=tok").json()
    assert mode["colour"] == "#4A3ABF" and mode["grid_fade"] is True
    assert client.get("/wall/seat_qr_gate.json?t=tok").json() == {"schema": 1, "state": "open"}
    assert client.get("/wall/control.json?t=tok").json() == {}
    assert client.get("/wall/poster/01?t=tok").content == b"\x89PNG"
    assert client.get("/wall/layout.json?t=tok").json() == LAYOUT.page_geometry()


class _Clock:
    def __init__(self, log):
        self.log = log

    def set_fixed_time(self, ms):
        self.log.append(("clock", ms))


class _Page:
    def __init__(self, log):
        self.log, self.clock = log, _Clock(log)

    def goto(self, url):
        self.log.append(("goto", url))

    def wait_for_timeout(self, ms):
        self.log.append(("wait", ms))

    def screenshot(self, path, full_page=False):
        self.log.append(("shot", Path(path).parent.name + "/" + Path(path).name, full_page))
        Path(path).write_bytes(b"png")

    def close(self):
        pass


class _Browser:
    def __init__(self):
        self.log = []

    def new_page(self, viewport=None):
        return _Page(self.log)


def _recording(tmp_path):
    rows = [{"checkpoint": "2", "source": s, "kind": "poll", "data": b} for s, b in BODIES.items()]
    rows.append({"checkpoint": "5-turn1-live", "source": "wand.json", "kind": "poll", "data": WALL})
    path = tmp_path / "behaviour.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_render_replay_shoots_every_wall_view_the_floor_and_the_room(tmp_path):
    browser = _Browser()

    @contextmanager
    def fake():
        yield browser
    out = rx.render_replay(tmp_path / "out", REPO / "instances/example-workshop", _recording(tmp_path),
                           wait_ms=13000, open_browser=fake)
    names = [p.relative_to(tmp_path / "out").as_posix() for p in out]
    # mutant killed: room or floor left out, or a mid-transition sample replayed
    assert names == [f"wall/2__{v}.png" for v in rx.wall_variants(LAYOUT)] + [
        "floor/2__full.png", "room/2__full.png"]
    # mutant killed: the clock pinned after navigation, or given in ms (Playwright reads seconds, so
    # Date.now() is 1000 times too large and every master timer reads 0:00: the cue 5 loss of #382)
    first_goto = next(i for i, e in enumerate(browser.log) if e[0] == "goto")
    assert browser.log[first_goto - 1] == ("clock", 1765000000.5)
    assert ("wait", 13000) in browser.log
    assert ("shot", "wall/2__panorama.png", True) in browser.log
    assert any("&wall=front" in e[1] for e in browser.log if e[0] == "goto")


def test_unknown_checkpoint_exits_2(tmp_path, capsys):
    code = rx.main([str(tmp_path / "out"), "--replay", str(_recording(tmp_path)), "--checkpoint", "nope"])
    assert code == 2
    assert "nope" in capsys.readouterr().err


def test_a_checkpoint_before_the_desk_wrote_a_cue_pointer_is_cue_zero():
    # The recorded run's first checkpoint has an empty cue body and no `room_cue_index`:
    # the previous wall treated "no cue pointer yet" as the room before the first cue.
    wall = {k: v for k, v in WALL.items() if k != "room_cue_index"}
    shown = replay.RecordedDisplay({"wand.json": wall, "cue.json": {}}, LAYOUT, poster_png=b"png", checkpoint="0")
    assert shown.cue()["index"] == 0


def test_a_cue_body_without_an_index_next_to_a_malformed_wall_index_is_still_an_error():
    wall = {**WALL, "room_cue_index": "x"}
    with pytest.raises(replay.ReplayError, match="9"):
        replay.RecordedDisplay({"wand.json": wall, "cue.json": {}}, LAYOUT, poster_png=b"png", checkpoint="9")


def test_the_previous_phase_key_vorstellen_is_the_introduce_timer():
    # mutant killed: the recorded key passes through unchanged; the page knows no timer under
    # it and cue 1b (the introduction round) shows no master timer on either wall (#382)
    wall = {**WALL, "master_timer_phase_key": "vorstellen", "phase_key": "vorstellen"}
    shown = replay.RecordedDisplay({**BODIES, "wand.json": wall}, LAYOUT, poster_png=b"png", checkpoint="1b")
    state = shown.wall_state()
    assert state["master_timer_phase_key"] == "introduce" and state["phase_key"] == "introduce"
    # a key the page knows, and a recorded null, stay as recorded
    other = replay.RecordedDisplay({**BODIES, "wand.json": {**WALL, "master_timer_phase_key": None,
                                                              "phase_key": "sort"}},
                                   LAYOUT, poster_png=b"png", checkpoint="5").wall_state()
    assert other["master_timer_phase_key"] is None and other["phase_key"] == "sort"
