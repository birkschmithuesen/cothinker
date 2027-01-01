# CoThinker — surfaces/inscribe_workshop: the InScribe Workshop surface
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_workshop/tests/test_inscribe_workshop_surface.py"""
from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import json
import re
import sys
import time
import tomllib
from pathlib import Path

import pytest

from plugins.contrast_pairs import SORT_PHASE
from shared.instance import InstanceError
from shared.plugin_registry import load_plugin
from shared.modules import CoreEvent
from shared.speechmatics import SttEvent
from shared.stt import SttConfig
from shared.stt import open_stt as real_open_stt
from shared.surface import ViewIntent
from shared.templates import load_template
from surfaces.external_display import display as display_mod
from surfaces.inscribe_workshop import wire
from surfaces.inscribe_workshop.room import Connection, Room
from surfaces.inscribe_workshop.wire import TableWire, WireRule, envelope

CHUNK = bytes(1280)  # 40 ms of s16le mono 16 kHz


def _until(pred, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.005)
    return False


class _FakeEngine:
    """In-memory stand-in for a Speechmatics stream (the surface
    `shared.stt_inprocess.InprocessSession` expects): no network."""

    def __init__(self) -> None:
        self.sent: list = []
        self.closed = 0
        self._q: asyncio.Queue = asyncio.Queue()
        self._loop = None

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()

    async def send_pcm(self, chunk: bytes) -> None:
        self.sent.append(chunk)

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self) -> None:
        self.closed += 1
        await self._q.put(None)

    def push(self, ev) -> None:
        self._loop.call_soon_threadsafe(self._q.put_nowait, ev)

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import tools.publish_check as publish_check  # noqa: E402
from tools.design_gate.reference_diff import load_states  # noqa: E402

GOLDEN = REPO / "tests" / "fixtures" / "inscribe_workshop" / "golden"
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"


def _golden(name: str) -> dict:
    return json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))


def _phase_ids() -> list[str]:
    return [p.id for p in load_template(TEMPLATE, "workshop").phases]


def _bar(current: str, phases: list[str]) -> ViewIntent:
    return ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                      payload={"current": current, "phases": phases})


# The contrast-pairs block's one-time sort intent on entering the sort phase
# (issue #96), with no pairs_call/themes_call injected: `_enter_sort` always
# settles on this payload, which `_replay` otherwise never sees since it only
# feeds phase:bar intents, never a Room running the block.
_INERT_SORT_INTENT = ViewIntent(id="sort:pairs", block="contrast-pairs", kind="status",
                                audience="room", payload={"pairs": [], "state": "none",
                                                          "reason": "format"})


def _replay(golden: dict, phases: list[str]) -> dict[str, list[str]]:
    """Feed the golden's advance/back steps to one TableWire per table as
    phase:bar intents; envelope every message with a local counter."""
    cfg = golden["config"]
    t_emit_ms = cfg["clock_s"] * 1000.0
    wires = {nn: TableWire(nn, phases, start_from_desk=cfg["start_from_desk"])
             for nn in cfg["tables"]}
    seqs = {nn: 0 for nn in wires}
    out: dict[str, list[str]] = {nn: [] for nn in wires}
    entered_sort = {nn: False for nn in wires}
    current = phases[0]
    for w in wires.values():              # the start intent: silent restore
        assert w.on_intent(_bar(current, phases)) == []
    for step in golden["steps"]:
        if step["op"] == "advance":
            current = step["to"]
        elif step["op"] == "back":
            current = phases[phases.index(current) - 1]
        else:
            continue
        entering_sort = step["op"] == "advance" and current == SORT_PHASE
        for nn, w in wires.items():
            intents = list(w.on_intent(_bar(current, phases)))
            if entering_sort and not entered_sort[nn]:
                entered_sort[nn] = True
                intents += w.on_intent(_INERT_SORT_INTENT)
            for typ, payload in intents:
                seqs[nn] += 1
                out[nn].append(envelope(typ, payload, seqs[nn], t_emit_ms))
    return out


def test_phase_bar_maps_to_step_and_goodbye_matches_golden():
    phases = _phase_ids()
    assert phases == ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
    for name in ("phase_walk", "phase_back"):
        golden = _golden(name)
        assert golden["expected"], name
        assert _replay(golden, phases) == golden["expected"], name


def test_wire_rule_unique_per_message_type():
    types = [rule.type for rule in wire.WIRE]
    assert len(types) == len(set(types))
    assert not set(types) & set(wire.SURFACE_TYPES)
    assert all(rule.prefix for rule in wire.WIRE)
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=True)
    table.on_intent(_bar("0", phases))
    timer = ViewIntent(id="timer:current", block="timer", kind="status", audience="room",
                       payload={"remaining_s": 60})
    unknown = ViewIntent(id="unknown:thing", block="x", kind="status", audience="room",
                         payload={})
    assert table.on_intent(timer) == []
    assert table.on_intent(unknown) == []
    rule = wire.WIRE[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        rule.type = "other"  # type: ignore[misc]
    assert isinstance(rule, WireRule)


def test_block_output_message_matches_golden_fixture():
    golden = _golden("capture_bullets_wire")
    for case in golden["cases"]:
        got = wire.block_output_message(case["payload"])
        expected = tuple(case["expected"]) if case["expected"] is not None else None
        assert got == expected, case["payload"]


def _room(tmp_path: Path, golden: dict, **kw) -> tuple[Room, dict[str, list[str]]]:
    cfg = golden["config"]
    room = Room(template=load_template(TEMPLATE, cfg["format"]), run_dir=tmp_path,
                tables=cfg["tables"], secret=cfg["secret"], base_url=cfg["base_url"],
                passive_view=cfg["passive_view"], small_tables=cfg["small_tables"],
                start_from_desk=cfg["start_from_desk"], clock=lambda: cfg["clock_s"],
                log=lambda line: None, **kw)
    lines: dict[str, list[str]] = {nn: [] for nn in cfg["tables"]}
    room.start()
    return room, lines


def _play(room: Room, golden: dict, lines: dict[str, list[str]],
          after_each=None) -> None:
    """Run the golden's steps; lines are recorded from `record_from_here` on."""
    live = {nn: [] for nn in lines}
    for nn in lines:
        def send(data, nn=nn):
            live[nn].append(data)
            return True
        room.table(nn).connect(Connection(send))
    for step in golden["steps"]:
        op = step["op"]
        if op == "advance":
            room.advance(step["to"], step["cause"])
        elif op == "back":
            room.back(step["cause"])
        elif op == "record_from_here":
            for nn in live:
                live[nn].clear()
        elif op == "speak_tap":
            room.speak_tap(step["table"], step["seat"], step["kind"], step["cause"])
        if after_each:
            after_each(step)
    for nn in lines:
        lines[nn].extend(live[nn])


def _history(run: Path) -> list[dict]:
    path = run / ".blocks" / "phase-history.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_room_advance_moves_every_table(tmp_path):
    golden = _golden("phase_walk")
    room, lines = _room(tmp_path, golden)
    seen: list[tuple] = []

    def check(step):
        if step["op"] == "advance":
            phases = {t.runtime.phases.current().id for t in room.tables.values()}
            seen.append((room.room_runtime.phases.current().id, phases, room.current_phase()))

    _play(room, golden, lines, check)
    assert seen and all(r == c and p == {r} for r, p, c in seen)
    assert lines == golden["expected_room"]
    runs = [tmp_path / "room"] + [tmp_path / "tables" / nn for nn in golden["config"]["tables"]]
    for run in runs:
        history = _history(run)
        assert len(history) == 11
        assert all(h["cause"] == "operator" for h in history)


def test_room_back_returns_every_table(tmp_path):
    golden = _golden("phase_back")
    room, lines = _room(tmp_path, golden)
    _play(room, golden, lines)
    assert lines == golden["expected_room"]
    assert room.current_phase() == "5"
    assert room.table("01").runtime.phases.current().id == "5"
    assert room.room_runtime.phases.current().id == "5"
    assert _history(tmp_path / "tables" / "01")[-1]["cause"] == "back"
    for expected, cause in (("4", "again"), ("3", "once more")):
        assert room.back(cause)
        assert room.current_phase() == expected
        for run in (tmp_path / "room", tmp_path / "tables" / "01"):
            assert _history(run)[-1]["cause"] == cause
        assert {t.runtime.phases.current().id for t in room.tables.values()} == {expected}
    room.advance("0", "operator")
    assert room.back("first") is False
    assert room.current_phase() == "0"


def test_vad_message_reaches_only_the_seats_own_connection(tmp_path):
    """Table.on_text's "vad" branch builds a seat_status_intent (audio.py) and hands it
    to Table.handle_intent, which used to reach TableWire.on_intent and get dropped
    (no rule for "seat:status") -- the regression is the whole path, not the intent
    alone: it must reach the seat's own connection, and nobody else's."""
    golden = _golden("phase_walk")
    room, _ = _room(tmp_path, golden)
    table = room.table("01")
    seat_sent: list[dict] = []
    other_sent: list[dict] = []
    seat_conn = Connection(lambda data: seat_sent.append(json.loads(data)) or True)
    other_conn = Connection(lambda data: other_sent.append(json.loads(data)) or True)
    table.connect(seat_conn)
    table.connect(other_conn)
    table.on_text(seat_conn, json.dumps({"type": "hello", "seat": 3}))
    table.on_text(other_conn, json.dumps({"type": "hello", "seat": 1}))
    seat_sent.clear()
    other_sent.clear()
    table.on_text(seat_conn, json.dumps({"type": "vad", "speaking": True, "t": 1.0, "id": "vad-1"}))
    assert [m["type"] for m in seat_sent] == ["seat_status"]
    assert seat_sent[0]["seat"] == 3
    assert seat_sent[0]["speaking"] is True
    assert other_sent == []


def test_workshop_room_wires_external_display(tmp_path):
    golden = _golden("phase_walk")
    room, _ = _room(tmp_path, golden)
    assert room.display is not None
    assert display_mod.attach(room.room_runtime) is not None


def test_room_seats_reach_the_external_display(tmp_path):
    """A seat that says hello at a table shows on the floor and the wall: the
    display reads the room's tables through its board source."""
    golden = _golden("phase_walk")
    room, _ = _room(tmp_path, golden)
    assert room.display.floor_seats()["01"]["connected"] == []
    table = room.table("01")
    conn = Connection(lambda data: True)
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": 2}))
    assert room.display.floor_seats()["01"]["connected"] == [2]
    group = next(g for g in room.display.wall_state()["groups"] if g["table"] == "01")
    assert group["table"] == "01"
    room.stop()


class _Probe:
    id = "capture-bullets"
    api_version = 1

    def __init__(self, raw: Path, fail: bool = False) -> None:
        self.raw, self.fail, self.seen = raw, fail, []

    def start(self, ctx, config) -> None:
        pass

    def stop(self) -> None:
        pass

    def on_event(self, ev: CoreEvent):
        if ev.kind == "utterance":
            self.seen.append((ev.payload, self.raw.read_text(encoding="utf-8")))
            if self.fail:
                raise RuntimeError("probe")
        return ()


def _probe_room(tmp_path: Path, fail: bool = False):
    golden = _golden("phase_walk")
    probes = {}

    def load(block_id: str):
        if block_id != "capture-bullets":
            return load_plugin(block_id)
        nn = "01" if "01" not in probes else "02"
        probes[nn] = _Probe(tmp_path / "tables" / nn / "raw.jsonl", fail and nn == "01")
        return probes[nn]

    room, _ = _room(tmp_path, golden, load=load)
    for to in ("0b", "1", "1b", "2", "3"):
        room.advance(to, "operator")
    return room, probes


def test_final_reaches_raw_transcript_before_blocks(tmp_path):
    room, probes = _probe_room(tmp_path)
    final = {"text": "Gr\u00fcne Br\u00fccke", "speaker": "P2", "turn_id": 7,
             "t_start": 1.5, "t_end": 3.25, "at": 1700000000.0, "extra": "kept"}
    room.feed_final("01", final)
    payload, raw_seen = probes["01"].seen[0]
    assert raw_seen == json.dumps(final, ensure_ascii=False) + "\n"
    assert payload == {k: final[k] for k in ("text", "speaker", "turn_id", "t_start", "t_end", "at")}
    assert not probes["02"].seen
    assert not (tmp_path / "tables" / "02" / "raw.jsonl").exists()
    room.feed_final("01", {"text": "second"})
    assert (tmp_path / "tables" / "01" / "raw.jsonl").read_text(encoding="utf-8").count("\n") == 2
    # a block that raises does not lose the raw line
    room, probes = _probe_room(tmp_path / "failing", fail=True)
    room.feed_final("01", {"text": "kept"})
    raw = (tmp_path / "failing" / "tables" / "01" / "raw.jsonl").read_text(encoding="utf-8")
    assert raw == json.dumps({"text": "kept"}, ensure_ascii=False) + "\n"
    assert probes["01"].seen


class _BulletProbe:
    """A fake capture-bullets block (issue #65): one "utterance" turns into
    one "bullet" `block_output` event -- the block's own real shape is one
    event per CLOSED answer, carrying the whole answer's `bullets`/`terms`
    arrays (`plugins/capture_bullets/__init__.py`), not one event per note --
    so the test can check it reaches the phone through
    `Table.handle_block_output` without a real model call."""
    id = "capture-bullets"
    api_version = 1

    def start(self, ctx, config) -> None:
        pass

    def stop(self) -> None:
        pass

    def on_event(self, ev: CoreEvent):
        if ev.kind != "utterance":
            return ()
        return (CoreEvent("block_output", {
            "from": "capture-bullets", "kind": "bullet", "answer_id": "answer-1",
            "person": ev.payload.get("speaker"), "bullets": [ev.payload.get("text")],
            "terms": [], "final": True}),)


def test_capture_bullets_block_output_reaches_the_phone(tmp_path):
    golden = _golden("phase_walk")

    def load(block_id: str):
        return _BulletProbe() if block_id == "capture-bullets" else load_plugin(block_id)

    room, _ = _room(tmp_path, golden, load=load)
    for to in ("0b", "1", "1b", "2", "3"):
        room.advance(to, "operator")
    sent: list[str] = []
    room.table("01").connect(Connection(lambda data: sent.append(data) or True))
    room.feed_final("01", {"text": "I want three-week rehearsals", "speaker": "P1"})
    # issue #383 (L-3): the final is relayed as the live transcript (`words`, `words_confirmed`)
    # before the block's bullets frame, as the previous implementation sent `words` first
    types = [json.loads(s)["type"] for s in sent]
    assert types.index("words") < types.index("bullets_live")
    bullets = [json.loads(s) for s in sent if json.loads(s)["type"] == "bullets_live"]
    assert len(bullets) == 1
    line = bullets[0]
    assert line["type"] == "bullets_live"
    assert line["answer_id"] == "answer-1"
    assert line["person"] == "P1"
    assert line["bullets"] == ["I want three-week rehearsals"]
    assert line["terms"] == []
    assert line["final"] is True


def test_room_opens_one_stt_session_per_table_and_feeds_finals(tmp_path):
    """Table/Room wiring of `surfaces.inscribe_workshop.audio` end to end: a
    real `InprocessSession` per table (over an in-memory fake engine, no
    network), PCM reaching only its own table's engine, and a recognised
    final -- read on the audio reader's own worker thread -- landing in that
    table's raw transcript through `Room.feed_final`, labelled by the mic
    holder."""
    golden = _golden("phase_walk")
    engines: list[_FakeEngine] = []

    def stub_open_stt(cfg):
        eng = _FakeEngine()
        engines.append(eng)
        return real_open_stt(cfg, engine_factory=lambda speakers, eng=eng: eng)

    cfg = SttConfig(transport="inprocess", url="", engine="speechmatics-eu")
    room, _ = _room(tmp_path, golden, stt_config=cfg, open_stt=stub_open_stt)
    try:
        nns = list(golden["config"]["tables"])
        assert len(nns) >= 2
        assert len(engines) == len(nns)                        # one session opened per table
        sessions = [room.table(nn).audio_session for nn in nns]
        assert all(s is not None for s in sessions)
        assert len({id(s) for s in sessions}) == len(sessions)  # none shared across tables

        nn0, eng0 = nns[0], engines[0]
        assert _until(lambda: sessions[0].state == "ok")
        room.table(nn0).on_pcm(CHUNK)                           # the websocket binary-frame branch
        assert _until(lambda: eng0.sent == [CHUNK])
        for eng in engines[1:]:
            assert eng.sent == []                               # never another table's engine

        room.table(nn0).audio_stage.set_holder("P2", at=0.0)    # the pipeline's own mic holder
        eng0.push(SttEvent(kind="final", text="hi", speaker_label="SPK1",
                           start_s=0.0, end_s=0.03, msg_id="m"))
        eng0.push(SttEvent(kind="eou", text="", speaker_label=None,
                           start_s=None, end_s=None, msg_id="e"))
        raw_path = tmp_path / "tables" / nn0 / "raw.jsonl"
        assert _until(lambda: raw_path.exists() and raw_path.read_text(encoding="utf-8").strip())
        last = json.loads(raw_path.read_text(encoding="utf-8").splitlines()[-1])
        assert last["text"] == "hi" and last["speaker"] == "P2"
    finally:
        room.stop()
    assert all(eng.closed >= 1 for eng in engines)


def test_queue_maps_to_speak_queue_matches_golden(tmp_path):
    golden = _golden("speak_queue")
    room, lines = _room(tmp_path, golden)
    _play(room, golden, lines)
    assert lines == golden["expected"]
    # pure: outside feedback a room queue intent maps to nothing
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=True)
    table.on_intent(_bar("0", phases))
    table.on_intent(_bar("5", phases))
    assert table.step == "sort"
    queue = ViewIntent(id="queue:room", block="speaker-queue", kind="status", audience="room",
                       payload={"mode": "queue", "speaking": None, "waiting": [], "round": None})
    assert table.on_intent(queue) == []


def test_sort_intent_reaches_phone_during_sort_step():
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=True)
    table.on_intent(_bar("0", phases))
    sort_intent = ViewIntent(id="sort:pairs", block="contrast-pairs", kind="status",
                             audience="room", payload={"pairs": [{"id": "t1"}]})
    # outside the sort step, the intent maps to nothing
    assert table.on_intent(sort_intent) == []
    table.on_intent(_bar("5", phases))
    assert table.step == "sort"
    assert table.on_intent(sort_intent) == [("sort", {"pairs": [{"id": "t1"}]})]
    # an id the TableWire does not know falls through to the default empty list
    unknown = ViewIntent(id="unknown:thing", block="x", kind="status", audience="room",
                         payload={})
    assert table.on_intent(unknown) == []


def test_intro_round_broadcasts_pass_through_unchanged():
    """issue #90: `vorstellen:room`/`vorstellen_points`/`role_names` have no
    per-table state to combine with, unlike `phase:bar`/`queue:room` --
    every table's phones get the same payload the block emitted."""
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=True)
    table.on_intent(_bar("0", phases))
    vorstellen = ViewIntent(id="vorstellen:room", block="intro-round", kind="queue", audience="room",
                            payload={"order": ["P1"], "current": "P1"})
    assert table.on_intent(vorstellen) == [("vorstellen", {"order": ["P1"], "current": "P1"})]
    names = ViewIntent(id="role_names", block="intro-round", kind="status", audience="room",
                       payload={"names": {"P1": "scout"}})
    assert table.on_intent(names) == [("role_names", {"names": {"P1": "scout"}})]


def test_role_names_carry_the_bare_role_on_the_phone():
    """The phone's headings show the bare role, as in the original: the block's
    "Given · Role" label is reduced to the part after the last " · "; a label
    without the separator stays as it is."""
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=True)
    table.on_intent(_bar("0", phases))
    names = ViewIntent(id="role_names", block="intro-round", kind="status", audience="room",
                       payload={"names": {"P1": "Maria · Visitor", "P2": "scout"}})
    assert table.on_intent(names) == [("role_names", {"names": {"P1": "Visitor", "P2": "scout"}})]


def _lines_of_type(sent: list[str], typ: str) -> list[dict]:
    return [line for raw in sent if (line := json.loads(raw)).get("type") == typ]


def test_vorstellen_phone_taps_drive_intro_round(tmp_path):
    """The phone's Speak/Done tap (table.js `pressVorstellen`) must reach the
    intro-round block through the table runtime -- the only route this
    control has, since intro-round `runs_in = "table"`."""

    class _Instance:
        def plugin_config(self, block_id: str) -> dict:
            return {"persons": ["P1", "P2"]} if block_id == "intro-round" else {}

        def content(self, rel: str) -> Path:
            raise InstanceError(f"content {rel} missing")

    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path,
                tables=["01"], instance=_Instance(), secret="s",
                base_url="https://phone.example.org", passive_view="combined",
                small_tables=True, start_from_desk=True, clock=lambda: 1700000000.0,
                log=lambda line: None)
    room.start()
    room.advance("1b", "operator")
    table = room.table("01")
    sent: list[str] = []
    conn1 = Connection(lambda data: sent.append(data) or True)
    conn2 = Connection(lambda data: sent.append(data) or True)
    table.connect(conn1)
    table.connect(conn2)
    conn1.seat, conn2.seat = 1, 2
    sent.clear()

    # P2 taps out of turn -- P1 is still `current`, nobody is speaking yet;
    # the fixed order must reject this, never let a later seat jump ahead.
    table.on_text(conn2, json.dumps({"type": "vorstellen_speak", "person": "P2",
                                    "t": 1700000000.5, "id": "v0"}))
    rounds = _lines_of_type(sent, "vorstellen")
    assert not rounds or rounds[-1]["speaking"] is None

    sent.clear()
    table.on_text(conn1, json.dumps({"type": "vorstellen_speak", "person": "P1",
                                    "t": 1700000001.0, "id": "v1"}))
    rounds = _lines_of_type(sent, "vorstellen")
    assert rounds and rounds[-1]["speaking"] == "P1"

    sent.clear()
    table.on_text(conn1, json.dumps({"type": "vorstellen_done", "person": "P1",
                                    "t": 1700000002.0, "id": "v2"}))
    rounds = _lines_of_type(sent, "vorstellen")
    assert rounds and rounds[-1]["speaking"] is None
    assert rounds[-1]["current"] == "P2"


# --- static phone page ---------------------------------------------------------

STATIC = REPO / "surfaces" / "inscribe_workshop" / "static"
_REFERENCE = re.compile(
    r"""(?:src=|href=|from\s+|import\(|addModule\()\s*["']\./([A-Za-z0-9_.\-/]+)["']""")


def _static_closure() -> set[str]:
    """Files reachable from table.html (plus the strings.en.js variant served
    as strings.js); ./skin/... is served from stage/static/workshop instead."""
    seen: set[str] = set()
    todo = ["table.html", "strings.en.js", "desk.html", "gp-desk.html", "desk.js", "gp-desk.js"]
    while todo:
        name = todo.pop()
        if name in seen or name.startswith("skin/"):
            continue
        seen.add(name)
        if name.endswith((".js", ".html")):
            text = (STATIC / name).read_text(encoding="utf-8")
            todo.extend(_REFERENCE.findall(text))
    return seen


def test_static_files_listed_in_provenance_and_clean():
    provenance = tomllib.loads(
        (REPO / "surfaces" / "inscribe_workshop" / "PROVENANCE.toml").read_text(encoding="utf-8"))
    rows = {row["path"]: row for row in provenance["file"]}
    on_disk = {p.name for p in STATIC.iterdir() if p.is_file()}
    assert not [p for p in STATIC.iterdir() if p.is_dir()]
    assert on_disk == _static_closure()                     # no unused, no missing file
    assert set(rows) == {f"surfaces/inscribe_workshop/static/{n}" for n in on_disk}
    denylist = publish_check.load_list(publish_check.PUBLIC_DENYLIST, "public")
    internal_ref = re.compile(r"\bfb ?\d{2,3}\b")
    for rel, row in rows.items():
        path = REPO / rel
        assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest(), rel
        assert row["reviewed"] is True, rel
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            assert not denylist.hit(line), f"{rel}:{number}"
            assert not internal_ref.search(line), f"{rel}:{number}"


# --- the FastAPI app: page, assets, short links, socket guard ---------------------------
from fastapi.testclient import TestClient  # noqa: E402

from surfaces.inscribe_workshop import links  # noqa: E402
from surfaces.inscribe_workshop.app import create_app  # noqa: E402

SURFACE = REPO / "surfaces" / "inscribe_workshop"
SECRET = "example-workshop-secret"  # pragma: allowlist secret
BASE_URL = "https://phone.example.org"


def _app_room(tmp_path: Path) -> Room:
    return Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path,
                tables=("01", "02"), table_languages={"01": "de", "02": "en"},
                secret=SECRET, base_url=BASE_URL, log=lambda line: None)


def test_external_display_mounted_in_app(tmp_path):
    room = _app_room(tmp_path)
    assert room.display is not None
    client = TestClient(create_app(room))
    tok = room.token or room.secret
    assert client.get(f"/wall/state.json?t={tok}").status_code == 200
    assert client.get(f"/floor/seats.json?t={tok}").status_code == 200
    assert client.get(f"/room?t={tok}").status_code == 200
    assert client.get("/wall/state.json?t=wrong").status_code == 404
    assert client.get("/wall/state.json").status_code == 404


def test_table_page_served_with_seat_token(tmp_path):
    client = TestClient(create_app(_app_room(tmp_path)))
    tok = links.table_token(SECRET, "01")
    page = client.get(f"/table/01/?t={tok}&seat=2")
    assert page.status_code == 200
    assert page.headers["content-type"] == "text/html; charset=utf-8"
    assert page.headers["cache-control"] == "no-store"
    assert page.content == (SURFACE / "static" / "table.html").read_bytes()
    script = client.get("/table/01/table.js")                   # assets need no token
    assert script.status_code == 200
    assert script.headers["content-type"] == "text/javascript; charset=utf-8"
    assert script.content == (SURFACE / "static" / "table.js").read_bytes()
    master = client.get("/table/01/strings.js")
    assert master.content == (SURFACE / "static" / "strings.js").read_bytes()
    english = client.get("/table/02/strings.js")
    assert b"export const STRINGS = {" in english.content      # complete file: served as is
    assert english.content != master.content
    skin = client.get("/table/01/skin/workshop.css")
    assert skin.headers["content-type"] == "text/css; charset=utf-8"
    assert skin.content == (REPO / "stage" / "static" / "workshop" / "workshop.css").read_bytes()


def test_desk_pages_served_from_real_static_files(tmp_path):
    client = TestClient(create_app(_app_room(tmp_path)))
    tok = links.table_token(SECRET, "01")
    static = SURFACE / "static"
    table = client.get(f"/table/01/desk?t={tok}")
    assert (table.status_code, table.content) == (200, (static / "desk.html").read_bytes())
    room = client.get(f"/desk?t={tok}")
    assert (room.status_code, room.content) == (200, (static / "gp-desk.html").read_bytes())
    for url, name in ((f"/table/01/desk.js", "desk.js"), ("/desk/gp-desk.js", "gp-desk.js"),
                      ("/desk/cue-sheet-data.js", "cue-sheet-data.js")):
        asset = client.get(url)
        assert (asset.status_code, asset.content) == (200, (static / name).read_bytes()), url
    assert client.get("/desk/strings.js").status_code == 200


def test_short_link_redirects_to_seat(tmp_path):
    room = _app_room(tmp_path)
    client = TestClient(create_app(room), follow_redirects=False)
    tok = links.table_token(SECRET, "01")
    code = links.short_link_token(tok, "01")
    hit = client.get(f"/s/012/{code}")
    assert hit.status_code == 302
    assert hit.headers["location"] == links.seat_url(BASE_URL, "01", tok, 2)
    for path in (f"/s/012/{'A' * 8}", f"/s/016/{code}", f"/s/990/{code}", f"/s/012/{code.lower()}"):
        assert client.get(path).status_code == 404, path
    bare = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path / "bare",
                tables=("01",), secret=SECRET, log=lambda line: None)
    assert TestClient(create_app(bare), follow_redirects=False).get(f"/s/012/{code}").status_code == 404


def test_bad_token_refused(tmp_path):
    client = TestClient(create_app(_app_room(tmp_path)))
    tok = links.table_token(SECRET, "01")
    for path in ("/table/01/", "/table/01/?t=wrong", f"/table/02/?t={tok}", f"/table/99/?t={tok}"):
        refused = client.get(path)
        assert (refused.status_code, refused.text) == (404, "not found"), path
    with pytest.raises(Exception):
        with client.websocket_connect("/table/01/ws?t=wrong"):
            pass
    with pytest.raises(Exception):
        with client.websocket_connect("/table/01/ws"):
            pass
    for path in ("/table/01/Table.js", "/table/01/table.css", "/table/01/missing.js",
                 "/table/99/table.js", "/table/01/skin/missing.css", "/table/01/skin/a.js",
                 f"/table/01/poster?t={tok}", f"/table/01/ws?t={tok}",
                 "/table/01/desk", "/table/01/desk?t=wrong", "/desk", f"/table/02/desk?t={tok}"):
        assert client.get(path).status_code == 404, path
    with client.websocket_connect(f"/table/01/ws?t={tok}"):    # the right token is let in
        pass


# --- seat hello over real sockets -------------------------------------------------------
import concurrent.futures  # noqa: E402


def _receive(ws, pool) -> str:
    """One line from a socket; a missing line fails the test instead of hanging it."""
    try:
        return pool.submit(ws.receive_text).result(timeout=10)
    except concurrent.futures.TimeoutError:
        raise AssertionError("no line received within 10 s") from None


def test_websocket_receives_view_state_on_connect_matches_golden(tmp_path):
    golden = _golden("seat_hello")
    room, _ = _room(tmp_path, golden)
    tok = links.table_token(golden["config"]["secret"], "01")
    expected = golden["expected"]
    got: dict[str, list[str]] = {sid: [] for sid in expected}
    sockets: dict = {}

    def until_done(sid: str, step: dict, pool) -> None:
        """Read the sender's lines up to the last one its own step causes."""
        while True:
            line = _receive(sockets[sid], pool)
            got[sid].append(line)
            msg = json.loads(line)
            if step["op"] == "mic_permission":
                done = msg["cause"] == step["id"]
            elif sid == "S2" and step["device"] == "dev-b":
                done = msg["type"] == "view_state"            # busy: one line to the sender
            else:
                done = msg["type"] == "speak_queue"
            if done:
                return

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        with TestClient(create_app(room)) as client:
            try:
                for step in golden["steps"]:
                    if step["op"] == "connect":
                        ws = client.websocket_connect(f"/table/{step['table']}/ws?t={tok}")
                        sockets[step["socket"]] = ws.__enter__()
                        continue
                    message = {"type": step["op"], "table": "01", "client": "phone", "clock": 1.0}
                    message.update({k: v for k, v in step.items() if k not in ("op", "socket")})
                    sockets[step["socket"]].send_text(json.dumps(message))
                    until_done(step["socket"], step, pool)
                for sid, ws in sockets.items():                # the broadcasts the others got
                    while len(got[sid]) < len(expected[sid]):
                        got[sid].append(_receive(ws, pool))
            finally:
                for ws in sockets.values():
                    ws.__exit__(None, None, None)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    # a seat beyond the ring is answered like any other (the previous build had no bounds check)
    table = room.table("01")
    sent: list[dict] = []
    far = Connection(lambda data: sent.append(json.loads(data)) or True)
    table.connect(far)
    table.on_text(far, json.dumps({"type": "hello", "seat": table.seats.ring_size + 1}))
    assert far.seat == table.seats.ring_size + 1
    assert [m["type"] for m in sent][-1] == "speak_queue"
    seats_msg = next(m for m in sent if m["type"] == "seats")
    assert far.seat in seats_msg["connected"]
    assert len(seats_msg["names"]) == seats_msg["ring_size"] == len(seats_msg["login_at"])
    room.stop()
    assert got == expected


CHECKPOINTS = ["0", "0b-open", "0b-login", "0b", "1", "1b", "1b-speak-P1", "1b-speak-P2",
               "1b-speak-P3", "1b-speak-P4", "1b-speak-P5", "2", "3", "3-ask", "3-picked",
               "3-answer", "3-listen", "3-terms", "4", "5", "5-nach-12", "6", "6-fertig", "7",
               "8", "8-queue", "8-graph", "9"]
PHONE_CHECKPOINTS = [c for c in CHECKPOINTS if c not in ("0", "0b-open")]
SIGNED_GOD = [f"god-{p}" for p in ("0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9")]


def test_states_toml_declares_every_reference_checkpoint():
    from surfaces.inscribe_workshop.state_script import check_setup
    surface = REPO / "surfaces" / "inscribe_workshop"
    doc = tomllib.loads((surface / "states.toml").read_text(encoding="utf-8"))
    assert load_states(surface / "states.toml") == frozenset(doc["states"])
    phases = _phase_ids()
    want = (["phone-0"] + [f"phone-{c}" for c in PHONE_CHECKPOINTS]
            + [f"desk-{c}" for c in CHECKPOINTS] + [f"god-{c}" for c in CHECKPOINTS])
    assert sorted(doc["states"]) == sorted(want)
    assert set(doc["setup"]) == set(doc["states"])
    for state, setup in doc["setup"].items():
        kind, _, checkpoint = state.partition("-")
        check_setup(setup, phases)
        assert setup["phase"] == checkpoint.split("-")[0]      # "0b-login" -> "0b", "5-nach-12" -> "5"
        assert setup.get("page") == {"phone": None, "desk": "desk", "god": "god"}[kind]
        assert 1 <= setup["seat"] <= 5
    # the signed-off overview desk states keep their setup; only [compare.*] may differ
    signed = {s: doc["setup"][s] for s in SIGNED_GOD}
    assert all(set(v) <= {"phase", "page", "seat"} for v in signed.values())
    assert set(doc.get("compare", {})) <= set(SIGNED_GOD)
    for state, extra in doc.get("compare", {}).items():
        check_setup({**doc["setup"][state], **extra}, phases)
    from tools.design_gate import reference_diff
    entries = reference_diff.load_manifest(surface / "reference" / "manifest.toml")
    assert {e.state for e in entries} == set(SIGNED_GOD)     # new god states get no reference
    assert all(e.reference.is_file() for e in entries)
    on_disk = {p.resolve() for p in surface.rglob("*")
               if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}}
    assert on_disk == {e.reference.resolve() for e in entries}


def test_interview_round_turn_intent_reaches_table_wire():
    phases = _phase_ids()
    table = TableWire("01", phases, start_from_desk=False)
    payload = {"person": "P2", "at": 12.5}
    intent = ViewIntent(id="turn", block="interview-round", kind="status",
                        audience="room", payload=payload)
    assert table.on_intent(intent) == [("turn", payload)]
    seats = ViewIntent(id="seats", block="interview-round", kind="status",
                       audience="room", payload={"connected": []})
    assert table.on_intent(seats) == []


def test_floor_serves_the_instance_object_icons(tmp_path):
    """The mounted display router gets the instance's `external-display/icons`, like the
    standalone display's launcher does; without it the seat marker stays plain and the router
    logs every shipped icon as missing."""
    from shared.instance import load as load_instance
    fixture = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "external_display_symbols"
    logged: list[str] = []
    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path,
                tables=("01", "02"), secret=SECRET, base_url=BASE_URL,
                instance=load_instance(fixture), log=logged.append)
    client = TestClient(create_app(room))
    assert client.get("/floor/static/icons/icon-object-0.svg").status_code == 200
