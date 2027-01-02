# CoThinker — tests for plugins/quote_station/flow.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/quote_station/tests/test_flow.py"""
from __future__ import annotations

import pytest

from plugins.quote_station.flow import check_questions, contribution_id, crew_name


def test_a_crew_name_is_trimmed():
    assert crew_name("  Blue Herons  ", 24) == "Blue Herons"


def test_a_name_of_exactly_the_limit_is_accepted():
    assert crew_name("a" * 24, 24) == "a" * 24


def test_a_name_one_over_the_limit_is_rejected():
    with pytest.raises(ValueError, match="too_long"):
        crew_name("a" * 25, 24)


def test_an_empty_name_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        crew_name("   ", 24)


def test_a_name_with_a_line_break_is_rejected():
    with pytest.raises(ValueError, match="control_character"):
        crew_name("Blue\nHerons", 24)


def test_a_contribution_id_carries_milliseconds_and_the_counter():
    assert contribution_id(1765280000.123, 2) == "c-1765280000123-2"


def test_a_question_needs_an_id_and_a_text():
    with pytest.raises(ValueError):
        check_questions([{"id": "q1"}])


def test_question_ids_are_unique():
    with pytest.raises(ValueError):
        check_questions([{"id": "q1", "text": "A?"}, {"id": "q1", "text": "B?"}])


def test_at_least_one_question_is_needed():
    with pytest.raises(ValueError):
        check_questions([])
