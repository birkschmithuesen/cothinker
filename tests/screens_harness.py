# CoThinker — a consumer-shaped session with the screens block (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Shared by `tests/test_screens_contract.py` (levels 1/2) and the screens
surface's browser tests (level 3): real contract app, actions spool and
reader, block host with the real `screens` block, `CallLane`,
`StageSurface` and `StageState`; fake agent (`ScriptedLane`) and stage
writer (`FileWriter`)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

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

TEMPLATE = """\
[template]
name = "screens-test"
api_version = 1
surfaces = ["stage"]
rules = ["grounding", "add-dont-restructure"]
[[plugins]]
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
    def __init__(self, root: Path, name: str = "2026-12-05-screens",
                 spool_dir: Path | None = None) -> None:
        self.session_dir = root / name
        self.session_dir.mkdir(parents=True)
        self.spool_dir = spool_dir if spool_dir is not None else root / "spool"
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

    def app(self, cors_origins=None):
        return build_live_app(self.session_dir, cors_origins=cors_origins,
                              spool_dir=self.spool_dir)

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
