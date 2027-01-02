# CoThinker — plugins/capture_terms: table mode (words, history, confirmations)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_capture_terms_table.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.capture_terms import CaptureTermsPlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).parent / "golden" / "capture_terms"


def _ctx(tmp_path):
    emitted = []
    ctx = PluginContext(instance=None, session_dir=tmp_path,
                       state=StateStore(tmp_path / "capture-terms"), agent=None, llm=None,
                       language="en", clock=lambda: 0.0, emit=emitted.append,
                       artefact=lambda name, text: None)
    return ctx, emitted


def _utterance(speaker, text):
    return CoreEvent("utterance", {"text": text, "speaker": speaker})


def _eval_terms(person, phase, terms):
    return CoreEvent("block_output", {"eval_terms": terms, "person": person, "phase": phase})


def _run_case(block, case: dict) -> None:
    for step in case["steps"]:
        if step["kind"] == "utterance":
            block.on_event(_utterance(step["speaker"], step["text"]))
        elif step["kind"] == "eval_terms":
            block.on_event(_eval_terms(step["person"], step["phase"], step["terms"]))
        else:
            raise ValueError(f"unknown step kind: {step['kind']!r}")


def _load(case_name: str) -> tuple[dict, dict]:
    case = json.loads((GOLDEN / f"{case_name}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / f"{case_name}.expected.json").read_text(encoding="utf-8"))
    return case, expected


def test_terms_from_utterances_match_golden(tmp_path):
    case, expected = _load("speech_words")
    ctx, _ = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    _run_case(block, case)
    assert block.words() == expected["words"]


def test_existing_terms_considered(tmp_path):
    ctx, _ = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    block.on_event(_utterance("Ada", "The garden project needs more water today."))
    before = {w["word"]: w for w in block.words()}
    assert before["garden"]["mentions"] == 1
    assert before["garden"]["persons"] == ["Ada"]

    block.on_event(_utterance("Ben", "Our garden committee will meet tomorrow."))
    after = {w["word"]: w for w in block.words()}
    # "garden" is considered already captured: one merged entry, not two.
    assert after["garden"]["mentions"] == 2
    assert after["garden"]["persons"] == ["Ada", "Ben"]
    assert sum(1 for w in block.words() if w["word"] == "garden") == 1


def test_eval_terms_routed_to_board(tmp_path):
    ctx, emitted = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    block.on_event(_utterance("Ada", "The garden project needs more water today."))

    out = block.on_event(_eval_terms("Ben", "sort", [{"term": "Open Question", "replaces": None}]))

    words_by_name = {w["word"]: w for w in block.words()}
    assert words_by_name["garden"]["confirmed"] is False
    assert words_by_name["Open Question"]["confirmed"] is True
    confirmed = {w["word"] for w in block.confirmed_words()}
    assert confirmed == {"Open Question"}

    assert len(out) == 1
    assert out[0].kind == "block_output"
    assert out[0].payload["from"] == "capture-terms"
    assert out[0].payload["terms"]["confirmed"] == block.confirmed_words()


def test_confirmed_words_match_golden(tmp_path):
    case, expected = _load("evaluation_confirms_words")
    ctx, _ = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    _run_case(block, case)
    assert block.confirmed_words() == expected["confirmed"]


def test_history_matches_golden(tmp_path):
    case, expected = _load("evaluation_confirms_words")
    ctx, _ = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    _run_case(block, case)
    assert block.history() == expected["history"]
