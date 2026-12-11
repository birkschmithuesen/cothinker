# CoThinker — surfaces/quote_wall/chunks.py: numbered one-second audio chunks, in memory only (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A contribution's audio is a run of numbered chunks: 1.0 s = 32 000 bytes of
s16le mono 16 kHz, `seq` from 0 (design spec Q18). The ledger remembers which
seqs arrived; it keeps the PCM only of chunks that still need transcribing
(late uploads) and forgets it on demand. Nothing here touches a file."""
from __future__ import annotations

import struct

CHUNK_BYTES = 32000
MAX_CHUNKS = 600
_SEQ = struct.Struct(">I")


def seconds_of(pcm: bytes) -> float:
    return len(pcm) / CHUNK_BYTES


def check_chunk(seq: int, pcm: bytes) -> None:
    if not 0 <= seq < MAX_CHUNKS:
        raise ValueError("seq out of range")
    if not pcm or len(pcm) > CHUNK_BYTES or len(pcm) % 2:
        raise ValueError("a chunk is 2..32000 bytes of whole 16-bit samples")


def parse_frame(message: bytes) -> tuple[int, bytes]:
    if len(message) <= _SEQ.size:
        raise ValueError("frame carries no audio")
    seq = _SEQ.unpack_from(message)[0]
    pcm = bytes(message[_SEQ.size:])
    check_chunk(seq, pcm)
    return seq, pcm


class ChunkLedger:
    def __init__(self) -> None:
        self._seen: set[int] = set()
        self._kept: dict[int, bytes] = {}

    def add(self, seq: int, pcm: bytes, *, keep: bool) -> bool:
        check_chunk(seq, pcm)
        if seq in self._seen:
            return False
        self._seen.add(seq)
        if keep:
            self._kept[seq] = bytes(pcm)
        return True

    def has(self, seq: int) -> bool:
        return seq in self._seen

    def contiguous(self) -> int:
        k = 0
        while k in self._seen:
            k += 1
        return k

    def missing(self, count: int) -> list[int]:
        return [s for s in range(count) if s not in self._seen]

    def kept_in_order(self, below: int | None = None) -> list[bytes]:
        return [self._kept[s] for s in sorted(self._kept) if below is None or s < below]

    def forget_audio(self) -> None:
        self._kept.clear()
