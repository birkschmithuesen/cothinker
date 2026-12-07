# CoThinker — InScribe production surface: readers over a group's intents
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Payloads are built by the blocks' own view functions where one exists
(allowed here: tests are outside the import boundary).

python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py
"""
from __future__ import annotations

from blocks.choice_list.views import build_view
from blocks.piece_model.views import piece_summary
from shared.surface import ViewIntent
from surfaces.inscribe_production import progress


def _intent(intent_id, payload, kind="artefact", block="b"):
    return ViewIntent(id=intent_id, block=block, kind=kind, audience="room", payload=payload)


def _questions(rows):
    items = {f"q{n}": {"text": text, "state": state} for n, (text, state) in enumerate(rows, 1)}
    data = {"title": "Questions", "groups": [{"heading": "", "items": list(items)}],
            "items": items, "allow_edit": True, "done_label": "Done"}
    return _intent("choices:questions", build_view("questions", data), kind="choice_list")


def test_terms_come_from_the_board_first():
    board = _intent("terms:board", {"terms": [{"term": "harbour"}, {"term": "night shift"}],
                                    "selectable": False}, kind="choice_list")
    confirmed = _intent("words-confirmed", {"confirmed": ["other"]})
    assert progress.terms_of([confirmed, board]) == ["harbour", "night shift"]


def test_terms_fall_back_to_the_confirmed_words_then_to_nothing():
    assert progress.terms_of([_intent("words-confirmed", {"confirmed": ["a", "b"]})]) == ["a", "b"]
    assert progress.terms_of([]) == []


def test_questions_keep_order_and_drop_rejected_rows():
    intent = _questions([("Who opens?", "accepted"), ("Why?", "rejected"), ("When?", "open")])
    assert progress.questions_of([intent]) == ["Who opens?", "When?"]


def test_interviews_read_the_list_and_the_older_single_shape():
    listed = _intent("condense:interview", {
        "mode": "interview", "summary": "S2", "findings": [],
        "interview": {"id": "iv-2", "name": "Interview 2"},
        "interviews": [
            {"id": "iv-1", "name": "Interview 1", "summary": "S1",
             "findings": [{"topic": "t", "short": "work", "quote": "q"}]},
            {"id": "iv-2", "name": "Interview 2", "summary": "S2", "findings": []}]})
    got = progress.interviews_of([listed])
    assert [i["id"] for i in got] == ["iv-1", "iv-2"]
    assert got[0]["findings"] == [{"topic": "t", "short": "work", "quote": "q"}]
    single = _intent("condense:interview", {"mode": "interview", "summary": "S", "findings": []})
    assert progress.interviews_of([single]) == [
        {"id": None, "name": None, "summary": "S", "findings": []}]
    assert progress.interviews_of([]) == []


def test_interview_label_and_short_forms():
    text = {"interview_fallback": "Interview {n}"}
    entry = {"name": None, "findings": [{"short": s} for s in ("a", "", "b", "c", "d")]}
    assert progress.interview_label(entry, 2, text) == "Interview 2"
    assert progress.interview_label({"name": "Baker"}, 2, text) == "Baker"
    assert progress.short_forms(entry) == ["a", "b", "c"]


def test_piece_is_any_piece_artefact():
    piece = {"rev": 1, "title": "Night harbour", "frame": {"place": "a quay", "time": "dawn"},
             "cast": [{"id": "c1", "name": "Ada"}],
             "scenes": [{"order": 1, "phase": "opening", "title": "Arrival"}]}
    intent = _intent("piece:summary", piece_summary(piece))
    assert progress.piece_of([intent])["title"] == "Night harbour"
    assert progress.piece_of([_intent("piece:summary", "not a mapping")]) is None


def test_script_lists_only_existing_files():
    a = _intent("export:script:en:md", {"name": "script-en.md", "artefact": "script-en.md",
                                        "kind": "script", "language": "en", "format": "md"})
    b = _intent("export:script:de:md", {"name": "script-de.md", "artefact": "script-de.md",
                                        "kind": "script", "language": "de", "format": "md"})
    got = progress.script_of([a, b], lambda name: name == "script-en.md")
    assert got == [progress.ScriptFile("en", "md", "script-en.md")]


def test_recording_needs_the_interview_round_block():
    on = ViewIntent(id="status", block="interview-round", kind="status", audience="room",
                    payload={"interview:recording": True})
    other = ViewIntent(id="status", block="status-line", kind="status", audience="room",
                       payload={"interview:recording": True})
    off = ViewIntent(id="status", block="interview-round", kind="status", audience="room",
                     payload={"interview:recording": False})
    assert progress.is_recording([on]) is True
    assert progress.is_recording([other]) is False
    assert progress.is_recording([off]) is False
