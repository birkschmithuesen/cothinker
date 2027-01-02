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
    """In-process (plugins/decisions_tasks_questions/policy_runner.py): while the
    mode check is open (first MODE_CHECK_S seconds) every level-1 result
    costs ONE more decide() call (the mode vote); once it has run, none."""
    from datetime import datetime

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
    import consumer
    import stage_state as ss
    import plugins.decisions_tasks_questions.decide as d
    import plugins.decisions_tasks_questions.policy as pol
    import plugins.decisions_tasks_questions.policy_runner as pr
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


def _start_fake_openai():
    """tests/fake_openai.py as a subprocess on a free port (as test_deploy_ci does)."""
    import subprocess
    import time
    import urllib.request

    from consumer_harness import free_port

    port = free_port()
    proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve().parent / "fake_openai.py"),
                             "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/v1/models", timeout=1).read()
            return proc, base
        except OSError:
            time.sleep(0.1)
    proc.kill()
    raise RuntimeError("fake_openai did not start")


def _chat_requests(base: str) -> int:
    import urllib.request
    with urllib.request.urlopen(base + "/requests", timeout=5) as r:
        return json.loads(r.read())["chat_completions"]


def test_demo_profile_condense_requests_per_topic(tmp_path):
    """Condense sends at most 2 chat requests per topic output (1 try + 1 retry:
    the fake server's reply does not match condense's reply schema).

    The topics block confirms a topic only when the running one is already
    90 s old (template.toml `min_topic_age_s`, not reachable from the command
    line), and condense runs when a topic closes. So the replay keeps real
    gaps (`finals_spacing_s`): three finals, the 2nd and 3rd each open a topic.
    The spacing keeps a margin of 10 s over the hold so scheduler jitter cannot flip the result.
    Slow on purpose (about 3.5 minutes of wall clock)."""
    script = tmp_path / "rules.json"
    script.write_text(json.dumps({"default": 0.0, "rules": [
        {"match": "naechster Punkt", "answers": {"neues_thema": 0.9}}]}), encoding="utf-8")
    spoken = ["Guten Abend zusammen, wir fangen an.",
              "Dann kommt jetzt der naechster Punkt: das Budget fuer den Saal.",
              "Und der naechster Punkt ist die Werbung fuer die Veranstaltung."]
    def second_topic_condensed(sd):
        # The last final and the 2nd topic block land within about a second;
        # end the run only once that block AND the condense result for the
        # 1st (now closed) topic are in the trace, else the harness can stop
        # the consumer between the two.
        evs = [json.loads(l) for p in sd.rglob("stage-events.jsonl") for l in _lines(p)]
        blocks = [e for e in evs if e.get("event") == "policy_action" and e.get("kind") == "topic_block"]
        done = [e for e in evs if e.get("event") in ("condense_not_condensed", "condense_llm_failed")]
        return len(blocks) >= 2 and bool(done)

    proc, base = _start_fake_openai()
    try:
        run = run_consumer(tmp_path, finals=spoken, extra_args=("--lanes", "--policy"), timeout_s=340,
                           finals_spacing_s=100.0, until=second_topic_condensed,
                           env_extra={"COTHINKER_DECIDER": "script", "COTHINKER_DECIDER_SCRIPT": str(script),
                                      "INFOMANIAK_API_KEY": "x",
                                      "COTHINKER_INFOMANIAK_BASE": base + "/v1"})
        requests = _chat_requests(base)
    finally:
        proc.kill()
        proc.wait()
    events = [json.loads(l) for p in run.project.rglob("stage-events.jsonl") for l in _lines(p)]
    topics = [e for e in events if e.get("event") == "policy_action" and e.get("kind") == "topic_block"]
    assert len(topics) == 2
    assert requests <= 2 * len(topics)
    # Measured: condense runs when a topic closes, i.e. once here (the 1st
    # topic closes as the 2nd opens), as 1 request + 1 retry.
    assert requests == 2 * (len(topics) - 1)
