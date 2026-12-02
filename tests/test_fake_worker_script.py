"""`FAKE_WORKER_SCRIPT`: the recorded answers of the zero-key demo
(tests/fake_worker.py), driven over the real worker line protocol."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FAKE_WORKER = Path(__file__).resolve().parent / "fake_worker.py"


def _run(script: Path, prompts: list[str]) -> list[dict]:
    env = dict(os.environ, FAKE_WORKER_SCRIPT=str(script))
    turns = "".join(json.dumps({"type": "turn", "id": f"t{i}", "prompt": p}) + "\n"
                    for i, p in enumerate(prompts, start=1))
    out = subprocess.run([sys.executable, str(FAKE_WORKER), "--session-id", "s"],
                         input=turns, capture_output=True, text=True, env=env, timeout=30)
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]


def _reply(msg: dict) -> dict:
    final = msg["final"]
    assert final.startswith("```json\n") and final.endswith("\n```"), final
    return json.loads(final[len("```json\n"):-len("\n```")])


def test_a_matching_turn_gets_the_recorded_reply_once(tmp_path):
    script = tmp_path / "meeting.jsonl"
    script.write_text(
        json.dumps({"text": "the budget", "agent": {"buehne": [{"action": "mirror", "text": "M"}]}})
        + "\n" + json.dumps({"text": "no answer here"}) + "\n", encoding="utf-8")
    ready, first, second = _run(script, ["we talk about the budget", "the budget again"])
    assert ready["type"] == "ready"
    assert _reply(first)["buehne"] == [{"action": "mirror", "text": "M"}]
    assert second["final"] == "" and second["ok"] is True


def test_one_turn_matching_two_lines_merges_them_in_file_order(tmp_path):
    script = tmp_path / "meeting.jsonl"
    script.write_text(
        json.dumps({"text": "alpha", "agent": {"verlauf": ["A"], "buehne": [{"action": "headline", "text": "H"}]}})
        + "\n" + json.dumps({"text": "beta", "agent": {"verlauf": ["B"]}}) + "\n", encoding="utf-8")
    _ready, msg = _run(script, ["alpha then beta"])
    reply = _reply(msg)
    assert reply["verlauf"] == ["A", "B"]
    assert reply["buehne"] == [{"action": "headline", "text": "H"}]


def test_the_shipped_demo_meeting_has_recorded_stage_proposals():
    meeting = Path(__file__).resolve().parents[1] / "deploy" / "demo" / "meeting.jsonl"
    actions = [a["action"] for line in meeting.read_text(encoding="utf-8").splitlines()
               for a in (json.loads(line).get("agent") or {}).get("buehne", [])]
    assert {"headline", "mirror", "decision", "question"} <= set(actions)
