# tools/parity/targets/port_stack.py
"""The port as one workshop stack in this process: Room + the inscribe_workshop app (phone, table
desk, overview desk, wall, floor, room) on uvicorn in a thread. Mirrors
tools/design_gate/render_inscribe_workshop.py:77-139."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Sequence

REPO = Path(__file__).resolve().parents[3]
INSTANCE = REPO / "instances" / "example-workshop"
TOKEN = "parity-token"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class PortStack:
    def __init__(self, tables: Sequence[str], run_dir: Path, stt=None) -> None:
        self.tables = [str(t) for t in tables]
        self.run_dir = Path(run_dir)
        self.stt = stt
        self.room = None
        self.port = 0
        self.base = ""
        self._server = None
        self._thread = None

    def _app(self):
        """The workshop app plus the guest view and the feedback recorder on the same server
        (all three are separate routers on main; no route collides)."""
        from surfaces.feedback_recorder.app import create_router as feedback_router
        from surfaces.guest_view.app import create_router as results_router
        from surfaces.guest_view.room_source import room_intents
        from surfaces.inscribe_workshop.app import create_app
        app = create_app(self.room)
        app.include_router(results_router(lambda: room_intents(self.room), instance_root=INSTANCE,
                                          poster_source=self.room._poster_for, icon_dir=None))
        app.include_router(feedback_router(self.run_dir / "feedback", token=TOKEN))
        return app

    def start(self) -> str:
        import uvicorn

        from shared import instance as instance_mod
        from shared.stt import SttConfig
        from shared.templates import load_template
        from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME
        from surfaces.inscribe_workshop.room import Room

        self.run_dir.mkdir(parents=True, exist_ok=True)
        template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        kw = {}
        if self.stt is not None:
            kw = {"stt_config": SttConfig(transport="inprocess", url="", language="en"),
                  "open_stt": self.stt.open}
        self.room = Room(template=template, run_dir=self.run_dir, tables=self.tables,
                         instance=instance_mod.load(INSTANCE), token=TOKEN, base_url=self.base,
                         log=lambda line: None, **kw)
        self.room.start()
        self._server = uvicorn.Server(uvicorn.Config(self._app(), host="127.0.0.1",
                                                     port=self.port, log_level="warning"))
        self._thread = threading.Thread(target=self._server.run, name="parity-port-uvicorn", daemon=True)
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started:
            if time.monotonic() > deadline:
                raise RuntimeError("port server did not start")
            time.sleep(0.05)
        return self.base

    def token_for(self, nn: str) -> str:
        return self.room.token_for(nn)

    def seat_url(self, nn: str, seat: int) -> str:
        from surfaces.inscribe_workshop.links import seat_url
        return seat_url(self.base, nn, self.token_for(nn), seat)

    def ws_url(self, nn: str) -> str:
        return f"ws://127.0.0.1:{self.port}/table/{nn}/ws?t={self.token_for(nn)}"

    def desk_url(self, nn: str) -> str:
        return f"{self.base}/table/{nn}/desk?t={self.token_for(nn)}"

    def overview_url(self) -> str:
        nn = self.tables[0]
        fragment = "&".join(f"{n}={self.token_for(n)}" for n in self.tables)
        return f"{self.base}/desk?t={self.token_for(nn)}#{fragment}"

    def display_url(self, kind: str) -> str:
        return f"{self.base}/{kind}?t={TOKEN}"

    def results_url(self) -> str:
        return f"{self.base}/"

    def feedback_url(self, nn: str, seat: int) -> str:
        return f"{self.base}/feedback/?t={TOKEN}&table={nn}&seat={seat}"

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(10)
        if self.room is not None:
            self.room.stop()
        if self.stt is not None:
            for sess in self.stt.by_table.values():
                sess.close()
