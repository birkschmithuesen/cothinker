"""Live mode (ADR 0019 point 2, issue #141): the player-shaped counterpart
to `surfaces.contract.player.ScenarioPlayer`, fed by a running meeting's
`buehne.json` instead of a replayed fixture scenario.

Read-only: `gateway.consumer.StageWriter` stays the single writer of
`buehne.json`; this class only polls the file and maps its content onto
`StageStateSnapshot`, it never writes it.

Mapping choice (documented in `docs/surface-contract.md`): a change to a
field with an obvious owning view-intent kind (`queue`, `voice`, `share`,
`session_graph`, `knowledge`) is emitted as that kind's intent; every
other changed field is folded into one `StatusIntent` naming the changed
fields, since most of the snapshot (headline, history, decisions, ...)
has no intent kind of its own.

Two ways to name the session directory (issue #161): a fixed `session_dir`
(the caller already knows it, e.g. a manual run) reads that one directory
for as long as the process lives, same as before. A `session_pointer`
instead names a small file the consumer writes with its current session's
path (`gateway.consumer.write_session_pointer`) -- read once at startup and
re-read on every poll tick, so the surface follows the consumer's actual
session instead of guessing a folder, and switches when the consumer opens
a new one, without a restart of its own. Before the pointer resolves (the
consumer has not opened a session yet, or just switched into one whose
`buehne.json` is not written yet), `snapshot` stays `None` rather than
raising -- a `--live-pointer` contract must come up and answer "not ready
yet", never crash-loop into a 502 (the exact failure issue #161 reports).
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from surfaces.contract.models import (
    ChatIntent,
    GraphIntent,
    KnowledgeIntent,
    ListenIntent,
    QueueIntent,
    ShareIntent,
    StageStateSnapshot,
    ScreenIntent,
    StatusIntent,
    TasksIntent,
    TranscriptPartialIntent,
    TranscriptRecentIntent,
    VoiceIntent,
)

POLL_INTERVAL_S = 0.3

# The id a changed field's owning intent gets. A plain string for a
# fixed-identity region (`queue:room`); `knowledge`'s id carries the
# topic id, filled in from the new snapshot value's own fields via
# `str.format` -- a no-op for the fixed strings, which have no `{}`.
_OWNED_INTENT = {
    "queue": (QueueIntent, "queue:room"),
    "voice": (VoiceIntent, "voice:room"),
    "share": (ShareIntent, "share:room"),
    "session_graph": (GraphIntent, "graph:session"),
    "knowledge": (KnowledgeIntent, "knowledge:{topic_id}"),
    "listen": (ListenIntent, "listen:room"),
    "transcript_partial": (TranscriptPartialIntent, "transcript:partial"),
    "chat": (ChatIntent, "chat:room"),
}

# Fields holding a bare list rather than a single model (issue #147 point 3:
# tasks/transcript_recent are now owned fields too, like queue/share/
# session_graph), mapped to the list kwarg their intent class expects.
_OWNED_LIST_INTENT = {
    "tasks": (TasksIntent, "tasks:live", "tasks"),
    "transcript_recent": (TranscriptRecentIntent, "transcript:live", "lines"),
}


class LivePlayer:
    """Holds the latest mapped snapshot and fans out view intents to SSE
    readers, built from a session dir's `buehne.json` instead of a
    replayed fixture."""

    def __init__(self, session_dir: Path | None = None, *,
                 session_pointer: Path | None = None,
                 poll_interval_s: float = POLL_INTERVAL_S):
        if (session_dir is None) == (session_pointer is None):
            raise ValueError("pass exactly one of session_dir or session_pointer")
        self._session_pointer = Path(session_pointer) if session_pointer is not None else None
        self._poll_interval_s = poll_interval_s
        self._subscribers: set[asyncio.Queue] = set()
        self._status_seq = 0
        self._session_dir: Path | None = None
        self._path: Path | None = None
        self.snapshot: StageStateSnapshot | None = None
        if self._session_pointer is not None:
            self._follow_pointer()
            self._try_read()
        else:
            self._point_at(Path(session_dir))
            self.snapshot = self._read()

    def _point_at(self, session_dir: Path) -> None:
        self._session_dir = session_dir
        self._path = session_dir / "buehne.json"

    def _follow_pointer(self) -> bool:
        """Re-read the pointer file; move to the session dir it now names
        if that differs from the current one. Returns whether it moved."""
        try:
            target_text = self._session_pointer.read_text(encoding="utf-8").strip()
        except OSError:
            return False
        if not target_text:
            return False
        target = Path(target_text)
        if target == self._session_dir:
            return False
        self._point_at(target)
        self.snapshot = None
        return True

    def _try_read(self) -> None:
        if self._path is None:
            return
        try:
            self.snapshot = self._read()
        except (OSError, ValueError):
            pass

    def _read(self) -> StageStateSnapshot:
        data = json.loads(self._path.read_text(encoding="utf-8"))
        return StageStateSnapshot.model_validate(data)

    @property
    def session_dir(self) -> Path | None:
        """The session directory currently being read -- `None` before a
        `session_pointer` resolves (issue #183: names the spool folder a
        live action write goes into)."""
        return self._session_dir

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    async def _publish(self, intent) -> None:
        for queue in list(self._subscribers):
            await queue.put(intent)

    def _diff(self, before: StageStateSnapshot, after: StageStateSnapshot) -> list:
        """One intent per changed field with an owning kind, plus one
        `StatusIntent` for every other changed field, in that order."""
        intents = []
        other_changed = []
        for name in type(after).model_fields:
            new = getattr(after, name)
            if new == getattr(before, name):
                continue
            if name == "transcript_partial" and new is None:
                # The final landed: tell surfaces to drop the grey line.
                old_partial = getattr(before, name)
                intents.append(TranscriptPartialIntent(
                    id="transcript:partial", turn_id=old_partial.turn_id,
                    speaker=old_partial.speaker, text="", started_at=old_partial.started_at))
                continue
            if name == "screens":
                # One `screen:<name>` intent per screen whose entry changed
                # (issue #314), not one for the whole field.
                old = {e.name: e for e in (getattr(before, name).screens
                                           if getattr(before, name) else [])}
                for entry in (new.screens if new is not None else []):
                    if old.get(entry.name) != entry:
                        intents.append(ScreenIntent(
                            id=f"screen:{entry.name}", **entry.model_dump()))
                continue
            owned = _OWNED_INTENT.get(name)
            if owned is not None and new is not None:
                intent_cls, intent_id_template = owned
                dumped = new.model_dump()
                intents.append(intent_cls(id=intent_id_template.format(**dumped), **dumped))
                continue
            owned_list = _OWNED_LIST_INTENT.get(name)
            if owned_list is not None:
                intent_cls, intent_id, kwarg = owned_list
                intents.append(intent_cls(id=intent_id, **{kwarg: new}))
                continue
            other_changed.append(name)
        if other_changed:
            self._status_seq += 1
            intents.append(StatusIntent(
                id=f"status:live:{self._status_seq}",
                text="stage state changed: " + ", ".join(sorted(other_changed)),
            ))
        return intents

    async def run(self) -> None:
        """Poll `buehne.json` for content changes; never write it.

        In pointer mode, re-read the pointer first: a switch (or the first
        resolution, or the session dir not having a readable `buehne.json`
        yet) is handled as a silent new baseline, not a diff against an
        unrelated session's content."""
        while True:
            await asyncio.sleep(self._poll_interval_s)
            if self._session_pointer is not None:
                switched = self._follow_pointer()
                if switched or self.snapshot is None:
                    self._try_read()
                    continue
            try:
                new_snapshot = self._read()
            except (OSError, ValueError):
                continue
            if new_snapshot == self.snapshot:
                continue
            intents = self._diff(self.snapshot, new_snapshot)
            self.snapshot = new_snapshot
            for intent in intents:
                await self._publish(intent)
