# CoThinker — surfaces/quote_wall/upload.py: late upload of buffered audio chunks (issue #380, block 4)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Routes under `/station` (design spec §4.8). The sink decides what a chunk
means (the host counts it against the quota and transcribes it later);
`MemoryUploadSink` is the reference sink over `ChunkLedger`. A contribution
ends only through `complete` (design spec Q21). No route writes a file."""
from __future__ import annotations

import asyncio
import threading
from typing import Callable, Protocol

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from surfaces.contract.station_upload import ChunkAck, CompleteRequest, CompleteResult, MissingChunks
from surfaces.quote_wall.chunks import CHUNK_BYTES, ChunkLedger, check_chunk


class ContributionClosed(Exception):
    pass


class UploadSink(Protocol):
    def known(self, cid: str) -> bool: ...
    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool: ...
    def complete(self, cid: str, count: int) -> list[int]: ...


class MemoryUploadSink:
    def __init__(self, *, on_chunk: Callable[[str, int, bytes], None],
                 on_complete: Callable[[str, int, list[bytes]], None]) -> None:
        self._on_chunk, self._on_complete = on_chunk, on_complete
        self._ledgers: dict[str, ChunkLedger] = {}
        self._closed: set[str] = set()
        self._lock = threading.Lock()

    def open(self, cid: str) -> None:
        with self._lock:
            self._ledgers.setdefault(cid, ChunkLedger())

    def known(self, cid: str) -> bool:
        return cid in self._ledgers

    def live(self, cid: str, seq: int, pcm: bytes) -> bool:
        return self._add(cid, seq, pcm, keep=False)

    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool:
        return self._add(cid, seq, pcm, keep=True)

    def _add(self, cid: str, seq: int, pcm: bytes, *, keep: bool) -> bool:
        with self._lock:
            if cid in self._closed:
                raise ContributionClosed(cid)
            new = self._ledgers[cid].add(seq, pcm, keep=keep)
        if new:
            self._on_chunk(cid, seq, pcm)
        return new

    def complete(self, cid: str, count: int) -> list[int]:
        with self._lock:
            if cid in self._closed:
                raise ContributionClosed(cid)
            ledger = self._ledgers[cid]
            missing = ledger.missing(count)
            if missing:
                return missing
            self._closed.add(cid)
            late = ledger.kept_in_order(below=count)
            ledger.forget_audio()
        self._on_complete(cid, count, late)
        return []


def create_upload_router(sink: UploadSink) -> APIRouter:
    router = APIRouter(prefix="/station")

    @router.get("/health", status_code=204, tags=["station"])
    def health() -> Response:
        """Reachability probe of the offline buffer."""
        return Response(status_code=204)

    @router.put("/contributions/{cid}/chunks/{seq}", response_model=ChunkAck, tags=["station"])
    async def put_chunk(cid: str, seq: int, request: Request) -> ChunkAck:
        """One buffered chunk (raw s16le mono 16 kHz, at most 1 s). Idempotent."""
        pcm = await request.body()
        if len(pcm) > CHUNK_BYTES:
            raise HTTPException(status_code=413, detail="chunk larger than one second")
        if not sink.known(cid):
            raise HTTPException(status_code=404, detail="unknown contribution")
        try:
            check_chunk(seq, pcm)
            new = await asyncio.to_thread(sink.put_chunk, cid, seq, pcm)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except ContributionClosed:
            raise HTTPException(status_code=409, detail="contribution already complete") from None
        return ChunkAck(contribution_id=cid, seq=seq, duplicate=not new)

    @router.post("/contributions/{cid}/complete", status_code=202, response_model=CompleteResult,
                 responses={409: {"model": MissingChunks}}, tags=["station"])
    def complete(cid: str, body: CompleteRequest):
        """End of the recording: every chunk below `count` must be there."""
        if not sink.known(cid):
            raise HTTPException(status_code=404, detail="unknown contribution")
        try:
            missing = sink.complete(cid, body.count)
        except ContributionClosed:
            raise HTTPException(status_code=409, detail="contribution already complete") from None
        if missing:
            return JSONResponse(status_code=409, content=MissingChunks(missing=missing).model_dump())
        return CompleteResult(contribution_id=cid, count=body.count)

    return router
