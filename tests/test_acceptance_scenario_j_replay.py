"""Level-1 CI coverage for the decider-enabled transcript replay (issue #191
acceptance evidence, failure 4): with `COTHINKER_DECIDER=fake` the real
consumer confirms a topic change offline, no network. Locks in the
clean-topic baseline this scenario currently gets; reproducing the actual
wake-sentence-becomes-the-topic regression (#195) needs the `topics`
block's `titles=true`, which `templates/reflect/template.toml` defaults
off and the consumer has no CLI override for -- out of reach here, see
docs/acceptance-evidence.md."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from demo.acceptance.catalogue import load_all  # noqa: E402
from demo.acceptance.replay import run  # noqa: E402
from demo.acceptance import oracle  # noqa: E402

SCEN = load_all(ROOT / "demo" / "acceptance" / "scenarios")


def test_replay_scenario_j_topic_stays_clean_of_the_wake_phrase(tmp_path, monkeypatch):
    monkeypatch.setenv("COTHINKER_DECIDER", "fake")
    obs = run(SCEN["j"], repo=ROOT, workdir=tmp_path, speed=4.0, timeout_s=60)
    check = oracle.grade(SCEN["j"], obs, baseline={}, overrides={})[0]
    assert check.status in ("PASS", "SKIPPED")
    if check.status == "PASS":
        for forbidden in SCEN["j"].expect["topic"]["must_not_contain"]:
            assert forbidden.lower() not in " ".join(obs.topics).lower()
