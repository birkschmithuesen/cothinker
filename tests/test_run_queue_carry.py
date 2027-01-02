# CoThinker — tests: a failed agent run's text survives failures and restarts
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_run_queue_carry.py"""
from __future__ import annotations

from gateway import consumer as k


def _block(text: str):
    return k.Segment(sentences=[text], start=0.0, end=1.0, reason="pause", wake_word=False)


def test_block_failing_twice_shows_up_after_next_success(tmp_path):
    seen: list[str] = []
    outcomes = iter([False, False, True])

    def run(b):
        seen.append(b.text)
        return next(outcomes)

    q = k.RunQueue(run=run, carry_path=tmp_path / "carry.json")
    q.process(_block("Der Beschluss lautet zwoelftausend Euro."))
    q.process(_block("Zweiter Abschnitt."))
    assert q.process(_block("Dritter Abschnitt.")) is True
    assert "zwoelftausend" in seen[-1] and "Zweiter" in seen[-1]
    assert q.carry_text() == ""
    assert not (tmp_path / "carry.json").exists()


def test_restart_between_failures_keeps_the_carry(tmp_path):
    path = tmp_path / "carry.json"
    q1 = k.RunQueue(run=lambda b: False, carry_path=path)
    q1.process(k.Segment(sentences=["Robo, Beschluss zwoelftausend."], start=0.0, end=1.0,
                       reason="wake", wake_word=True))
    assert path.exists()

    seen = []
    q2 = k.RunQueue(run=lambda b: (seen.append(b), True)[1], carry_path=path)
    assert "zwoelftausend" in q2.carry_text()
    q2.process(_block("Es geht weiter."))
    assert "zwoelftausend" in seen[0].text
    assert seen[0].wake_word is True
    assert not path.exists()


def test_unreadable_carry_file_is_ignored(tmp_path):
    path = tmp_path / "carry.json"
    path.write_text("{not json", encoding="utf-8")
    q = k.RunQueue(run=lambda b: True, carry_path=path)
    assert q.carry_text() == ""


def test_carry_file_is_per_day_in_flat_layout(tmp_path):
    """Flat, the project folder outlives the day: yesterday's carry is not today's."""
    (tmp_path / "protokoll-2026-05-01.md").write_text("x", encoding="utf-8")
    old = k.session_paths(tmp_path, "2026-05-01", None)
    assert old["flat"] and old["carry"] == tmp_path / "agent_carry-2026-05-01.json"
    (tmp_path / "protokoll-2026-05-02.md").write_text("x", encoding="utf-8")
    new = k.session_paths(tmp_path, "2026-05-02", None)
    assert new["carry"] == tmp_path / "agent_carry-2026-05-02.json"
    q1 = k.RunQueue(run=lambda b: False, carry_path=old["carry"])
    q1.process(_block("Beschluss zwoelftausend."))
    assert old["carry"].exists()
    q2 = k.RunQueue(run=lambda b: True, carry_path=new["carry"])
    assert q2.carry_text() == ""


def test_carry_file_in_session_folder_keeps_its_plain_name(tmp_path):
    paths = k.session_paths(tmp_path, "2026-05-02", "Round")
    assert not paths["flat"]
    assert paths["carry"] == paths["folder"] / "agent_carry.json"
