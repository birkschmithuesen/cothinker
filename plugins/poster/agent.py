# CoThinker — plugins/poster/agent.py: the compose-and-parse half of the poster block
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Turns a (system, user) prompt pair into one field of a JSON reply.

`Compose` is the seam the poster block calls through for its two text
turns (the title, the motif): a provider- and model-agnostic
`(system, user) -> raw reply text` callable, injected the same way
`plugins/image_generation`'s `Render` is -- choosing a text backend is a
separate concern, out of this block's scope. `make_block()`'s default
(`NO_TEXT_BACKEND`) always raises, so `run()` always returns `None` until a
caller injects a real `compose`; the poster block then falls back the way
the previous one-day application did (the motif falls back to the raw
prologue text, the title is simply left out of the strip)."""
from __future__ import annotations

import json
from typing import Callable, Optional

Compose = Callable[[str, str], str]  # (system, user) -> raw reply text


def no_text_backend(system: str, user: str) -> str:
    raise RuntimeError("no text backend wired for the poster block")


def run(compose: Compose, system: str, user: str, field: str) -> Optional[str]:
    """Calls `compose`, then pulls `field` out of its reply as one JSON
    object (`{"<field>": "..."}`, the shape every poster prompt asks for).
    Any failure -- the call raising, an unparsable reply, a missing or
    non-string field -- is reported as `None`, never raised."""
    try:
        reply = compose(system, user)
    except Exception:  # noqa: BLE001 -- a text backend failure is reported, never raised
        return None
    try:
        obj = json.loads(reply)
    except (TypeError, ValueError):
        return None
    if not isinstance(obj, dict):
        return None
    value = obj.get(field)
    return value if isinstance(value, str) else None
