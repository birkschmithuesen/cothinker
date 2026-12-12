# CoThinker — shared/results_store.py: durable per-instance store of published items (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One SQLite file per instance data dir (ADR 0034, design spec Q14).

`items` holds published items `{id, kind, active, published_at, changed_at,
payload}`; `contributions` holds each contribution's transcript and crew
name. One connection per call (thread-safe without a pool), WAL so the feed
can read while the release block writes. Never holds audio. A database with a
newer `user_version` is refused (`SchemaVersionError`); an older one (0, the
version before stamping) is migrated by the idempotent schema script."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Mapping, Optional

SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, active INTEGER NOT NULL,
    published_at INTEGER NOT NULL, changed_at INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contributions (
    contribution_id TEXT PRIMARY KEY, question_id TEXT NOT NULL, crew TEXT NOT NULL,
    transcript TEXT NOT NULL, late INTEGER NOT NULL, at_ms INTEGER NOT NULL);
"""
_COLUMNS = "id, kind, active, published_at, changed_at, payload"


def iso_utc(at_ms: int) -> str:
    return datetime.fromtimestamp(at_ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _item(row: tuple) -> dict:
    item_id, kind, active, published_at, changed_at, payload = row
    return {"id": item_id, "kind": kind, "active": bool(active), "published_at": published_at,
            "changed_at": changed_at, "payload": json.loads(payload)}


class SchemaVersionError(RuntimeError):
    """The database was written by a newer release; this one must not touch it."""


class ResultsStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect():
            pass

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            # Every call makes sure the schema exists: the retention purge may
            # delete the file under a live store, and a fresh connection would
            # otherwise open a tableless database.
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise SchemaVersionError(
                    f"{self.path.name} has schema version {version}, newer than the {SCHEMA_VERSION} "
                    "this release understands; upgrade the software instead of opening it")
            conn.executescript(_SCHEMA)
            if version < SCHEMA_VERSION:     # 0: unversioned or purged; the tables are idempotent
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            with conn:
                yield conn
        finally:
            conn.close()

    def add_contribution(self, *, contribution_id: str, question_id: str, crew: str,
                         transcript: str, late: bool, at_ms: int) -> None:
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO contributions VALUES (?, ?, ?, ?, ?, ?)",
                         (contribution_id, question_id, crew, transcript, int(late), at_ms))

    def publish(self, item: Mapping) -> dict:
        with self._connect() as conn:
            # Upsert: new content replaces the old, moderation state (active,
            # published_at) of an existing row is kept.
            conn.execute(f"INSERT INTO items ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?) "
                         "ON CONFLICT(id) DO UPDATE SET kind = excluded.kind, "
                         "changed_at = excluded.changed_at, payload = excluded.payload",
                         (item["id"], item["kind"], int(bool(item["active"])), item["published_at"],
                          item["changed_at"], json.dumps(item["payload"], ensure_ascii=False)))
        return self.get(item["id"])

    def set_active(self, item_id: str, active: bool, at_ms: int) -> Optional[dict]:
        with self._connect() as conn:
            cur = conn.execute("UPDATE items SET active = ?, changed_at = ? WHERE id = ?",
                               (int(active), at_ms, item_id))
        return self.get(item_id) if cur.rowcount else None

    def get(self, item_id: str) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(f"SELECT {_COLUMNS} FROM items WHERE id = ?", (item_id,)).fetchone()
        return _item(row) if row else None

    def items(self, *, kind: Optional[str] = None, active_only: bool = False) -> list[dict]:
        where, args = [], []
        if kind is not None:
            where.append("kind = ?")
            args.append(kind)
        if active_only:
            where.append("active = 1")
        sql = f"SELECT {_COLUMNS} FROM items"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY published_at DESC, id DESC"
        with self._connect() as conn:
            return [_item(r) for r in conn.execute(sql, args).fetchall()]
