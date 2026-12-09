# CoThinker — surfaces/guest_view/strings.py: the guest view's wording (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Wording of the results pages: `strings.json` next to this file is the neutral
default (no venue or event word); an instance overrides any key per language in
`content/guest-view/strings.json`. The instance file is re-read when it changes and a
broken edit keeps the last good copy, as the previous results server did."""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "strings.json"
DEFAULT = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
KEYS = tuple(DEFAULT["en"])
INSTANCE_REL = Path("content") / "guest-view" / "strings.json"


class Strings:
    def __init__(self, instance_root: Path | None) -> None:
        self._path = Path(instance_root) / INSTANCE_REL if instance_root else None
        self._mtime: float | None = None
        self._good: dict = {}

    def _instance(self) -> dict:
        if self._path is None:
            return {}
        try:
            mtime = self._path.stat().st_mtime
        except OSError:
            return self._good
        if mtime != self._mtime:
            self._mtime = mtime
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._good = data
            except (OSError, ValueError):
                pass
        return self._good

    def for_language(self, language: str) -> dict[str, str]:
        base = DEFAULT.get(language) or DEFAULT["en"]
        own = self._instance().get(language)
        own = own if isinstance(own, dict) else {}
        return {k: own[k] if isinstance(own.get(k), str) else base.get(k, DEFAULT["en"][k])
                for k in KEYS}
