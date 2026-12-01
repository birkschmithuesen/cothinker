#!/usr/bin/env python3
# CoThinker — table state files
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The hub's writer for `<run>/tisch-NN/` .

Single writer: the hub writes every file here except `szene.md`, which
belongs to the table agent -- `path()` refuses it, and refuses any name that
is not a hub file. `append_raw()` is the raw transcript's only door: one
`write` and one `flush` per final, returning the byte span so later steps
(answer ends, S6, S10) can point at lines without carrying text.

"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

HUB_FILES = frozenset({"rohtranskript.jsonl", "personen.json", "stichpunkte.json", "begriffe.json",
                       "rahmen.json", "freigabe.json", "latency.jsonl", "sprache.json",
                       "prolog.json",   # the prologue's state and history
                       "prolog-eingabe.json",   # the agent's one prepared input
                       "sortieren.json",   # the sort step's state
                       "rollen.json",   # placeholder -> role + a "by_label" branch
                                        # (raw label -> placeholder), read by prologue_input.py
                       "trace.jsonl",   # every model call and step/event, append-only
                       "client_log.jsonl",  # phone taps/panels/reconnects/mic, append-only
                       "start_lock.json",  # survives a hub restart (card's own MUST 4)
                       "feedback_step.json",  # whether this table is in "feedback",
                                               # survives a hub restart the same way start_lock.json does
                       "seats.json",   # which seats are logged in right now (floor markers)
                       "anwesenheit.json",  # a phone's first seat login, existence only (GP finding 31)
                       "login.json",   # per-seat names/mic (Q0b) -- the wall's own
                                       # future W3 person-node work (sibling this card) reads
                                       # this later; wall.py's own INPUTS does not list it yet
                       "rollefinden.json",   # "Rolle finden" transient marker (wall hint)
                       "speaking.json",   # this table's current speaking_person
                                          # (`_write_speaking_person()`), for the wall's W3 highlight
                       "begriffe-vektoren.jsonl",   # hub -> wall side file (spec §4)
                       "begriffe-belege.jsonl"})   # hub -> wall side file (spec §4)
AGENT_FILES = frozenset({"szene.md", "entwurf-1.md", "entwurf-2.md"})   


def table_dir(run_dir, nn: str) -> Path:
    if not isinstance(nn, str) or not re.fullmatch(r"\d{2}", nn):
        raise ValueError(f"table id must be two digits, got {nn!r}")
    return Path(run_dir) / f"tisch-{nn}"


class TableFiles:
    def __init__(self, run_dir, nn: str) -> None:
        self.dir = table_dir(run_dir, nn)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._raw = None
        self._trace = None
        self._client_log = None

    def path(self, name: str) -> Path:
        if name in AGENT_FILES:
            raise PermissionError(f"{name} belongs to the table agent ")
        if name not in HUB_FILES:
            raise ValueError(f"{name} is not a hub file")
        return self.dir / name

    def append_raw(self, row: dict) -> tuple[int, int]:
        line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
        if self._raw is None:
            self._raw = open(self.path("rohtranskript.jsonl"), "ab")
        start = self._raw.seek(0, os.SEEK_END)
        self._raw.write(line)
        self._raw.flush()
        return start, start + len(line)

    def append_jsonl(self, name: str, rows: list) -> None:
        """Append-only JSONL (side files): one write() of whole lines,
        so a reader sees either a complete line or a torn LAST line it can skip."""
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        with self.path(name).open("a", encoding="utf-8") as fh:
            fh.write(data)

    def append_trace(self, row: dict) -> None:
        """One line to `trace.jsonl`. The caller (the trace writer)
        already serializes concurrent writers with its own lock -- this keeps one open
        handle per table, same shape as `append_raw`."""
        line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
        if self._trace is None:
            self._trace = open(self.path("trace.jsonl"), "ab")
        self._trace.write(line)
        self._trace.flush()

    def append_client_log(self, row: dict) -> None:
        """One line to `client_log.jsonl`. Same one-open-handle,
        one-write-one-flush shape as `append_trace` -- the caller (the client log)
        already serializes concurrent writers with its own lock."""
        line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
        if self._client_log is None:
            self._client_log = open(self.path("client_log.jsonl"), "ab")
        self._client_log.write(line)
        self._client_log.flush()

    def raw_size(self) -> int:
        p = self.dir / "rohtranskript.jsonl"
        return p.stat().st_size if p.exists() else 0

    def read_raw_finals(self) -> list[dict]:
        """fb 206: the desk's own full transcript history replays from
        this -- every row `append_raw()` ever wrote for this table, oldest first. A
        malformed line (a torn write mid-crash) is skipped, never raised; the raw file
        stays this table's source of truth either way."""
        p = self.dir / "rohtranskript.jsonl"
        if not p.exists():
            return []
        rows = []
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
        return rows

    def write_json(self, name: str, obj) -> None:
        target = self.path(name)
        tmp = target.with_name(f".{target.name}.tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, target)

    def read_json(self, name: str, default=None):
        try:
            return json.loads(self.path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default

    def close(self) -> None:
        if self._raw is not None:
            self._raw.close()
            self._raw = None
        if self._trace is not None:
            self._trace.close()
            self._trace = None
        if self._client_log is not None:
            self._client_log.close()
            self._client_log = None
