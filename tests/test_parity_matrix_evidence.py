"""Every original:<path>:<line> in the matrix points at an existing line of the original.
Runs only where the original trees are present (private hosts); skips elsewhere."""
import os
from pathlib import Path

import pytest

from tools.parity import matrix

DOC = matrix.load()
TREES = {"workshop": "PARITY_ORIGINAL_WORKSHOP_TREE", "interview": "PARITY_ORIGINAL_INTERVIEW_TREE"}
EVENTS_REQUIRED = {"ev.seat.hello", "ev.seat.refused", "ev.view.assign", "ev.step.changed", "ev.turn.state",
                   "ev.mic.permission", "ev.mic.off", "ev.room.mode", "ev.cue.index", "ev.desk.state",
                   "ev.desk.control", "ev.speech.final", "ev.chat.message", "ev.interview.mode",
                   "ev.ticker.entry"}


def _citations():
    for kind in ("facts", "events"):
        for name, item in DOC[kind].items():
            origin = DOC["surfaces"][item["surface"]]["origin"]
            for ev in item["evidence"]:
                yield origin, f"{kind}:{name}", ev
    for row in DOC["rows"]:
        origin = DOC["surfaces"][row["surface"]]["origin"]
        for ev in row["evidence"]:
            yield origin, row["id"], ev


def test_required_events_declared():
    assert EVENTS_REQUIRED - set(DOC["events"]) == set()


@pytest.mark.parametrize("origin", sorted(TREES))
def test_every_cited_line_exists(origin):
    root = os.environ.get(TREES[origin])
    if not root:
        pytest.skip(f"{TREES[origin]} not set (the original is not on this host)")
    bad = []
    for o, where, ev in _citations():
        if o != origin:
            continue
        _, path, lines = ev.split(":", 2)
        last = int(lines.split("-")[-1])
        f = Path(root) / path
        if not f.is_file() or last > len(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            bad.append(f"{where} {ev}")
    assert bad == []
