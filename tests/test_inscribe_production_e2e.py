# CoThinker — end-to-end test of the InScribe production format over two days
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One invented group (`fixtures/inscribe_production/group.json`) works through
the seven production phases on two days against the real surface: day 1 is
terms, questions and interviews, day 2 is frame, selection, cards and script.
The session host is stopped between the days and started again on the same
data root.

The scripted agent talks to the host the way a real agent does: through the
real `python3 -m shared.mcp_stdio` relay (a subprocess) to the tool endpoint
the production surface serves with uvicorn on 127.0.0.1. Nothing here calls a
model; the agent's turns, their tool calls and their replies are data.

python3 -m pytest -q tests/test_inscribe_production_e2e.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from plugins.conversation_agent.grounding import audit_reply, to_trace_fields  # noqa: E402
from plugins.piece_model.events import scene_cards_event  # noqa: E402
from plugins.piece_model.readiness import (  # noqa: E402
    decline_offer, phase_offer, phase_readiness, set_current_phase)
from plugins.piece_model.store import PieceStore  # noqa: E402
from shared import instance as shared_instance  # noqa: E402
from shared.events import EventLog, NUMERIC_FIELDS, TOKEN_FIELDS  # noqa: E402
from shared.modules import StateStore  # noqa: E402
from surfaces.contract.check import _ServerThread  # noqa: E402
from surfaces.inscribe_production import app as app_module  # noqa: E402
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

FIXTURE = json.loads((REPO / "tests" / "fixtures" / "inscribe_production" / "group.json")
                     .read_text(encoding="utf-8"))
GROUP_ID = FIXTURE["group"]["id"]
LANGUAGE = FIXTURE["group"]["language"]
PHASE_ORDER = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]


# ---------------------------------------------------------------- the relay

class ScriptedAgent:
    """An agent whose turns are data, speaking MCP over stdio to the real
    relay process, which calls the surface's tool endpoint over HTTP."""

    def __init__(self, base_url: str, scope: str, token: str) -> None:
        env = {**os.environ, "COTHINKER_TOOL_TOKEN": token, "PYTHONPATH": str(REPO)}
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "shared.mcp_stdio", "--url", base_url, "--scope", scope],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, cwd=str(REPO), env=env)
        self._next_id = 0

    def rpc(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        message = {"jsonrpc": "2.0", "id": self._next_id, "method": method}
        if params is not None:
            message["params"] = params
        self._proc.stdin.write(json.dumps(message) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        assert line, f"relay closed without a reply: {self._proc.stderr.read()}"
        reply = json.loads(line)
        assert reply["id"] == self._next_id
        return reply

    def call(self, tool: str, arguments: dict) -> tuple[dict, bool]:
        """(the tool's result envelope or the relay's error text, isError)."""
        result = self.rpc("tools/call", {"name": tool, "arguments": arguments})["result"]
        text = result["content"][0]["text"]
        return (json.loads(text) if not result["isError"] or text.startswith("{") else {"error": text},
                result["isError"])

    def turn(self, turn: dict) -> tuple[list[dict], str]:
        """Plays one scripted turn: its tool calls in order, then its reply."""
        envelopes = []
        for scripted in turn["calls"]:
            envelope, is_error = self.call(scripted["tool"], scripted["arguments"])
            assert not is_error and envelope["ok"], (scripted["tool"], envelope)
            envelopes.append(envelope)
        return envelopes, turn["reply"]

    def close(self) -> None:
        self._proc.stdin.close()
        self._proc.wait(timeout=10)
        self._proc.stdout.close()
        self._proc.stderr.close()


# --------------------------------------------------------------- the surface

class TraceTap:
    """The trace callback the host hands its blocks: keeps every call as the
    block made it, and writes the same calls through the real event log."""

    def __init__(self, path: Path) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.log = EventLog(path)

    def __call__(self, event: str, fields) -> None:
        self.calls.append((event, dict(fields)))
        self.log.record(event, **dict(fields))


class Day:
    """One session host with the production surface on a local port."""

    def __init__(self, data_root: Path, trace: TraceTap, link_token: str) -> None:
        self.link_token = link_token
        self.host = SessionHost(
            data_root=data_root, instance=shared_instance.load(REPO / "instances" / "example"),
            tool_url="http://127.0.0.1:9", log=lambda message: None, trace=trace)
        self.group = self.host.start_group(GROUP_ID, link_token, language=LANGUAGE)
        self.server = _ServerThread(app_module.create_app(self.host, stream_idle_s=0.1, stream_tick_s=0.01))
        self.base = self.server.start()
        self.agent = ScriptedAgent(self.base, GROUP_ID, self.group.scope_token)

    @property
    def runtime(self):
        return self.group.runtime

    @property
    def current_phase(self) -> str:
        return self.runtime.phases.current().id

    def tap_phase(self, phase: str) -> None:
        """The group taps a phase on its page (the real route)."""
        request = urllib.request.Request(
            f"{self.base}/g/{self.link_token}/chat/phase", method="POST",
            data=json.dumps({"confirmed": True, "phase": phase}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as answer:
            assert answer.status == 200
            assert json.load(answer)["phase"] == phase

    def piece(self) -> dict:
        envelope, is_error = self.agent.call("read_piece", {"view": "full"})
        assert not is_error
        return envelope["data"]["piece"]

    def play(self, scripted_day: dict) -> list[str]:
        """Plays a day's phases in order; returns every reply the agent gave."""
        replies = []
        for entry in scripted_day["phases"]:
            if self.current_phase != entry["phase"]:
                self.tap_phase(entry["phase"])
            for final in entry.get("finals", ()):
                self.host.feed_final(self.group, final)
            for turn in entry.get("turns", ()):
                _, reply = self.agent.turn(turn)
                replies.append(reply)
            for text in entry.get("scene_texts", ()):
                # what the write-text block hands the piece over the event bus
                self.runtime.dispatch("block_output", {"from": "write-text", "text": text})
        return replies

    def close(self) -> None:
        self.agent.close()
        self.server.stop()
        self.host.stop_group(GROUP_ID)


class Production:
    def __init__(self, tmp_path: Path) -> None:
        self.data_root = tmp_path / "data"
        self.trace = TraceTap(tmp_path / "trace.jsonl")
        self._open: list[Day] = []

    def open_day(self, number: int) -> Day:
        day = Day(self.data_root, self.trace, f"link-token-day-{number}")
        self._open.append(day)
        return day

    def close_day(self, day: Day) -> None:
        self._open.remove(day)
        day.close()

    def close(self) -> None:
        for day in list(self._open):
            self.close_day(day)


@pytest.fixture
def production(tmp_path):
    prod = Production(tmp_path)
    yield prod
    prod.close()


def _two_days(production: Production) -> Day:
    """Plays both days with a host restart in between; returns day 2."""
    first = production.open_day(1)
    first.play(FIXTURE["days"][0])
    production.close_day(first)
    second = production.open_day(2)
    second.play(FIXTURE["days"][1])
    return second


# -------------------------------------------------------------------- tests

def test_seven_phases_across_two_sessions_keep_the_piece(production):
    day_one = production.open_day(1)
    assert day_one.runtime.missing_blocks == ()
    day_one.play(FIXTURE["days"][0])
    assert day_one.current_phase == "interviews"
    piece_before = day_one.piece()
    scope_token_before = day_one.group.scope_token
    assert piece_before["rev"] > 0
    assert [d["status"] for d in piece_before["decisions"]] == ["confirmed"]
    production.close_day(day_one)

    day_two = production.open_day(2)        # a new host on the same data root
    assert day_two.group.scope_token != scope_token_before
    assert day_two.current_phase == "interviews"
    assert day_two.piece() == piece_before
    listed, is_error = day_two.agent.call("choice_status", {"list_id": "terms"})
    assert not is_error and listed["ok"] and listed["data"]["counter"]["total"] == 3
    day_two.play(FIXTURE["days"][1])

    piece = day_two.piece()
    assert piece["frame"]["title"] == "The Last Ferry"
    assert [s["title"] for s in piece["scenes"]] == ["Boarding", "Crossing"]
    assert [c["name"] for c in piece["cast"]] == ["Mira", "Tobias"]
    assert piece["decisions"] == piece_before["decisions"]
    assert piece["scenes"][0]["text"][LANGUAGE].startswith("MIRA:")
    visited = [change.to_id for change in day_two.runtime.phases.history()]
    assert visited == PHASE_ORDER[1:]
    assert day_two.current_phase == "script"


def test_agent_tool_calls_travel_through_the_mcp_relay(production):
    day = production.open_day(1)
    agent = day.agent
    started = time.time()

    hello = agent.rpc("initialize", {"protocolVersion": "2025-06-18"})["result"]
    assert hello["serverInfo"]["name"] == "cothinker-mcp-stdio-relay"
    names = {tool["name"] for tool in agent.rpc("tools/list")["result"]["tools"]}
    assert {"read_piece", "add_scene", "set_phase", "export_script", "offer_choices"} <= names

    added, is_error = agent.call("add_scene", {"title": "Boarding"})
    assert not is_error and added["ok"]
    # the block instance inside the session host holds what the relay wrote
    in_host = day.runtime.call_tool("read_piece", {"view": "summary"})
    assert [s["title"] for s in in_host["data"]["scenes"]] == ["Boarding"]
    moved, is_error = agent.call("set_phase", {"to": "questions"})
    assert not is_error and moved["ok"] and day.current_phase == "questions"

    # a refused call comes back as an error result, not as a dead relay
    unknown, is_error = agent.call("no_such_tool", {})
    assert is_error and unknown["ok"] is False and unknown["error"].startswith("unknown_tool")
    bad, is_error = agent.call("add_scene", {})
    assert is_error and bad["error"].startswith("bad_args")

    seen = [(call["tool"], call["ok"]) for call in day.runtime.tool_calls_since(started)]
    assert ("add_scene", True) in seen    # phase tools belong to the runtime, not a block
    assert ("no_such_tool", False) not in seen          # never reached a block

    # a relay holding another scope's token is refused by the endpoint
    stranger = ScriptedAgent(day.base, GROUP_ID, "not-this-groups-token")
    try:
        text, is_error = stranger.call("read_piece", {})
        assert is_error and "403" in json.dumps(text)
    finally:
        stranger.close()


def test_grounding_audit_flags_a_scripted_ungrounded_reply(production):
    day = production.open_day(1)
    reply = FIXTURE["audit"]["ungrounded_reply"]

    began = time.time()
    findings = audit_reply(reply, calls=day.runtime.tool_calls_since(began))
    assert [f["class"] for f in findings] == ["B"]
    assert to_trace_fields(findings) == [
        {"class": "B", "needs": ["piece_status", "read_piece", "scene_card"]}]

    # the same reply after the agent read the piece through the relay is grounded
    grounded_from = time.time()
    for scripted in FIXTURE["audit"]["grounded_calls"]:
        envelope, is_error = day.agent.call(scripted["tool"], scripted["arguments"])
        assert not is_error and envelope["ok"]
    calls = day.runtime.tool_calls_since(grounded_from)
    assert [c["tool"] for c in calls] == ["read_piece"]
    assert audit_reply(reply, calls=calls) == []


def test_export_script_after_phase_7(production):
    day = _two_days(production)
    assert day.current_phase == PHASE_ORDER[-1]
    # The scene texts were saved while export was not yet an active block (it is only active in
    # the script phase), so export never saw piece-model's scene cards: replay piece-model's own
    # scene-cards event from the persisted piece so export holds the rows.
    store = PieceStore(StateStore(day.group.group_dir / ".blocks" / "piece-model"))
    event = scene_cards_event(store)
    day.runtime.dispatch(event.kind, event.payload)

    exported, is_error = day.agent.call("export_script", {"language": LANGUAGE, "format": "md"})
    assert not is_error and exported["ok"]
    assert exported["data"]["artefact"] == f"script-{LANGUAGE}.md"
    text = exported["data"]["text"]
    assert "1. Boarding" in text and "2. Crossing" in text
    assert "MIRA: Seven boats out, six boats home." in text
    written = Path(day.runtime.cfg.session_dir) / "artefacts" / f"script-{LANGUAGE}.md"
    assert written.read_text(encoding="utf-8") == text
    announced = {i.id: i for i in day.runtime.intents.current()}
    assert announced[f"export:script:{LANGUAGE}:md"].kind == "artefact"


def test_phase_offers_never_block(production):
    day = production.open_day(1)
    piece = day.piece()
    for phase in ("questions", "frame", "stage_script"):
        readiness = phase_readiness(piece, phase)
        assert readiness["ok"] is True and readiness["data"]["ready"] is False
        assert readiness["data"]["missing"]         # unmet, and it says what to ask for

    # the group taps straight to the last phase, over every unmet condition
    day.tap_phase("script")
    assert day.current_phase == "script"
    # the agent moves it back through the relay; repeating a move is a warning
    moved, is_error = day.agent.call("set_phase", {"to": "frame"})
    assert not is_error and moved["ok"] and moved["warnings"] == []
    again, is_error = day.agent.call("set_phase", {"to": "frame"})
    assert not is_error and again["ok"] and again["warnings"] == ["already in this phase"]
    # the piece's own phase change succeeds whatever the readiness said
    changed = set_current_phase(piece, "stage_script")
    assert changed["ok"] is True and changed["changed"] is True

    # an offer appears only once the next phase is ready, and a declined one
    # stays quiet until the piece changes
    fresh = {"rev": 1, "current_phase": "terms", "counts": {}}
    assert phase_offer(fresh) is None
    fresh["counts"] = {"terms": 3}
    offer = phase_offer(fresh)
    assert offer["id"] == "phase:offer" and offer["payload"]["phase"] == "questions"
    assert decline_offer(fresh, "questions")["ok"] is True
    assert phase_offer(fresh) is None
    fresh["rev"] = 2
    assert phase_offer(fresh) is not None


def test_no_conversation_text_in_event_traces(production):
    day = _two_days(production)
    tap = production.trace
    assert tap.calls, "the blocks traced nothing; the test would prove nothing"

    # speech, chat and agent replies all carried conversation text by now
    spoken = [final["text"] for entry in FIXTURE["days"][0]["phases"]
              for final in entry.get("finals", ())]
    assert set(spoken) <= set(FIXTURE["conversation_markers"])
    day.host.feed_final(day.group, {"text": FIXTURE["conversation_markers"][2], "speaker": "Ada"})
    findings = audit_reply(FIXTURE["audit"]["ungrounded_reply"], calls=())
    tap("grounding_audit", {"count": len(findings), "kind": "audit"})

    everything = json.dumps(tap.calls) + (production.trace.log.path).read_text(encoding="utf-8")
    for marker in FIXTURE["conversation_markers"] + [FIXTURE["audit"]["ungrounded_reply"]]:
        assert marker not in everything

    # what the log keeps is type, ids, timestamps and counts, nothing else
    allowed = set(NUMERIC_FIELDS) | set(TOKEN_FIELDS) | {"at", "event"}
    rows = [json.loads(line) for line in production.trace.log.path.read_text(encoding="utf-8").splitlines()]
    assert rows
    for row in rows:
        assert set(row) <= allowed
        for key, value in row.items():
            if key not in ("at", "event") and key in TOKEN_FIELDS:
                assert isinstance(value, str) and len(value) <= 32 and " " not in value
    for _event, fields in tap.calls:
        for value in fields.values():
            assert not (isinstance(value, str) and " " in value)


# ------------------------------------------- the script tab's edit (issue #87)

def _http(day: Day, method: str, path: str, body: dict | None = None) -> tuple[int, str]:
    request = urllib.request.Request(
        f"{day.base}/g/{day.link_token}/{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def test_script_tab_edit_form_comes_from_the_real_piece(production):
    day = _two_days(production)
    assert day.current_phase == "script"
    scenes = day.piece()["scenes"]
    status, tab = _http(day, "GET", "parts/textbuch")
    assert status == 200 and 'class="tb-edit-form"' in tab
    for scene in scenes:
        form = f'class="tb-edit-form" data-scene="{scene["id"]}" data-language="{LANGUAGE}"'
        assert form in tab
        assert f'>{scene["text"][LANGUAGE]}</textarea>' in tab


def test_script_tab_edit_form_keys_by_scene_id_not_order(production):
    day = _two_days(production)
    first, second = day.piece()["scenes"]
    moved, is_error = day.agent.call("reorder_scenes", {"order": [second["id"], first["id"]]})
    assert not is_error and moved["ok"]
    by_title = {s["title"]: s for s in day.piece()["scenes"]}
    assert by_title["Crossing"]["order"] == 1 and by_title["Crossing"]["id"] != 1
    _status, tab = _http(day, "GET", "parts/textbuch")
    for title, scene in by_title.items():
        # this scene's own form (title and text) carries this scene's id, not its order
        assert (f'data-scene="{scene["id"]}" data-language="{LANGUAGE}"><label>{title}'
                f'<textarea name="text" lang="{LANGUAGE}">{scene["text"][LANGUAGE]}</textarea>') in tab


def test_script_tab_poll_does_not_make_other_blocks_rewrite_the_piece(production):
    day = _two_days(production)
    cache = Path(day.runtime.cfg.session_dir) / ".blocks" / "export" / "piece_cache.json"
    assert not cache.exists()                       # nothing told export the piece changed yet
    answers = day.runtime.collect("block_output", {"scene_cards_query": {}}, "piece-model")
    assert any("scene_rows" in a for a in answers) and not any("scene_cards" in a for a in answers)
    for _ in range(2):
        status, _tab = _http(day, "GET", "parts/textbuch")
        assert status == 200
    assert not cache.exists()                       # a poll is no "piece changed" for export


def test_script_tab_edit_reaches_the_piece_in_the_script_phase(production):
    day = _two_days(production)
    assert day.current_phase == "script"
    scene = day.piece()["scenes"][0]
    status, body = _http(day, "POST", "chat/edit",
                         {"scene": scene["id"], "language": LANGUAGE, "text": "MIRA: By hand."})
    assert status == 200 and json.loads(body)["stored"] is True
    stored = day.piece()["scenes"][0]
    assert stored["text"][LANGUAGE] == "MIRA: By hand."
    assert stored["text_versions"][LANGUAGE][-1] == {"text": "MIRA: By hand.", "source": "group-manual"}


def test_script_tab_edit_of_an_unknown_scene_is_not_reported_as_saved(production):
    day = _two_days(production)
    status, body = _http(day, "POST", "chat/edit",
                         {"scene": 999, "language": LANGUAGE, "text": "nowhere"})
    assert status == 409 and json.loads(body)["stored"] is False


def test_script_tab_edit_over_the_cap_is_refused_and_not_stored(production):
    from surfaces.inscribe_production import limits
    day = _two_days(production)
    scene = day.piece()["scenes"][0]
    before = scene["text"][LANGUAGE]
    status, _body = _http(day, "POST", "chat/edit", {
        "scene": scene["id"], "language": LANGUAGE, "text": "x" * (limits.MAX_EDIT_CHARS + 1)})
    assert status == 400
    stored = day.piece()["scenes"][0]
    assert stored["text"][LANGUAGE] == before
    assert all(v["source"] != "group-manual" for v in stored["text_versions"][LANGUAGE])
