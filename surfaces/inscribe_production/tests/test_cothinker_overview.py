# surfaces/inscribe_production/tests/test_cothinker_overview.py
# CoThinker — InScribe production surface: the CoThinker questions overview
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview.py"""
from __future__ import annotations

import html

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, page

TOKEN = "tok-a"
e = html.escape
OVERVIEW = '<div id="buehne-panel" data-ansicht="fragen">'


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _phase(client, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200


def _cothinker(client):
    r = client.get(f"/g/{TOKEN}/parts/buehne")
    assert r.status_code == 200
    return r.text


def test_questions_phase_shows_questions_per_term(setup):
    client, group, data = setup
    _phase(client, "questions")
    fixture.seed(group, "questions", data)
    body = _cothinker(client)
    text = page.page_text("en")["cothinker"]
    assert OVERVIEW in body
    assert f'<h2 class="fragen-kopf">{e(text["questions_heading"])}</h2>' in body
    for term in data["terms"]:
        asked = [q for q, t in zip(data["questions"], data["question_terms"]) if t == term]
        if asked:
            assert (f'<li data-begriff="{e(term)}"><span class="begriff">{e(term)}</span>'
                    '<ul class="fragen">' + "".join(f"<li>{e(q)}</li>" for q in asked)
                    + "</ul></li>") in body
        else:
            assert (f'<li data-begriff="{e(term)}" data-offen="1"><span class="begriff">{e(term)}</span>'
                    f'<p class="fragen-offen">{e(text["questions_open"])}</p></li>') in body
    positions = [body.index(f'data-begriff="{e(t)}"') for t in data["terms"]]
    assert positions == sorted(positions)


def test_questions_without_a_term_have_no_head_but_keep_the_attribute():
    text = page.page_text("en")["cothinker"]
    out = page.questions_overview_html([("harbour", ["Q1?"]), ("", ["Anything else?"])], text)
    assert ('<li data-begriff=""><ul class="fragen"><li>Anything else?</li></ul></li>') in out
    assert out.count('class="begriff"') == 1


def test_questions_phase_without_terms_or_questions_says_so(setup):
    client, _group, _data = setup
    _phase(client, "questions")
    text = page.page_text("en")["cothinker"]
    assert (f'{OVERVIEW}<p class="buehne-leer">{e(text["questions_empty"])}</p></div>'
            in _cothinker(client))


@pytest.mark.parametrize("phase", ["terms", "frame"])
def test_other_phases_show_no_overview(setup, phase):
    client, group, data = setup
    _phase(client, phase)
    fixture.seed(group, phase, data)
    assert 'data-ansicht="fragen"' not in _cothinker(client)
