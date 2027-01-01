# CoThinker — plugins/release/: publish a session's results to guests
# (issue #102; published items: issue #380, ADR 0034)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The release block (issue #102, issue #111 follow-up; issue #380).

Mode `tables` (the default, unchanged): only an `action` event naming
`RELEASE_INTENT_ID` (the operator's own gesture, `kind` `"accept"` to release
or `"reject"` to withdraw) builds and publishes a per-table release
(`blocks.release.logic`); without a configured `target` the action is a
no-op. One record per table, one `ViewIntent` `release:{table}` each.

The block tracks one released record per table (`{table: released}`),
keyed by the `table` field the operator's action payload carries,
alongside `version`/`quote`/`prologue`/`language`/`graph` (record v2).
An invalid accept (malformed prologue or table) publishes nothing and
a second accept for a table replaces its record. Each action only touches the
table it names -- withdrawing one table's result never affects another
table's. Every table gets its own `ViewIntent` (`id=f"release:{table}"`,
the same convention `blocks.poster` uses for `id=f"poster:{table}"`), so
the `IntentBoard` (keyed by `intent.id`) keeps every table's latest
result rather than only the last one released.

Mode `items` (the quote-wall ADR, post-moderation): every `quote_picked` output of the
block named by `publish_from` (default `quote-pick`) is published at once as
a published item, kept in the results store at config `store` (a path the
host injects, never instance content). An `action` on `ITEM_INTENT_ID`
re-activates (`accept`) or deactivates (`reject`) the item named in
`payload.item`. Every change emits `ViewIntent` `release:item:<id>`
(kind `artefact`, payload `{"item": ...}`) and returns `published` or
`active_changed`.

A surface never imports this package; it reads only the payload shapes
documented here.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext, PluginError
from shared.modules import CoreEvent
from shared.results_store import ResultsStore
from shared.surface import ViewIntent

from .logic import build_item, build_release, build_withdrawal

RELEASE_INTENT_ID = "release:control"
ITEM_INTENT_ID = "release:item"
MODES = ("tables", "items")


class ReleasePlugin:
    id = "release"
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._target: Optional[str] = None
        self._released: dict[str, dict] = {}
        self._mode = "tables"
        self._store: Optional[ResultsStore] = None
        self._publish_from = "quote-pick"

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._target = config.get("target")
        self._mode = str(config.get("mode", "tables"))
        if self._mode not in MODES:
            raise PluginError(f"release: unknown mode {self._mode!r}")
        if self._mode == "items":
            if not config.get("store"):
                raise PluginError("release: mode 'items' needs a `store` path")
            self._store = ResultsStore(config["store"])
            self._publish_from = str(config.get("publish_from", "quote-pick"))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "items":
            return self._on_item_event(ev)
        return self._on_table_event(ev)

    def stop(self) -> None:
        pass

    # -- mode items (ADR 0034) ---------------------------------------------
    def _now_ms(self) -> int:
        return int(self._ctx.clock() * 1000)

    def _on_item_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "block_output" and ev.payload.get("from") == self._publish_from:
            q = ev.payload.get("quote_picked")
            if not isinstance(q, Mapping):
                return ()
            item = build_item(item_id=f"quote-{q['contribution_id']}", kind="quote", at_ms=self._now_ms(),
                              payload={"quote": q["quote"], "question_id": q["question_id"],
                                       "question": q.get("question") or "", "crew": q.get("crew") or "",
                                       "contribution_id": q["contribution_id"], "span": q.get("span"),
                                       "language": self._ctx.language})
            return self._changed("published", self._store.publish(item))
        if ev.kind == "action" and ev.payload.get("intent_id") == ITEM_INTENT_ID \
                and ev.payload.get("kind") in ("accept", "reject"):
            item_id = (ev.payload.get("payload") or {}).get("item")
            if not isinstance(item_id, str):
                return ()
            changed = self._store.set_active(item_id, ev.payload["kind"] == "accept", self._now_ms())
            return self._changed("active_changed", changed) if changed is not None else ()
        return ()

    def _changed(self, key: str, item: dict) -> Sequence[CoreEvent]:
        self._ctx.emit(ViewIntent(id=f"release:item:{item['id']}", block=self.id, kind="artefact",
                                  audience="room", payload={"item": item}))
        return (CoreEvent("block_output", {"from": self.id, key: item}),)

    # -- mode tables (issue #102, unchanged) -------------------------------
    def _on_table_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "action" or ev.payload.get("intent_id") != RELEASE_INTENT_ID:
            return ()
        if not self._target:
            return ()
        at_ms = self._now_ms()
        kind = ev.payload.get("kind")
        payload = ev.payload.get("payload") or {}
        table = payload.get("table")
        if kind == "accept":
            released = build_release(
                version=payload.get("version"), quote=payload.get("quote"),
                prologue=payload.get("prologue"), table=table,
                poster=payload.get("poster"), at_ms=at_ms,
                language=payload.get("language"), graph=payload.get("graph"))
            if released is None:
                return ()
        elif kind == "reject" and table in self._released:
            released = build_withdrawal(self._released[table], at_ms)
        else:
            return ()
        self._released[table] = released
        self._ctx.emit(ViewIntent(
            id=f"release:{table}", block=self.id, kind="artefact", audience="room",
            payload={"target": self._target, "released": released}))
        return (CoreEvent("block_output", {"from": self.id, "released": released}),)


def make_plugin() -> ReleasePlugin:
    return ReleasePlugin()
