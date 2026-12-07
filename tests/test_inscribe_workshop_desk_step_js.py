"""desk.js keeps the last `step` message to label the table's step. The interview cue is the
step `null` (the wire's step message for "no step"), so the label must follow a null step too;
otherwise the status line keeps naming the role-finding step while the interview runs.

The test runs the real statement from desk.js in node (skipped when node is absent) and
asserts on the resulting `lastStep`, so it does not depend on how the line is spelled."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

DESK_JS = Path(__file__).resolve().parents[1] / "surfaces" / "inscribe_workshop" / "static" / "desk.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _last_step_after(messages: list[dict]) -> object:
    """Feed `messages` through the `step` statement of desk.js's websocket handler."""
    line = next(l for l in DESK_JS.read_text(encoding="utf-8").splitlines()
                if 'ev.type === "step"' in l)
    script = (
        "let lastStep = null;\n"
        f"for (const ev of {json.dumps(messages)}) {{\n  {line}\n}}\n"
        "console.log(JSON.stringify(lastStep));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_step_message_sets_the_last_step():
    assert _last_step_after([{"type": "step", "step": "role_finding"}]) == "role_finding"


def test_a_null_step_message_clears_the_last_step():
    got = _last_step_after([{"type": "step", "step": "role_finding"},
                            {"type": "step", "step": None}])
    assert got is None


def test_other_message_types_leave_the_last_step_alone():
    got = _last_step_after([{"type": "step", "step": "role_finding"},
                            {"type": "turn", "step": None}])
    assert got == "role_finding"
