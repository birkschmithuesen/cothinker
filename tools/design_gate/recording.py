# CoThinker — design gate: read a recorded reference run (issue #382, shared with #381, #383)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A reference run records every poll of the previous pages in `behaviour.jsonl`, one JSON row
per poll (checkpoint, source, kind, data). This module only reads it; what a surface makes of
the bodies is the surface's business."""
from __future__ import annotations

import json
from pathlib import Path

CUE_SOURCE = "cue.json"


def load_recording(path: Path) -> dict:
    """{checkpoint: {source: body}}: the last poll of each source at each checkpoint."""
    out: dict = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") == "poll":
            out.setdefault(str(row.get("checkpoint")), {})[str(row.get("source"))] = row.get("data")
    return out


def recorded_checkpoints(rec: dict) -> list[str]:
    """The checkpoints proper: those with a cue poll. Rows with a wall state alone are samples
    taken while a transition ran."""
    return [cp for cp, bodies in rec.items() if CUE_SOURCE in bodies]


def checkpoint_clock_ms(wall_state):
    """The recorded server clock in ms (the previous server wrote seconds)."""
    at = wall_state.get("generated_at") if isinstance(wall_state, dict) else None
    if isinstance(at, bool) or not isinstance(at, (int, float)):
        return None
    return round(at * 1000) if at < 1e11 else round(at)
