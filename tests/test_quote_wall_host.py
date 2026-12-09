# CoThinker — tests for gateway/quote_wall_host.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_host.py"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from gateway.quote_wall_config import from_instance
from gateway.quote_wall_host import STT_KEY_ENV, MissingSttKey, create_host_app, main
from shared.instance import load
from tests.quote_wall_harness import (AUTH, EXAMPLE, FIVE, OCTET, ONE_S, REPO, act, feed_ids, make_app, start,
                                      stop_and_complete, stream, wait, wall)


@pytest.fixture
def client(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch)) as c:
        yield c


def test_the_snapshot_carries_the_station_in_choose(client):
    assert wall(client)["station"]["phase"] == "choose"


def test_an_action_moves_the_station_and_the_template_phase(client):
    act(client, {"kind": "choose", "intent_id": "station:question", "option": "q1"})
    assert (wall(client)["station"]["phase"], client.app.state.host.runtime.phases.current().id) == ("name", "name")


def test_an_action_outside_the_station_is_422(client):
    assert act(client, {"kind": "tap", "intent_id": "phase:bar", "target": "x"}).status_code == 422


def test_a_malformed_action_is_422(client):
    assert act(client, {"kind": "choose", "intent_id": "station:question"}).status_code == 422


def test_a_live_chunk_is_acknowledged(client):
    stream(client, start(client), 1)


def test_audio_for_an_unknown_contribution_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as info:
        with client.websocket_connect("/station/audio?contribution=c-0-0") as ws:
            ws.receive_text()
    assert info.value.code == 4404


def test_live_text_reaches_the_ticker(client):
    stream(client, start(client), 2)
    assert wait(lambda: [line["text"] for line in wall(client)["ticker"]]) == [FIVE]


def test_completion_publishes_a_poster_on_the_wall_and_in_the_feed(client):
    cid = start(client)
    stream(client, cid, 2)
    assert stop_and_complete(client, cid, 2).status_code == 202
    poster = wait(lambda: wall(client)["posters"])[0]
    assert (poster["id"], poster["quote"], poster["crew"], feed_ids(client)) == (
        f"quote-{cid}", FIVE, "Blue Herons", [f"quote-{cid}"])


def test_late_audio_is_transcribed_after_completion(client):
    cid = start(client)
    for seq in (1, 0):
        client.put(f"/station/contributions/{cid}/chunks/{seq}", content=ONE_S, headers=OCTET)
    stop_and_complete(client, cid, 2)
    assert wait(lambda: wall(client)["posters"])[0]["quote"] == FIVE


def test_deactivation_leaves_wall_and_feed_before_the_answer_returns(client):
    cid = start(client)
    stream(client, cid, 2)
    stop_and_complete(client, cid, 2)
    wait(lambda: wall(client)["posters"])
    client.post(f"/curation/api/items/quote-{cid}/active", json={"active": False}, headers=AUTH)
    assert (wall(client)["posters"], feed_ids(client)) == ([], [])


def test_curation_without_a_password_is_503(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, password=None)) as c:
        assert c.get("/curation/api/items", headers=AUTH).status_code == 503


def test_the_pages_are_served(client):
    codes = [client.get(p).status_code for p in ("/pages/station/station.html", "/pages/room/index.html",
                                                 "/pages/capture/audio-worklet.js", "/pages/capture/table.js")]
    assert codes == [200, 200, 200, 404]


def test_without_an_stt_key_the_host_is_not_built(tmp_path, monkeypatch):
    monkeypatch.delenv(STT_KEY_ENV, raising=False)
    with pytest.raises(MissingSttKey):
        create_host_app(from_instance(load(EXAMPLE)), data_dir=tmp_path, stt_engine=None)


def test_serve_without_a_key_and_without_the_fixture_flag_exits_2(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != STT_KEY_ENV}
    try:
        done = subprocess.run([sys.executable, "-m", "gateway.quote_wall_host", "serve", "--instance", str(EXAMPLE),
                               "--data-dir", str(tmp_path)], env=env, cwd=REPO, capture_output=True, text=True,
                              timeout=60)
    except subprocess.TimeoutExpired:
        pytest.fail("serve kept running although there is no STT key and no fixture flag")
    assert done.returncode == 2
    assert STT_KEY_ENV in done.stderr


def test_check_reports_ok_for_the_example(capsys):
    assert (main(["check", str(EXAMPLE)]), capsys.readouterr().out.strip()) == (0, "ok")
