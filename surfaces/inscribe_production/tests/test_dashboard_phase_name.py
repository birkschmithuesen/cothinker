# CoThinker — the operator dashboard names a group's phase, it does not print its id.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_dashboard_phase_name.py
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import instance as shared_instance  # noqa: E402
from shared.blocks import BlockError  # noqa: E402
from shared.surface import ViewIntent  # noqa: E402
from surfaces.inscribe_production import app as group_app  # noqa: E402
from surfaces.inscribe_production import dashboard  # noqa: E402
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

OPERATOR_TOKEN = "operator-token"
NAMES = {"terms": "Terms", "questions": "Questions", "interviews": "Interviews",
         "frame": "Frame", "selection": "Interview Selection", "cards": "Scene Cards",
         "script": "Stage Script"}


def _no_blocks(block_id):
    raise BlockError(block_id)


@pytest.fixture
def host(tmp_path):
    return SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=lambda m: None, load=_no_blocks,
                       operator_token=OPERATOR_TOKEN)


def _report(group, phase):
    group.runtime.intents.put(ViewIntent(
        id="status:operator", block="demo", kind="status", audience="operator",
        payload={"phase": phase, "piece_rev": None, "interviews": None, "findings": None}))


def _phase_lines(host):
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    return re.findall(r'<p class="dashboard-phase">(.*?)</p>', body)


@pytest.mark.parametrize("phase_id", sorted(NAMES))
def test_dashboard_shows_the_phase_name_from_the_template(host, phase_id):
    _report(host.start_group("group-a", "link-a"), phase_id)
    assert _phase_lines(host) == [NAMES[phase_id]]


def test_dashboard_falls_back_to_the_id_for_a_phase_the_template_lacks(host):
    _report(host.start_group("group-a", "link-a"), "mystery")
    assert _phase_lines(host) == ["mystery"]


def test_dashboard_keeps_its_wording_for_a_group_without_a_status(host):
    host.start_group("group-a", "link-a")
    assert _phase_lines(host) == ["no phase yet"]


def test_group_page_labels_every_phase_with_its_name(host):
    host.start_group("group-a", "link-a", language="en")
    page = TestClient(group_app.create_app(host)).get("/g/link-a/").text
    for name in NAMES.values():
        assert name in page
