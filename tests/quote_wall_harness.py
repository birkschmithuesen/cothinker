# CoThinker — shared helpers for the quote-wall host tests (issue #380); not a test file
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
from __future__ import annotations

import struct
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

from gateway.quote_wall_config import from_instance
from gateway.quote_wall_fixture_engine import fixture_engine_for
from gateway.quote_wall_host import create_host_app
from shared.instance import load

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-quote-wall"
PASSWORD = "correct horse"  # pragma: allowlist secret
AUTH = {"Authorization": f"Bearer {PASSWORD}"}
OCTET = {"Content-Type": "application/octet-stream"}
FIVE = "One two three four five."
ONE_S = bytes(32000)
BEFORE = date(2030, 6, 29)
DAY = date(2030, 6, 30)


def make_app(tmp_path, monkeypatch, *, password=PASSWORD, quota_hours=None, today=BEFORE, late_pace=0.0,
             sentences=(FIVE,) * 40, data_dir=None, api_origins=()):
    cfg = from_instance(load(EXAMPLE))
    cfg = replace(cfg, late_pace=late_pace, quota_hours=quota_hours or cfg.quota_hours,
                  api_cors_origins=tuple(api_origins))
    if password is None:
        monkeypatch.delenv(cfg.curation_password_env, raising=False)
    else:
        monkeypatch.setenv(cfg.curation_password_env, password)
    return create_host_app(cfg, data_dir=data_dir or tmp_path / "data",
                           stt_engine=fixture_engine_for(list(sentences)), llm_for=lambda block_id: None,
                           today=lambda: today)


def frame(seq: int, pcm: bytes = ONE_S) -> bytes:
    return struct.pack(">I", seq) + pcm


def act(client, body):
    return client.post("/station/actions", json=body)


def start(client, crew="Blue Herons") -> str:
    act(client, {"kind": "choose", "intent_id": "station:question", "option": "q1"})
    act(client, {"kind": "edit", "intent_id": "station:crew", "text": crew})
    assert act(client, {"kind": "tap", "intent_id": "station:record", "target": "record",
                        "payload": {"op": "start"}}).status_code == 202
    return wall(client)["station"]["contribution_id"]


def stream(client, cid, n, first=0):
    with client.websocket_connect(f"/station/audio?contribution={cid}") as ws:
        for seq in range(first, first + n):
            ws.send_bytes(frame(seq))
            assert ws.receive_json() == {"type": "ack", "seq": seq}


def stop_and_complete(client, cid, count):
    act(client, {"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "stop"}})
    return client.post(f"/station/contributions/{cid}/complete", json={"count": count})


def wall(client) -> dict:
    return client.get("/snapshot").json()["quote_wall"]


def feed_ids(client) -> list[str]:
    return [q["id"] for q in client.get("/feed/v1/quotes").json()["quotes"]]


def wait(predicate, timeout_s=15.0):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("condition not reached in time")
