# CoThinker — InScribe production surface: the tabs and the Workbench
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py"""
from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
TOKEN = "tok-a"


class _Tabs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs, self._in = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "button" and a.get("role") == "tab":
            self._in = a["data-tab"]

    def handle_data(self, data):
        if self._in:
            self.tabs.append((self._in, data.strip()))
            self._in = None


class _Phases(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks, self._summary = [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "details" and a.get("class") == "wb-phase":
            self.blocks.append({"n": int(a["data-phase"]), "open": "open" in a, "done": False})
        if tag == "span" and a.get("class") == "wb-done":
            self.blocks[-1]["done"] = True


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _goto(client, group, data, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200
    fixture.seed(group, phase, data)


def test_page_has_four_tabs_in_order_with_english_labels(setup):
    client, _group, _data = setup
    parser = _Tabs()
    parser.feed(client.get(f"/g/{TOKEN}/").text)
    assert parser.tabs == [("chat", "Chat"), ("stand", "Workbench"), ("textbuch", "Script"),
                           ("buehne", "CoThinker")]


def test_page_carries_the_two_new_panels_hidden(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/").text
    assert re.search(r'<section class="panel panel-stand" id="tab-stand" role="tabpanel" hidden>', body)
    assert re.search(r'<section class="panel panel-textbuch" id="tab-textbuch" role="tabpanel" hidden>', body)


@pytest.mark.parametrize("phase", PHASES)
def test_workbench_opens_the_current_phase_and_ticks_earlier_ones(setup, phase):
    client, group, data = setup
    _goto(client, group, data, phase)
    r = client.get(f"/g/{TOKEN}/parts/stand")
    assert r.status_code == 200
    parser = _Phases()
    parser.feed(r.text)
    now = PHASES.index(phase) + 1
    assert [b["n"] for b in parser.blocks] == list(range(1, 8))
    assert [b["n"] for b in parser.blocks if b["open"]] == [now]
    assert [b["n"] for b in parser.blocks if b["done"]] == list(range(1, now))
    assert "To change something, just tell the bot in the chat." in r.text


def test_workbench_shows_terms_questions_interviews_piece_and_cards(setup):
    client, group, data = setup
    _goto(client, group, data, "cards")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert ", ".join(data["terms"]) in body
    for q in data["questions"]:
        assert f"<li>{q}</li>" in body
    assert "Interview 1 · night routine · waiting" in body
    assert data["interviews"][0]["summary"] in body
    assert "Night harbour" in body and "Card 2 · The late boat" in body


def test_workbench_empty_blocks_say_so(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert body.count("Nothing here yet.") == 6      # every block but terms


def test_unknown_part_is_still_404(setup):
    client, _group, _data = setup
    assert client.get(f"/g/{TOKEN}/parts/nothing").status_code == 404


def test_workbench_tab_opens_in_chromium(chromium, group_server):
    fixture.seed(group_server.group, "terms", fixture.load()["group-a"])
    page = chromium.new_page()
    try:
        page.goto(group_server.group_url)
        page.click('.tabs button[data-tab="stand"]')
        page.wait_for_selector('#tab-stand details.wb-phase[open][data-phase="1"]', timeout=10000)
    finally:
        page.close()


def test_a_phase_id_outside_the_sections_shows_the_empty_text():
    from shared.phases import PhaseSpec
    from surfaces.inscribe_production import page, workbench
    phase = PhaseSpec(id="unknown-phase", titles={"en": "Unknown"}, blocks=(), surfaces=())
    html = workbench.workbench_html("group-a", [phase], "unknown-phase", "en", [], lambda _id: False)
    assert page.page_text("en")["workbench"]["empty"] in html


# surfaces/inscribe_production/tests/test_tabs_workbench.py (appended)
import html  # noqa: E402
from pathlib import Path  # noqa: E402

from surfaces.inscribe_production import guide as guide_views  # noqa: E402
from surfaces.inscribe_production import page, progress  # noqa: E402


def test_workbench_phase_one_shows_term_details(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert '<dl class="wb-begriffe">' in body
    for d in data["term_details"]:
        assert f"<dt>{html.escape(d['term'])}</dt>" in body
        if d["reason"]:
            assert f"<dd>{html.escape(d['reason'])}</dd>" in body
        if d["double_meaning"]:
            assert f'<dd class="zeit">{html.escape(d["double_meaning"])}</dd>' in body


def test_workbench_phase_two_links_the_guide(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    text = page.page_text("en")["workbench"]
    guide = progress.guide_of(Path(group.runtime.cfg.session_dir), "en")
    assert guide is not None
    assert (f'<dl><dt>{html.escape(text["guide_label"])}</dt>'
            f'<dd><pre class="leitfaden">{html.escape(guide_views.plain_text(guide, "en"))}</pre>'
            f'<div class="zeit"><a href="guide">{html.escape(text["guide_link"])}</a></div></dd></dl>') in body
    phase_two = body.split('data-phase="2"', 1)[1].split('data-phase="3"', 1)[0]
    assert '<pre class="leitfaden">' in phase_two


def test_workbench_before_the_guide_has_no_guide_block(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    assert 'class="leitfaden"' not in client.get(f"/g/{TOKEN}/parts/stand").text
