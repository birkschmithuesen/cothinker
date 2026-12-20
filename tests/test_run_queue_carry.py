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
    return k.Block(sentences=[text], start=0.0, end=1.0, reason="pause", wake_word=False)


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
    q1.process(k.Block(sentences=["Robo, Beschluss zwoelftausend."], start=0.0, end=1.0,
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
