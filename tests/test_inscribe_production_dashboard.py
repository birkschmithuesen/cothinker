# CoThinker — tests for the InScribe production operator dashboard (issue #110)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_inscribe_production_dashboard.py

The dashboard is a read-only consumer of `operator`-audience intents
already on each group's `IntentBoard`; nothing here calls `runtime.act()`.
"""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from shared import instance as shared_instance
from shared.blocks import BlockError
from shared.modules import StateStore
from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard
from surfaces.inscribe_production.session_host import SessionHost

REPO = Path(__file__).resolve().parents[1]
EXAMPLE_INSTANCE = REPO / "instances" / "example"
TOOL_URL = "http://127.0.0.1:9"
OPERATOR_TOKEN = "operator-secret"  # noqa: S105 -- a test fixture, not a real secret


class FixedLlm:
    """Always answers the same text; counts calls (test_translation.py's
    pattern) so a cache hit is visible as `calls` staying at 1."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        self.calls += 1
        return self.reply


def _no_blocks(block_id: str):
    raise BlockError(f"no block registered for {block_id!r}")


def _host(tmp_path, operator_token: str | None = OPERATOR_TOKEN) -> SessionHost:
    return SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(EXAMPLE_INSTANCE),
                       tool_url=TOOL_URL, log=lambda m: None, load=_no_blocks,
                       operator_token=operator_token)


def _put(group, intent_id, kind, audience, payload, block="demo"):
    group.runtime.intents.put(ViewIntent(id=intent_id, block=block, kind=kind,
                                         audience=audience, payload=payload))


def test_dashboard_requires_operator_token(tmp_path):
    host = _host(tmp_path)
    host.start_group("group-a", "link-a")
    client = TestClient(dashboard.create_app(host))

    ok = client.get(f"/dashboard/{OPERATOR_TOKEN}")
    assert ok.status_code == 200
    assert "group-a" in ok.text

    wrong = client.get("/dashboard/wrong-token")
    assert wrong.status_code == 404

    unconfigured_host = _host(tmp_path / "unconfigured", operator_token=None)
    unconfigured_host.start_group("group-a", "link-a")
    unconfigured_client = TestClient(dashboard.create_app(unconfigured_host))
    unconfigured = unconfigured_client.get(f"/dashboard/{OPERATOR_TOKEN}")
    # wrong token and no dashboard configured at all answer identically
    assert unconfigured.status_code == wrong.status_code == 404

    assert client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker").status_code == 200
    assert client.get("/dashboard/wrong-token/ticker").status_code == 404


def test_dashboard_lists_every_group_runtime(tmp_path):
    host = _host(tmp_path)
    a = host.start_group("group-a", "link-a")
    b = host.start_group("group-b", "link-b")
    c = host.start_group("group-c", "link-c")  # never reported anything yet
    _put(a, "status:operator", "status", "operator",
        {"phase": "terms", "piece_rev": 3, "interviews": 2, "findings": 1})
    _put(b, "status:operator", "status", "operator",
        {"phase": "cards", "piece_rev": None, "interviews": 0, "findings": None})

    client = TestClient(dashboard.create_app(host))
    body = client.get(f"/dashboard/{OPERATOR_TOKEN}").text

    assert "group-a" in body and "group-b" in body and "group-c" in body
    assert "Terms" in body and "Scene Cards" in body
    assert "piece revision 3" in body
    assert "no draft yet" in body
    assert "2 interviews recorded" in body
    assert "0 interviews recorded" in body
    assert "1 grounding finding" in body and "1 grounding findings" not in body
    assert "no grounding findings yet" in body
    assert "no phase yet" in body  # group-c, which never emitted a status


def test_ticker_shows_operator_intents_only(tmp_path):
    host = _host(tmp_path)
    a = host.start_group("group-a", "link-a")
    b = host.start_group("group-b", "link-b")
    _put(a, "status:operator", "status", "operator",
        {"phase": "terms", "piece_rev": 1, "interviews": 0, "findings": 0})
    _put(a, "coach:1", "prompt", "room", {"text": "Ada, what is a lantern?"})
    _put(a, "own:1", "prompt", "person:ada", {"text": "Only for Ada"})
    _put(a, "note:1", "prompt", "operator", {"text": "Group A is drifting from the brief"})
    _put(b, "note:1", "prompt", "operator", {"text": "Group B needs a nudge"})

    client = TestClient(dashboard.create_app(host))
    body = client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker").text

    assert "Group A is drifting from the brief" in body
    assert "Group B needs a nudge" in body
    assert "Ada, what is a lantern?" not in body
    assert "Only for Ada" not in body


def test_grounding_finding_shown_without_text(tmp_path):
    host = _host(tmp_path)
    group = host.start_group("group-a", "link-a")
    _put(group, "status:operator", "status", "operator", {
        "phase": "frame", "piece_rev": None, "interviews": None,
        "findings": {"count": 2, "text": "Ada said the lantern means home"},
    })

    client = TestClient(dashboard.create_app(host))
    body = client.get(f"/dashboard/{OPERATOR_TOKEN}").text

    assert "2 grounding findings" in body
    assert "Ada said" not in body
    assert "lantern means home" not in body


def test_translated_operator_text_from_cache(tmp_path):
    host = _host(tmp_path)
    group = host.start_group("group-a", "link-a")
    _put(group, "note:1", "prompt", "operator", {"text": "Hallo Team"})

    llm = FixedLlm("Hello Team")
    state = StateStore(tmp_path / ".dashboard")
    client = TestClient(dashboard.create_app(
        host, operator_language="en", llm=llm, state=state))

    first = client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker")
    second = client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker")

    assert "Hello Team" in first.text
    assert "Hello Team" in second.text
    assert "Hallo Team" not in first.text
    assert llm.calls == 1
