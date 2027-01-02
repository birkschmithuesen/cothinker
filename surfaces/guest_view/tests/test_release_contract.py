"""The hand-off contract end to end (issue #381): the accept payload the room sends ->
the release block -> the `release:<nn>` intent -> the guest view router -> the pages.
Tests may import blocks.*; the surface itself does not."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from plugins.release import RELEASE_INTENT_ID, ReleasePlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.surface import ViewIntent
from surfaces.guest_view.app import create_router

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
FIXTURE = REPO / "plugins" / "release" / "tests" / "fixtures" / "accept-payload.json"


def _released_intent(tmp_path) -> ViewIntent:
    emitted = []
    ctx = PluginContext(
        instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks" / "release"),
        agent=None, llm=None, language="en", clock=lambda: 1700000000.0,
        emit=emitted.append, artefact=lambda name, text: None)
    block = ReleasePlugin()
    block.start(ctx, {"target": "guest-view"})
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))["payload"]
    block.on_event(CoreEvent("action", {"intent_id": RELEASE_INTENT_ID, "kind": "accept",
                                        "person": "operator", "payload": payload, "at": 1700000000.0}))
    assert len(emitted) == 1
    return emitted[0]


def _client(tmp_path) -> TestClient:
    intent = _released_intent(tmp_path)
    assert intent.id == "release:01"
    app = FastAPI()
    app.include_router(create_router(lambda: [intent], instance_root=EXAMPLE,
                                     poster_source=lambda nn: b"PNG" if nn == "01" else None))
    return TestClient(app, follow_redirects=False)


def test_overview_links_the_released_poster(tmp_path):
    r = _client(tmp_path).get("/results/")
    assert r.status_code == 200
    assert "plakat/tisch-01-v3-titled.png" in r.text
    assert "The Lake Keeps Its Names" in r.text


def test_prologue_page_shows_the_roles_and_the_poster(tmp_path):
    r = _client(tmp_path).get("/results/tisch/01/")
    assert r.status_code == 200
    assert "KEEPER" in r.text and "WEAVER" in r.text
    assert "Someone will come." in r.text
    assert "plakat/tisch-01-v3-titled.png" in r.text


def test_graph_page_shows_the_theme_and_a_term_label(tmp_path):
    r = _client(tmp_path).get("/results/tisch/01/graph/")
    assert r.status_code == 200
    assert "Waiting" in r.text
    assert "Harbour" in r.text


def test_the_poster_file_is_served_under_the_record_version(tmp_path):
    c = _client(tmp_path)
    r = c.get("/results/plakat/tisch-01-v3-titled.png")
    assert (r.status_code, r.content) == (200, b"PNG")
