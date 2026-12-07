"""desk.js keeps the last `step` message to label the table's step. The interview cue is the
step `null` (the wire's step message for "no step"), so the label must follow a null step too;
otherwise the status line keeps naming the role-finding step while the interview runs."""
from __future__ import annotations

import re
from pathlib import Path

DESK_JS = Path(__file__).resolve().parents[1] / "surfaces" / "inscribe_workshop" / "static" / "desk.js"


def test_a_null_step_message_clears_the_last_step():
    src = DESK_JS.read_text(encoding="utf-8")
    line = next(l for l in src.splitlines() if 'ev.type === "step"' in l)
    assert not re.search(r'&&\s*typeof ev\.step === "string"\)\s*lastStep', line), line
    assert "lastStep = " in line and "null" in line
