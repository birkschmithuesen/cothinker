# CoThinker — pins the consumer's speaker-attribution write path (issue #313)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_consumer_speaker_attribution.py

Runs the REAL gateway/consumer.py as a subprocess (--speakers,
--speaker-split, --speaker-labels) against a fake STT event stream and a fake
embedding endpoint, and asserts on the `transcript_recent` lines of the
resulting stage file (ADR 0030): the wiring of resolve_scored's cosine,
label_resolved and split into the `utterance` event, not just the
`attribution_meta` helper.

The fake embedding endpoint decodes the vector from the FIRST SAMPLE of the
posted clip, so the session wav (one constant value per time region) decides
what every span embeds to. Only invented names and speech.
"""
from __future__ import annotations

import json
import os
import signal
import struct
import subprocess
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CONSUMER = REPO / "gateway" / "consumer.py"
RATE = 8000
PEOPLE = "Ada Vance, Ben Ortiz, Cora"

# sample value -> embedding vector (unit vectors: dot product == cosine)
VECTORS = {100: [1.0, 0.0],      # Ada's voice
           200: [0.0, 1.0],      # Ben's voice
           300: [0.8, 0.6]}      # cosine 0.8 to Ada, 0.6 to Ben
# (start s, end s, sample value) regions of the session wav, 60 s long
REGIONS = [(0, 14, 100), (14, 30, 200), (30, 33, 300), (33, 40, 100),
           (40, 43, 100), (43, 46, 200), (46, 60, 100)]
SPLIT_TEXT = "ja genau das passt und dann machen wir weiter mit dem naechsten Punkt"

# (recognizer id, text, t_start, t_end)
EVENTS = [
    ("S1", "Robo, Vorstellungsrunde starten.", 0.0, 2.0),
    ("S1", "Ich bin Ada.", 2.0, 14.0),
    ("S2", "Ich bin Ben.", 14.0, 26.0),
    ("S1", "Das passt gut so.", 30.0, 33.0),          # (a) cosine 0.8
    ("S1", SPLIT_TEXT, 40.0, 46.0),                   # (c) two speakers
    ("S1", "Label line outside the wav.", 100.0, 103.0),   # (b) label name
    ("S9", "Nobody knows this voice.", 110.0, 113.0),      # (d) unmeasured
]


def write_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(RATE)
        for a, b, value in REGIONS:
            wf.writeframes(struct.pack("<h", value) * int((b - a) * RATE))


class _SSE(BaseHTTPRequestHandler):
    stop: threading.Event

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for i, (label, text, t0, t1) in enumerate(EVENTS):
                ev = {"type": "final", "text": text, "recognizer_id": label,
                      "turn_id": f"T{i}", "t_start": t0, "t_end": t1}
                self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                self.wfile.flush()
                time.sleep(0.4)
            while not self.stop.wait(0.5):
                self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
        except OSError:
            pass

    def log_message(self, *args):
        pass


class _Embed(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n)
        sample = struct.unpack("<h", body[44:46])[0]
        out = json.dumps({"embedding": VECTORS[sample]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


def _serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _read_stage(project: Path):
    sds = sorted(p for p in (project / "sessions").glob("*") if p.is_dir())
    try:
        return json.loads((sds[-1] / "buehne.json").read_text("utf-8"))
    except (IndexError, OSError, ValueError):
        return None


def _lines(stage) -> list:
    return (stage or {}).get("transcript_recent") or []


@pytest.fixture(scope="module")
def lines(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("attr")
    instance = tmp / "instance"
    instance.mkdir()
    (instance / "instance.toml").write_text(
        '[instance]\nname = "example"\ntimezone = "UTC"\n'
        'languages = ["en"]\napp_format = "1080x1920"\n'
        'poster_format = "1080x1350"\n', encoding="utf-8")
    entities = tmp / "vault" / "entities"
    project = entities / "example" / "projekte" / "demo"
    project.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=project, check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wav = tmp / "session.wav"
    write_wav(wav)

    stop = threading.Event()
    sse, stt_url = _serve(type("H", (_SSE,), {"stop": stop}))
    emb, emb_url = _serve(_Embed)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("COTHINKER_", "INFOMANIAK_", "SPEAKER_"))}
    env.update(COTHINKER_INSTANCE_DIR=str(instance),
               COTHINKER_ENTITIES=str(entities),
               COTHINKER_PROJECT_DIR=str(project),
               SPEAKER_EMBED_URL=emb_url,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@example.invalid")
    cmd = [sys.executable, str(CONSUMER), "--stt", stt_url,
           "--project", "demo", "--title", "Attribution", "--pause", "0.5",
           "--check-every", "0", "--participants", PEOPLE, "--no-agent",
           "--speakers", "--speaker-split", "--speaker-labels",
           "--session-wav", str(wav)]
    log_path = tmp / "consumer.log"
    result = []
    try:
        with open(log_path, "w") as logf:
            proc = subprocess.Popen(cmd, env=env, stdout=logf,
                                    stderr=subprocess.STDOUT, cwd=tmp)
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and proc.poll() is None:
                got = _lines(_read_stage(project))
                if any("Nobody knows" in ln["text"] for ln in got):
                    break
                time.sleep(0.3)
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        result = _lines(_read_stage(project))
    finally:
        stop.set()
        for srv in (sse, emb):
            srv.shutdown()
            srv.server_close()
    if not result:
        pytest.fail("no transcript_recent from the consumer:\n"
                    + log_path.read_text("utf-8", "replace")[-3000:])
    return result


def _line(lines, fragment):
    hits = [ln for ln in lines if fragment in ln["text"]]
    assert hits, f"no line with {fragment!r}: {lines}"
    return hits


def test_enrolled_voice_line_carries_the_measured_cosine(lines):
    (ln,) = _line(lines, "Das passt gut so")
    assert ln["speaker"] == "Ada"
    assert ln["speaker_source"] == "embedding"
    assert ln["speaker_confidence"] == pytest.approx(0.8)


def test_diarization_label_line_says_label_and_has_no_number(lines):
    (ln,) = _line(lines, "Label line outside")
    assert ln["speaker"].startswith("Ada")
    assert ln["speaker_source"] == "label"
    assert ln["speaker_confidence"] is None


def test_split_sub_turns_carry_neither_value(lines):
    turns = [ln for ln in lines if ln["text"].lstrip("~ ") and
             ln["text"].lstrip("~ ") in SPLIT_TEXT and ln["speaker"] in ("Ada", "Ben")
             and ln["text"] != "Ich bin Ada." and "Das passt" not in ln["text"]]
    assert {ln["speaker"] for ln in turns} == {"Ada", "Ben"}
    assert len(turns) >= 2
    for ln in turns:
        assert ln["speaker_confidence"] is None
        assert ln["speaker_source"] is None


def test_unmeasured_line_carries_neither_value(lines):
    (ln,) = _line(lines, "Nobody knows")
    assert ln["speaker_confidence"] is None
    assert ln["speaker_source"] is None
