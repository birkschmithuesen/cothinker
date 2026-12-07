# CoThinker — InScribe production surface: one group's progress for the monitor
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_group_progress.py"""
from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.inscribe_production import fixture, progress


def test_progress_of_a_seeded_group(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    group.runtime.advance("interviews", "test")
    fixture.seed(group, "interviews", data)
    got = progress.group_progress(group)
    assert (got.group_id, got.number, got.total, got.phase_name) == ("group-a", 3, 7, "Interviews")
    assert got.terms == data["terms"] and got.questions == data["questions"]
    assert [i["id"] for i in got.interviews] == ["iv-1", "iv-2"]
    assert got.phase_changes[0]["to"] == "interviews"
    assert got.bot["role"] == "main"
    assert got.bot["last_change"] == got.phase_changes[0]["at"]


def test_the_model_comes_from_the_group_profile(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    # the example instance profile sets model.default (instances/example/profiles/main/config.yaml)
    assert progress.group_progress(group).bot["model"] == "example-model"
    (group.profile_dir / "config.yaml").write_text("other: 1\n", encoding="utf-8")
    assert progress.group_progress(group).bot["model"] is None


def test_operator_intents_never_count_as_room_data(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="x", kind="choice_list",
                                         audience="operator", payload={"terms": [{"term": "secret"}]}))
    assert progress.group_progress(group).terms == []


def test_logs_are_newest_first_and_capped(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    for _ in range(15):
        group.runtime.advance("questions", "test")
        group.runtime.advance("terms", "test")
    changes = progress.group_progress(group).phase_changes
    assert len(changes) == progress.LOG_LIMIT
    assert changes[0]["at"] >= changes[-1]["at"]
