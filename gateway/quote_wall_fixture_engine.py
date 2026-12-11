# CoThinker — gateway/quote_wall_fixture_engine.py: a scripted STT engine for fixture mode (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A stand-in engine with the surface `shared/stt_inprocess.py` expects
(`async start/send_pcm/close`, async `events()`). It "hears" the sentences of
reference texts in proportion to the audio it receives (`words_per_s`), so a
page author or a test gets realistic finals with no key and no network
(design spec Q26). Chosen only by the host flag `--fixture-engine`, never as
a fallback (ADR 0028); the host says so loudly at start (S§9 R4)."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable, Sequence

from shared.speechmatics import BYTES_PER_S, SttEvent


def load_sentences(paths: Sequence[Path]) -> list[str]:
    """One sentence per non-empty line, files in the given order."""
    out: list[str] = []
    for path in paths:
        out += [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not out:
        raise ValueError("fixture engine: the reference texts hold no sentence")
    return out


class FixtureEngine:
    def __init__(self, sentences: Sequence[str], *, words_per_s: float = 2.5) -> None:
        self._sentences, self._wps = list(sentences), float(words_per_s)
        self._audio_s = 0.0
        self._next = 0
        self._words = 0
        self._q: asyncio.Queue = asyncio.Queue()

    async def start(self) -> None:
        self._q = asyncio.Queue()

    async def send_pcm(self, chunk: bytes) -> None:
        self._audio_s += len(chunk) / BYTES_PER_S
        while self._next < len(self._sentences):
            text = self._sentences[self._next]
            n = len(text.split())
            if (self._words + n) / self._wps > self._audio_s:
                return
            start = self._words / self._wps
            self._words += n
            self._next += 1
            end = self._words / self._wps
            await self._q.put(SttEvent(kind="final", text=text, speaker_label="S1", start_s=start, end_s=end,
                                       msg_id=f"f{self._next}"))
            await self._q.put(SttEvent(kind="eou", text="", speaker_label="S1", start_s=end, end_s=end,
                                       msg_id=f"e{self._next}"))

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self) -> None:
        await self._q.put(None)


def fixture_engine_for(sentences: Sequence[str], *, words_per_s: float = 2.5) -> Callable:
    """The engine seam of `shared.stt.open_stt` (a callable of `speakers`): a fresh engine per session."""
    def make(speakers):
        return FixtureEngine(sentences, words_per_s=words_per_s)
    return make
