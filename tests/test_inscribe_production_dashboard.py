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

import re
from pathlib import Path

from fastapi.testclient import TestClient

from shared import instance as shared_instance
from shared.kernel import PluginError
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
    raise PluginError(f"no block registered for {block_id!r}")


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


def test_monitor_shows_one_card_per_group_in_id_order(tmp_path):
    host = _host(tmp_path)
    host.start_group("group-b", "tok-b", language="en")
    host.start_group("group-a", "tok-a", language="en")
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert body.index('data-group="group-a"') < body.index('data-group="group-b"')
    assert body.count('class="monitor-card"') == 2
    assert "Progress of all groups" in body and "Nothing decided yet." in body
    assert 'href="' in body and "Ticker" in body
    assert body.count('<details class="monitor-bots">') == 1


def test_monitor_without_groups(tmp_path):
    body = TestClient(dashboard.create_app(_host(tmp_path))).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert "No group has written yet." in body


def test_monitor_reads_room_intents_never_acts(tmp_path, monkeypatch):
    host = _host(tmp_path)
    group = host.start_group("group-a", "tok-a", language="en")
    _put(group, "terms:board", "choice_list", "room", {"terms": [{"term": "harbour"}]})
    monkeypatch.setattr(group.runtime, "act", lambda *a, **k: (_ for _ in ()).throw(AssertionError("acted")))
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert '<section class="monitor-terms"><h3>Terms</h3><p>harbour</p></section>' in body


def test_monitor_shows_as_of_from_the_clock(tmp_path):
    import time
    host = _host(tmp_path)
    fixed = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
    body = TestClient(dashboard.create_app(host, clock=lambda: fixed)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert "As of 2026-12-07 14:05" in body


def test_ticker_is_newest_first_and_operator_only(tmp_path):
    host = _host(tmp_path)
    a = host.start_group("group-a", "tok-a", language="en")
    b = host.start_group("group-b", "tok-b", language="en")
    _put(a, "note:1", "prompt", "operator", {"text": "first note"})
    _put(b, "note:1", "prompt", "operator", {"text": "second note"})
    _put(a, "room-prompt", "prompt", "room", {"text": "not for the operator"})
    _put(a, "note:2", "prompt", "person:someone", {"text": "private to a person"})
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}/ticker").text
    assert "Director's ticker" in body and "not for the operator" not in body
    assert "private to a person" not in body
    assert '<article class="ticker-new">' in body and body.count('<details class="ticker-old"') == 1
    assert body.index("second note") < body.index("first note")


def test_ticker_empty(tmp_path):
    host = _host(tmp_path)
    host.start_group("group-a", "tok-a", language="en")
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}/ticker").text
    assert "No entries yet." in body


def test_monitor_page_has_no_colour_literal_and_inlines_the_tokens(tmp_path):
    import re
    body = TestClient(dashboard.create_app(_host(tmp_path))).get(f"/dashboard/{OPERATOR_TOKEN}").text
    style = body.split("<style>", 1)[1].split("</style>", 1)[0]
    assert "--ct-accent" in style and "var(--ct-" in style
    authored = style.split("/* monitor.css */", 1)[1]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", authored)
    assert "letter-spacing" not in authored
    assert 'data-reload-ms="10000"' in body


def test_translated_operator_text_from_cache(tmp_path):
    from plugins.translation.ui import translate_operator_text
    host = _host(tmp_path)
    group = host.start_group("group-a", "link-a")
    _put(group, "note:1", "prompt", "operator", {"text": "Hallo Team"})

    state = StateStore(tmp_path / ".dashboard")
    client = TestClient(dashboard.create_app(
        host, operator_language="en", llm=FixedLlm("unused"), state=state))

    # a miss shows the original text; the page request never calls the model
    miss = client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker")
    assert "Hallo Team" in miss.text

    translate_operator_text("Hallo Team", "en", FixedLlm("Hello Team"), state)
    llm = FixedLlm("unused")
    client = TestClient(dashboard.create_app(
        host, operator_language="en", llm=llm, state=state))
    hit = client.get(f"/dashboard/{OPERATOR_TOKEN}/ticker")

    assert "Hello Team" in hit.text and "Hallo Team" not in hit.text
    assert llm.calls == 0


def test_fonts_named_by_the_inlined_tokens_resolve(tmp_path):
    host = _host(tmp_path)
    client = TestClient(dashboard.create_app(host))
    page = client.get(f"/dashboard/{OPERATOR_TOKEN}").text
    names = sorted(set(re.findall(r'url\("fonts/([a-z0-9-]+\.woff2)"\)', page)))
    assert names
    for name in names:
        assert client.get(f"/dashboard/fonts/{name}").status_code == 200
        assert client.get(f"/dashboard/{OPERATOR_TOKEN}/fonts/{name}").status_code == 200
    assert client.get("/dashboard/fonts/..%2Fapp.py").status_code == 404
    assert client.get("/dashboard/fonts/missing.woff2").status_code == 404
