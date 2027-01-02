# CoThinker — tests for plugins/piece_model decisions, questions and pending
# outcomes (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_piece_model_decisions.py"""
from __future__ import annotations

from plugins.piece_model.store import PieceStore
from plugins.piece_model.tools_decisions import confirm_decision, propose_decision, state_decision
from plugins.piece_model.tools_pending import land_outcomes, stage_outcomes
from plugins.piece_model.tools_questions import (
    answer_question,
    ask_question,
    defer_question,
    discard_question,
    reopen_question,
)
from shared.modules import StateStore


def make_store(tmp_path):
    return PieceStore(StateStore(tmp_path / "piece"))


def test_agent_proposal_is_pending_not_a_confirmed_decision(tmp_path):
    store = make_store(tmp_path)

    result = propose_decision(store, text="We open with the kitchen scene.")
    assert result["ok"] is True

    piece = store.read()
    assert len(piece["decisions"]) == 1
    decision = piece["decisions"][0]
    assert decision["status"] == "pending"
    assert decision["source"] == "agent"
    assert decision["text"] == "We open with the kitchen scene."


def test_confirm_decision_moves_pending_proposal_to_confirmed(tmp_path):
    store = make_store(tmp_path)
    proposed = propose_decision(store, text="We open with the kitchen scene.")
    decision_id = proposed["data"]["decision"]["id"]

    confirmed = confirm_decision(store, id=decision_id)
    assert confirmed["ok"] is True
    assert confirmed["data"]["decision"]["status"] == "confirmed"

    piece = store.read()
    assert piece["decisions"][0]["status"] == "confirmed"


def test_confirm_decision_refuses_unknown_id(tmp_path):
    store = make_store(tmp_path)

    result = confirm_decision(store, id=999)
    assert result["ok"] is False
    assert result["error"] == "unknown_decision: 999"


def test_state_decision_is_confirmed_immediately_in_the_groups_words(tmp_path):
    store = make_store(tmp_path)

    result = state_decision(store, text="The piece is called Afterglow.")
    assert result["ok"] is True
    decision = result["data"]["decision"]
    assert decision["status"] == "confirmed"
    assert decision["source"] == "group"
    assert decision["text"] == "The piece is called Afterglow."

    piece = store.read()
    assert piece["decisions"][0]["status"] == "confirmed"
    assert piece["decisions"][0]["source"] == "group"


def test_ask_question_then_answer_closes_it(tmp_path):
    store = make_store(tmp_path)
    asked = ask_question(store, text="Who is the narrator?")
    question_id = asked["data"]["question"]["id"]
    assert asked["data"]["question"]["status"] == "open"

    answered = answer_question(store, id=question_id, answer="Nobody, it stays unnarrated.")
    assert answered["ok"] is True
    assert answered["data"]["question"]["status"] == "answered"
    assert answered["data"]["question"]["answer"] == "Nobody, it stays unnarrated."

    piece = store.read()
    assert piece["questions"][0]["status"] == "answered"


def test_defer_question_then_reopen_restores_open(tmp_path):
    store = make_store(tmp_path)
    asked = ask_question(store, text="Where does act two end?")
    question_id = asked["data"]["question"]["id"]

    deferred = defer_question(store, id=question_id)
    assert deferred["ok"] is True
    assert deferred["data"]["question"]["status"] == "deferred"

    reopened = reopen_question(store, id=question_id)
    assert reopened["ok"] is True
    assert reopened["data"]["question"]["status"] == "open"

    piece = store.read()
    assert piece["questions"][0]["status"] == "open"


def test_discard_question_drops_it_without_an_answer(tmp_path):
    store = make_store(tmp_path)
    asked = ask_question(store, text="Does the dog ever appear on stage?")
    question_id = asked["data"]["question"]["id"]

    discarded = discard_question(store, id=question_id)
    assert discarded["ok"] is True

    piece = store.read()
    assert piece["questions"] == []


def test_discussion_outcomes_are_pending_until_the_choice_list_accepts_them(tmp_path):
    store = make_store(tmp_path)

    staged = stage_outcomes(
        store,
        list_id="talk-1",
        kind="decision",
        texts=["Scenes run chronologically.", "The ending stays open.", "There is no interval."],
    )
    assert staged["ok"] is True
    offer = staged["data"]["offer_choices"]
    assert offer["list_id"] == "talk-1"
    offered = offer["groups"][0]["items"]
    assert [i["text"] for i in offered] == [
        "Scenes run chronologically.", "The ending stays open.", "There is no interval."]
    assert store.read().get("decisions", []) == []

    first, second, _third = (i["id"] for i in offered)
    # Shape of the choice-list block's `choices_done`: `accepted` carries the
    # ids of accepted AND edited items, `edited` maps the edited ids to text.
    landed = land_outcomes(
        store, list_id="talk-1", accepted=[first, second],
        edited={second: "Sharpened: the ending stays open."})
    assert landed["ok"] is True

    piece = store.read()
    assert [d["text"] for d in piece["decisions"]] == [
        "Scenes run chronologically.", "Sharpened: the ending stays open."]
    for decision in piece["decisions"]:
        assert decision["status"] == "confirmed"
        assert decision["source"] == "group"
    assert "talk-1" not in piece.get("pending", {})

    again = land_outcomes(store, list_id="talk-1", accepted=[first], edited={})
    assert again["ok"] is False
    assert again["error"] == "unknown_pending_list: talk-1"
