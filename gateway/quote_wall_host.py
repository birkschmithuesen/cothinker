# CoThinker — gateway/quote_wall_host.py: the quote wall's host process (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The composition root of the quote wall (design spec Q8, S§4.11).

One `SessionRuntime` over the `quote-wall` template (blocks `quote-station`,
`quote-pick`, `release` in items mode); the contract app (`/snapshot`,
`/events`) fed by `QuoteWallPlayer`; the station's actions and live audio;
the routers of the chains (upload, curation, feed); the pages under `/pages/`.
Audio lives only in memory (ChunkLedger, STT sessions); the data dir holds
`results.sqlite3`, `quota.json` (with its `quota.json.bak` last-good copy),
`events.jsonl` and the runtime's `station/`.

    python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR [--fixture-engine REF.txt ...]
    python3 -m gateway.quote_wall_host check DIR
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gateway.block_host_wiring import default_llm_for, template_path_for
from gateway.quote_wall_config import QuoteWallConfig, QuoteWallConfigError, check, curation_password, from_instance
from gateway.quote_wall_fixture_engine import fixture_engine_for, load_sentences
from shared.events import EventLog
from shared.instance import InstanceError, load as load_instance
from shared.results_store import ResultsStore, iso_utc
from shared.retention import retention_loop
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.speaking_quota import SpeakingQuota, budget_from_hours
from shared.stack_config import STT_ENGINE_REQUIRED
from shared.stt import SttConfig, open_stt
from shared.surface import UserAction as CoreAction, ViewIntent as CoreIntent
from shared.templates import load_template
from surfaces.contract.app import create_app
from surfaces.contract.models import StageMain, StageStateSnapshot, StatusIntent, UserAction
from surfaces.contract.quote_wall import (TICKER_MAX, QuotePoster, QuoteWallIntent, QuoteWallSnapshot,
                                          StationState, TickerLine)
from surfaces.quote_wall.chunks import parse_frame, seconds_of
from surfaces.quote_wall.curation import create_curation_router
from surfaces.quote_wall.feed import create_feed_app
from surfaces.quote_wall.late import transcribe_late
from surfaces.quote_wall.upload import ContributionClosed, MemoryUploadSink, create_upload_router

HOST_ID = "quote-wall-host"
STATION = "quote-station"
REPO = Path(__file__).resolve().parents[1]
STATION_PAGES = REPO / "surfaces" / "quote_wall" / "static"
ROOM_PAGES = REPO / "surfaces" / "room_display"
CAPTURE_DIR = REPO / "surfaces" / "inscribe_workshop" / "static"
CAPTURE_FILES = ("audio-worklet.js", "pcm.js", "vad.js", "gain-calibration.js")   # M:P4, reused unchanged
STATION_ACTIONS = frozenset({("station:question", "choose"), ("station:crew", "edit"),
                             ("station:record", "tap"), ("station:next", "tap")})
STT_KEY_ENV = STT_ENGINE_REQUIRED[SttConfig(transport="inprocess", url="").engine][0]
TICK_S = 1.0
FLUSH_TIMEOUT_S = 10.0
API_PATHS = ("/snapshot", "/events")                 # R2: the API a page on another origin may call
API_PREFIXES = ("/station/", "/curation/api/")
WS_POLICY_VIOLATION = 1008

log = logging.getLogger("quote_wall_host")


class _ApiCors:
    """R2 (review round 1): Starlette's `CORSMiddleware` with exactly
    `api_cors_origins`, applied to the page API only. `/feed` keeps its own
    sub-app middleware over `feed_cors_origins`; static pages get none."""

    def __init__(self, app, origins: Sequence[str]) -> None:
        self._plain = app
        self._cors = CORSMiddleware(app, allow_origins=list(origins), allow_methods=["GET", "POST", "PUT"],
                                    allow_headers=["Content-Type", "Authorization"], allow_credentials=False)

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if scope["type"] == "http" and (path in API_PATHS or path.startswith(API_PREFIXES)):
            await self._cors(scope, receive, send)
        else:
            await self._plain(scope, receive, send)


def origin_allowed(origin: Optional[str], host: Optional[str], allowed: Sequence[str]) -> bool:
    """WebSocket `Origin` rule (R2): absent (not a browser), the host's own
    origin, or listed in `api_cors_origins`."""
    if not origin:
        return True
    return origin in allowed or (host is not None and urlsplit(origin).netloc == host)


class MissingSttKey(Exception):
    """No STT key and no fixture engine: the host never falls back (ADR 0028)."""


class StationPaused(Exception):
    pass


class QuoteWallPlayer:
    """The contract app's player (`surfaces/contract/app.py:112-227`): the
    latest snapshot plus the SSE fan-out. `publish` is safe from any thread."""

    def __init__(self, snapshot: StageStateSnapshot) -> None:
        self.snapshot = snapshot
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    async def run(self) -> None:
        self._loop = asyncio.get_running_loop()
        await asyncio.Event().wait()

    def publish(self, intent) -> None:
        loop = self._loop
        if loop is None:
            return
        for queue in list(self._subscribers):
            loop.call_soon_threadsafe(queue.put_nowait, intent)


class _ClosableSink(MemoryUploadSink):
    """The reference sink, refusing every write once the host has closed (Q23)."""

    def __init__(self, host: "QuoteWallHost", **kwargs) -> None:
        super().__init__(**kwargs)
        self._host = host

    def live(self, cid: str, seq: int, pcm: bytes) -> bool:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().live(cid, seq, pcm)

    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().put_chunk(cid, seq, pcm)

    def complete(self, cid: str, count: int) -> list[int]:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().complete(cid, count)


class QuoteWallHost:
    def __init__(self, cfg: QuoteWallConfig, *, data_dir: Path, stt_engine: Optional[Callable],
                 llm_for: Callable[[str], object], clock: Callable[[], float] = time.time) -> None:
        self.cfg, self.clock = cfg, clock
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.closed = False
        self._stt_engine = stt_engine
        self._stt_key = None if stt_engine is not None else os.environ.get(STT_KEY_ENV)
        self._blocks_lock = threading.RLock()
        self._lock = threading.RLock()
        self._station: Optional[dict] = None
        self._ticker: list[TickerLine] = []
        self._current: Optional[str] = None
        self._open: dict[str, dict] = {}
        self.events = EventLog(self.data_dir / "events.jsonl")
        self.store = ResultsStore(self.data_dir / "results.sqlite3")
        self.quota = SpeakingQuota(self.data_dir / "quota.json", budget_from_hours(cfg.quota_hours),
                                   on_warn=self._on_quota_warning)
        self._quota_state = self.quota.state()
        self.player = QuoteWallPlayer(self._snapshot(self._wall()))
        self.sink = _ClosableSink(self, on_chunk=self._on_chunk, on_complete=self._on_complete)
        self.runtime = SessionRuntime(RuntimeConfig(
            template=load_template(template_path_for("quote-wall")), session_dir=self.data_dir / "station",
            instance=cfg.instance, language=cfg.language, llm_for=llm_for, sink=self._on_intent,
            trace=lambda event, fields: self.events.record(event, **dict(fields)),
            clock=clock, log=log.info,
            block_configs={"release": {"store": str(self.data_dir / "results.sqlite3")}}))
        self.runtime.on_output(self._on_output)
        with self._blocks_lock:
            self.runtime.start()
        self._tell_station({"quota": self._quota_payload()})

    # -- the wall ---------------------------------------------------------------
    def _wall(self) -> QuoteWallSnapshot:
        items = [] if self.closed else self.store.items(kind="quote", active_only=True)
        posters = [QuotePoster(id=i["id"], quote=i["payload"]["quote"], crew=i["payload"].get("crew", ""),
                               question_id=i["payload"].get("question_id", ""),
                               question=i["payload"].get("question", ""), published_at=iso_utc(i["published_at"]))
                   for i in items[: self.cfg.wall_posters_max]]
        station = StationState.model_validate(self._station) if self._station else None
        return QuoteWallSnapshot(station=station, ticker=self._ticker[-TICKER_MAX:], posters=posters)

    def _snapshot(self, wall: QuoteWallSnapshot) -> StageStateSnapshot:
        now = iso_utc(int(self.clock() * 1000))
        return StageStateSnapshot(version=7, updated=now, mirror="", main=StageMain(id="quote-wall", markdown="",
                                                                                   set_at=now),
                                  parked=0, age_visible_after_s=20, follow_up_after_s=300, quote_wall=wall)

    def push(self) -> None:
        wall = self._wall()
        self.player.snapshot = self._snapshot(wall)
        self.player.publish(QuoteWallIntent(**wall.model_dump()))

    def _on_intent(self, intent: CoreIntent) -> None:
        if intent.id == "station:state":
            self._station = dict(intent.payload)
            self.push()
        elif intent.id.startswith("release:item:"):
            self.push()

    # -- blocks -------------------------------------------------------------------
    def _tell_station(self, payload: Mapping) -> None:
        with self._blocks_lock:
            self.runtime.dispatch("block_output", {"from": HOST_ID, **payload})

    def _on_output(self, payload: Mapping) -> None:
        if payload.get("from") != STATION:
            return
        if "advance" in payload:
            self.runtime.advance(str(payload["advance"]), STATION)
        recording = payload.get("recording")
        if isinstance(recording, Mapping) and recording.get("op") == "start":
            self._open_contribution(dict(recording))

    def act(self, action) -> None:
        if (action.intent_id, action.kind) not in STATION_ACTIONS:
            raise ValueError(f"not a station action: {action.intent_id} {action.kind}")
        if self.closed:
            raise StationPaused()
        if action.kind == "choose":
            payload = {"option": action.option}
        elif action.kind == "edit":
            payload = {"text": action.text}
        else:
            payload = dict(action.payload or {})
        if action.intent_id == "station:record" and payload.get("op") == "start" and not self.quota.may_start():
            raise StationPaused()
        with self._blocks_lock:
            self.runtime.act(CoreAction(intent_id=action.intent_id, kind=action.kind, person="station",
                                        payload=payload, at=self.clock()))

    def curate(self, item_id: str, active: bool) -> Optional[dict]:
        if self.closed or self.store.get(item_id) is None:
            return None
        with self._blocks_lock:
            self.runtime.act(CoreAction(intent_id="release:item", kind="accept" if active else "reject",
                                        person="curation", payload={"item": item_id}, at=self.clock()))
        return self.store.get(item_id)

    def tick(self) -> None:
        if not self.closed:
            with self._blocks_lock:
                self.runtime.tick()

    # -- audio ----------------------------------------------------------------------
    def _open_session(self):
        return open_stt(SttConfig(transport="inprocess", url="", language=self.cfg.language,
                                  api_key=self._stt_key), engine_factory=self._stt_engine)   # open_stt's existing keyword

    def _open_contribution(self, meta: dict) -> None:
        cid = meta["contribution_id"]
        with self._lock:
            self.sink.open(cid)
            self._current, self._ticker = cid, []
            entry = {"meta": meta, "finals": [], "session": None, "reader": None}
            self._open[cid] = entry
        try:
            session = self._open_session()
        except Exception as exc:  # noqa: BLE001 -- no live text, the late path still works
            log.error("quote wall: live STT session failed to open: %s", type(exc).__name__)
            self.events.record("stt_open_failed", kind=type(exc).__name__[:32])
            return
        entry["session"] = session
        entry["reader"] = threading.Thread(target=self._read_finals, args=(cid, session), daemon=True,
                                           name=f"stt-{cid}")
        entry["reader"].start()

    def _read_finals(self, cid: str, session) -> None:
        for ev in session.events():
            text = (ev.text or "").strip()
            if ev.type != "final" or not text:
                continue
            with self._lock:
                entry = self._open.get(cid)
                if entry is not None:
                    entry["finals"].append(text)
                if self._current == cid:
                    line = TickerLine(text=text, at=iso_utc(int(self.clock() * 1000)))
                    self._ticker = (self._ticker + [line])[-TICKER_MAX:]
            self.push()

    def live_chunk(self, cid: str, seq: int, pcm: bytes) -> None:
        if self.sink.live(cid, seq, pcm):
            entry = self._open.get(cid)
            if entry is not None and entry["session"] is not None:
                entry["session"].send_pcm(pcm)

    def _quota_payload(self) -> dict:
        return {"state": self.quota.state(), "used_s": self.quota.used_s, "budget_s": self.quota.budget_s}

    def _on_chunk(self, cid: str, seq: int, pcm: bytes) -> None:
        state = self.quota.add(seconds_of(pcm))
        if state != self._quota_state:
            self._quota_state = state
            self._tell_station({"quota": self._quota_payload()})

    def _on_quota_warning(self, used_s: float, budget_s: float) -> None:
        self.events.record("quota_warning", duration_s=round(used_s, 1), count=int(budget_s))
        self.player.publish(StatusIntent(id="quota:warning", severity="warning",
                                         text=f"Speaking time: {round(100 * used_s / budget_s)} % of the budget used."))

    def _on_complete(self, cid: str, count: int, late: list[bytes]) -> None:
        self._tell_station({"contribution_closed": {"contribution_id": cid}})
        threading.Thread(target=self._finish, args=(cid, late), daemon=True, name=f"finish-{cid}").start()

    def _finish(self, cid: str, late: list[bytes]) -> None:
        with self._lock:
            entry = self._open.pop(cid, None)
        if entry is None:
            return
        flushed: list[str] = []
        session = entry["session"]
        if session is not None:
            try:
                flushed = [ev.text.strip() for ev in session.flush(FLUSH_TIMEOUT_S)
                           if ev.type == "final" and (ev.text or "").strip()]
            finally:
                session.close()
                entry["reader"].join(5.0)
        late_texts: list[str] = []
        if late:
            try:
                late_texts = transcribe_late(late, self._open_session, pace=self.cfg.late_pace)
            except Exception as exc:  # noqa: BLE001 -- keep the live text, never the audio
                log.error("quote wall: late transcription failed: %s", type(exc).__name__)
                self.events.record("late_stt_failed", kind=type(exc).__name__[:32])
        if self.closed:
            return
        meta = entry["meta"]
        transcript = " ".join(entry["finals"] + flushed + late_texts)
        self.store.add_contribution(contribution_id=cid, question_id=meta["question_id"], crew=meta["crew"],
                                    transcript=transcript, late=bool(late), at_ms=int(self.clock() * 1000))
        self._tell_station({"contribution_ready": {
            "contribution_id": cid, "question_id": meta["question_id"], "question": meta["question"],
            "crew": meta["crew"], "language": self.cfg.language, "transcript": transcript, "late": bool(late)}})

    # -- retention and shutdown -------------------------------------------------------
    def close_for_good(self) -> None:
        """After the retention purge (Q23): nothing is accepted any more; the
        store is an empty schema again, so feed and curation answer empty lists."""
        self.closed = True
        ResultsStore(self.data_dir / "results.sqlite3")
        # The purge removed `station/`; `StateStore` creates its directory only
        # once (shared/modules.py:66-68), so the blocks' state dirs come back
        # empty before the `closed` dispatch writes the station's state.
        for ref in self.runtime.cfg.template.blocks:
            (self.data_dir / "station" / ".blocks" / ref.id).mkdir(parents=True, exist_ok=True)
        with self._lock:
            entries, self._open, self._ticker, self._current = list(self._open.values()), {}, [], None
        for entry in entries:
            if entry["session"] is not None:
                entry["session"].close()
        self._tell_station({"closed": {"reason": "closed"}})
        self.push()

    def stop(self) -> None:
        with self._lock:
            entries = list(self._open.values())
        for entry in entries:
            if entry["session"] is not None:
                entry["session"].close()
        self.runtime.stop()


def _file_route(path: Path) -> Callable[[], FileResponse]:
    def serve() -> FileResponse:
        return FileResponse(path, media_type="text/javascript")
    return serve


def create_host_app(cfg: QuoteWallConfig, *, data_dir: Path, stt_engine: Optional[Callable],
                    llm_for: Callable[[str], object] = default_llm_for, clock: Callable[[], float] = time.time,
                    today: Optional[Callable[[], date]] = None) -> FastAPI:
    if stt_engine is None and not os.environ.get(STT_KEY_ENV):
        raise MissingSttKey(STT_KEY_ENV)
    host = QuoteWallHost(cfg, data_dir=data_dir, stt_engine=stt_engine, llm_for=llm_for, clock=clock)
    app = create_app(player=host.player)
    app.state.host = host
    contract_lifespan = app.router.lifespan_context

    async def tick_loop() -> None:
        while True:
            await asyncio.sleep(TICK_S)
            await asyncio.to_thread(host.tick)

    def closing() -> None:
        # Before the purge deletes anything: a request between the deletion and
        # the flag would otherwise recreate a tableless results.sqlite3.
        host.closed = True

    def purged() -> None:
        # `closed` is already set (see `closing`); this restores an empty schema
        # so feed and curation answer empty lists instead of 500.
        threading.Thread(target=host.close_for_good, daemon=True, name="close-for-good").start()

    @asynccontextmanager
    async def lifespan(inner_app: FastAPI):
        async with contract_lifespan(inner_app):
            tasks = [asyncio.create_task(tick_loop()),
                     asyncio.create_task(retention_loop(host.data_dir, cfg.delete_after,
                                                        today=today or cfg.today, on_purged=purged,
                                                        before_purge=closing))]
            try:
                yield
            finally:
                for task in tasks:
                    task.cancel()
                host.stop()

    app.router.lifespan_context = lifespan

    @app.post("/station/actions", status_code=202, tags=["station"])
    def station_action(action: UserAction) -> dict:
        """A station tap (S§4.2): `ChooseAction`, `EditAction` or `TapAction` on a `station:*` intent."""
        try:
            host.act(action)
        except StationPaused:
            raise HTTPException(status_code=409, detail="paused") from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        return {"accepted": True}

    @app.websocket("/station/audio")
    async def station_audio(ws: WebSocket, contribution: str) -> None:
        await ws.accept()
        if not origin_allowed(ws.headers.get("origin"), ws.headers.get("host"), cfg.api_cors_origins):
            await ws.close(code=WS_POLICY_VIOLATION)      # R2: before any audio is read
            return
        if not host.sink.known(contribution):
            await ws.close(code=4404)
            return
        try:
            while True:
                message = await ws.receive_bytes()
                try:
                    seq, pcm = parse_frame(message)
                    await asyncio.to_thread(host.live_chunk, contribution, seq, pcm)
                except ValueError:
                    await ws.close(code=1003)
                    return
                except ContributionClosed:
                    await ws.close(code=4409)
                    return
                await ws.send_text(json.dumps({"type": "ack", "seq": seq}))
        except WebSocketDisconnect:
            return

    app.include_router(create_upload_router(host.sink))
    app.include_router(create_curation_router(list_items=lambda: [] if host.closed else host.store.items(kind="quote"),
                                              set_active=host.curate, password=curation_password(cfg)))
    app.mount("/feed", create_feed_app(host.store, cfg.feed_cors_origins))
    for name in CAPTURE_FILES:
        app.add_api_route(f"/pages/capture/{name}", _file_route(CAPTURE_DIR / name), include_in_schema=False)
    app.mount("/pages/station", StaticFiles(directory=STATION_PAGES), name="station-pages")
    app.mount("/pages/room", StaticFiles(directory=ROOM_PAGES), name="room-pages")
    if cfg.api_cors_origins:                       # empty: same-origin only, no middleware at all
        app.add_middleware(_ApiCors, origins=cfg.api_cors_origins)
    return app


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m gateway.quote_wall_host")
    sub = parser.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="run the quote wall host")
    serve.add_argument("--instance", required=True)
    serve.add_argument("--data-dir", required=True)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8090)
    serve.add_argument("--fixture-engine", nargs="+", metavar="REF_TXT",
                       help="scripted STT from reference texts (fixture mode, no key)")
    serve.add_argument("--words-per-s", type=float, default=2.5)
    checker = sub.add_parser("check", help="check an instance's quote wall keys")
    checker.add_argument("instance")
    args = parser.parse_args(argv)

    if args.cmd == "check":
        errs = check(Path(args.instance))
        print("\n".join(errs) if errs else "ok")
        return 1 if errs else 0
    try:
        cfg = from_instance(load_instance(Path(args.instance)))
    except (InstanceError, QuoteWallConfigError) as exc:
        print(exc, file=sys.stderr)
        return 1
    engine = None
    if args.fixture_engine:
        engine = fixture_engine_for(load_sentences([Path(p) for p in args.fixture_engine]),
                                    words_per_s=args.words_per_s)
        print("quote wall: FIXTURE ENGINE -- transcripts come from reference texts, not from speech",
              file=sys.stderr)
    try:
        app = create_host_app(cfg, data_dir=Path(args.data_dir), stt_engine=engine)
    except MissingSttKey as exc:
        print(f"quote wall: set {exc} (the STT key) or pass --fixture-engine", file=sys.stderr)
        return 2
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
