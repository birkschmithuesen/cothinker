# CoThinker — surfaces/quote_wall/feed.py: read-only JSON feed of active quotes (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`GET /v1/quotes` (mounted at `/feed` by the host). Read from the store on
every request, so a deactivation shows in the next answer; `max-age=2`
bounds a website's cache (design spec Q15). CORS lives on this sub-app
only, with the instance's allow-list."""
from __future__ import annotations

import time
from typing import Callable, Sequence

from fastapi import APIRouter, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from shared.results_store import ResultsStore, iso_utc
from surfaces.contract.quote_feed import FeedQuote, QuoteFeed

FEED_SCHEMA_VERSION = 1
CACHE_CONTROL = "public, max-age=2"


def create_feed_router(store: ResultsStore, *, clock: Callable[[], float] = time.time) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/quotes", response_model=QuoteFeed, tags=["feed"])
    def get_quotes(response: Response) -> QuoteFeed:
        """Active quotes, newest first."""
        response.headers["Cache-Control"] = CACHE_CONTROL
        quotes = []
        for item in store.items(kind="quote", active_only=True):
            p = item["payload"]
            quotes.append(FeedQuote(id=item["id"], quote=p["quote"], question_id=p["question_id"],
                                    question=p["question"], crew=p["crew"],
                                    published_at=iso_utc(item["published_at"])))
        return QuoteFeed(schema_version=FEED_SCHEMA_VERSION,
                         generated_at=iso_utc(int(clock() * 1000)), quotes=quotes)

    return router


def create_feed_app(store: ResultsStore, cors_origins: Sequence[str], *,
                    clock: Callable[[], float] = time.time) -> FastAPI:
    app = FastAPI(title="CoThinker quote feed", version=str(FEED_SCHEMA_VERSION))
    if cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(cors_origins),
                           allow_methods=["GET"], allow_headers=[], allow_credentials=False)
    app.include_router(create_feed_router(store, clock=clock))
    return app
