# CoThinker — tests for surfaces/quote_wall/chunks.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_chunks.py"""
from __future__ import annotations

import struct

import pytest

from surfaces.quote_wall.chunks import CHUNK_BYTES, ChunkLedger, parse_frame, seconds_of


def pcm(seq: int, n: int = CHUNK_BYTES) -> bytes:
    return bytes([seq % 256]) * n


def test_a_full_chunk_is_one_second():
    assert seconds_of(pcm(0)) == 1.0


def test_a_frame_is_a_big_endian_seq_and_its_pcm():
    assert parse_frame(struct.pack(">I", 7) + pcm(7, 4)) == (7, pcm(7, 4))


def test_a_frame_without_pcm_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 7))


def test_an_odd_length_chunk_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 1) + b"\x00\x01\x02")


def test_a_chunk_larger_than_one_second_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 1) + pcm(1, CHUNK_BYTES + 2))


def test_a_repeated_seq_is_not_new():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=True)
    assert ledger.add(0, pcm(0), keep=True) is False


def test_missing_names_every_absent_seq_below_the_count():
    ledger = ChunkLedger()
    for seq in (0, 2):
        ledger.add(seq, pcm(seq), keep=False)
    assert ledger.missing(4) == [1, 3]


def test_contiguous_counts_the_prefix():
    ledger = ChunkLedger()
    for seq in (0, 1, 3):
        ledger.add(seq, pcm(seq), keep=False)
    assert ledger.contiguous() == 2


def test_kept_chunks_come_back_in_seq_order_whatever_the_arrival_order():
    ledger = ChunkLedger()
    for seq in (5, 3, 4):
        ledger.add(seq, pcm(seq), keep=True)
    assert [c[0] for c in ledger.kept_in_order()] == [3, 4, 5]


def test_live_chunks_are_recorded_but_not_kept():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=False)
    assert (ledger.has(0), ledger.kept_in_order()) == (True, [])


def test_forget_audio_drops_every_kept_buffer():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=True)
    ledger.forget_audio()
    assert ledger.kept_in_order() == []
