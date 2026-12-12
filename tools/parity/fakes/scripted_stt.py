# tools/parity/fakes/scripted_stt.py
"""A scripted in-process STT session for the port (design section 6.2). Like the reference rig's
fake STT server it releases words only as PCM actually arrives, so a blocked or suspended mic
yields no words on either build."""
from __future__ import annotations

import itertools
import queue
import threading
import time
from collections import deque
from dataclasses import replace
from typing import Sequence

from shared.stt import SttConfig, TranscriptEvent, run_stages

_END = object()
_turns = itertools.count(1)
DROP_MESSAGE = "parity: scripted STT stream dropped"


def _silence_expected_drop() -> None:
    """A scripted `stt drop` raises ConnectionError out of `events()` on purpose: it is the stream
    failure the scenario simulates, and the port's reader thread (`feed_finals`) lets it end the
    thread. That thread dump is therefore expected, not a failure of the run, and is not printed;
    every other exception in any thread still goes to the previous `threading.excepthook`."""
    if getattr(threading.excepthook, "parity_quiet_drop", False):
        return
    previous = threading.excepthook

    def hook(args) -> None:
        if args.exc_type is ConnectionError and str(args.exc_value) == DROP_MESSAGE:
            return
        previous(args)
    hook.parity_quiet_drop = True
    threading.excepthook = hook


class ScriptedSession:
    def __init__(self, cfg: SttConfig, nn: str, *, word_s: float = 0.22, bytes_per_s: int = 32000) -> None:
        self.state = "ok"
        self.nn = nn
        self._cfg = cfg
        self._word_bytes = max(1, int(word_s * bytes_per_s))
        self._q: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._utter: deque = deque()    # [words_left(list), words_done(list), speaker, turn_id, t0]
        self._pcm = 0
        self._failed = False
        self._log = lambda m: None

    def say(self, text: str, *, speaker: str | None = None, turn_id: str | None = None) -> None:
        with self._lock:
            self._utter.append([text.split(), [], speaker, turn_id or f"p{next(_turns)}", time.time()])

    def pending_words(self) -> int:
        with self._lock:
            return sum(len(u[0]) for u in self._utter)

    def _final(self, u) -> TranscriptEvent:
        ev = TranscriptEvent(type="final", text=" ".join(u[1]), speaker=u[2], turn_id=u[3],
                             t_start=u[4], t_end=time.time(), timestamp=time.time(),
                             recognizer_id=self._cfg.recognizer_id)
        return ev

    def _staged(self, ev: TranscriptEvent) -> list:
        return run_stages(self._cfg.stages, ev, self._log)

    def send_pcm(self, pcm16k: bytes) -> None:
        out = []
        with self._lock:
            self._pcm += len(pcm16k)
            while self._utter and self._pcm >= self._word_bytes:
                u = self._utter[0]
                if u[0]:
                    u[1].append(u[0].pop(0))
                    self._pcm -= self._word_bytes
                if not u[0]:
                    self._utter.popleft()
                    out.append(self._final(u))
            if not self._utter:
                self._pcm = 0
        for ev in out:
            for staged in self._staged(ev):
                self._q.put(staged)

    def flush(self, timeout_s: float = 2.0) -> list:
        with self._lock:
            pending, self._utter = list(self._utter), deque()
        finals = []
        for u in pending:
            u[1].extend(u[0])
            u[0] = []
            finals.extend(self._staged(self._final(u)))
        return finals

    def events(self):
        while True:
            item = self._q.get()
            if item is _END:
                if self._failed:
                    raise ConnectionError(DROP_MESSAGE)
                return
            yield item

    def drop(self) -> None:
        self.state, self._failed = "degraded", True
        self._q.put(_END)

    def restore(self) -> None:
        self.state, self._failed = "ok", False

    def close(self) -> None:
        self.state = "closed"
        self._q.put(_END)


class ScriptedStt:
    """`Room(open_stt=stt.open, stt_config=...)`: binds one session per table in open order."""

    def __init__(self, tables: Sequence[str], **kw) -> None:
        _silence_expected_drop()
        self._tables = [str(t) for t in tables]
        self._kw = kw
        self.by_table: dict[str, ScriptedSession] = {}

    def open(self, cfg: SttConfig) -> ScriptedSession:
        if len(self.by_table) >= len(self._tables):
            raise RuntimeError("more STT sessions opened than tables declared")
        nn = self._tables[len(self.by_table)]
        sess = ScriptedSession(replace(cfg), nn, **self._kw)
        self.by_table[nn] = sess
        return sess

    def say(self, nn: str, text: str, speaker: str | None = None) -> None:
        self.by_table[nn].say(text, speaker=speaker)
