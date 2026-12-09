# CoThinker — fixture scenario `quote_wall` (issue #380): invented data only
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Five frames: an idle station with one poster; a group speaking (ticker);
their poster published in front; the older poster deactivated by staff; the
speaking-time budget used up (station paused). Times anchored to `now`."""
from __future__ import annotations

import time
from datetime import datetime, timezone

from surfaces.contract.fixtures import Frame
from surfaces.contract.models import StageMain, StageStateSnapshot
from surfaces.contract.quote_wall import (QuotePoster, QuoteWallIntent, QuoteWallSnapshot, StationPoster,
                                          StationQuestion, StationState, TickerLine)

QUESTIONS = [StationQuestion(id="q1", text="What should this place keep?"),
             StationQuestion(id="q2", text="What would you change here first?"),
             StationQuestion(id="q3", text="Who is missing from this place?")]
OLD = QuotePoster(id="quote-c-1765280000000-1", quote="We met here every summer as children.",
                  crew="Night Owls", question_id="q1", question=QUESTIONS[0].text,
                  published_at="2026-12-09T09:56:30Z")
NEW = QuotePoster(id="quote-c-1765280300000-2", quote="The lake should stay open for everyone.",
                  crew="Blue Herons", question_id="q1", question=QUESTIONS[0].text,
                  published_at="2026-12-09T10:03:10Z")


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_frames(now: float | None = None) -> list[Frame]:
    now = time.time() if now is None else now
    t0 = _iso(now)

    def frame(delay_s: float, qw: QuoteWallSnapshot) -> Frame:
        snap = StageStateSnapshot(version=7, updated=t0, mirror="", main=StageMain(id="M0", markdown="", set_at=t0),
                                  parked=0, age_visible_after_s=20, follow_up_after_s=300, quote_wall=qw)
        return Frame(delay_s=delay_s, snapshot=snap, view_intents=[QuoteWallIntent(**qw.model_dump())])

    idle = StationState(phase="choose", questions=QUESTIONS)
    speaking = idle.model_copy(update={"phase": "speak", "question_id": "q1", "crew": "Blue Herons",
                                       "contribution_id": "c-1765280300000-2", "recording": True,
                                       "started_at": now + 1.0})
    ticker = [TickerLine(text="We used to swim here before school.", at=_iso(now + 4.0)),
              TickerLine(text="The lake should stay open for everyone.", at=_iso(now + 7.0))]
    poster = speaking.model_copy(update={"phase": "poster", "recording": False, "poster_state": "ready",
                                         "poster": StationPoster(quote=NEW.quote, crew=NEW.crew,
                                                                 question=NEW.question)})
    paused = idle.model_copy(update={"paused": True, "paused_reason": "quota"})
    return [
        frame(0.5, QuoteWallSnapshot(station=idle, posters=[OLD])),
        frame(1.0, QuoteWallSnapshot(station=speaking, ticker=ticker, posters=[OLD])),
        frame(1.0, QuoteWallSnapshot(station=poster, ticker=ticker, posters=[NEW, OLD])),
        frame(1.0, QuoteWallSnapshot(station=poster, ticker=ticker, posters=[NEW])),
        frame(1.0, QuoteWallSnapshot(station=paused, posters=[NEW])),
    ]
