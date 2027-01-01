"""Characterization: the stage state each feeder produces today. Golden files
live under tests/golden/stage_state/. Regenerate only on purpose:
    python3 -m pytest -q tests/test_characterization_stage_state.py --update-golden
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from gateway.stage_state import StageState
from gateway.stage_surface import StageSurface
from shared.surface import ViewIntent

GOLDEN = Path(__file__).resolve().parent / "golden" / "stage_state"
T0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)  # aware: no local-zone dependence

ACTIONS = [
    {"action": "topic", "title": "Budget", "markdown": "About money."},
    {"action": "decision", "text": "We buy the lamp."},
    {"action": "question", "text": "Who orders it?"},
    {"action": "resolve", "id": "Q1", "text": "Sam orders it."},
]


def snapshot(state: StageState) -> dict:
    return {k: v for k, v in state.content().items() if k != "updated"}


def check(name: str, steps: list[dict], update: bool) -> None:
    path = GOLDEN / f"{name}.json"
    if update:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(steps, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")
    assert steps == json.loads(path.read_text(encoding="utf-8"))


def new_state() -> StageState:
    return StageState(now=lambda: 0.0, clock=lambda: T0)


class CountingWriter:
    def __init__(self, state):
        self.state, self.writes = state, 0

    def write(self):
        self.writes += 1
        return True

    def announce(self, kind, label):
        return self.state.announce(kind, label)

    def settle(self, pending_id, outcome):
        return self.state.settle(pending_id, outcome)

    def warn(self, text): pass
    def clear_warning(self, only=""): pass
    def warning(self): return ""
    def set_status(self, state, *, at="", count=0, failed=None): pass


def test_stage_surface_render_sequence(request):
    state = new_state()
    writer = CountingWriter(state)
    surface = StageSurface(writer, state, lambda *_: None)
    state.confirmed_topic("Budget", "About money")
    entry = state.main.id
    board: list[ViewIntent] = []
    steps = []
    for intent_id, kind, payload in [
        ("topic:t1", "status", {"title": "Money", "since": 2.0, "provisional": False,
                                "replaces": "Budget"}),
        ("mirror:1", "prompt", {"text": "Coach: a mirror", "contribution": "reply",
                                "topic_id": entry, "addition": "Mirror: a mirror"}),
        ("queue:room", "queue", {"mode": "tap", "speaking": {"pid": "a", "name": "Ann"},
                                 "waiting": [{"pid": "b", "name": "Bo"}], "round": None}),
        ("timer:current", "timer", {"current": 1, "current_text": "A", "next": None,
                                    "next_text": None, "total": 1, "item_started_at": 1.0,
                                    "item_budget_s": 60, "meeting_deadline": 900.0,
                                    "anchor_at": 0.0, "planned_cumulative_min": [1.0]}),
        ("tasks:room", "tasks", {"tasks": [{"text": "Sam orders the lamp.", "person": "Sam",
                                            "due": "Thursday"}]}),
    ]:
        board.append(ViewIntent(id=intent_id, block="b", kind=kind, audience="room",
                                payload=payload))
        surface.render(list(board))
        steps.append({"intent": intent_id, "writes": writer.writes, "state": snapshot(state)})
    check("stage_surface_render", steps, request.config.getoption("--update-golden"))


def test_apply_actions_sequence(request):
    state = new_state()
    steps = []
    for action in ACTIONS:
        reason = state.apply(action)          # "" = accepted, else a short reason
        steps.append({"action": action["action"], "reason": reason, "state": snapshot(state)})
    check("apply_actions", steps, request.config.getoption("--update-golden"))


def test_ingest_sequence(request, tmp_path):
    from gateway.consumer import StageWriter
    state = new_state()
    proposals = tmp_path / "vorschlag.jsonl"
    writer = StageWriter(tmp_path, state, log=lambda *a: None, proposals=proposals)
    steps = []
    for action in ACTIONS:
        with open(proposals, "a", encoding="utf-8") as f:
            f.write(json.dumps(action, ensure_ascii=False) + "\n")
        discarded = writer.ingest()
        steps.append({"action": action["action"], "discarded": discarded,
                      "state": snapshot(state)})
    check("ingest", steps, request.config.getoption("--update-golden"))


def test_policy_runner_sequence(request, tmp_path):
    import plugins.decisions_tasks_questions.decide as decide
    import plugins.decisions_tasks_questions.policy_runner as policy_runner
    from gateway.consumer import StageWriter
    sentence = "Wir sollten die Tabelle mit den Raumkosten bis Freitag fertig haben"
    run_dir = tmp_path / "sessions" / "2026-09-26-probe"
    run_dir.mkdir(parents=True)
    state = new_state()
    writer = StageWriter(run_dir, state, log=lambda *a: None,
                         proposals=run_dir / "vorschlag.jsonl")
    writer.protocol = object()       # level 2 acts only while a v2 protocol is open
    runner = policy_runner.PolicyRunner(
        writer, mode="sitzung", session_dir=run_dir, backend=None,
        decide_fn=lambda *a, **k: None, now=lambda: 1000.0, clock=lambda: T0,
        project_dir=tmp_path, log=lambda *a: None)
    answers = [{"question_id": "aufgabe", "p": 0.8, "confidence": 0.9, "ms": 1.0}]
    steps = []
    runner.on_result(decide.Result(answers=answers, backend="fake"),
                     decide.State(block=sentence), "pause")
    steps.append({"step": "heard a task", "state": snapshot(state)})
    assert "AUFTRAG A1" in runner.take_turn().note
    steps.append({"step": "turn taken", "state": snapshot(state)})
    runner.delivered("A1")
    steps.append({"step": "delivered", "state": snapshot(state)})
    check("policy_runner", steps, request.config.getoption("--update-golden"))


def test_call_lane_on_topic_sequence(request):
    from gateway.call_lane import CallLane
    clock = [1000.0]
    state = StageState(now=lambda: clock[0], clock=lambda: T0)
    writer = CountingWriter(state)
    lane = CallLane(call_command=["unused"], call_session_id="characterization",
                    project_agenda="", state=state, writer=writer,
                    now=lambda: clock[0], log=lambda *a: None)
    steps = []
    for topic, block in [({"id": "t1", "title": "Budget", "since": 1000.0, "provisional": True},
                         "We talk about the budget for the lamp."),
                         ({"return": True, "since": 1100.0}, ""),
                         ({"id": "t2", "title": "Schedule", "since": 1200.0, "provisional": True},
                          "Now the schedule for the workshop.")]:
        clock[0] = topic["since"]
        lane.note_decider_block(block)
        lane.on_topic(topic)
        steps.append({"topic": topic.get("title", "return"), "writes": writer.writes,
                      "state": snapshot(state)})
    check("call_lane_on_topic", steps, request.config.getoption("--update-golden"))
