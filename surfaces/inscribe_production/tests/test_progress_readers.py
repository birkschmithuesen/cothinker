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

from plugins.choice_list.views import build_view
from plugins.piece_model.views import piece_summary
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
    intent = _questions([("Who opens?", "accepted"), ("Why?", "rejected"), ("When?", "accepted")])
    assert progress.questions_of([intent]) == ["Who opens?", "When?"]


def test_questions_while_sorting_the_workbench_still_lists_open_rows():
    intent = _questions([("Who opens?", "accepted"), ("Why?", "rejected"), ("When?", "open")])
    assert progress.questions_of([intent]) == ["Who opens?", "When?"]


def test_the_monitor_question_list_hides_open_rows_while_sorting():
    intent = _questions([("Who opens?", "accepted"), ("Why?", "rejected"), ("When?", "open")])
    listing = progress.question_list([intent])
    assert listing["sorting"] is True
    assert [r["text"] for g in listing["groups"] for r in g["rows"]] == ["Who opens?"]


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


def test_the_setting_line_skips_empty_and_non_text_frame_values():
    frame = {"place": "a quay", "time": None, "mood": "  ", "n": 3, "extra": ["x"], "light": "dawn"}
    intent = _intent("piece:summary", {"title": "T", "frame": frame})
    assert progress.piece_fields([intent])["setting"] == ""
    frame["setting"] = " a quay at dawn "
    assert progress.piece_fields([intent])["setting"] == "a quay at dawn"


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


# --- interview guide, term details, questions by term ---
from plugins.interview_questions.long import TEXT_NO_GUIDE_YET, build_guide  # noqa: E402
from plugins.interview_questions.selection import build_choice_groups  # noqa: E402

OPENING = "We say who we are."
CLOSING = "We say thank you."
QS = ["What does a normal night look like?", "Who do you hand over to?"]


def _by_term(questions, rejected=()):
    """`choices:questions` as the interview-questions and choice-list blocks build it."""
    groups = build_choice_groups(questions)
    items = {q["id"]: {"text": q["text"], "state": "rejected" if q["id"] in rejected else "accepted"}
             for q in questions}
    data = {"title": "Questions",
            "groups": [{"heading": g["heading"], "items": [i["id"] for i in g["items"]]} for g in groups],
            "items": items, "allow_edit": True, "done_label": "Done"}
    return _intent("choices:questions", build_view("questions", data), kind="choice_list")


def _board(entries):
    return _intent("terms:board", {"terms": entries, "selectable": False}, kind="choice_list")


def test_parse_guide_reads_opening_questions_and_closing():
    text = build_guide([{"text": q} for q in QS], OPENING, CLOSING)
    assert progress.parse_guide(text) == progress.Guide(OPENING, tuple(QS), CLOSING)


def test_parse_guide_without_opening_or_closing():
    assert progress.parse_guide(build_guide([{"text": q} for q in QS], "", CLOSING)) == \
        progress.Guide("", tuple(QS), CLOSING)
    assert progress.parse_guide(build_guide([{"text": q} for q in QS], OPENING, "")) == \
        progress.Guide(OPENING, tuple(QS), "")


def test_parse_guide_without_questions_is_none():
    assert progress.parse_guide(TEXT_NO_GUIDE_YET) is None
    assert progress.parse_guide(build_guide([], OPENING, CLOSING)) is None
    assert progress.parse_guide("") is None


def test_guide_of_reads_the_interview_questions_artefact(tmp_path):
    path = tmp_path / "artefacts" / progress.QUESTIONS_BLOCK / "guide.en.md"
    path.parent.mkdir(parents=True)
    path.write_text(build_guide([{"text": q} for q in QS], OPENING, CLOSING), encoding="utf-8")
    assert progress.guide_path(tmp_path, "en") == path
    assert progress.guide_of(tmp_path, "en") == progress.Guide(OPENING, tuple(QS), CLOSING)
    assert progress.guide_of(tmp_path, "de") is None


def test_term_details_keep_only_terms_with_a_reason_or_a_double_meaning():
    board = _board([{"term": "harbour", "reason": "on every wall", "double_meaning": ""},
                    {"term": "waiting", "reason": "", "double_meaning": ""},
                    {"term": "night shift", "reason": "", "double_meaning": "a change of view"}])
    assert progress.term_details_of([board]) == [
        {"term": "harbour", "reason": "on every wall", "double_meaning": ""},
        {"term": "night shift", "reason": "", "double_meaning": "a change of view"}]
    assert progress.term_details_of([_intent("words-confirmed", {"confirmed": ["a"]})]) == []


def test_questions_by_term_follows_the_term_order_and_keeps_open_terms():
    board = _board([{"term": "harbour"}, {"term": "night shift"}, {"term": "waiting"}])
    listing = _by_term([{"id": "q1", "term": "waiting", "text": "What do you wait for?"},
                        {"id": "q2", "term": "night shift", "text": "What is a normal night?"},
                        {"id": "q3", "term": "night shift", "text": "Who comes at night?"},
                        {"id": "q4", "term": None, "text": "Anything else?"}],
                       rejected={"q3"})
    assert progress.questions_by_term([board, listing]) == [
        ("harbour", []),
        ("night shift", ["What is a normal night?"]),
        ("waiting", ["What do you wait for?"]),
        ("", ["Anything else?"])]


def test_questions_by_term_without_anything_is_empty():
    assert progress.questions_by_term([]) == []
