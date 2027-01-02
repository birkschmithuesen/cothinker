# CoThinker — tests for the long format's length frame, post pass, language pass and short story
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The long format's passes that run after a scene text is written (the length frame and its
quarter-factor plan, the post pass, the language pass) and the frame phase's short-story draft,
against the golden files under `tests/golden/write_text/long/`, which were recorded from the
previous implementation's final state on invented input. The model is a fake that returns the
replies recorded in the input files.

python3 -m pytest -q tests/test_write_text_passes.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.write_text import make_plugin
from plugins.write_text.long import lengths, passes, revise
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).resolve().parent / "golden" / "write_text" / "long"


def _load(case: str) -> tuple[dict, dict]:
    read = lambda kind: json.loads((GOLDEN / f"{case}.{kind}.json").read_text(encoding="utf-8"))  # noqa: E731
    return read("input"), read("expected")


class FakeLlm:
    """Pops one recorded reply per call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls: list[tuple[str, str]] = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        reply = self.replies.pop(0)
        return reply if isinstance(reply, str) else json.dumps(reply)


def _fmt(tmp_path, llm, scenes=(), **config):
    """A started `LongFormat` (`block.long`) with a fake model, for calling its helpers and
    passes directly -- the way `passes.run_post_pass`/`short_story.write_short_story` are called
    by this card, not (yet) through the tool surface."""
    intents: list = []
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                       agent=None, llm=llm, language="en", clock=lambda: 0.0, emit=intents.append,
                       artefact=lambda name, text: None)
    block = make_plugin()
    block.start(ctx, {"mode": "long", "prompt_language": "en", **config})
    if scenes:
        block.on_event(CoreEvent("block_output", {"from": "piece-model", "scene_cards": list(scenes)}))
    return block.long, intents


# --- the length frame --------------------------------------------------------------------------

def test_length_frame_matches_golden(tmp_path):
    inp, expected = _load("length_frame")
    config = inp["config"]
    seed = inp["seed"]

    pattern = lengths.pattern_for(seed, config)
    assert list(pattern) == expected["pattern"]

    budgets, stages = {}, {}
    for row in inp["scenes"]:
        number, form = row["number"], row["form"]
        stages[str(number)] = lengths.stage_for(number, pattern)
        budgets[str(number)] = lengths.budget_for(number, form, seed, 1.0, config)
    assert stages == expected["stages"]
    assert budgets == expected["budgets"]

    too_long = [lengths.too_long(c["words"], c["budget"], config) for c in inp["too_long_cases"]]
    assert too_long == expected["too_long"]


# --- the quarter-factor plan -------------------------------------------------------------------

def test_shortening_factor_quarter(tmp_path):
    inp, expected = _load("quarter_factor")
    config = inp["config"]
    seed = inp["seed"]

    assert lengths.short_factor(config) == expected["short_factor"]
    assert lengths.short_factor({}) == lengths.DEFAULT_SHORT_FACTOR == 0.25
    # the quarter-factor plan and the on-request "shorten by a quarter" tool agree on what a
    # quarter means: the plan's cut factor is the complement of `shorten_scene`'s kept factor.
    assert round(1 - lengths.short_factor(config), 4) == revise.DEFAULT_FACTOR
    assert expected["kept_factor_matches_shorten_scene_default"] is True

    full, quarter = {}, {}
    for row in inp["scenes"]:
        number, form = row["number"], row["form"]
        full[str(number)] = lengths.budget_for(number, form, seed, 1.0, config)
        quarter[str(number)] = lengths.budget_for(number, form, seed, lengths.short_factor(config), config)
    assert full == expected["budgets_factor_1_0"]
    assert quarter == expected["budgets_short_factor"]


# --- the language pass -------------------------------------------------------------------------

def test_language_pass_limits(tmp_path):
    inp, expected = _load("language_pass")
    language, limits = inp["language"], inp["limits"]

    under_raw = passes.raw_counts(inp["under"], language)
    under_overflow = passes.overflows(passes.counts(inp["under"], language), limits)
    assert under_raw == expected["under"]["raw"]
    assert under_overflow == expected["under"]["overflows"]
    assert passes.language_note(under_overflow, language) == ""

    over_raw = passes.raw_counts(inp["over"], language)
    over_overflow = passes.overflows(passes.counts(inp["over"], language), limits)
    assert over_raw == expected["over"]["raw"]
    assert over_overflow == expected["over"]["overflows"]
    assert passes.language_note(over_overflow, language).split("\n") == expected["over"]["note_lines"]


# --- the post pass ------------------------------------------------------------------------------

def _scene_row(number: int, text: str, quote: str) -> dict:
    return {"id": number, "order": number, "title": "", "card_type": "spoken", "card_about": "",
            "card_quotes": [{"quote": quote}], "card_confirmed": True, "text": {"en": text}}


def test_post_pass_matches_golden(tmp_path):
    inp, expected = _load("post_pass")
    ok_case, discard_case = inp["cases"]["ok"], inp["cases"]["discarded"]
    scenes = [_scene_row(ok_case["scene_number"], inp["before_text"], inp["card_quote"]),
             _scene_row(discard_case["scene_number"], inp["before_text"], inp["card_quote"])]
    llm = FakeLlm([ok_case["llm_reply"], discard_case["llm_reply"]])
    fmt, _intents = _fmt(tmp_path, llm, scenes, text_kind="prose", **inp["config"])

    ok_result = passes.run_post_pass(fmt, ok_case["scene_number"], "en")
    assert ok_result["note"] == expected["note"]
    assert {k: v for k, v in ok_result.items() if k != "note"} == expected["ok"]
    assert fmt.book.scene(ok_case["scene_number"])["texts"]["en"] == ok_case["llm_reply"]

    discard_result = passes.run_post_pass(fmt, discard_case["scene_number"], "en")
    assert {k: v for k, v in discard_result.items() if k != "note"} == expected["discarded"]
    # discarded: the scene's stored text goes back to what it was before this run.
    assert fmt.book.scene(discard_case["scene_number"])["texts"]["en"] == inp["before_text"]


# --- the short-story draft ----------------------------------------------------------------------

def test_short_story_matches_golden(tmp_path):
    inp, expected = _load("short_story")
    llm = FakeLlm([inp["llm_reply"]])
    fmt, intents = _fmt(tmp_path, llm, inp["scenes"], **inp["config"])
    fmt.on_event(CoreEvent("block_output", {"discussion": inp["discussion"]}))

    before_journal = len(fmt.book.journal)
    result = fmt.write_short_story(inp["discussion"]["ref"])
    assert result["ok"] is True
    assert result["data"]["sections"] == expected["sections"]
    assert result["warnings"] == expected["warnings"]

    assert fmt._outbox == [{"from": fmt.block_id, "short_story": {"sections": expected["sections"]}}]
    assert len(intents) == 1
    intent = intents[0]
    assert (intent.id, intent.kind, intent.payload) == (expected["intent"]["id"], expected["intent"]["kind"],
                                                        expected["intent"]["payload"])
    assert fmt.book.journal[before_journal:] == [expected["journal_suffix"]]
