# CoThinker — surfaces/contract/quote_curation.py: the curation API's wire models (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
from __future__ import annotations

from pydantic import BaseModel, Field


class CurationItem(BaseModel):
    id: str = Field(description="Published item id.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(description="The verbatim quote.", examples=["The lake should stay open for everyone."])
    crew: str = Field(description="Crew name (a pseudonym).", examples=["Blue Herons"])
    question_id: str = Field(description="Question id.", examples=["q1"])
    question: str = Field(description="Question text.", examples=["What should this place keep?"])
    published_at: str = Field(description="Went live, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])
    changed_at: str = Field(description="Last activation change, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])
    active: bool = Field(description="Shown on the wall and in the feed.", examples=[True])


class CurationList(BaseModel):
    items: list[CurationItem] = Field(description="Every published quote, newest first.")


class ActiveChange(BaseModel):
    active: bool = Field(description="True re-activates, False deactivates.", examples=[False])
