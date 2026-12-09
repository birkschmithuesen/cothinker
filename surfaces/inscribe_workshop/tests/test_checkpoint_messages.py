# surfaces/inscribe_workshop/tests/test_checkpoint_messages.py
"""Every design-gate state delivers the message types its reference checkpoint received.
Runs each state against the example instance with an in-process driver socket (no browser)."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from shared import instance as instance_mod
from shared.templates import load_template
from surfaces.inscribe_workshop.__main__ import setup_state
from surfaces.inscribe_workshop.app import create_app
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
EXPECT = tomllib.loads((HERE / "checkpoint_messages.toml").read_text(encoding="utf-8"))
STATES = tomllib.loads((REPO / "surfaces" / "inscribe_workshop" / "states.toml").read_text(encoding="utf-8"))
TABLES = ["01", "02", "03"]


def received_types(state: str, tmp_path: Path) -> set[str]:
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path, tables=TABLES,
                instance=instance_mod.load(REPO / "instances" / "example-workshop"),
                token="t", base_url="http://x", log=lambda line: None)
    room.start()
    create_app(room)                        # the room's desk, as the server has it
    seen: set[str] = set()
    setup = STATES["setup"][state]
    table = room.table(TABLES[0])
    conn = Connection(lambda data: seen.add(json.loads(data)["type"]) or True)

    def attach(url: str) -> None:
        table.connect(conn)
        hello = ({"type": "hello", "client": "desk"} if setup.get("page")
                 else {"type": "hello", "seat": setup["seat"], "device": "oracle"})
        table.on_text(conn, json.dumps(hello))
    try:
        setup_state(room, tpl, setup, TABLES, "http://x", attach=attach)
        if not table._conns or conn not in table._conns:   # a state without `others`: attach now
            attach("")
    finally:
        room.stop()
    return seen


def _cases():
    for section in ("phone", "desk"):
        for state, types in EXPECT[section].items():
            yield pytest.param(state, set(EXPECT["common"][section]) | set(types), id=state)


@pytest.mark.parametrize("state,want", list(_cases()))
def test_state_delivers_the_reference_message_types(state, want, tmp_path):
    missing = want - received_types(state, tmp_path)
    assert not missing, f"{state}: never received {sorted(missing)}"
