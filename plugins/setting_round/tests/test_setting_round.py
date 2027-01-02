# CoThinker — tests for plugins/setting_round
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Golden-file tests for the `setting-round` block (issue #92). Every
fixture under `plugins/setting_round/tests/fixtures/golden/` is synthetic (no real
group material); each `<case>.expected.json` was recorded once from this
same code (see the task's golden recording procedure) and is pinned here.

python3 -m pytest -q plugins/setting_round/tests
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from plugins.setting_round import answer, check, make_plugin
from plugins.setting_round.round import (
    AskModel, BlockParams, BlockRound, Hint, RoundDone, Show, make_questions,
)
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).parent / "fixtures" / "golden"


def _load(case: str) -> tuple[dict, dict]:
    input_ = json.loads((GOLDEN / f"{case}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / f"{case}.expected.json").read_text(encoding="utf-8"))
    return input_, expected


class Clock:
    def __init__(self, t: float = 0.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _effect_to_dict(effect: object) -> dict:
    if isinstance(effect, Show):
        return {"type": "Show", "payload": effect.payload}
    if isinstance(effect, Hint):
        return {"type": "Hint", "level": effect.level, "open": effect.open, "text": effect.text}
    if isinstance(effect, AskModel):
        return {"type": "AskModel", "qid": effect.qid}
    if isinstance(effect, RoundDone):
        return {"type": "RoundDone"}
    raise TypeError(effect)


def test_block_round_matches_golden():
    data, expected = _load("block_round")
    clock = Clock(data["enter_at"])
    questions = make_questions(data["questions"])
    params = BlockParams(**data["params"])
    br = BlockRound(questions, params, clock, language=data["language"])

    enter_effects = [_effect_to_dict(e) for e in br.enter()]
    assert enter_effects == expected["enter_effects"]

    for tick in expected["ticks"]:
        clock.t = tick["at"]
        effects = [_effect_to_dict(e) for e in br.on_timer()]
        assert effects == tick["effects"], f"tick at {tick['at']}"


def test_setting_answer_matches_golden():
    data, expected = _load("setting_answer")
    user_message = answer.build_user_message(
        data["qid"], data["question_text"], data["overview"], data["slot_text"], data["context"])
    assert user_message == expected["user_message"]
    assert answer.SCHEMA == expected["schema"]

    for reply, want in zip(data["llm_replies"], expected["results"]):
        result = answer.parse_reply(reply, answer_max_chars=data["answer_max_chars"])
        assert {"ok": result.ok, "answer": result.answer, "revise": list(result.revise)} == want


def test_setting_check_matches_golden():
    data, expected = _load("setting_check")
    clock = Clock(0.0)
    questions = make_questions(data["questions"])
    params = check.SettingCheckParams(**data["params"])
    sc = check.SettingCheck(questions, clock)

    events = []
    for cycle in data["cycles"]:
        clock.t = cycle["at"]
        assert sc.due(params, cycle["word_count"]) is True
        sc.begin_call(cycle["word_count"])
        if cycle["ok"]:
            parsed = check.parse_check_reply(cycle["reply"])
            events.append(sc.on_result(parsed, params))
        else:
            events.append(sc.on_failure())
    assert events == expected["events"]


def test_check_replay_matches_golden():
    data, expected = _load("check_replay")
    clock = Clock(0.0)
    questions = make_questions(data["questions"])
    params = BlockParams(**data["params"])
    br = BlockRound(questions, params, clock, language=data["language"])
    br.enter()

    for event, want in zip(data["events"], expected["steps"]):
        br.on_setting_check(event)
        got = {
            "checked": br._checked,
            "open_ids": br._open_ids(),
            "questions": {qid: {"status": br.setting.q[qid].status, "answer": br.setting.q[qid].answer}
                         for qid in br.setting.order},
        }
        assert got == want

    assert br.current_show().payload == expected["final_show"]


def test_round_done_emits_setting():
    data, expected = _load("round_done")
    clock = Clock(data["start_at"])
    tmp = Path(tempfile.mkdtemp())
    intents = []
    ctx = PluginContext(
        instance=None, session_dir=tmp, state=StateStore(tmp), agent=None, llm=None,
        language="en", clock=clock,
        emit=lambda i: intents.append({"id": i.id, "kind": i.kind, "audience": i.audience,
                                       "payload": i.payload}),
        artefact=lambda n, t: None, trace=None,
    )
    block = make_plugin()
    block.start(ctx, {"enter_phase": data["enter_phase"], "questions": data["questions"],
                      **data["params"]})

    outputs = []
    for event in data["events"]:
        clock.t = event["at"]
        out = block.on_event(CoreEvent(event["kind"], event["payload"]))
        outputs.append({"kind": event["kind"], "at": event["at"],
                        "block_output": [{"kind": o.kind, "payload": o.payload} for o in out]})

    assert intents == expected["intents"]
    assert outputs == expected["outputs"]
    assert outputs[-1]["block_output"][0]["payload"]["from"] == "setting-round"
    assert "setting" in outputs[-1]["block_output"][0]["payload"]
