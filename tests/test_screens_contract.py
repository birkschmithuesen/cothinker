# CoThinker — screens through the call lane and the surface contract (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #314's acceptance at levels 1/2 (ADR 0022), the whole path with
real pieces and a fake agent:

- a screen registers through `POST /actions` (the contract's user action);
- an order (a chat message, the lane a spoken wake order shares) whose answer
  carries a ```screen:<name>``` block produces EXACTLY ONE new revision on
  that screen -- the file in the session folder, the `screen:<name>` view
  intent on `/events`, the entry in `/snapshot`;
- `all` updates every screen; an answer without a marker, or a turn that is
  no order, changes nothing;
- every call-lane turn carries one line per connected screen;
- the content route answers with the sandbox's CSP and nothing else is
  readable through it.

Real: the contract app (`build_live_app`), the actions spool and reader, the
block host with the real `screens` block, `CallLane`, `StageSurface`,
`StageState`. Fake: the agent (a lane factory) and the stage writer.

    python3 -m pytest -q tests/test_screens_contract.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))
import call_lane as call_lane_mod  # noqa: E402

from gateway.actions_reader import ActionsReader, dispatcher_for  # noqa: E402
from gateway.block_host_wiring import build_session_blocks, wire_screens  # noqa: E402
from gateway.stage_state import StageState  # noqa: E402
from gateway.stage_surface import StageSurface  # noqa: E402
from gateway.sync_safe import atomic_write_text  # noqa: E402
from shared.actions_spool import ACTIONS_FILE  # noqa: E402
from surfaces.contract.__main__ import build_live_app  # noqa: E402
from surfaces.contract.models import StageStateSnapshot  # noqa: E402

TEMPLATE = """\
[template]
name = "screens-test"
api_version = 1
surfaces = ["stage"]
rules = ["grounding", "add-dont-restructure"]
[[blocks]]
id = "screens"
[[phases]]
id = "session"
blocks = ["screens"]
surfaces = ["stage"]
"""


def fence(target, body):
    return f"```screen:{target}\n{body}\n```"


class FileWriter:
    def __init__(self, path: Path, state: StageState) -> None:
        self.path, self.state = path, state

    def write(self) -> bool:
        atomic_write_text(self.path, json.dumps(self.state.content(), ensure_ascii=False))
        return True

    def warn(self, text: str) -> None:
        pass

    def clear_warning(self, only: str = "") -> None:
        pass


class ScriptedLane:
    """The fake agent: `reply` is what the next job answers."""

    def __init__(self) -> None:
        self.reply = "Done."
        self.jobs: list = []

    def __call__(self, session_id, *, on_result, on_dropped, merge):
        self.on_result = on_result
        return self

    def submit(self, job) -> bool:
        self.jobs.append(job)
        self.on_result(job, {"ok": True, "final": self.reply, "error": ""}, 0.1)
        return False

    def start(self) -> bool:
        return True

    def stop(self) -> None:
        pass

    def stats(self) -> dict:
        return {}

    def waiting_count(self) -> int:
        return 0


class Session:
    def __init__(self, root: Path) -> None:
        self.session_dir = root / "2026-12-05-screens"
        self.session_dir.mkdir()
        self.spool_dir = root / "spool"
        template = root / "template.toml"
        template.write_text(TEMPLATE, encoding="utf-8")
        self.logs: list[str] = []
        self.state = StageState()
        self.writer = FileWriter(self.session_dir / "buehne.json", self.state)
        surface = StageSurface(self.writer, self.state, self.logs.append)
        cell: list = []

        def sink(intent) -> None:
            if cell:
                current = {i.id: i for i in cell[0].intents.current()}
                current.setdefault(intent.id, intent)
                surface.render(list(current.values()))

        self.blocks = build_session_blocks(
            session_dir=self.session_dir, sink=sink, log=self.logs.append,
            template_path=template)
        cell.append(self.blocks)
        self.writer.write()
        self.lane = ScriptedLane()
        self.call_lane = call_lane_mod.CallLane(
            call_command=[], call_session_id="screens-test", project_agenda="PROJECT",
            state=self.state, writer=self.writer, call_lane_factory=self.lane,
            log=lambda *a: self.logs.append(" ".join(map(str, a))))
        self.call_lane.attach(self.blocks.dispatch)
        wire_screens(self.blocks, self.call_lane)
        self.reader = ActionsReader(self.spool_dir / self.session_dir.name / ACTIONS_FILE,
                                    dispatcher_for(self.blocks), self.logs.append)

    def app(self):
        return build_live_app(self.session_dir, spool_dir=self.spool_dir)

    def register(self, app, name, width=1920, height=1080, orientation="landscape"):
        with TestClient(app) as client:        # its own cookie: its own person
            r = client.post("/actions", json={
                "kind": "tap", "intent_id": "screens:register", "target": name,
                "payload": {"op": "register", "name": name, "width": width,
                            "height": height, "orientation": orientation}})
            assert r.status_code == 202, r.text
        self.reader.poll()

    def order(self, reply):
        self.lane.reply = reply
        self.call_lane.handle_chat("c1", "Person A", "show something on the screens")

    def html(self, name):
        p = self.session_dir / "screens" / name / "index.html"
        return p.read_text(encoding="utf-8") if p.exists() else None

    def revisions(self):
        return {n: v["revision"] for n, v in
                (self.blocks.get("screens")._shown).items()}


@pytest.fixture
def session(tmp_path):
    s = Session(tmp_path)
    app = s.app()
    s.register(app, "wall-left")
    s.register(app, "wall-right", 1080, 1920, "portrait")
    s.app_instance = app
    return s


def _snapshot_with_screens(session):
    """`/snapshot` follows `buehne.json` by polling (LivePlayer.run)."""
    with TestClient(session.app_instance) as client:
        deadline = time.monotonic() + 5.0
        while True:
            snap = StageStateSnapshot.model_validate(client.get("/snapshot").json())
            if snap.screens is not None or time.monotonic() > deadline:
                return snap
            time.sleep(0.1)


def test_an_order_produces_exactly_one_new_revision_on_the_named_screen(session):
    session.order("Here you go.\n" + fence("wall-left", "<h1>Big</h1>"))

    assert session.revisions() == {"wall-left": 1}
    assert session.html("wall-left") == "<h1>Big</h1>"
    assert session.html("wall-right") is None
    snap = _snapshot_with_screens(session)
    assert [(s.name, s.revision) for s in snap.screens.screens] == [("wall-left", 1)]


def test_the_html_never_reaches_the_stage_text(session):
    session.order("Here you go.\n" + fence("wall-left", "<h1>Big</h1>"))
    assert "<h1>" not in session.state.call_answer
    assert "Here you go." in session.state.call_answer


def test_an_answer_that_is_only_html_still_says_something(session):
    session.order(fence("wall-left", "<h1>Big</h1>"))
    assert session.state.call_answer.strip() not in ("", "Robo:")
    assert "wall-left" in session.state.call_answer


def test_all_updates_every_screen(session):
    session.order(fence("all", "<p>same</p>"))
    assert session.revisions() == {"wall-left": 1, "wall-right": 1}
    assert session.html("wall-left") == session.html("wall-right") == "<p>same</p>"


def test_two_screens_one_order(session):
    session.order(fence("wall-left", "<p>a</p>") + "\n" + fence("wall-right", "<p>b</p>"))
    assert session.revisions() == {"wall-left": 1, "wall-right": 1}
    assert (session.html("wall-left"), session.html("wall-right")) == ("<p>a</p>", "<p>b</p>")


def test_a_turn_without_a_marker_changes_nothing(session):
    session.order(fence("wall-left", "<p>a</p>"))
    before = (session.revisions(), session.html("wall-left"))
    session.order("Just words, no screen content.")
    session.order("```html\n<p>not tagged</p>\n```")
    assert (session.revisions(), session.html("wall-left")) == before


def test_a_result_that_is_not_an_order_changes_nothing(session):
    """A lane job without a call behind it (no `calls` meta) never plays."""
    from lanes import Job
    job = Job(id="x-1", prompt="p", timeout=1.0, meta={})
    session.call_lane._on_call_result(
        job, {"ok": True, "final": fence("wall-left", "<p>x</p>")}, 0.1)
    assert session.revisions() == {} and session.html("wall-left") is None


def test_every_turn_carries_one_line_per_connected_screen(session):
    session.order(fence("wall-left", "<title>Roadmap</title><p>a</p>"))
    session.order("Anything.")
    prompt = session.lane.jobs[-1].prompt
    assert "wall-left: 1920x1080 landscape, showing \"Roadmap\" (revision 1)" in prompt
    assert "wall-right: 1080x1920 portrait, showing nothing" in prompt
    first = session.lane.jobs[0].prompt
    assert "wall-left: 1920x1080 landscape, showing nothing" in first


def test_the_intent_reaches_events_with_a_shared_start_time(session):
    with TestClient(session.app_instance) as client:
        with client.stream("GET", "/events") as stream:
            session.order(fence("all", "<p>same</p>"))
            seen = {}
            deadline = time.monotonic() + 5.0
            for line in stream.iter_lines():
                if time.monotonic() > deadline:
                    break
                if line and line.startswith("data:"):
                    payload = json.loads(line[len("data: "):])
                    if payload["kind"] == "screen":
                        seen[payload["id"]] = payload
                        if len(seen) == 2:
                            break
    assert sorted(seen) == ["screen:wall-left", "screen:wall-right"]
    assert len({p["start_at"] for p in seen.values()}) == 1
    assert {p["revision"] for p in seen.values()} == {1}


def test_the_content_route_serves_the_stored_html_under_the_sandbox_csp(session):
    session.order(fence("wall-left", "<h1>Big</h1>"))
    with TestClient(session.app_instance) as client:
        r = client.get("/screens/wall-left/content")
        assert r.status_code == 200 and r.text == "<h1>Big</h1>"
        csp = r.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "connect-src 'none'" in csp
        assert "sandbox allow-scripts" in csp
        assert "allow-same-origin" not in csp
        assert client.get("/screens/wall-right/content").status_code == 404
        assert client.get("/screens/..%2Fbuehne/content").status_code in (404, 422)
