# tools/parity/fakes/quote_wall.py
"""Fake participants of the quote wall at level 3 (ADR 0035 rule 4): a model that answers as
scripted, a station that streams or buffers silence, and a curator's page. They talk to the real
host over its HTTP and websocket interface, in this process; nothing here opens a socket."""
from __future__ import annotations

import json
import struct

from plugins.quote_pick.pick import fallback, units

ONE_S = bytes(32000)          # one second of silence, s16le mono 16 kHz
WORDS_PER_S = 2.5             # the fixture engine's pace (gateway/quote_wall_fixture_engine.py)
OCTET = {"Content-Type": "application/octet-stream"}


class FakeModel:
    """The quote-pick model (`complete(system, user, timeout_s=)`), answering by `mode`."""

    def __init__(self) -> None:
        self.mode = "ok"
        self.calls = 0

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        self.calls += 1
        if self.mode == "unavailable":
            raise ConnectionError("fake model: unavailable")
        if self.mode == "timeout":
            raise TimeoutError("fake model: no answer within the timeout")
        transcript = json.loads(user)["transcript"]
        if self.mode == "no-candidates":
            return json.dumps({"candidates": []})
        if self.mode == "no-verbatim":
            return json.dumps({"candidates": [{"text": "A sentence nobody in the room said.", "relevance": 5}]})
        found = units(transcript, max_sentences=1) or ([fallback(transcript)] if fallback(transcript) else [])
        return json.dumps({"candidates": [{"text": found[0].text, "relevance": 5}] if found else []})


def finals_after(sentences: list[str], audio_s: float) -> int:
    """How many finals the fixture engine has produced after `audio_s` seconds of live audio."""
    words = done = 0
    for text in sentences:
        n = len(text.split())
        if (words + n) / WORDS_PER_S > audio_s:
            break
        words += n
        done += 1
    return done


class StationClient:
    """The station page as the host sees it: taps, a live audio socket, and the offline buffer.
    `drop` makes the audio path unreachable (live socket and chunk upload; taps still reach the
    host); chunks spoken meanwhile wait in `buffered` and go up as late chunks on `restore`."""

    def __init__(self, http) -> None:
        self.http = http
        self.net_up = True
        self.cid: str | None = None
        self.seq = 0
        self.live_s = 0
        self.buffered: list[tuple[int, bytes]] = []
        self.frames: list[dict] = []
        self.last_status = 0

    def _frame(self, raw: str, n: int = 1) -> None:
        self.frames += [{"dir": "c2s", "json": {"type": raw}}] * n

    def tap(self, body: dict) -> int:
        self._frame("action")
        self.last_status = self.http.post("/station/actions", json=body).status_code
        return self.last_status

    def snapshot_station(self) -> dict:
        return self.http.get("/snapshot").json()["quote_wall"]["station"] or {}

    def start(self) -> None:
        status = self.tap({"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "start"}})
        station = self.snapshot_station()
        if status == 202 and station.get("recording") and station.get("contribution_id") != self.cid:
            self.cid, self.seq, self.live_s, self.buffered = station["contribution_id"], 0, 0, []

    def stop(self) -> None:
        if self.cid is not None and self.snapshot_station().get("recording"):
            self.tap({"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "stop"}})

    def speak(self, seconds: int) -> None:
        if self.cid is None:
            return                      # the start button was refused: the page records nothing
        if not self.net_up:
            for _ in range(seconds):
                self.buffered.append((self.seq, ONE_S))
                self.seq += 1
            return
        with self.http.websocket_connect(f"/station/audio?contribution={self.cid}") as ws:
            for _ in range(seconds):
                ws.send_bytes(struct.pack(">I", self.seq) + ONE_S)
                ws.receive_json()
                self.seq += 1
                self.live_s += 1
        self._frame("audio", seconds)

    def restore(self) -> None:
        self.net_up = True
        for seq, pcm in self.buffered:
            self.http.put(f"/station/contributions/{self.cid}/chunks/{seq}", content=pcm, headers=OCTET)
        self._frame("late-chunk", len(self.buffered))
        self.buffered = []

    def complete(self) -> int:
        """The end of the recording; the status of the host's answer (0: nothing to complete)."""
        if self.cid is None or self.buffered:
            return 0
        self._frame("complete")
        return self.http.post(f"/station/contributions/{self.cid}/complete", json={"count": self.seq}).status_code

    @property
    def offline(self) -> bool:
        return not self.net_up and (self.cid is not None)


class CuratorClient:
    """The curation page: the password form, then the list, and one change at a time."""

    def __init__(self, http, password: str) -> None:
        self.http, self.password = http, password
        self.auth = "login"
        self.items: list[dict] = []
        self.frames: list[dict] = []
        self._last: str | None = None

    def _call(self, method: str, path: str, password: str, **kw):
        return self.http.request(method, path, headers={"Authorization": f"Bearer {password}"}, **kw)

    def refresh(self) -> None:
        if self.auth == "listed":
            self.items = self._call("GET", "/curation/api/items", self.password).json()["items"]

    def open(self, password: str | None = None) -> None:
        self.frames.append({"dir": "c2s", "json": {"type": "list"}})
        reply = self._call("GET", "/curation/api/items", self.password if password is None else password)
        if reply.status_code == 200:
            self.auth, self.items = "listed", reply.json()["items"]
        else:
            self.auth, self.items = "denied", []

    def change(self, active: bool) -> None:
        if self.auth != "listed":
            return
        pool = [i for i in self.items if i["active"] is not active]
        target = self._last if (active and self._last) else (pool[0]["id"] if pool else None)
        if target is None:
            return
        self.frames.append({"dir": "c2s", "json": {"type": "change"}})
        self._call("POST", f"/curation/api/items/{target}/active", self.password, json={"active": active})
        self._last = target if not active else None
        self.refresh()
