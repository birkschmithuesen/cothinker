# tests/test_parity_baselines_committed.py
"""ADR 0035 rule 6: the public baselines are structure only and cover exactly the current scenario set."""
import json

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import baseline, matrix, report, scenario  # noqa: E402

DOC = matrix.load()


@pytest.mark.parametrize("fmt", ["workshop", "production"])
def test_baseline_is_structure_only_and_current(fmt):
    rows = [json.loads(line) for line in (baseline.BASELINES / f"inscribe-{fmt}" / baseline.SNAPSHOT)
            .read_text(encoding="utf-8").splitlines() if line.strip()]
    vocab = report._vocab_values(DOC)
    for r in rows:
        assert r["kind"] in ("step", "view")
        if r["kind"] == "view":
            assert r["png"] is None
            assert all(report._safe(v, vocab) for v in r["facts"].values()), r["scenario"]
            assert all(e["name"] in DOC["events"] or e["name"] == "ev.unmapped" for e in r["events"])
    assert {r["scenario"] for r in rows} == {s.id for s in scenario.for_format("inscribe", fmt)}
