# CoThinker — InScribe production surface: the Script tab
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, workbench

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
TOKEN = "tok-a"
EMPTY = "No scene yet — the play will be here as soon as there is one."


@pytest.fixture
def setup(make_host):
    host = make_host(load=fixture.fixture_loader())     # the real piece-model, as in a session
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _at(client, group, data, phase):
    client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase})
    fixture.seed(group, phase, data)
    r = client.get(f"/g/{TOKEN}/parts/textbuch")
    assert r.status_code == 200
    return r.text


def _stamp(body):
    return re.search(r'data-stempel="([0-9a-f]{16})"', body).group(1)


@pytest.mark.parametrize("phase", PHASES[:-1])
def test_script_tab_is_empty_before_the_script_phase(setup, phase):
    client, group, data = setup
    body = _at(client, group, data, phase)
    assert "group-a — rehearsal view" in body and EMPTY in body


def test_script_tab_shows_the_text_and_the_download(setup):
    client, group, data = setup
    body = _at(client, group, data, "script")
    assert EMPTY not in body
    assert "The boat is late again." in body
    assert 'href="files/script-en.md"' in body
    assert "Arrival" in body                   # scene overview from the piece


def test_the_stamp_changes_with_the_content(setup):
    client, group, data = setup
    before = _stamp(_at(client, group, data, "script"))
    path = Path(group.runtime.cfg.session_dir) / "artefacts" / "script-en.md"
    path.write_text(data["script_md"] + "\n- ADA: One more line.\n", encoding="utf-8")
    after = _stamp(client.get(f"/g/{TOKEN}/parts/textbuch").text)
    assert before != after
    assert _stamp(client.get(f"/g/{TOKEN}/parts/textbuch").text) == after


def test_the_page_carries_the_script_body(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/").text
    assert re.search(r'id="tab-textbuch"[^>]*hidden>\s*<div class="tb" data-stempel=', body)


import html  # noqa: E402

from surfaces.inscribe_production import page, workbench  # noqa: E402


@pytest.mark.parametrize("phase", PHASES)
def test_script_tab_links_where_we_are_and_hints_printing(setup, phase):
    client, group, data = setup
    body = _at(client, group, data, phase)
    text = page.page_text("en")["script"]
    link = f'<p class="wege"><a href="#stand">{html.escape(text["where_we_are"])}</a></p>'
    hint = f'<p class="hinweis-druck leer">{html.escape(text["print_hint"])}</p>'
    assert link in body and hint in body
    assert body.index('class="tb-title"') < body.index(link) < body.index(hint)


def test_script_tab_has_an_edit_form_per_scene_and_language(setup):
    client, group, data = setup
    body = _at(client, group, data, "script")
    assert 'id="tb-edit-en"' in body and 'class="tb-edit-form" data-scene="1" data-language="en"' in body
    assert page.page_text("en")["script"]["edit_save"] in body
    assert ">ARRIVAL: example text.</textarea>" in body       # the piece's current text


def test_the_edit_view_keys_by_scene_id_and_prefills_the_text():
    text = page.page_text("en")["script"]
    scenes = [{"id": 7, "order": 1, "title": "Dock", "text": {"en": "A <b> line."}},
              {"id": 3, "order": 2, "title": "Quay", "text": {"de": "Nur deutsch."}},
              {"order": 3, "title": "no id"}]
    view = workbench._edit_view(text, "en", scenes)
    assert 'data-scene="7" data-language="en"' in view and 'data-scene="3" data-language="en"' in view
    assert 'data-scene="1"' not in view and "no id" not in view       # never the order
    assert ">A &lt;b&gt; line.</textarea>" in view
    assert '<textarea name="text" lang="en"></textarea>' in view      # no text in this language yet


def test_edit_post_becomes_an_edit_action(setup):
    client, group, _data = setup
    seen = []

    def collect(kind, payload, from_id):
        seen.append((kind, from_id, payload["kind"], payload["payload"]))
        return [{"from": "piece-model", "scene_cards": []}]
    group.runtime.collect = collect
    sent = client.post(f"/g/{TOKEN}/chat/edit", json={"scene": 2, "language": "en", "text": "Exact words."})
    assert sent.status_code == 200 and sent.json()["stored"] is True
    assert seen == [("action", "piece-model", "edit", {"scene": 2, "language": "en", "text": "Exact words."})]
    for bad in ({"scene": "x", "language": "en", "text": "t"}, {"scene": 1, "language": "EN!", "text": "t"},
                {"scene": 1, "language": "en", "text": 5}):
        assert client.post(f"/g/{TOKEN}/chat/edit", json=bad).status_code == 400


def test_edit_post_reports_a_refusal_or_a_dropped_event_as_not_stored(setup):
    client, group, _data = setup
    body = {"scene": 1, "language": "en", "text": "t"}
    group.runtime.collect = lambda *a: [{"from": "piece-model", "text_refused": {
        "scene": 1, "language": "en", "error": "busy", "note": "a run is writing"}}]
    refused = client.post(f"/g/{TOKEN}/chat/edit", json=body)
    assert refused.status_code == 409 and refused.json()["stored"] is False
    assert refused.json()["note"] == "a run is writing"
    group.runtime.collect = lambda *a: []
    dropped = client.post(f"/g/{TOKEN}/chat/edit", json=body)
    assert dropped.status_code == 409 and dropped.json()["error"] == "dropped"


def test_the_edit_forms_render_with_scenes_but_without_an_exported_script(tmp_path):
    scenes = [{"id": 4, "order": 1, "title": "Dock", "text": {"en": "A line."}}]
    body = workbench.script_html("group-a", "en", [], tmp_path, scenes)       # no .md artefact
    assert 'class="tb-edit-form" data-scene="4" data-language="en"' in body
    assert ">A line.</textarea>" in body


def test_each_edit_form_has_a_finalise_button_next_to_save(setup):
    client, group, data = setup
    body = _at(client, group, data, "script")
    texts = page.page_text("en")["script"]
    assert texts["edit_finalise"] and page.page_text("de")["script"]["edit_finalise"]
    assert body.count(f'data-action="finalize">{texts["edit_finalise"]}</button>') == 6   # three scenes, two languages
    assert body.index(texts["edit_save"] + "</button>") < body.index(texts["edit_finalise"] + "</button>")
    assert 'data-finalised=' in body


def test_finalise_post_becomes_an_edit_action_without_a_text(setup):
    client, group, _data = setup
    seen = []

    def collect(kind, payload, from_id):
        seen.append(payload["payload"])
        return [{"from": "piece-model", "scene_cards": []}]
    group.runtime.collect = collect
    sent = client.post(f"/g/{TOKEN}/chat/edit", json={"scene": 2, "language": "en", "finalize": True})
    assert sent.status_code == 200 and sent.json()["stored"] is True
    assert seen == [{"scene": 2, "language": "en", "finalize": True}]
    assert client.post(f"/g/{TOKEN}/chat/edit", json={"scene": 2, "language": "en"}).status_code == 400


def test_finalise_post_stores_the_final_version_in_the_real_piece(setup):
    client, group, data = setup
    _at(client, group, data, "script")
    sent = client.post(f"/g/{TOKEN}/chat/edit", json={"scene": 1, "language": "en", "finalize": True})
    assert sent.status_code == 200 and sent.json()["stored"] is True
    scene = group.runtime.call_tool("read_piece", {"view": "summary"})
    assert scene["ok"]
    check = group.runtime.call_tool("final_text_check", {"scene": 1, "language": "en"})
    assert check["data"]["clean"] is True
