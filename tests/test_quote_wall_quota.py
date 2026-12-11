# CoThinker — issue #380 acceptance: a 60 s speaking budget, warned once at 80 %, refused at 100 %
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_quota.py"""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from surfaces.contract.models import StatusIntent
from tests.quote_wall_harness import OCTET, ONE_S, act, make_app, start, stream, wait, wall

MINUTE_H = 60 / 3600


def warnings(tmp_path):
    lines = (tmp_path / "data" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return [row for row in map(json.loads, lines) if row["event"] == "quota_warning"]


def test_the_warning_is_logged_once_at_eighty_percent(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 47)
        assert not (tmp_path / "data" / "events.jsonl").exists() or warnings(tmp_path) == []
        stream(c, wall(c)["station"]["contribution_id"], 10, first=47)
    (row,) = warnings(tmp_path)
    assert (row["duration_s"], row["count"]) == (48.0, 60)


def test_the_warning_reaches_the_operator_channel(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        queue = c.app.state.host.player.subscribe()
        stream(c, start(c), 48)
        seen = []
        wait(lambda: seen.extend(iter(lambda: queue.get_nowait() if not queue.empty() else None, None))
             or any(isinstance(i, StatusIntent) and i.severity == "warning" for i in seen))


def test_a_new_recording_is_refused_at_the_budget(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
        reply = act(c, {"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "start"}})
        assert (reply.status_code, reply.json()) == (409, {"detail": "paused"})


def test_the_station_shows_paused_for_quota(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
        station = wall(c)["station"]
        assert (station["paused"], station["paused_reason"]) == (True, "quota")


def test_a_running_recording_may_finish(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        cid = start(c)
        stream(c, cid, 60)
        stream(c, cid, 2, first=60)


def test_uploaded_late_audio_counts(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        cid = start(c)
        for seq in (0, 1):
            c.put(f"/station/contributions/{cid}/chunks/{seq}", content=ONE_S, headers=OCTET)
        assert c.app.state.host.quota.used_s == 2.0


def test_the_budget_survives_a_restart(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        assert wall(c)["station"]["paused_reason"] == "quota"
    assert len(warnings(tmp_path)) == 1


def test_the_warning_is_not_repeated_after_a_restart(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 50)
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 2)
    assert len(warnings(tmp_path)) == 1
