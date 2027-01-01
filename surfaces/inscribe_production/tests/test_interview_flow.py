# CoThinker — InScribe production surface: an interview from start to write-up
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The real interview-round (mode recording) and condense blocks, a fake
model, through the FastAPI app.

python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_flow.py
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import dashboard, fixture, progress

REPO = Path(__file__).resolve().parents[3]
TOKEN = "tok-a"
SAID = ["We open the harbour gate at five every morning.",
        "Most of the night is waiting for the ships to come in."]


@pytest.fixture
def flow(make_host):
    llm = fixture.FixtureLlm()
    host = make_host(load=fixture.fixture_loader(), llm_for=lambda package: llm)
    group = host.start_group("group-a", TOKEN, language="en")
    client = TestClient(app_module.create_app(host))
    assert client.post(f"/g/{TOKEN}/chat/phase",
                       json={"confirmed": True, "phase": "interviews"}).status_code == 200
    return host, group, client


def _state(client):
    return client.get(f"/g/{TOKEN}/chat/state").json()


def test_template_runs_interview_round_in_recording_mode():
    template = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
    entry = [b for b in template["plugins"]
             if b["id"] == "interview-round" and b.get("format") == "production"]
    assert [b.get("mode") for b in entry] == ["recording"]


def test_start_feed_stop_writes_the_interview_up(flow):
    host, group, client = flow
    assert _state(client)["interview_knopf"] is True
    assert _state(client)["interviewmodus"] is False
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": True}).status_code == 202
    assert _state(client)["interviewmodus"] is True
    for n, text in enumerate(SAID):
        host.feed_final(group, {"text": text, "speaker": "S1", "turn_id": n})
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": False}).status_code == 202
    assert _state(client)["interviewmodus"] is False

    interviews = progress.interviews_of(group.runtime.intents.current())
    assert [(i["id"], i["name"]) for i in interviews] == [("iv-1", "Interview 1")]
    assert interviews[0]["summary"] == fixture.FixtureLlm.SUMMARY
    assert interviews[0]["findings"][0]["quote"] == "We open the harbour gate at"

    stand = client.get(f"/g/{TOKEN}/parts/stand").text
    assert "Interview 1 · daily work" in stand
    monitor = TestClient(dashboard.create_app(host)).get("/dashboard/operator-token").text
    assert "<li><b>Interview 1</b> daily work</li>" in monitor


def test_a_second_interview_is_listed_after_the_first(flow):
    host, group, client = flow
    for n in range(2):
        client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
        host.feed_final(group, {"text": SAID[n], "speaker": "S1", "turn_id": n})
        client.post(f"/g/{TOKEN}/chat/interview", json={"an": False})
    names = [i["name"] for i in progress.interviews_of(group.runtime.intents.current())]
    assert names == ["Interview 1", "Interview 2"]


def test_without_a_model_the_interview_is_recorded_but_not_written_up(make_host):
    host = make_host(load=fixture.fixture_loader())
    group = host.start_group("group-a", TOKEN, language="en")
    client = TestClient(app_module.create_app(host))
    client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": "interviews"})
    client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
    host.feed_final(group, {"text": SAID[0], "speaker": "S1", "turn_id": 0})
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": False}).status_code == 202
    assert progress.interviews_of(group.runtime.intents.current()) == []
    assert SAID[0] in group.raw_transcript_path.read_text(encoding="utf-8")


def test_interview_endpoint_refuses_a_non_boolean(flow):
    _host, _group, client = flow
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": "yes"}).status_code == 400


def test_no_interview_tool_path_is_left():
    source = (REPO / "surfaces" / "inscribe_production" / "app.py").read_text(encoding="utf-8")
    gate = (REPO / "surfaces" / "inscribe_production" / "design_gate.py").read_text(encoding="utf-8")
    assert "INTERVIEW_TOOL" not in source and "call_tool" not in source
    assert "interview_round" not in gate


def test_changing_phase_with_an_interview_open_writes_it_up(flow):
    host, group, client = flow
    client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
    for n, text in enumerate(SAID):
        host.feed_final(group, {"text": text, "speaker": "S1", "turn_id": n})
    assert _state(client)["interviewmodus"] is True
    assert client.post(f"/g/{TOKEN}/chat/phase",
                       json={"confirmed": True, "phase": "frame"}).status_code == 200
    assert group.runtime.phases.current().id == "frame"
    assert _state(client)["interviewmodus"] is False
    interviews = progress.interviews_of(group.runtime.intents.current())
    assert [i["id"] for i in interviews] == ["iv-1"]
    assert interviews[0]["summary"] == fixture.FixtureLlm.SUMMARY


def test_changing_phase_without_an_interview_ends_none(flow):
    host, group, client = flow
    client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": "frame"})
    assert progress.interviews_of(group.runtime.intents.current()) == []
