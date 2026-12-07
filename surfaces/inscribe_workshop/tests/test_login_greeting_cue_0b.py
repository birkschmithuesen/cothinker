"""One-day format, cue 0b: the seat phone shows the login greeting (role name, mic permission,
"n of 5 connected", connect button) instead of the generic microphone wait screen.

Two halves: the hub's snapshot to a seat phone at 0b carries the seat's role name and the
connected count; the phone's own state logic (table-state.js, run in node, skipped when node is
absent) picks the login board for exactly that snapshot."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from shared import instance as instance_mod
from shared.templates import load_template
from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME, setup_state
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[3]
STATE_JS = REPO / "surfaces" / "inscribe_workshop" / "static" / "table-state.js"


@pytest.fixture(scope="module")
def snapshot_0b(tmp_path_factory) -> list[dict]:
    """Every message the seat-1 phone receives while the room is advanced to cue 0b."""
    template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
    instance = instance_mod.load(REPO / "instances" / "example-workshop")
    room = Room(template=template, run_dir=tmp_path_factory.mktemp("run"), tables=["01"],
                instance=instance, token="t", base_url="http://example.invalid", log=lambda line: None)
    room.start()
    sent: list[dict] = []

    def attach(url: str) -> None:
        conn = Connection(lambda data: sent.append(json.loads(data)) or True)
        table = room.table("01")
        table.connect(conn)
        table.on_text(conn, json.dumps({"type": "hello", "seat": 1, "device": "d1"}))
        table.on_text(conn, json.dumps({"type": "mic_permission", "allowed": True}))

    try:
        setup_state(room, template, {"phase": "0b", "others": "connected", "seat": 1},
                    ["01"], "http://example.invalid", attach=attach)
    finally:
        room.stop()
    return sent


def test_0b_snapshot_carries_role_name_and_connected_count(snapshot_0b):
    seats = [m for m in snapshot_0b if m["type"] == "seats"][-1]
    assert seats["names"][0] == "Ada"            # seat 1's role card, from the example instance
    assert len(seats["connected"]) == seats["ring_size"] == 5
    assert seats["mic"][0] == "allowed"
    assert any(m["type"] == "start_lock" and m["locked"] for m in snapshot_0b)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_phone_picks_the_login_board_for_the_0b_snapshot(snapshot_0b):
    script = (
        f"import {{ initialState, applyEvent, loginBoardAtStartLock }} from {json.dumps(STATE_JS.as_uri())};\n"
        "const s = initialState();\n"
        f"for (const ev of {json.dumps(snapshot_0b)}) applyEvent(s, ev);\n"
        "console.log(JSON.stringify({ own: loginBoardAtStartLock(s, 1),\n"
        "  noSeat: loginBoardAtStartLock(s, null),\n"
        "  released: loginBoardAtStartLock({ ...s, startLocked: false }, 1) }));\n"
    )
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == {"own": True, "noSeat": False, "released": False}
