# CoThinker — tests/test_quote_wall_e2e.py: issue #380 acceptance, 3-minute sample to wall, feed, curation
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_e2e.py

The sample is `de-parl-01` (166.51 s) plus the first 13.49 s of `de-parl-02`
(CC0, demo/acceptance/clips/SOURCES.md) = 180 chunks of 1 s, decoded with
ffmpeg into the test's temp dir (nothing new is committed). The fixture
engine "hears" the clips' reference sentences in proportion to the audio."""
from __future__ import annotations

import os
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from gateway.quote_wall_fixture_engine import load_sentences
from tests.quote_wall_harness import (AUTH, REPO, feed_ids, make_app, start, stop_and_complete, wait,
                                      wall)

CLIPS = REPO / "demo" / "acceptance" / "clips"
REFS = [CLIPS / "de-parl-01.ref.txt", CLIPS / "de-parl-02.ref.txt"]
ALLOWED_TOP = {"results.sqlite3", "results.sqlite3-wal", "results.sqlite3-shm", "quota.json", "quota.json.bak",
               "events.jsonl"}
AUDIO_MAGIC = (b"RIFF", b"OggS", b"fLaC", b"ID3", b"\x1aE\xdf\xa3")


def decode(path, tmp_path, seconds=None) -> bytes:
    out = tmp_path / (path.stem + ".pcm")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(path)]
    if seconds is not None:
        cmd += ["-t", f"{seconds}"]
    subprocess.run(cmd + ["-ac", "1", "-ar", "16000", "-f", "s16le", str(out)], check=True, timeout=120)
    data = out.read_bytes()
    out.unlink()
    return data


@pytest.fixture
def sample(tmp_path):
    if shutil.which("ffmpeg") is None:
        if os.environ.get("CI"):
            pytest.fail("ffmpeg missing on the CI runner (S§9 R3): add it in .github/workflows/tests.yml")
        pytest.skip("ffmpeg missing (local run)")
    pcm = decode(CLIPS / "de-parl-01.opus", tmp_path) + decode(CLIPS / "de-parl-02.opus", tmp_path, 13.49)
    chunks = [pcm[i:i + 32000] for i in range(0, len(pcm), 32000)]
    assert len(chunks) == 180
    return chunks


def run_sample(client, chunks) -> dict:
    cid = start(client)
    with client.websocket_connect(f"/station/audio?contribution={cid}") as ws:
        for seq, pcm in enumerate(chunks):
            ws.send_bytes(seq.to_bytes(4, "big") + pcm)
            assert ws.receive_json()["seq"] == seq
    assert stop_and_complete(client, cid, len(chunks)).status_code == 202
    return wait(lambda: wall(client)["posters"], timeout_s=60.0)[0]


def test_sample_to_wall_feed_and_back(tmp_path, monkeypatch, sample):
    with TestClient(make_app(tmp_path, monkeypatch, sentences=load_sentences(REFS))) as c:
        poster = run_sample(c, sample)
        assert poster["quote"] in " ".join(load_sentences(REFS))
        assert poster["id"] in feed_ids(c)
        t0 = time.monotonic()
        assert c.post(f"/curation/api/items/{poster['id']}/active", json={"active": False},
                      headers=AUTH).status_code == 200
        wait(lambda: poster["id"] not in [p["id"] for p in wall(c)["posters"]] and poster["id"] not in feed_ids(c),
             timeout_s=5.0)
        assert time.monotonic() - t0 < 5.0


def test_no_audio_file_in_data_dir(tmp_path, monkeypatch, sample):
    with TestClient(make_app(tmp_path, monkeypatch, sentences=load_sentences(REFS))) as c:
        run_sample(c, sample)
    data = tmp_path / "data"
    files = [p for p in data.rglob("*") if p.is_file()]
    for path in files:
        rel = path.relative_to(data)
        top_ok = len(rel.parts) == 1 and rel.name in ALLOWED_TOP
        station_ok = rel.parts[0] == "station" and path.suffix in (".json", ".jsonl", ".lock")
        assert top_ok or station_ok, rel
        assert not path.read_bytes()[:4].startswith(AUDIO_MAGIC), rel
