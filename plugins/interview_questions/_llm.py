# CoThinker — interview-questions: minimal JSON-schema model-call helper
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `client.chat(...) -> ChatReply` shape `ctx.llm` is expected to carry
for this block, and the one-attempt JSON-schema call wrapper every
own-question module here calls through. Ported from the parts of the
archive's `workshop/bullets.py`/`gateway/infomaniak_chat.py` that
`call_json` needs (plan task E.3.12); the retry/backoff
machinery is dropped since every caller in this package already passes an
empty backoff tuple.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional


class ChatError(Exception):
    """The model was not reachable, or did not answer usably."""

    def __init__(self, message: str, *, status: Optional[int] = None, kind: str = "error") -> None:
        super().__init__(message)
        self.status = status
        self.kind = kind


@dataclass
class ChatReply:
    text: str
    usage: dict = field(default_factory=dict)
    latency_s: Optional[float] = None
    model: str = ""


def parse_first_json(content: Optional[str]) -> dict:
    """The JSON object out of an answer that may carry prose in front."""
    text = (content or "").strip()
    obj = None
    try:
        obj = json.loads(text)
    except ValueError:
        for i, ch in enumerate(text):
            if ch not in "{[":
                continue
            try:
                obj = json.loads(text[i:].strip())
            except ValueError:
                continue
            break
    if not isinstance(obj, dict):
        raise ChatError(f"no JSON object in an answer of {len(text)} characters", kind="format")
    return obj


def call_json(client, model_id: str, system: str, user: str, schema: dict, schema_name: str, *,
             max_tokens: int = 200, effort: Optional[str] = None) -> tuple:
    """(parsed JSON object or None, latency_s or None, outcome) -- outcome
    is "ok", "format" or "error"."""
    chat_kwargs = {"schema_name": schema_name, "max_tokens": max_tokens}
    if effort is not None:
        chat_kwargs["effort"] = effort
    try:
        reply = client.chat(model_id, system, user, schema, **chat_kwargs)
    except ChatError:
        return None, None, "error"
    try:
        obj = parse_first_json(reply.text)
    except ChatError:
        return None, reply.latency_s, "format"
    return obj, reply.latency_s, "ok"
