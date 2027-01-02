"""Level-1 regression coverage for failure 2 (issue #191 acceptance evidence):
a wake order welded to its first clause ("Hey Robo. Ich geb dir ...") must
keep the sentences that follow, not just the clause the wake phrase arrived
in (issue #180's "SegmentBuilder opens a call window instead of an instant
cut"). Runs the real consumer against a fake STT server, no network."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from demo.acceptance.catalogue import load_all  # noqa: E402
from demo.acceptance.replay import run  # noqa: E402

SCEN = load_all(ROOT / "demo" / "acceptance" / "scenarios")


def test_replay_scenario_i_keeps_the_welded_orders_content(tmp_path):
    obs = run(SCEN["i"], repo=ROOT, workdir=tmp_path, speed=4.0, timeout_s=50)
    assert len(obs.lane_calls) == 1
    call_text = obs.lane_calls[0].lower()
    for keyword in SCEN["i"].expect["lane_calls"]["keywords_all"]:
        assert keyword.lower() in call_text
