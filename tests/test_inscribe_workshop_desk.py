# CoThinker — surfaces/inscribe_workshop: the operator desk and the room overview desk
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_inscribe_workshop_desk.py"""
from __future__ import annotations

import concurrent.futures
import dataclasses
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from shared.plugin_registry import load_plugin
from shared.kernel import PLUGIN_API_VERSION
from shared.instance import InstanceError
from shared.templates import PluginRef, load_template
from surfaces.inscribe_workshop import links
from surfaces.inscribe_workshop.app import create_app
from surfaces.inscribe_workshop.desk import Desk
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "golden" / "inscribe_workshop"
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
SECRET = "example-workshop-secret"
CLOCK_S = 1700000000.0


class RecordingPlugin:
    """A stand-in block that notes every action its runtime hands it."""
    api_version = PLUGIN_API_VERSION

    def __init__(self, block_id: str, log: list) -> None:
        self.id = block_id
        self._log = log
        self._ctx = None

    def start(self, ctx, config) -> None:
        self._ctx = ctx

    def on_event(self, ev):
        if ev.kind == "action":
            self._log.append((self.id, self._ctx.session_dir.name, ev.kind, dict(ev.payload)))
        return ()

    def stop(self) -> None:
        pass


def _with_block(template, block_id: str, phase_ids: tuple):
    """`template` with one more table block, running in the given phases."""
    declared = any(b.id == block_id for b in template.blocks)
    return dataclasses.replace(
        template,
        blocks=template.blocks if declared
        else template.blocks + (PluginRef(block_id, {"runs_in": "table"}),),
        phases=tuple(dataclasses.replace(p, blocks=p.blocks + (block_id,))
                     if p.id in phase_ids and block_id not in p.blocks else p
                     for p in template.phases))


def _room(tmp_path: Path, template=None, load=load_plugin) -> tuple[Room, Desk]:
    room = Room(template=template or load_template(TEMPLATE, "workshop"), run_dir=tmp_path,
                tables=("01", "02"), secret=SECRET, clock=lambda: CLOCK_S,
                log=lambda line: None, load=load)
    room.start()
    return room, Desk(room)


def _room_with(tmp_path: Path, block_id: str, phase_ids: tuple):
    log: list = []
    template = _with_block(load_template(TEMPLATE, "workshop"), block_id, phase_ids)
    room, desk = _room(tmp_path, template,
                       lambda bid: RecordingPlugin(bid, log) if bid == block_id else load_plugin(bid))
    return room, desk, log


def _seen(log: list, intent_id: str | None = None) -> list:
    """(block, table, intent id, payload) of every action a stand-in block got."""
    rows = [(b, t, p["intent_id"], p["payload"]) for b, t, _, p in log]
    return [r for r in rows if intent_id is None or r[2] == intent_id]


def _runs(room: Room) -> list:
    return [room.room_runtime] + [t.runtime for t in room.tables.values()]


def _history(room: Room) -> list:
    return [(h.from_id, h.to_id, h.cause) for h in room.room_runtime.phases.history()]


def _causes(room: Room) -> list[str]:
    return [h[2] for h in _history(room)]


def _everywhere(room: Room, phase: str) -> None:
    assert room.current_phase() == phase
    assert {r.phases.current().id for r in _runs(room)} == {phase}


def _go(desk: Desk, action: str, **fields) -> dict:
    return desk.apply({"action": action, **fields})


def _receive(ws, pool) -> str:
    """One line from a socket; a missing line fails the test instead of hanging it."""
    try:
        return pool.submit(ws.receive_text).result(timeout=10)
    except concurrent.futures.TimeoutError:
        raise AssertionError("no line received within 10 s") from None


def _until(ws, pool, typ: str) -> list[dict]:
    """The messages up to and including the first of type `typ`."""
    seen = []
    while True:
        seen.append(json.loads(_receive(ws, pool)))
        if seen[-1]["type"] == typ:
            return seen


def test_next_cue_advances_room_with_operator_cause(tmp_path):
    room, desk = _room(tmp_path)
    assert _go(desk, "cue_advance") == {"ok": True}
    _everywhere(room, "0b")
    for runtime in _runs(room):                    # the cause is recorded on every runtime
        assert runtime.phases.history()[-1].cause == "operator"
    assert _go(desk, "cue_advance", expected=0) == {"ok": False, "error": "cue_mismatch"}
    assert _go(desk, "cue_advance", expected="1") == {"ok": False, "error": "bad_expected"}
    assert _go(desk, "cue_advance", expected=1) == {"ok": True}
    _everywhere(room, "1")
    assert len(_history(room)) == 2
    for fields in ({}, {"force": True}):           # a next step is the table's, not a cue move
        assert _go(desk, "next_step", **fields) == {"ok": True, "demo_material": False}
    _everywhere(room, "1")
    assert len(_history(room)) == 2
    assert _go(desk, "no_such_action") == {"ok": False, "error": "bad_action"}
    for _ in range(9):
        assert _go(desk, "cue_advance") == {"ok": True}
    _everywhere(room, "9")
    assert _go(desk, "cue_advance") == {"ok": True}     # the last cue: nowhere to go
    _everywhere(room, "9")
    assert len(_history(room)) == 11
    assert set(_causes(room)) == {"operator"}

    static = tmp_path / "static"
    static.mkdir()
    (static / "desk.html").write_text("<p>desk</p>", encoding="utf-8")
    (static / "gp-desk.html").write_text("<p>overview</p>", encoding="utf-8")
    tok = links.table_token(SECRET, "01")
    with TestClient(create_app(room, static_dir=static)) as client:
        page = client.get(f"/table/01/desk?t={tok}")
        assert (page.status_code, page.text) == (200, "<p>desk</p>")
        assert client.get(f"/desk?t={tok}").text == "<p>overview</p>"
        for path in ("/table/01/desk", "/table/01/desk?t=wrong", f"/table/02/desk?t={tok}",
                     "/desk"):
            assert client.get(path).status_code == 404, path
        for gone in ("/table/01/desk/action", "/desk/action"):
            assert client.post(f"{gone}?t={tok}", json={"action": "cue_back"}).status_code in (404, 405)

    ws_room, _ = _room(tmp_path / "ws")                 # the desk over the table's socket
    _go(ws_room.desk, "jump", target="interview_start")
    _go(ws_room.desk, "cue_advance")
    _everywhere(ws_room, "4")
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        with TestClient(create_app(ws_room)) as client:
            with pytest.raises(WebSocketDisconnect):          # the wrong token is not let in
                with client.websocket_connect("/table/01/ws?t=wrong"):
                    pass
            with client.websocket_connect(f"/table/01/ws?t={tok}") as desk_ws, \
                    client.websocket_connect(f"/table/01/ws?t={tok}") as other_ws:
                desk_ws.send_text(json.dumps({"type": "hello", "table": "01", "client": "desk"}))
                first = _until(desk_ws, pool, "desk_state")
                assert [m["type"] for m in first] == [
                    "speak_queue", "room_mode", "goodbye", "start_lock", "desk_state"]
                assert json.loads(_receive(desk_ws, pool))["type"] == "seats"
                desk_ws.send_text(json.dumps({"type": "desk_control", "action": "cue_back",
                                              "id": "c1"}))
                answer = _until(desk_ws, pool, "desk_control_result")[-1]
                assert (answer["action"], answer["ok"], answer["cause"]) == ("cue_back", True, None)
                other_ws.send_text(json.dumps({"type": "desk_control", "action": "cue_back"}))
                refusal = _until(other_ws, pool, "desk_control_result")[-1]
                assert "action" not in refusal
                assert (refusal["ok"], refusal["error"]) == (False, "not_desk")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    _everywhere(ws_room, "3")                           # the refused one did not move the room
    assert _causes(ws_room)[-1] == "operator:back"


def test_back_and_jump_recorded_and_reversible(tmp_path):
    room, desk = _room(tmp_path)
    assert _go(desk, "jump", target="sort") == {"ok": True, "demo_material": False}
    _everywhere(room, "5")
    assert _causes(room)[-1] == "operator:jump"
    for target in ("5", "nowhere"):                     # only the desk's named targets
        assert _go(desk, "jump", target=target) == {"ok": False, "error": "bad_target"}
    assert _go(desk, "cue_back") == {"ok": True}
    _everywhere(room, "4")
    assert _go(desk, "undo") == {"ok": True}            # the back is reversed ...
    _everywhere(room, "5")
    assert _go(desk, "undo") == {"ok": True}            # ... and so is the jump
    _everywhere(room, "4")
    assert _go(desk, "undo") == {"ok": True}
    _everywhere(room, "5")
    expected = [("0", "5", "operator:jump"), ("5", "4", "operator:back"),
                ("4", "5", "operator:undo"), ("5", "4", "operator:undo"),
                ("4", "5", "operator:undo")]
    assert _history(room) == expected
    for runtime in _runs(room):                         # every runtime kept the same record
        assert [(h.from_id, h.to_id, h.cause) for h in runtime.phases.history()] == expected
    fresh, _ = _room(tmp_path)                          # the cue is derived from the history on disk
    assert fresh.current_phase() == "5"
    fresh.stop()
    other = _room(tmp_path / "other")[1]
    assert _go(other, "cue_back") == {"ok": True}       # at the first cue: nothing to go back to
    assert _go(other, "undo") == {"ok": False, "error": "nothing_to_undo"}

    mode = tmp_path / "mode"
    room, desk = _room(mode)
    assert _go(desk, "room_transition", target="envision") == {"ok": True}
    assert room.room_mode()["mode"] == "transition"
    _go(desk, "jump", target="sort")
    assert _go(desk, "undo") == {"ok": True}
    assert room.room_mode()["mode"] == "transition"     # only the mode's own taps change it
    _go(desk, "jump", target="sort")
    assert _go(desk, "cue_back", room_target="envision") == {"ok": True}
    assert room.room_mode()["label_key"] == "room.envision"
    assert _go(desk, "cue_back") == {"ok": True}        # no room target: back to work
    assert room.room_mode() == {"mode": "work", "label_key": None, "colour": None}
    before = len(_history(room))
    for field, value, error in (("room_target", "x", "bad_target"), ("step_target", "x", "bad_target"),
                                ("seat_qr_gate_open", "yes", "bad_value")):
        assert _go(desk, "cue_back", **{field: value}) == {"ok": False, "error": error}
    assert len(_history(room)) == before                # a refused back moves nothing


def test_reset_returns_to_first_cue(tmp_path):
    room, desk = _room(tmp_path)
    _go(desk, "jump", target="sort")
    assert _go(desk, "room_transition", target="envision") == {"ok": True}
    assert _go(desk, "room_transition", target="x") == {"ok": False, "error": "bad_target"}
    phone: list[dict] = []
    conn = Connection(lambda line: phone.append(json.loads(line)) or True)
    table = room.table("01")
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": 1, "device": "dev-a"}))
    modes = [m for m in phone if m["type"] == "room_mode"]
    assert [{k: m[k] for k in ("mode", "label_key", "colour")} for m in modes] == [
        {"mode": "transition", "label_key": "room.envision", "colour": "#8A2F4F"}]
    assert "room_look" not in modes[0]
    room.stop()

    room, desk = _room(tmp_path)                        # a restart keeps the mode
    phone.clear()
    conn = Connection(lambda line: phone.append(json.loads(line)) or True)
    room.table("01").connect(conn)
    room.table("01").on_text(conn, json.dumps({"type": "hello", "seat": 1, "device": "dev-a"}))
    assert [m["mode"] for m in phone if m["type"] == "room_mode"] == ["transition"]
    assert _go(desk, "cue_advance") == {"ok": True}
    assert room.room_mode()["mode"] == "transition"
    assert _go(desk, "undo") == {"ok": True}
    _everywhere(room, "5")
    assert _go(desk, "cue_reset") == {"ok": True}
    _everywhere(room, "0")
    assert _causes(room)[-1] == "operator:reset"
    assert room.room_mode() == {"mode": "work", "label_key": None, "colour": None}
    assert len(_history(room)) == 4                     # the history is kept, not erased
    state = desk.state("01")
    assert (state["reset_at"], state["anchor_ms"], state["actual_start_ms"]) == (
        CLOCK_S * 1000.0, None, {})
    assert _go(desk, "undo") == {"ok": True}            # a reset is reversible
    _everywhere(room, "5")
    assert _go(desk, "cue_reset") == {"ok": True}
    assert _go(desk, "cue_reset") == {"ok": True}       # already there: nothing to move
    _everywhere(room, "0")
    assert _go(desk, "reset") == {"ok": False, "error": "bad_action"}   # not a desk action here


def test_skip_intro_reaches_intro_round(tmp_path):
    room, desk, log = _room_with(tmp_path, "intro-round", ("0b", "1", "1b"))
    assert _go(desk, "skip_roles") == {"ok": True, "assigned": []}
    assert _go(desk, "vorstellen_skip") == {"ok": False, "error": "not_vorstellen"}
    assert log == []                                    # the opening runs no intro round
    _go(desk, "cue_advance")
    _go(desk, "cue_advance")
    _everywhere(room, "1")
    assert _go(desk, "skip_roles") == {"ok": True, "assigned": []}
    assert _seen(log) == [("intro-round", "01", "desk:skip_roles", {})]   # table 01 only
    assert _go(desk, "vorstellen_skip") == {"ok": False, "error": "not_vorstellen"}
    _go(desk, "cue_advance")
    _everywhere(room, "1b")
    assert _go(desk, "vorstellen_skip") == {"ok": True, "skipped": None}
    assert _seen(log) == [("intro-round", "01", "desk:skip_roles", {}),
                          ("intro-round", "01", "desk:vorstellen_skip", {})]
    assert _causes(room) == ["operator"] * 3            # no phase move of its own


def test_vorstellen_skip_moves_the_real_intro_round_to_the_next_person(tmp_path):
    """The operator's "Next person" through the real Desk and the real
    intro-round block (no stand-in): `current` moves P1 -> P2 and the phones
    get that `vorstellen` round."""

    class _Instance:
        def plugin_config(self, block_id: str) -> dict:
            return {"persons": ["P1", "P2", "P3"]} if block_id == "intro-round" else {}

        def content(self, rel: str) -> Path:
            raise InstanceError(f"content {rel} missing")

    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path,
                tables=["01"], instance=_Instance(), secret=SECRET,
                base_url="https://phone.example.org", passive_view="combined",
                small_tables=True, start_from_desk=True, clock=lambda: CLOCK_S,
                log=lambda line: None)
    room.start()
    desk = Desk(room)
    room.advance("1b", "operator")
    table = room.table("01")
    sent: list[str] = []
    table.connect(Connection(lambda data: sent.append(data) or True))
    sent.clear()

    assert _go(desk, "vorstellen_skip") == {"ok": True, "skipped": None}
    rounds = [m for m in map(json.loads, sent) if m.get("type") == "vorstellen"]
    assert rounds and rounds[-1]["current"] == "P2"
    assert rounds[-1]["speaking"] is None


def test_pass_turn_reaches_interview_round(tmp_path):
    room, desk, log = _room_with(tmp_path, "interview-round", ("3",))
    assert _go(desk, "jump", target="interview_start") == {"ok": True, "demo_material": False}
    _everywhere(room, "3")
    assert _go(desk, "pass_turn") == {"ok": True, "from_seat": None, "to_seat": None}
    assert _seen(log, "desk:pass_turn") == [("interview-round", "01", "desk:pass_turn", {})]
    assert _seen(log, "desk:jump") == [("interview-round", "01", "desk:jump",
                                        {"target": "interview_start", "turn": None})]
    assert _history(room) == [("0", "3", "operator:jump")]     # a pass moves no phase

    assert _go(desk, "jump", target="feedback") == {"ok": True, "demo_material": False}
    _everywhere(room, "8")
    room.speak_tap("01", 2, "speak_request")
    room.speak_tap("02", 3, "speak_request")

    def speaking() -> str:
        queue = [i for i in room.room_runtime.intents.current() if i.id == "queue:room"][-1]
        return queue.payload["speaking"]["pid"]

    assert speaking() == "01:P2"
    assert _go(desk, "pass_turn") == {"ok": True, "from_seat": None, "to_seat": None}
    assert speaking() == "02:P3"                        # the floor went to the next person
    _everywhere(room, "8")


def test_evaluate_now_reaches_condense(tmp_path):
    room, desk, log = _room_with(tmp_path, "condense", ("5", "8"))
    assert _go(desk, "evaluate_now") == {"ok": False, "error": "not_due"}
    assert log == []
    _everywhere(room, "0")
    _go(desk, "jump", target="sort")
    assert _go(desk, "evaluate_now") == {"ok": True}
    assert _seen(log, "desk:evaluate") == [("condense", "01", "desk:evaluate", {})]
    _everywhere(room, "5")                              # evaluating is not a cue move
    assert _history(room) == [("0", "5", "operator:jump")]
    _go(desk, "jump", target="prologue")
    _everywhere(room, "6")
    assert _go(desk, "evaluate_now") == {"ok": False, "error": "not_due"}


def test_desk_state_matches_golden(tmp_path):
    cases = sorted(GOLDEN.glob("*.input.json"))
    assert len(cases) >= 4
    for path in cases:
        name = path.name.removesuffix(".input.json")
        case = json.loads(path.read_text(encoding="utf-8"))
        expected = json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8"))
        clock = [case["clock_s"]]
        room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path / name,
                    tables=tuple(case["tables"]), secret=SECRET, clock=lambda: clock[0],
                    log=lambda line: None)
        room.start()
        desk = Desk(room)
        lines: list[str] = []
        captured = Connection(lambda line: lines.append(line) or True)
        hidden: dict[str, Connection] = {}
        for step in case["steps"]:
            op = step["op"]
            if op == "clock":
                clock[0] = step["s"]
            elif op == "attach_desk":
                desk.attach(step["table"], captured)
            elif op == "attach_phone":
                room.table(step["table"]).connect(captured)
            elif op == "control":
                if step["socket"] == "captured":
                    conn = captured
                else:
                    conn = hidden.get(step["table"])
                    if conn is None:
                        conn = hidden[step["table"]] = Connection(lambda line: True)
                        desk.attach(step["table"], conn)
                room.table(step["table"]).on_text(
                    conn, json.dumps({"type": "desk_control", **step["msg"]}))
            elif op == "emit_desk_state":
                desk.send_state(step["table"], captured)
        assert lines == expected["lines"], name
        room.stop()


def test_the_phone_room_mode_flags_only_the_grid_milestone_transition(tmp_path):
    """The phone starts its grid ride on `grid_fade`, not on a label: the time-travel
    transition carries the flag, every other transition (and work) does not."""
    room, desk = _room(tmp_path)
    phone: list[dict] = []
    conn = Connection(lambda line: phone.append(json.loads(line)) or True)
    table = room.table("01")
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": 1, "device": "dev-a"}))
    for target in ("time_travel", "envision"):
        phone.clear()
        assert _go(desk, "room_transition", target=target) == {"ok": True}
        live = [m for m in phone if m["type"] == "room_mode"]
        assert live and all(m["mode"] == "transition" for m in live)
        expected = True if target == "time_travel" else None
        assert live[-1].get("grid_fade") is expected
        assert room.room_mode().get("grid_fade") is expected
    _go(desk, "room_go")
    assert "grid_fade" not in room.room_mode()
    room.stop()
