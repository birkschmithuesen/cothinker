# CoThinker — surfaces/contract/quote_wall.py: the quote wall's snapshot and push models (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`StageStateSnapshot.quote_wall` and the `quote_wall` view intent (design
spec Q11, S§4.10). The host pushes the FULL state on every change, so a page
never merges and loses nothing if one push is dropped."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TICKER_MAX = 6
POSTERS_MAX = 50


class StationQuestion(BaseModel):
    id: str = Field(description="The question's id.", examples=["q1"])
    text: str = Field(description="The question as shown.", examples=["What should this place keep?"])


class StationPoster(BaseModel):
    quote: str = Field(description="The picked verbatim quote.", examples=["The lake should stay open for everyone."])
    crew: str = Field(description="The crew name the group typed.", examples=["Blue Herons"])
    question: str = Field(description="The question the group answered.", examples=["What should this place keep?"])


class StationState(BaseModel):
    """The `quote-station` block's `station:state` payload."""

    phase: Literal["choose", "name", "speak", "poster", "done"] = Field(examples=["speak"])
    questions: list[StationQuestion] = Field(description="The configured questions, in order.")
    question_id: str | None = Field(default=None, description="The chosen question; `None` before the choice.", examples=["q1"])
    crew: str = Field(default="", description="The crew name; empty before it is typed.", examples=["Blue Herons"])
    crew_max_chars: int = Field(default=24, description="Longest accepted crew name.", examples=[24])
    contribution_id: str | None = Field(default=None, description="The current recording's contribution.", examples=["c-1765280000000-1"])
    recording: bool = Field(default=False, description="True while the microphone is open.", examples=[True])
    speak_s: int = Field(default=180, description="Speaking-time limit in seconds.", examples=[180])
    started_at: float | None = Field(default=None, description="Epoch seconds the recording started.", examples=[1765280000.0])
    paused: bool = Field(default=False, description="True when no new recording may start.", examples=[False])
    paused_reason: Literal["quota", "closed"] | None = Field(default=None, examples=[None])
    poster_state: Literal["none", "pending", "ready", "no_quote"] = Field(default="none", examples=["ready"])
    poster: StationPoster | None = Field(default=None, description="The group's poster once ready.")


class TickerLine(BaseModel):
    text: str = Field(description="One final line of the current contribution.", examples=["We met here every summer as children."])
    at: str = Field(description="ISO-8601 UTC time of the line.", examples=["2026-12-09T10:00:05Z"])


class QuotePoster(BaseModel):
    id: str = Field(description="The published item id.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(examples=["The lake should stay open for everyone."])
    crew: str = Field(examples=["Blue Herons"])
    question_id: str = Field(examples=["q1"])
    question: str = Field(examples=["What should this place keep?"])
    published_at: str = Field(description="ISO-8601 UTC.", examples=["2026-12-09T10:03:10Z"])


class QuoteWallSnapshot(BaseModel):
    station: StationState | None = Field(default=None, description="The station; `None` before the host started it.")
    ticker: list[TickerLine] = Field(default=[], max_length=TICKER_MAX,   # pydantic copies list defaults
                                     description="Finals of the current contribution, oldest first.")
    posters: list[QuotePoster] = Field(default=[], max_length=POSTERS_MAX,
                                       description="Active quotes, newest first.")


class QuoteWallIntent(QuoteWallSnapshot):
    """`quote_wall:room`: the full quote-wall state, pushed on every change."""

    kind: Literal["quote_wall"] = "quote_wall"
    id: str = Field(default="quote_wall:room", description="Identity a user action refers back to.", examples=["quote_wall:room"])
