# CoThinker — InScribe production surface: the example data of the design gate
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The fixture writes payloads literally (surfaces may not import blocks);
these tests pin them to what the blocks' own view functions return.

python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.choice_list.views import build_view
from plugins.piece_model.views import piece_summary
from surfaces.inscribe_production import fixture, progress

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]


def _ids(group):
    return {i.id for i in group.runtime.intents.current()}


def test_fixture_has_two_groups_with_different_content():
    data = fixture.load()
    assert set(data) == {"group-a", "group-b"}
    assert data["group-a"]["terms"] != data["group-b"]["terms"]
    assert data["group-a"]["questions"] != data["group-b"]["questions"]


def test_questions_payload_is_the_choice_list_view():
    qs = fixture.load()["group-a"]["questions"]
    payload = fixture.questions_payload(qs)
    items = {row["id"]: {"text": row["text"], "state": row["state"]}
             for row in payload["groups"][0]["rows"]}
    data = {"title": payload["title"], "groups": [{"heading": "", "items": list(items)}],
            "items": items, "allow_edit": payload["allow_edit"], "done_label": payload["done_label"]}
    assert payload == build_view("questions", data)


def test_piece_payload_is_the_piece_summary_view():
    piece = fixture.load()["group-a"]["piece"]
    store_shape = {"rev": 1, "title": piece["title"], "frame": dict(piece["frame"]),
                   "cast": [dict(c) for c in piece["cast"]],
                   "scenes": [{"order": s["order"], "phase": s["phase"], "title": s["title"]}
                              for s in piece["scenes"]]}
    assert fixture.piece_payload(piece) == piece_summary(store_shape)


def test_interviews_payload_has_the_condense_keys():
    payload = fixture.interviews_payload(fixture.load()["group-a"]["interviews"])
    assert set(payload) == {"mode", "summary", "findings", "interview", "interviews"}
    assert payload["interview"]["id"] == payload["interviews"][-1]["id"]


def test_seed_puts_sections_up_to_the_phase_and_is_idempotent(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "interviews", data)
    fixture.seed(group, "interviews", data)
    intents = group.runtime.intents.current()
    assert progress.terms_of(intents) == data["terms"]
    assert progress.questions_of(intents) == data["questions"]
    assert len(progress.interviews_of(intents)) == len(data["interviews"])
    assert progress.piece_of(intents) is None
    assert not any(i.id.startswith("export:script:") for i in intents)


def test_seed_removes_later_phases(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "script", data)
    artefact = Path(group.runtime.cfg.session_dir) / "artefacts" / "script-en.md"
    assert artefact.is_file() and "export:script:en:md" in _ids(group)
    fixture.seed(group, "terms", data)
    assert _ids(group) & {"choices:questions", "condense:interview", "piece:summary",
                          "export:script:en:md"} == set()
    assert not artefact.exists()


def test_fixture_llm_quotes_the_first_segment():
    reply = json.loads(fixture.FixtureLlm().complete(
        "system", json.dumps({"segments": [{"id": 1, "text": "We open the harbour gate at five every morning"}]})))
    assert reply["findings"][0]["quote"] == "We open the harbour gate at"
    assert reply["summary"]


import tomllib  # noqa: E402

from plugins.interview_questions.long import build_guide  # noqa: E402
from plugins.interview_questions.selection import build_choice_groups  # noqa: E402

REPO = Path(__file__).resolve().parents[3]


def _block_view(questions):
    groups = build_choice_groups(questions)
    items = {q["id"]: {"text": q["text"], "state": "accepted"} for q in questions}
    return build_view("questions", {
        "title": "Questions",
        "groups": [{"heading": g["heading"], "items": [i["id"] for i in g["items"]]} for g in groups],
        "items": items, "allow_edit": True, "done_label": "Done"})


def test_questions_payload_by_term_is_the_block_grouping():
    data = fixture.load()["group-a"]
    qs, terms = data["questions"], data["question_terms"]
    questions = [{"id": f"q{n}", "term": t, "text": q} for n, (q, t) in enumerate(zip(qs, terms), 1)]
    assert fixture.questions_payload(qs, terms) == _block_view(questions)


def test_a_question_without_a_term_goes_under_the_block_heading():
    questions = [{"id": "q1", "term": "harbour", "text": "x?"}, {"id": "q2", "term": None, "text": "y?"}]
    assert fixture.questions_payload(["x?", "y?"], ["harbour", ""]) == _block_view(questions)


def test_guide_markdown_is_the_block_guide():
    data = fixture.load()["group-a"]
    qs, opening, closing = data["questions"], data["guide_opening"], data["guide_closing"]
    for o, c in ((opening, closing), ("", closing), (opening, "")):
        assert fixture.guide_markdown(qs, o, c) == build_guide([{"text": q} for q in qs], o, c)


def test_the_questions_block_is_the_template_block_of_the_questions_phase():
    template = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
    production = [b["id"] for b in template["plugins"] if b.get("format") == "production"]
    questions = next(p for p in template["phases"] if p["format"] == "production" and p["id"] == "questions")
    assert progress.QUESTIONS_BLOCK in production
    assert progress.QUESTIONS_BLOCK in questions["blocks"]


def test_seed_writes_the_guide_from_the_questions_phase_on(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    session = group.runtime.cfg.session_dir
    fixture.seed(group, "terms", data)
    assert not progress.guide_path(session, "en").exists()
    fixture.seed(group, "questions", data)
    assert progress.guide_of(session, "en") == progress.Guide(
        data["guide_opening"], tuple(data["questions"]), data["guide_closing"])
    fixture.seed(group, "terms", data)
    assert not progress.guide_path(session, "en").exists()


def test_seed_puts_the_term_details_on_the_board(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "terms", data)
    expected = [{"term": d["term"], "reason": d["reason"], "double_meaning": d["double_meaning"]}
                for d in data["term_details"] if d["reason"] or d["double_meaning"]]
    assert expected and progress.term_details_of(group.runtime.intents.current()) == expected


def test_fixture_marks_group_b_recording_from_the_interviews_phase(make_host):
    host = make_host()
    group = host.start_group("group-b", "tok-b", language="en")
    data = fixture.load()["group-b"]
    fixture.seed(group, "questions", data)
    assert not progress.is_recording(progress.room_intents(group))
    fixture.seed(group, "interviews", data)
    assert progress.is_recording(progress.room_intents(group))


def test_seed_notes_writes_the_tech_text_of_a_non_empty_entry(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    fixture.seed_notes(group, ["one", "two"], tech=["", "⚠ mic 2 silent"])
    by_id = {i.id: i.payload for i in group.runtime.intents.current()}
    assert "tech" not in by_id["note:1"]
    assert by_id["note:2"]["tech"] == "⚠ mic 2 silent"
