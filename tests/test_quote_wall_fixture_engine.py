# CoThinker — tests for gateway/quote_wall_fixture_engine.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_fixture_engine.py"""
from __future__ import annotations

import asyncio

import pytest

from gateway.quote_wall_fixture_engine import FixtureEngine, fixture_engine_for, load_sentences
from shared.stt import SttConfig, open_stt
from surfaces.quote_wall.late import transcribe_late

FIVE = "One two three four five."
SECOND = "Six seven eight nine ten."
ONE_S = bytes(32000)


def finals_after(seconds, sentences=(FIVE, SECOND)):
    async def run():
        engine = FixtureEngine(list(sentences), words_per_s=2.5)
        await engine.start()
        for _ in range(seconds):
            await engine.send_pcm(ONE_S)
        await engine.close()
        return [ev.text async for ev in engine.events() if ev.kind == "final"]
    return asyncio.run(run())


def test_no_sentence_before_its_words_were_spoken():
    assert finals_after(1) == []


def test_a_sentence_arrives_once_its_audio_is_in():
    assert finals_after(2) == [FIVE]


def test_sentences_come_in_order():
    assert finals_after(4) == [FIVE, SECOND]


def test_reference_lines_become_sentences(tmp_path):
    (tmp_path / "a.ref.txt").write_text(f"{FIVE}\n\n{SECOND}\n", encoding="utf-8")
    assert load_sentences([tmp_path / "a.ref.txt"]) == [FIVE, SECOND]


def test_an_empty_reference_is_an_error(tmp_path):
    (tmp_path / "a.ref.txt").write_text("\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_sentences([tmp_path / "a.ref.txt"])


def test_the_engine_works_through_the_real_seam():
    session = lambda: open_stt(SttConfig(transport="inprocess", url="", language="en"),  # noqa: E731
                               engine_factory=fixture_engine_for([FIVE, SECOND]))
    assert transcribe_late([ONE_S] * 4, session, pace=0) == [FIVE, SECOND]
