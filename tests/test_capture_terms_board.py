# CoThinker — plugins/capture_terms: board mode (long-format term board)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_capture_terms_board.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.capture_terms import CaptureTermsPlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).parent / "golden" / "capture_terms"
PROMPT = (Path(__file__).parent.parent / "plugins" / "capture_terms" / "prompts"
          / "board.en.md")


class _FakeLlm:
    """A fake `ctx.llm`: `board_terms(transcript, board_so_far)` always
    returns the same configured raw reply, regardless of its arguments --
    the board module's own tests inject this instead of a real model
    client. One reply, called once per utterance as the transcript grows,
    reproduces the same final board as one reply against the full
    transcript: `validate()` filters by what is literally said so far."""

    def __init__(self, reply):
        self._reply = reply
        self.calls = []

    def board_terms(self, transcript, board_so_far):
        self.calls.append((transcript, board_so_far))
        return self._reply


def _ctx(tmp_path, llm=None):
    emitted = []
    ctx = PluginContext(instance=None, session_dir=tmp_path,
                       state=StateStore(tmp_path / "capture-terms"), agent=None, llm=llm,
                       language="en", clock=lambda: 0.0, emit=emitted.append,
                       artefact=lambda name, text: None)
    return ctx, emitted


def _utterance(speaker, text):
    return CoreEvent("utterance", {"text": text, "speaker": speaker})


def _load(case_name: str) -> tuple[dict, dict]:
    case = json.loads((GOLDEN / f"{case_name}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / f"{case_name}.expected.json").read_text(encoding="utf-8"))
    return case, expected


def _run_board_case(block, case: dict) -> None:
    for step in case["steps"]:
        if step["kind"] == "utterance":
            block.on_event(_utterance(step["speaker"], step["text"]))
        else:
            raise ValueError(f"unknown step kind: {step['kind']!r}")


def test_board_from_discussion_matches_golden(tmp_path):
    case, expected = _load("board_basics")
    llm = _FakeLlm(case["llm_replies"][0])
    ctx, _ = _ctx(tmp_path, llm=llm)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "board"})
    _run_board_case(block, case)
    assert block.board_entries() == expected["entries"]


def test_merge_only_on_meaning_equivalence_rule_in_prompt():
    text = " ".join(PROMPT.read_text(encoding="utf-8").split())
    assert "real meaning equivalence or sharpening, not on mere thematic closeness" in text


def test_autosave_top_terms_as_last_state(tmp_path):
    case, expected = _load("board_basics")
    llm = _FakeLlm(case["llm_replies"][0])
    ctx, _ = _ctx(tmp_path, llm=llm)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "board"})
    # No tool call from the group at all -- the top terms save on their own.
    _run_board_case(block, case)
    assert block.saved_terms() == expected["top_terms"]


def test_group_list_overrides_board_and_stops_autosave(tmp_path):
    case, expected = _load("board_basics")
    llm = _FakeLlm(case["llm_replies"][0])
    ctx, _ = _ctx(tmp_path, llm=llm)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "board"})
    _run_board_case(block, case)
    assert block.saved_terms() == expected["top_terms"]

    tools = {t.name: t for t in block.tools()}
    result = tools["set_terms"].fn(terms=["their own pick"])
    assert result["ok"] is True
    assert block.saved_terms() == ["their own pick"]

    # The board keeps running (same reply, transcript still supports the
    # same top terms) -- autosave must not overwrite the group's own value.
    block.on_event(_utterance("Dana", "Nothing new, just repeating garden."))
    assert block.board_entries() == expected["entries"]
    assert block.saved_terms() == ["their own pick"]


def test_board_intent_not_selectable(tmp_path):
    case, _ = _load("board_basics")
    llm = _FakeLlm(case["llm_replies"][0])
    ctx, emitted = _ctx(tmp_path, llm=llm)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "board"})
    _run_board_case(block, case)

    board_intents = [i for i in emitted if i.id == "terms:board"]
    assert board_intents, "no terms:board intent emitted"
    assert board_intents[-1].kind == "choice_list"
    assert board_intents[-1].payload["selectable"] is False


def test_table_mode_unchanged(tmp_path):
    ctx, _ = _ctx(tmp_path)
    block = CaptureTermsPlugin()
    block.start(ctx, {"mode": "table"})
    block.on_event(_utterance("Ada", "The garden project needs more water today."))
    before = {w["word"]: w for w in block.words()}
    assert before["garden"]["mentions"] == 1
    assert before["garden"]["persons"] == ["Ada"]

    block.on_event(_utterance("Ben", "Our garden committee will meet tomorrow."))
    after = {w["word"]: w for w in block.words()}
    assert after["garden"]["mentions"] == 2
    assert after["garden"]["persons"] == ["Ada", "Ben"]
