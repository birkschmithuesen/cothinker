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

from blocks.choice_list.views import build_view
from blocks.piece_model.views import piece_summary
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
