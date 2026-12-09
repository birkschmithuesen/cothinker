# CoThinker — surfaces/feedback_recorder/store.py (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The single writer of `<run>/feedback/`: one lock around "pick a free name, write it
atomically, append one index line" per upload, so phones that record in parallel never
collide on a file name or tear `index.jsonl` mid-line."""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

CONTENT_TYPE_EXT = {"audio/webm": "webm", "audio/mp4": "mp4", "audio/ogg": "ogg"}
DEFAULT_EXT = "webm"


def ext_for_content_type(content_type: str) -> str:
    """`audio/webm;codecs=opus` -> `webm`; an unknown or missing type falls back to
    `webm` rather than failing an upload over a header the browser controls."""
    base = (content_type or "").split(";", 1)[0].strip().lower()
    return CONTENT_TYPE_EXT.get(base, DEFAULT_EXT)


def file_stamp(ms: int) -> str:
    dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    return dt.strftime("%Y%m%d-%H%M%S") + f"-{ms % 1000:03d}"


def unique_path(dir_path: Path, base: str, ext: str) -> Path:
    path = dir_path / f"{base}.{ext}"
    i = 1
    while path.exists():
        path = dir_path / f"{base}-{i}.{ext}"
        i += 1
    return path


class FeedbackStore:
    def __init__(self, run_dir: str | Path) -> None:
        self.run_dir = Path(run_dir)
        self.feedback_dir = self.run_dir / "feedback"
        self.index_path = self.feedback_dir / "index.jsonl"
        self._lock = threading.Lock()

    def save(self, table: str, seat: str, content_type: str, body: bytes, received_at_ms: int) -> dict:
        ext = ext_for_content_type(content_type)
        table_dir = self.feedback_dir / f"tisch-{table}"
        with self._lock:
            table_dir.mkdir(parents=True, exist_ok=True)
            path = unique_path(table_dir, f"platz-{seat}-{file_stamp(received_at_ms)}", ext)
            tmp = path.with_name(f".{path.name}.tmp")
            tmp.write_bytes(body)
            os.replace(tmp, path)
            row = {"table": table, "seat": int(seat), "file": str(path.relative_to(self.run_dir)),
                   "bytes": len(body), "content_type": content_type, "received_at": received_at_ms}
            with open(self.index_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            return row
