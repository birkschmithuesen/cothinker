# CoThinker — level-1 tests for the quote-pick block (issue #380)
"""python3 -m pytest -q plugins/quote_pick/tests/test_quote_pick_block.py"""
from __future__ import annotations

import json

import pytest

from plugins.quote_pick import QuotePickPlugin
from shared.kernel import PluginContext, PluginError
from shared.modules import CoreEvent, StateStore

LAKE = "We met here every summer as children. The lake should stay open for everyone."
CONFIG = {"criteria": ["Speaks about the place"]}


class FakeLlm:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def make(tmp_path, llm=None, config=CONFIG):
    traces = []
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                       agent=None, llm=llm, language="en", clock=lambda: 1765280000.0,
                       emit=lambda i: None, artefact=lambda n, t: None,
                       trace=lambda event, fields: traces.append((event, dict(fields))))
    block = QuotePickPlugin()
    block.start(ctx, config)
    return block, traces


def ready(transcript=LAKE):
    return CoreEvent("block_output", {"from": "quote-wall-host", "contribution_ready": {
        "contribution_id": "c-1", "question_id": "q1", "question": "What should this place keep?",
        "crew": "Blue Herons", "language": "en", "transcript": transcript, "late": False}})


def model(*cands):
    return json.dumps({"candidates": [{"text": t, "relevance": r} for t, r in cands]})


def out_of(events):
    (ev,) = events
    assert ev.kind == "block_output" and ev.payload["from"] == "quote-pick"
    return ev.payload


def test_a_valid_model_candidate_becomes_the_quote(tmp_path):
    block, _ = make(tmp_path, FakeLlm(model(("The lake should stay open for everyone.", 5))))
    picked = out_of(block.on_event(ready()))["quote_picked"]
    assert (picked["quote"], picked["span"], picked["source"]) == (
        "The lake should stay open for everyone.", {"start": 38, "end": 77}, "model")


def test_the_quote_carries_question_and_crew(tmp_path):
    block, _ = make(tmp_path)
    picked = out_of(block.on_event(ready()))["quote_picked"]
    assert (picked["question_id"], picked["crew"]) == ("q1", "Blue Herons")


def test_a_paraphrase_from_the_model_is_dropped_and_logged(tmp_path):
    block, traces = make(tmp_path, FakeLlm(model(("The lake must stay open to everybody.", 5))))
    block.on_event(ready())
    assert ("quote_pick_dropped", {"reason": "not_verbatim"}) in traces


def test_without_a_valid_candidate_the_fallback_picks(tmp_path):
    block, _ = make(tmp_path, FakeLlm(model(("The lake must stay open to everybody.", 5))))
    assert out_of(block.on_event(ready()))["quote_picked"]["source"] == "fallback"


def test_without_a_model_the_fallback_picks(tmp_path):
    block, _ = make(tmp_path, llm=None)
    assert out_of(block.on_event(ready()))["quote_picked"]["quote"] == LAKE


def test_a_failing_model_is_logged_and_falls_back(tmp_path):
    block, traces = make(tmp_path, FakeLlm(RuntimeError("down")))
    block.on_event(ready())
    assert ("quote_pick_model_failed", {}) in traces


def test_the_question_and_the_criteria_reach_the_model(tmp_path):
    llm = FakeLlm(model())
    block, _ = make(tmp_path, llm)
    block.on_event(ready())
    system, user = llm.calls[0]
    assert "- Speaks about the place" in system and json.loads(user)["question"] == "What should this place keep?"


def test_an_empty_transcript_gives_no_quote(tmp_path):
    block, _ = make(tmp_path)
    assert out_of(block.on_event(ready("  ")))["quote_none"]["reason"] == "empty_transcript"


def test_no_unit_in_bounds_gives_no_quote(tmp_path):
    block, _ = make(tmp_path)
    assert out_of(block.on_event(ready("Too short here.")))["quote_none"]["reason"] == "no_unit_in_bounds"


def test_other_events_are_ignored(tmp_path):
    block, _ = make(tmp_path)
    assert block.on_event(CoreEvent("utterance", {"text": LAKE})) == ()


def test_missing_criteria_refuse_to_start(tmp_path):
    with pytest.raises(PluginError):
        make(tmp_path, config={})


class SlowLlm:
    """A model that needs `latency_s` per call and honours `timeout_s` like the real client."""

    def __init__(self, reply, latency_s):
        self.reply, self.latency_s, self.timeouts = reply, latency_s, []

    def complete(self, system, user, *, timeout_s=60):
        self.timeouts.append(timeout_s)
        if self.latency_s > timeout_s:
            raise TimeoutError("model request timed out")
        return self.reply


def test_a_slow_model_within_the_configured_timeout_gives_a_model_pick(tmp_path):
    llm = SlowLlm(model(("The lake should stay open for everyone.", 5)), latency_s=110)
    block, _ = make(tmp_path, llm, {**CONFIG, "model_timeout_s": 180})
    assert out_of(block.on_event(ready()))["quote_picked"]["source"] == "model"
    assert llm.timeouts == [180]


def test_the_default_model_timeout_is_60_seconds(tmp_path):
    llm = SlowLlm(model(("The lake should stay open for everyone.", 5)), latency_s=0)
    block, _ = make(tmp_path, llm)
    block.on_event(ready())
    assert llm.timeouts == [60]


def test_exceeding_the_configured_timeout_still_gives_the_fallback(tmp_path):
    llm = SlowLlm(model(("The lake should stay open for everyone.", 5)), latency_s=110)
    block, traces = make(tmp_path, llm, {**CONFIG, "model_timeout_s": 90})
    picked = out_of(block.on_event(ready()))["quote_picked"]
    assert picked["source"] == "fallback"
    assert ("quote_pick_model_failed", {}) in traces


@pytest.mark.parametrize("bad", [0, -5, "x", True])
def test_an_invalid_model_timeout_refuses_to_start(tmp_path, bad):
    with pytest.raises(PluginError):
        make(tmp_path, None, {**CONFIG, "model_timeout_s": bad})
