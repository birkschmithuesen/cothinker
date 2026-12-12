# CoThinker — tests for shared/speaking_quota.py (issue #380, block 5)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_speaking_quota.py

The issue's acceptance: with a 60 s test budget, the 80 % event fires once
and recording is refused at 100 %."""
from __future__ import annotations

import json

from shared.speaking_quota import SpeakingQuota, budget_from_hours, seconds_of_pcm


def quota(tmp_path, budget=60.0, warns=None, exhausted=None):
    return SpeakingQuota(tmp_path / "quota.json", budget,
                         on_warn=lambda used, b: (warns if warns is not None else []).append(used),
                         on_exhausted=lambda used, b: (exhausted if exhausted is not None else []).append(used))


def test_pcm_bytes_convert_to_seconds():
    assert seconds_of_pcm(32000) == 1.0


def test_hours_convert_to_a_budget_in_seconds():
    assert budget_from_hours(20) == 72000.0


def test_the_warning_fires_at_eighty_percent(tmp_path):
    warns = []
    q = quota(tmp_path, warns=warns)
    for _ in range(47):
        q.add(1.0)
    assert warns == []
    q.add(1.0)
    assert warns == [48.0]


def test_the_warning_fires_only_once(tmp_path):
    warns = []
    q = quota(tmp_path, warns=warns)
    for _ in range(59):
        q.add(1.0)
    assert len(warns) == 1


def test_recording_is_allowed_below_the_budget(tmp_path):
    q = quota(tmp_path)
    q.add(59.0)
    assert q.may_start() is True


def test_recording_is_refused_at_the_budget(tmp_path):
    q = quota(tmp_path)
    q.add(60.0)
    assert q.may_start() is False


def test_the_state_names_the_threshold_reached(tmp_path):
    q = quota(tmp_path)
    states = [q.state()]
    q.add(48.0)
    states.append(q.state())
    q.add(12.0)
    states.append(q.state())
    assert states == ["open", "warned", "paused"]


def test_exhaustion_is_reported_once(tmp_path):
    exhausted = []
    q = quota(tmp_path, exhausted=exhausted)
    q.add(60.0)
    q.add(5.0)
    assert exhausted == [60.0]


def test_the_counter_survives_a_restart(tmp_path):
    quota(tmp_path).add(30.0)
    assert quota(tmp_path).used_s == 30.0


def test_the_warning_is_not_repeated_after_a_restart(tmp_path):
    warns = []
    quota(tmp_path).add(50.0)
    quota(tmp_path, warns=warns).add(1.0)
    assert warns == []


def test_the_counter_file_holds_no_audio_only_numbers(tmp_path):
    quota(tmp_path).add(3.0)
    data = json.loads((tmp_path / "quota.json").read_text())
    assert data == {"version": 1, "used_s": 3.0, "warned": False, "exhausted": False}


def test_a_garbage_counter_file_does_not_crash_and_counts_as_used_up(tmp_path):
    (tmp_path / "quota.json").write_text("{not json", encoding="utf-8")
    q = quota(tmp_path)
    assert q.may_start() is False


def test_an_empty_counter_file_does_not_crash_and_counts_as_used_up(tmp_path):
    (tmp_path / "quota.json").write_text("", encoding="utf-8")
    q = quota(tmp_path)
    assert q.may_start() is False


def test_a_corrupt_counter_file_falls_back_to_the_last_good_value(tmp_path):
    q = quota(tmp_path)
    q.add(10.0)
    q.add(5.0)
    (tmp_path / "quota.json").write_text('{"used_s": 1', encoding="utf-8")   # truncated
    again = quota(tmp_path)
    assert again.used_s == 10.0 and again.may_start() is True


def test_a_corrupt_counter_file_never_overwrites_the_last_good_backup(tmp_path):
    q = quota(tmp_path)
    q.add(10.0)
    q.add(5.0)                      # quota.json holds 15, the .bak holds 10
    good = json.loads((tmp_path / "quota.json.bak").read_text(encoding="utf-8"))
    (tmp_path / "quota.json").write_text('{"used_s": 1', encoding="utf-8")   # truncated
    q.add(1.0)                      # the writer sees a corrupt file and must not copy it
    backup = json.loads((tmp_path / "quota.json.bak").read_text(encoding="utf-8"))
    assert backup == good and backup["used_s"] == 10.0
