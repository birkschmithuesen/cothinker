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


def test_policy_runner_makes_one_extra_decide_call_per_result_early_on(tmp_path):
    """In-process (blocks/decisions_tasks_questions/policy_runner.py): while the
    mode check is open (first MODE_CHECK_S seconds) every level-1 result
    costs ONE more decide() call (the mode vote); once it has run, none."""
    from datetime import datetime

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
    import consumer
    import stage_state as ss
    import blocks.decisions_tasks_questions.decide as d
    import blocks.decisions_tasks_questions.policy as pol
    import blocks.decisions_tasks_questions.policy_runner as pr
    from shared.events import EventLog

    wall = datetime(2026, 9, 26, 14, 7, 0)
    t = [1000.0]
    run_dir = tmp_path / "sessions" / "2026-09-26-probe"
    run_dir.mkdir(parents=True)
    state = ss.StageState(now=lambda: t[0], clock=lambda: wall)
    writer = consumer.StageWriter(run_dir, state, log=lambda *a: None,
                                  proposals=run_dir / "vorschlag.jsonl",
                                  events=EventLog(run_dir / "stage-events.jsonl"))
    writer.protocol = object()            # level 2 acts only on a v2 protocol
    calls: list[list[str]] = []

    def decide_fn(snap, questions, *, backend=None):
        calls.append([q.id for q in questions])
        return d.Result(answers=d.interpret(questions, {}, 1.0), backend="fake")

    runner = pr.PolicyRunner(writer, mode="sitzung", session_dir=run_dir, backend=None,
                             decide_fn=decide_fn, now=lambda: t[0], clock=lambda: wall,
                             project_dir=tmp_path, log=lambda *a: None)

    def hear(block):
        res = d.Result(answers=[{"question_id": "aufgabe", "p": 0.0, "confidence": 0.9, "ms": 1.0}],
                       backend="fake")
        runner.on_result(res, d.State(block=block), "pause")

    for i in range(3):                    # three results inside the first 300 s
        t[0] += 10
        hear(f"Satz {i}")
    assert len(calls) == 3                # M1: 3 extra calls for 3 results
    t[0] = 1000.0 + pol.MODE_CHECK_S + 1
    hear("Satz 3")                        # the call that closes the mode check
    assert len(calls) == 4
    hear("Satz 4")                        # afterwards no extra call any more
    assert len(calls) == 4
