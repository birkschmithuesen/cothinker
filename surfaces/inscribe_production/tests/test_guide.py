# surfaces/inscribe_production/tests/test_guide.py
# CoThinker — InScribe production surface: the interview guide (page and chat bubble)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py"""
from __future__ import annotations

import html
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, page

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]
TOKEN = "tok-a"
e = html.escape


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _phase(client, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200


def _goto(client, group, data, phase):
    _phase(client, phase)
    fixture.seed(group, phase, data)


def test_guide_page_shows_opening_questions_closing_and_back_link(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")
    r = client.get(f"/g/{TOKEN}/guide")
    assert r.status_code == 200
    text = page.page_text("en")["guide"]
    body = r.text
    assert f"<title>{e(text['title'].format(title='group-a'))}</title>" in body
    assert "<h1>group-a</h1>" in body
    assert (f'<div class="block"><h2>{e(text["opening"])}</h2>'
            f'<p class="sagen">{e(data["guide_opening"])}</p></div>') in body
    assert f'<h2>{e(text["questions"])}</h2>' in body
    for n, q in enumerate(data["questions"], 1):
        assert f'<div class="frage"><span class="nummer">{n}</span><p>{e(q)}</p></div>' in body
    assert (f'<div class="block"><h2>{e(text["closing"])}</h2>'
            f'<p class="sagen">{e(data["guide_closing"])}</p></div>') in body
    assert f'<a class="zurueck" href="./">{e(text["back"])}</a>' in body
    assert "<main" not in body and '<p><a class="zurueck"' not in body
    assert e(text["empty"]) not in body


def test_guide_page_before_the_guide_says_so(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    r = client.get(f"/g/{TOKEN}/guide")
    assert r.status_code == 200
    text = page.page_text("en")["guide"]
    assert f'<p class="leer">{e(text["empty"])}</p>' in r.text
    assert 'class="frage"' not in r.text
    assert f'<a class="zurueck" href="./">{e(text["back"])}</a>' in r.text


def test_guide_page_of_an_unknown_token_is_404(setup):
    client, _group, _data = setup
    assert client.get("/g/no-such-token/guide").status_code == 404


def test_guide_page_takes_its_look_from_the_page_tokens(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/guide").text
    assert page.look_dark_css() in body
    assert "<main" not in body


def test_guide_page_prints_without_the_back_link_and_keeps_blocks_together(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/guide").text
    assert "@media print" in body
    printed = body.split("@media print", 1)[1]
    assert ".zurueck" in printed and "display: none" in printed
    assert "page-break-inside: avoid" in printed


def _bot_texts(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    return [m["text"] for m in state["nachrichten"] if m["von"] == "bot"]


def _recording_phase():
    return next(p for p in PHASES if "interview-round" in p["blocks"])


def test_entering_the_interview_phase_posts_the_guide_once(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")             # the guide file exists from here on
    head = page.page_text("en")["guide"]["chat_head"]
    assert not any(t.startswith(head) for t in _bot_texts(client))
    recording = _recording_phase()
    _phase(client, recording["id"])
    texts = _bot_texts(client)
    assert recording["goal"]["en"] in texts[-2]          # the intro, then the guide
    assert texts[-1].startswith(head)
    for part in (data["guide_opening"], *data["questions"], data["guide_closing"]):
        assert part in texts[-1]
    _phase(client, "frame")
    _phase(client, recording["id"])
    assert sum(t.startswith(head) for t in _bot_texts(client)) == 1


def test_the_guide_bubble_is_plain_text_like_the_original(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")
    _phase(client, _recording_phase()["id"])
    text = page.page_text("en")["guide"]
    expected = (f"{text['chat_head']}\n\n{text['opening']}\n{data['guide_opening']}\n\n"
                f"{text['questions']}\n"
                + "\n".join(f"{n}. {q}" for n, q in enumerate(data["questions"], 1))
                + f"\n\n{text['closing']}\n{data['guide_closing']}")
    assert _bot_texts(client)[-1] == expected
    assert "**" not in expected


def test_without_a_guide_the_interview_phase_posts_none(setup):
    client, _group, _data = setup
    _phase(client, _recording_phase()["id"])
    head = page.page_text("en")["guide"]["chat_head"]
    assert not any(t.startswith(head) for t in _bot_texts(client))


def test_a_guide_written_just_after_the_phase_move_still_follows_the_intro(setup):
    client, group, data = setup
    recording = _recording_phase()
    _phase(client, recording["id"])
    fixture.seed(group, recording["id"], data)           # as the design gate does
    texts = _bot_texts(client)
    at = next(i for i, t in enumerate(texts) if t.startswith(page.page_text("en")["guide"]["chat_head"]))
    assert recording["goal"]["en"] in texts[at - 1]      # right after the intro; seeded board bubbles follow
