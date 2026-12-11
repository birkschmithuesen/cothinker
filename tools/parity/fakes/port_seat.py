# tools/parity/fakes/port_seat.py
"""Wire clients for the port's websocket (design section 6.1): seats without a browser and the
desk's own desk_control frames."""
from __future__ import annotations

import json
import threading
import time

from websockets.sync.client import connect

SILENCE_20MS = b"\x00\x00" * 320


class _Wire:
    def __init__(self, url: str) -> None:
        self._ws = connect(url, open_timeout=5)
        self._frames: list[dict] = []
        self._lock = threading.Lock()
        self._closed = threading.Event()
        self._reader = threading.Thread(target=self._read, name="parity-wire-read", daemon=True)
        self._reader.start()

    def _read(self) -> None:
        try:
            for raw in self._ws:
                if isinstance(raw, bytes):
                    continue
                try:
                    obj = json.loads(raw)
                except ValueError:
                    obj = None
                with self._lock:
                    self._frames.append({"dir": "s2c", "json": obj})
        except Exception:  # noqa: BLE001 -- a closed socket ends the reader
            pass

    def send(self, obj: dict) -> None:
        with self._lock:
            self._frames.append({"dir": "c2s", "json": obj})
        self._ws.send(json.dumps(obj))

    def frames(self) -> list[dict]:
        with self._lock:
            out, self._frames = self._frames, []
        return out

    def close(self) -> None:
        self._closed.set()
        try:
            self._ws.close()
        finally:
            self._reader.join(5)


class PortSeat(_Wire):
    def __init__(self, url: str, seat: int, device: str) -> None:
        self._url, self.seat, self.device = url, seat, device
        self._pcm: threading.Thread | None = None
        self._mic = False

    def start(self, mic_allowed: bool) -> None:
        super().__init__(self._url)
        self.send({"type": "hello", "seat": self.seat, "device": self.device})
        self.set_mic(mic_allowed)

    def set_mic(self, allowed: bool) -> None:
        self._mic = allowed
        self.send({"type": "mic_permission", "allowed": allowed})
        if allowed and self._pcm is None:
            self._pcm = threading.Thread(target=self._stream, name="parity-seat-pcm", daemon=True)
            self._pcm.start()

    def _stream(self) -> None:
        while not self._closed.is_set():
            if self._mic:
                try:
                    self._ws.send(SILENCE_20MS)
                except Exception:  # noqa: BLE001
                    return
            time.sleep(0.02)

    def close(self) -> None:
        super().close()
        if self._pcm is not None:
            self._pcm.join(5)


class PortDesk(_Wire):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.send({"type": "hello", "client": "desk"})

    def control(self, action: str, **kw) -> dict | None:
        with self._lock:
            start = len(self._frames)
        self.send({"type": "desk_control", "action": action, **kw})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with self._lock:
                for f in self._frames[start:]:
                    j = f["json"] or {}
                    if j.get("type") == "desk_control_result" and j.get("action") == action:
                        return j
            time.sleep(0.05)
        return None
