# CoThinker — surfaces/contract/station_upload.py: late-upload wire models (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
from __future__ import annotations

from pydantic import BaseModel, Field

MAX_CHUNKS = 600


class ChunkAck(BaseModel):
    contribution_id: str = Field(description="The contribution.", examples=["c-1765280000000-1"])
    seq: int = Field(description="The chunk's number, from 0.", examples=[12])
    duplicate: bool = Field(description="True if the server already had this chunk.", examples=[False])


class CompleteRequest(BaseModel):
    count: int = Field(ge=0, le=MAX_CHUNKS, description="Number of chunks of the whole recording.", examples=[180])


class CompleteResult(BaseModel):
    contribution_id: str = Field(description="The contribution.", examples=["c-1765280000000-1"])
    count: int = Field(description="Accepted chunk count.", examples=[180])


class MissingChunks(BaseModel):
    missing: list[int] = Field(description="Seqs below `count` the server has not got.", examples=[[57, 58]])
