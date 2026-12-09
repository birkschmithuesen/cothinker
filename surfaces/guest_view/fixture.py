# CoThinker — surfaces/guest_view/fixture.py: a fixture file as the page source (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Loads a JSON fixture (release records, a phase list, poster files) into the
two callables the router takes; used by the standalone launcher, the design gate
and the tests."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from shared.surface import ViewIntent


def load(path: Path, phase: str | None = None) -> tuple[Callable[[], list[ViewIntent]], Callable[[str], bytes | None]]:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    items = [ViewIntent(id=f"release:{r['table']}", block="release", kind="artefact", audience="room",
                        payload={"target": "guest-view", "released": r}) for r in data.get("releases") or []]
    current = phase if phase is not None else data.get("phase")
    if current is not None:
        items.append(ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                                payload={"current": current,
                                         "phases": [{"id": p, "titles": {}} for p in data.get("phases") or []]}))
    posters = data.get("posters") or {}

    def poster_source(nn: str) -> bytes | None:
        rel = posters.get(nn)
        if not rel:
            return None
        try:
            return (path.parent / rel).read_bytes()
        except OSError:
            return None

    return (lambda: list(items)), poster_source
