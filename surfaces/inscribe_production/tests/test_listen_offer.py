# CoThinker — which listen controls the group page offers in which phase.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_listen_offer.py
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import instance as shared_instance  # noqa: E402
from shared.kernel import PluginError  # noqa: E402
from surfaces.inscribe_production import app as group_app  # noqa: E402
from surfaces.inscribe_production.listen_offer import (  # noqa: E402
    ListenOffer, everywhere, previous_application)
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

PHASES = ("terms", "questions", "interviews", "frame", "selection", "cards", "script")


def _no_blocks(block_id):
    raise PluginError(block_id)


def _client(tmp_path, **kwargs):
    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=lambda m: None, load=_no_blocks)
    host.start_group("group-a", "link-a", language="en")
    return TestClient(group_app.create_app(host, **kwargs))


def _state_in(client, phase):
    answer = client.post("/g/link-a/chat/phase", json={"confirmed": True, "phase": phase})
    assert answer.status_code == 200
    return client.get("/g/link-a/chat/state").json()


@pytest.mark.parametrize("phase, expected", [
    ("terms", ListenOffer(discussion=True, interview=False, target="diskussion")),
    ("questions", ListenOffer(discussion=False, interview=False)),
    ("interviews", ListenOffer(discussion=False, interview=True)),
    ("frame", ListenOffer(discussion=True, interview=False, target="brainstorm")),
    ("selection", ListenOffer(discussion=False, interview=False)),
])
def test_previous_application_offers_listening_in_its_phases(phase, expected):
    number = PHASES.index(phase) + 1
    assert previous_application(number) == expected


def test_state_reports_the_offer_of_the_phase(tmp_path):
    client = _client(tmp_path)
    terms = _state_in(client, "terms")
    assert terms["diskussion_knopf"] is True and terms["interview_knopf"] is False
    assert terms["mithoeren_ziel"] == "diskussion"
    frame = _state_in(client, "frame")
    assert frame["diskussion_knopf"] is True and frame["mithoeren_ziel"] == "brainstorm"
    interviews = _state_in(client, "interviews")
    assert interviews["interview_knopf"] is True and interviews["diskussion_knopf"] is False
    script = _state_in(client, "script")
    assert script["interview_knopf"] is False and script["diskussion_knopf"] is False


@pytest.mark.parametrize("phase", PHASES)
def test_an_instance_can_offer_listening_in_every_phase(tmp_path, phase):
    state = _state_in(_client(tmp_path, listen_offer=everywhere), phase)
    assert state["diskussion_knopf"] or state["interview_knopf"]


@pytest.mark.parametrize("number, target", [
    (1, "diskussion"), (2, "diskussion"), (4, "brainstorm"),
    (5, "diskussion"), (6, "diskussion"), (7, "diskussion"),
])
def test_everywhere_targets_the_discussion_of_the_phase(number, target):
    offer = everywhere(number)
    assert offer.discussion is True and offer.interview is False
    assert offer.target == target


def test_everywhere_offers_the_interview_button_in_the_interview_phase():
    assert everywhere(3).interview is True and everywhere(3).discussion is False
