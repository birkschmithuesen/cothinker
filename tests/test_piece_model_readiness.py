# CoThinker — tests for plugins/piece_model/readiness.py
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_piece_model_readiness.py"""
from __future__ import annotations

import pytest

from plugins.piece_model import readiness
from plugins.piece_model.store import empty_piece

EXPECTED_CONDITIONS = {
    "terms": [],
    "questions": ["terms_captured"],
    "interviews": ["questions_drafted"],
    "frame": ["interviews_condensed"],
    "interview_selection": ["setting_set", "figures_decided", "story_set", "scenes_planned"],
    "scene_cards": ["scenes_exist", "material_adopted"],
    "stage_script": ["all_cards_confirmed"],
}


def test_gate_conditions_per_phase_match_last_state():
    assert readiness.PHASES == tuple(EXPECTED_CONDITIONS)
    for phase in readiness.PHASES:
        assert readiness.gate_condition_ids(phase) == EXPECTED_CONDITIONS[phase]


def test_offer_never_blocks_set_phase():
    piece = empty_piece()

    result = readiness.phase_readiness(piece, "interview_selection")
    assert result["data"]["ready"] is False
    assert result["data"]["missing"]

    outcome = readiness.set_current_phase(piece, "interview_selection")
    assert outcome["ok"] is True
    assert outcome["changed"] is True
    assert piece["current_phase"] == "interview_selection"


def test_declined_offer_not_repeated_until_change():
    piece = empty_piece()
    piece["current_phase"] = "terms"
    piece["counts"] = {"terms": 1}

    offer = readiness.phase_offer(piece)
    assert offer is not None
    assert offer["payload"]["phase"] == "questions"

    readiness.decline_offer(piece, "questions")
    assert readiness.phase_offer(piece) is None

    piece["rev"] += 1
    assert readiness.phase_offer(piece) is not None


def test_phase5_overview_lists_unset_items():
    piece = empty_piece()

    result = readiness.phase_readiness(piece, "interview_selection")
    overview = result["data"]["overview"]

    assert overview["setting"] == readiness.NOT_SET
    assert overview["figures"] == [readiness.NOT_SET]
    assert overview["story"] == readiness.NOT_SET
    assert overview["scenes"] == [readiness.NOT_SET]


def test_performers_as_themselves_counts_as_figures_decided():
    piece = empty_piece()
    piece["frame"]["performers_as_themselves"] = True

    result = readiness.phase_readiness(piece, "interview_selection")
    missing_ids = [m["condition"] for m in result["data"]["missing"]]
    assert "figures_decided" not in missing_ids


def test_going_back_below_5_clears_the_phase5_confirmation():
    piece = empty_piece()
    readiness.confirm_phase5_overview(piece)
    assert piece["phase5_confirmed"] is True

    outcome = readiness.set_current_phase(piece, "frame")
    assert outcome["ok"] is True
    assert piece["phase5_confirmed"] is False


def test_reentering_phase5_from_below_also_clears_a_stale_confirmation():
    piece = empty_piece()
    piece["current_phase"] = "frame"
    piece["phase5_confirmed"] = True

    outcome = readiness.set_current_phase(piece, "interview_selection")
    assert outcome["ok"] is True
    assert outcome["data"]["phase5_confirmation_cleared"] is True
    assert piece["phase5_confirmed"] is False


COUNT_GATES = [
    ("questions", "terms_captured", "terms"),
    ("interviews", "questions_drafted", "questions"),
    ("frame", "interviews_condensed", "condensed"),
    ("scene_cards", "material_adopted", "material"),
]


def _missing_ids(piece, phase):
    return [m["condition"] for m in readiness.phase_readiness(piece, phase)["data"]["missing"]]


@pytest.mark.parametrize("phase, condition, count_key", COUNT_GATES)
@pytest.mark.parametrize("count, met", [(0, False), (1, True)])
def test_count_based_gate_flips_between_zero_and_one(phase, condition, count_key, count, met):
    piece = empty_piece()
    piece["counts"] = {count_key: count}

    assert (condition in _missing_ids(piece, phase)) is (not met)


@pytest.mark.parametrize("count_key, phase", [("terms", "questions"), ("questions", "interviews"),
                                              ("condensed", "frame")])
@pytest.mark.parametrize("count, ready", [(0, False), (1, True)])
def test_single_condition_phase_ready_follows_the_count(count_key, phase, count, ready):
    piece = empty_piece()
    piece["counts"] = {count_key: count}

    data = readiness.phase_readiness(piece, phase)["data"]
    assert data["ready"] is ready
    assert bool(data["missing"]) is (not ready)
