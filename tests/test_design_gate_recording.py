"""Reading a recorded reference run (#382; generic, shared with #381 and #383)."""
from __future__ import annotations

import json

from tools.design_gate import recording


def _write(tmp_path, rows):
    path = tmp_path / "behaviour.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_last_poll_per_checkpoint_and_source_and_only_real_checkpoints(tmp_path):
    rows = [{"checkpoint": "2", "source": "wand.json", "kind": "poll", "data": {"n": 1}},
            {"checkpoint": "2", "source": "wand.json", "kind": "poll", "data": {"n": 2}},
            {"checkpoint": "2", "source": "cue.json", "kind": "poll", "data": {"index": 4}},
            {"checkpoint": "2", "source": "wall", "kind": "probe", "data": {"overlay": True}},
            {"checkpoint": "5-turn1-live", "source": "wand.json", "kind": "poll", "data": {}},
            {"checkpoint": "3", "source": "cue.json", "kind": "poll", "data": {"index": 5}}]
    rec = recording.load_recording(_write(tmp_path, rows))
    # mutant killed: the first poll kept (a page mid-transition)
    assert rec["2"]["wand.json"] == {"n": 2}
    assert "wall" not in rec["2"]                       # probes are not payloads
    # mutant killed: mid-transition samples replayed as checkpoints
    assert recording.recorded_checkpoints(rec) == ["2", "3"]


def test_checkpoint_clock_reads_seconds_or_milliseconds():
    assert recording.checkpoint_clock_ms({"generated_at": 1765000000.5}) == 1765000000500
    assert recording.checkpoint_clock_ms({"generated_at": 1765000000500}) == 1765000000500
    assert recording.checkpoint_clock_ms({}) is None
