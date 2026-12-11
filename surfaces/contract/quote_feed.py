# CoThinker — surfaces/contract/quote_feed.py: the public quote feed's wire models (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Public, read-only JSON feed of active quotes for a website (ADR 0019 point 1).
`schema_version` rises only on an incompatible change; additive fields do not
raise it."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FeedQuote(BaseModel):
    id: str = Field(description="Stable id of the published quote.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(description="The verbatim quote, one or two sentences.",
                       examples=["The lake should stay open for everyone."])
    question_id: str = Field(description="Id of the question the group answered.", examples=["q1"])
    question: str = Field(description="The question text.", examples=["What should this place keep?"])
    crew: str = Field(description="The crew name the group typed (a pseudonym).", examples=["Blue Herons"])
    published_at: str = Field(description="When it went live, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])


class QuoteFeed(BaseModel):
    schema_version: Literal[1] = Field(description="Feed schema version.", examples=[1])
    generated_at: str = Field(description="When this answer was made, ISO-8601 UTC.",
                              examples=["2026-12-09T10:00:00Z"])
    quotes: list[FeedQuote] = Field(description="Active quotes, newest first.")
