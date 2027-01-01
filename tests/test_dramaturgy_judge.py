# CoThinker — tests/test_dramaturgy_judge.py: judge-model dramaturgy
# checks (issue #75, LLM faked, no network)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_dramaturgy_judge.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.dramaturgy_checks import judge, piece_check
from plugins.dramaturgy_checks.judge import CHECKS, JudgeConfig, JudgeRunner

GOLDEN = Path(__file__).parent / "golden" / "dramaturgy_checks"

EMPTY_REPLY = json.dumps({"findings": []})


class FakeLlm:
    """Answers from a list of fixed replies, records every call. Never
    touches a real model -- the judge reply is faked throughout this
    module."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        return self.replies.pop(0)


class FakeReader:
    def __init__(self, piece):
        self._piece = piece

    def read(self):
        return self._piece


def _piece(scene_ids=(1,), frame=None):
    return {
        "rev": 7,
        "frame": frame or {},
        "cast": [],
        "scenes": [
            {"id": i, "removed": False, "text": {"en": f"Scene {i} text."}}
            for i in scene_ids
        ],
    }


def test_same_judge_and_writer_model_refuses_the_run():
    llm = FakeLlm()
    config = JudgeConfig(judge_model="GPT-4", writer_model="gpt-4")
    runner = JudgeRunner(FakeReader(_piece()), llm, config)
    result = runner.run(scene=1)
    assert result == {"ok": False, "data": {}, "warnings": [], "rev": 7,
                       "error": "judge_equals_writer"}
    assert llm.calls == []


def test_rounds_capped_at_two():
    config = JudgeConfig(judge_model="judge-x", writer_model="writer-y", max_rounds=2)
    llm = FakeLlm(*([EMPTY_REPLY] * 6))
    runner = JudgeRunner(FakeReader(_piece()), llm, config)

    first = runner.run(scene=1)
    second = runner.run(scene=1)
    third = runner.run(scene=1)

    assert first["ok"] is True and second["ok"] is True
    assert third == {"ok": False, "data": {}, "warnings": [], "rev": 7,
                      "error": "round_limit_reached"}
    assert len(llm.calls) == 6                   # 3 jobs/scene x 2 rounds, none for round 3


def test_fanout_at_most_three_jobs_per_scene():
    config = JudgeConfig(judge_model="judge-x", writer_model="writer-y")
    llm = FakeLlm(EMPTY_REPLY, EMPTY_REPLY, EMPTY_REPLY)
    runner = JudgeRunner(FakeReader(_piece()), llm, config)

    result = runner.run(scene=1)

    assert result["ok"] is True
    assert len(llm.calls) == 3
    assert len(result["warnings"]) == len(CHECKS) - 3
    assert all(w.startswith("check_skipped_fanout_limit:") for w in result["warnings"])


def test_finding_parsed_from_judge_reply_matches_golden():
    data = json.loads((GOLDEN / "judge_reply_a2_causal_chain.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / "judge_reply_a2_causal_chain.expected.json").read_text(encoding="utf-8"))
    findings = judge.parse_judge_reply(data["reply"], data["check"])
    assert [f.as_dict() for f in findings] == expected


def test_piece_check_matches_golden():
    data = json.loads((GOLDEN / "piece_check_clean_scenes.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / "piece_check_clean_scenes.expected.json").read_text(encoding="utf-8"))
    llm = FakeLlm(data["reply"])
    config = JudgeConfig(judge_model="judge-x", writer_model="writer-y")
    result = piece_check.check_piece(FakeReader(data["piece"]), llm, config)
    assert result == expected
    assert len(llm.calls) == 1


def test_model_consent_rule_as_configured():
    piece_no_consent = _piece(frame={})
    piece_with_consent = _piece(frame={"model_consent": True})

    # a judge path configured to need consent refuses without it, no LLM call
    gated = JudgeConfig(judge_model="judge-x", writer_model="writer-y",
                         judge_requires_consent=True)
    llm = FakeLlm()
    runner = JudgeRunner(FakeReader(piece_no_consent), llm, gated)
    result = runner.run(scene=1)
    assert result == {"ok": False, "data": {}, "warnings": [], "rev": 7,
                       "error": "model_consent_required"}
    assert llm.calls == []

    # the same config proceeds once the group's consent is on the piece
    llm = FakeLlm(EMPTY_REPLY, EMPTY_REPLY, EMPTY_REPLY)
    runner = JudgeRunner(FakeReader(piece_with_consent), llm, gated)
    assert runner.run(scene=1)["ok"] is True

    # a judge path configured to NOT need consent proceeds either way
    ungated = JudgeConfig(judge_model="judge-x", writer_model="writer-y",
                           judge_requires_consent=False)
    llm = FakeLlm(EMPTY_REPLY, EMPTY_REPLY, EMPTY_REPLY)
    runner = JudgeRunner(FakeReader(piece_no_consent), llm, ungated)
    assert runner.run(scene=1)["ok"] is True
