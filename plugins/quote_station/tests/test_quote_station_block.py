# CoThinker — level-1 tests for the quote-station block (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/quote_station/tests/test_quote_station_block.py

Tests may import the contract models (the import boundary covers production
code only, `tests/test_import_boundaries.py:62-65`): every emitted state is
checked against `StationState`, so block and contract cannot drift apart."""
from __future__ import annotations

import pytest

from plugins.quote_station import QuoteStationPlugin
from shared.kernel import PluginContext, PluginError
from shared.modules import CoreEvent, StateStore
from surfaces.contract.quote_wall import StationState

QUESTIONS = [{"id": "q1", "text": "What should this place keep?"},
             {"id": "q2", "text": "What would you change here first?"},
             {"id": "q3", "text": "Who is missing from this place?"}]
CONFIG = {"questions": QUESTIONS, "crew_max_chars": 24, "speak_s": 180, "poster_s": 20, "done_s": 8}


class Station:
    def __init__(self, tmp_path, config=CONFIG):
        self.now = 1765280000.0
        self.intents, self.traces = [], []
        ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                           agent=None, llm=None, language="en", clock=lambda: self.now,
                           emit=self.intents.append, artefact=lambda n, t: None,
                           trace=lambda event, fields: self.traces.append((event, dict(fields))))
        self.block = QuoteStationPlugin()
        self.block.start(ctx, config)

    def act(self, intent_id, kind, payload):
        return self.out(CoreEvent("action", {"intent_id": intent_id, "kind": kind, "person": "station",
                                             "payload": payload, "at": self.now}))

    def host(self, **payload):
        return self.out(CoreEvent("block_output", {"from": "quote-wall-host", **payload}))

    def pick(self, **payload):
        return self.out(CoreEvent("block_output", {"from": "quote-pick", **payload}))

    def tick(self, after_s):
        self.now += after_s
        return self.out(CoreEvent("tick", {"at": self.now}))

    def out(self, ev):
        return [e.payload for e in self.block.on_event(ev)]

    @property
    def state(self):
        return self.intents[-1].payload

    def to_speak(self):
        self.act("station:question", "choose", {"option": "q1"})
        self.act("station:crew", "edit", {"text": "Blue Herons"})

    def recording(self):
        self.to_speak()
        return self.act("station:record", "tap", {"op": "start"})[0]["recording"]["contribution_id"]


def test_the_station_starts_in_choose_with_the_configured_questions(tmp_path):
    s = Station(tmp_path)
    assert (s.state["phase"], [q["id"] for q in s.state["questions"]]) == ("choose", ["q1", "q2", "q3"])


def test_choosing_a_question_moves_to_name(tmp_path):
    s = Station(tmp_path)
    out = s.act("station:question", "choose", {"option": "q2"})
    assert (out, s.state["question_id"]) == ([{"from": "quote-station", "advance": "name"}], "q2")


def test_an_unknown_question_is_ignored(tmp_path):
    s = Station(tmp_path)
    assert (s.act("station:question", "choose", {"option": "q9"}), s.state["phase"]) == ([], "choose")


def test_a_valid_crew_name_moves_to_speak(tmp_path):
    s = Station(tmp_path)
    s.act("station:question", "choose", {"option": "q1"})
    out = s.act("station:crew", "edit", {"text": " Blue Herons "})
    assert (out, s.state["crew"]) == ([{"from": "quote-station", "advance": "speak"}], "Blue Herons")


def test_a_crew_name_over_the_limit_stays_in_name_and_is_logged(tmp_path):
    s = Station(tmp_path)
    s.act("station:question", "choose", {"option": "q1"})
    s.act("station:crew", "edit", {"text": "x" * 25})
    assert (s.state["phase"], s.traces) == ("name", [("station_crew_rejected", {"reason": "too_long"})])


def test_start_opens_a_contribution_for_the_question_and_crew(tmp_path):
    s = Station(tmp_path)
    s.to_speak()
    (out,) = s.act("station:record", "tap", {"op": "start"})
    assert out["recording"] == {"op": "start", "contribution_id": "c-1765280000000-1", "question_id": "q1",
                                "question": "What should this place keep?", "crew": "Blue Herons"}


def test_start_while_the_quota_is_paused_is_refused(tmp_path):
    s = Station(tmp_path)
    s.to_speak()
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert (s.act("station:record", "tap", {"op": "start"}), s.state["recording"]) == ([], False)


def test_a_paused_quota_shows_as_paused_quota(tmp_path):
    s = Station(tmp_path)
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert (s.state["paused"], s.state["paused_reason"]) == (True, "quota")


def test_stop_moves_to_a_pending_poster(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    out = s.act("station:record", "tap", {"op": "stop"})
    assert out == [{"from": "quote-station", "recording": {"op": "stop", "contribution_id": cid}},
                   {"from": "quote-station", "advance": "poster"}]
    assert s.state["poster_state"] == "pending"


def test_the_recording_stops_by_itself_after_speak_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.tick(179)
    assert s.state["recording"] is True
    s.tick(1)
    assert (s.state["recording"], s.state["phase"]) == (False, "poster")


def test_completion_ends_a_recording_that_is_still_running(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.host(contribution_closed={"contribution_id": cid})
    assert (s.state["recording"], s.state["phase"]) == (False, "poster")


def test_the_quote_of_this_contribution_becomes_the_poster(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": cid, "quote": "The lake should stay open for everyone.",
                         "crew": "Blue Herons", "question": "What should this place keep?"})
    assert (s.state["poster_state"], s.state["poster"]) == ("ready", {
        "quote": "The lake should stay open for everyone.", "crew": "Blue Herons",
        "question": "What should this place keep?"})


def test_a_quote_for_another_contribution_is_ignored(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": "c-1-1", "quote": "Old.", "crew": "Night Owls", "question": "?"})
    assert s.state["poster_state"] == "pending"


def test_no_quote_shows_no_quote(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_none={"contribution_id": cid, "question_id": "q1", "reason": "empty_transcript"})
    assert s.state["poster_state"] == "no_quote"


def test_a_ready_poster_moves_to_done_after_poster_s(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_none={"contribution_id": cid, "question_id": "q1", "reason": "empty_transcript"})
    s.tick(19)
    assert s.state["phase"] == "poster"
    assert s.tick(1) == [{"from": "quote-station", "advance": "done"}]


def test_a_pending_poster_waits_past_poster_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.tick(60)
    assert s.state["phase"] == "poster"


def test_next_from_done_resets_for_the_next_group(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    out = s.act("station:next", "tap", {})
    assert out == [{"from": "quote-station", "advance": "choose"}]
    assert (s.state["question_id"], s.state["crew"], s.state["contribution_id"], s.state["poster"]) == (
        None, "", None, None)


def test_done_returns_to_choose_after_done_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    assert s.tick(8) == [{"from": "quote-station", "advance": "choose"}]


def test_closed_pauses_the_station_with_reason_closed(tmp_path):
    s = Station(tmp_path)
    s.host(closed={"reason": "closed"})
    assert (s.state["paused"], s.state["paused_reason"]) == (True, "closed")


def test_two_contributions_get_two_ids(tmp_path):
    s = Station(tmp_path)
    first = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    s.act("station:next", "tap", {})
    assert s.recording() != first


def test_every_emitted_state_matches_the_contract_model(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": cid, "quote": "Q.", "crew": "Blue Herons", "question": "Q?"})
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert all(i.id == "station:state" and i.kind == "status" for i in s.intents)
    for intent in s.intents:
        assert StationState.model_validate(intent.payload).model_dump() == intent.payload


def test_missing_questions_refuse_to_start(tmp_path):
    with pytest.raises(PluginError):
        Station(tmp_path, config={**CONFIG, "questions": []})
