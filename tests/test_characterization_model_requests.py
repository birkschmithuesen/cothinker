"""Characterization (ADR 0038 input, design spec Δ2): model requests per
segment on today's code. Written BEFORE the kernel refactor; it pins
behaviour, it does not judge it. Numbers: measurements file, M1."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from consumer_harness import run_consumer  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "reflect_meeting.jsonl"
SEGMENT_RE = re.compile(r"\bblock (?:#\d+ )?\(\w+, \d+ chars\)")
RULES = {"default": 0.0, "rules": [{"match": "Tagesordnung", "answers": {"beschluss": 0.9}}]}


def finals() -> list[str]:
    return [json.loads(l)["text"] for l in FIXTURE.read_text(encoding="utf-8").splitlines() if l.strip()]


def _lines(p: Path | None) -> list[str]:
    return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p and p.exists() else []


def segments(run) -> int:
    return len(SEGMENT_RE.findall(run.log))


def agent_turns(run) -> int:
    return len(_lines(run.worker_log))


def decider_calls(run) -> int:
    return sum(len(_lines(p)) for p in run.project.rglob("decisions-*.jsonl"))


def test_default_profile_one_agent_turn_per_segment(tmp_path):
    run = run_consumer(tmp_path, finals=finals(), timeout_s=45)
    assert not run.timed_out and run.returncode == 0
    n = segments(run)
    assert n >= 1
    assert agent_turns(run) == n          # M1: 1 per segment (no backlog merge at this pace)
    assert decider_calls(run) == 0        # COTHINKER_DECIDER unset -> no decider


def test_serial_turn_replays_history():
    """Source-level characterization: the serial worker is built WITHOUT
    --no-history (gateway/consumer.py:3673-3681), and the worker replays the
    session history on every turn (gateway/worker.py:564)."""
    root = Path(__file__).resolve().parents[1]
    consumer = (root / "gateway/consumer.py").read_text(encoding="utf-8")
    block = consumer.split("worker = WorkerClient(", 1)[1].split("session_id=session_id", 1)[0]
    assert "--no-history" not in block
    assert "conversation_history=load_history()" in (root / "gateway/worker.py").read_text(encoding="utf-8")


def test_demo_profile_one_decider_call_per_segment(tmp_path):
    script = tmp_path / "rules.json"
    script.write_text(json.dumps(RULES), encoding="utf-8")
    run = run_consumer(tmp_path, finals=finals(), extra_args=("--lanes", "--policy"), timeout_s=45,
                       env_extra={"COTHINKER_DECIDER": "script", "COTHINKER_DECIDER_SCRIPT": str(script)})
    n = segments(run)
    assert n >= 1
    assert decider_calls(run) == n        # M1: decider once per segment
    assert agent_turns(run) <= n          # lanes: no serial turn per segment
