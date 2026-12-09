# CoThinker — InScribe production surface: the intro message of every phase
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py"""
from __future__ import annotations

import copy
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import page

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]
TOKEN = "tok-a"


def _bot_texts(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    return [m["text"] for m in state["nachrichten"] if m["von"] == "bot"]


def _goto(client, phase_id):
    r = client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase_id})
    assert r.status_code == 200


@pytest.fixture
def client(make_host):
    host = make_host()
    host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host))


def test_phase_needs_keys_equal_the_template_phase_ids():
    text = tomllib.loads(page.PAGE_TEXT.read_text(encoding="utf-8"))
    ids = [p["id"] for p in PHASES]
    assert list(text["en"]["phase_needs"]) == ids
    assert list(text["de"]["phase_needs"]) == ids


def test_a_fresh_group_shows_the_first_phase_intro(client):
    texts = _bot_texts(client)
    assert texts and texts[0].startswith(f"**Phase 1 of {len(PHASES)} · Terms**")


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_each_phase_entry_adds_its_intro(client, number, phase):
    _goto(client, phase["id"])
    last = _bot_texts(client)[-1]
    needs = page.page_text("en")["phase_needs"][phase["id"]]
    assert f"Phase {number} of {len(PHASES)} · {phase['titles']['en']}" in last
    assert phase["goal"]["en"] in last
    assert f"What it takes: {needs}" in last


def test_earlier_intros_stay_and_reentering_adds_a_new_one(client):
    _goto(client, "questions")
    _goto(client, "terms")
    heads = [t.split("**")[1] for t in _bot_texts(client) if t.startswith("**Phase")]
    assert heads == [f"Phase 1 of {len(PHASES)} · Terms", f"Phase 2 of {len(PHASES)} · Questions",
                     f"Phase 1 of {len(PHASES)} · Terms"]


def test_the_intro_words_come_from_the_text_table(client, monkeypatch):
    patched = copy.deepcopy(page._all_text())
    patched["en"]["phase_intro"]["head"] = "STEP {number}/{total} {name}"
    monkeypatch.setattr(page, "_all_text", lambda: patched)
    _goto(client, "questions")
    assert _bot_texts(client)[-1].startswith(f"**STEP 2/{len(PHASES)} Questions**")


def test_the_intro_head_renders_bold(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    assert state["nachrichten"][0]["html"].startswith("<b>Phase 1 of")


def test_phase_suggestion_keys_equal_the_template_phase_ids():
    text = tomllib.loads(page.PAGE_TEXT.read_text(encoding="utf-8"))
    ids = [p["id"] for p in PHASES]
    assert list(text["en"]["phase_suggestion"]) == ids
    assert list(text["de"]["phase_suggestion"]) == ids


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_each_phase_entry_adds_its_suggestion(client, number, phase):
    _goto(client, phase["id"])
    last = _bot_texts(client)[-1]
    text = page.page_text("en")
    offer = text["phase_intro"]["offer"]
    suggestion = text["phase_suggestion"][phase["id"]]
    needs = text["phase_intro"]["needs"].format(needs=text["phase_needs"][phase["id"]])
    assert offer in last and suggestion in last
    assert (last.index(phase["goal"]["en"]) < last.index(offer)
            < last.index(suggestion) < last.index(needs))


def test_a_phase_without_a_suggestion_keeps_the_short_intro():
    from shared.phases import PhaseSpec
    from surfaces.inscribe_production.intro import phase_intro
    spec = PhaseSpec(id="other-phase", titles={"en": "Other"}, blocks=(), surfaces=(),
                     goal={"en": "A goal."})
    text = page.page_text("en")["phase_intro"]
    head = text["head"].format(number=1, total=1, name="Other")
    assert phase_intro([spec], "other-phase", "en") == (
        f"**{head}**\n\nA goal.\n\n{text['needs'].format(needs='')}")
