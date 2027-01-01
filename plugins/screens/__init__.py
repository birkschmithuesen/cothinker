# CoThinker — plugins/screens: free agent output on 1-4 fullscreen browsers
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `screens` (issue #314): a free output channel into the
room. Each screen is a browser in fullscreen on `/screens/<name>/`; the
agent fills it with any HTML, but only on an order.

Consumes `action` events: `screens:register` (`kind` `tap`, `payload`
`{"op": "register", "name", "width", "height", "orientation"}`) is a screen
reporting itself (and its heartbeat). Consumes `block_output` events from
`host` shaped `{"screen_order": {"blocks": [[target, html], ...]}}`: the
HTML the call lane cut out of an answer to an order (`gateway/screen_marker`).
Nothing else changes a screen -- there is no self-started playback.

Per target and order the block writes `screens/<name>/index.html` in the
session folder, bumps that screen's revision and emits one view intent
`screen:<name>` (kind `screen`, audience `room`) carrying the revision and
a shared `start_at` (epoch seconds, a few seconds ahead) so animations on
several screens can begin together. Target `all` is every connected screen
with the same HTML and the same `start_at`. A name that is not connected is
refused (an order never creates a screen).

`screen_lines()` is what the call lane puts into every turn: one line per
connected screen (name, size, what it shows). A screen is connected while
its last report is younger than CONNECTED_TTL_S.

The HTML is stored as given and served only through the sandboxed route
(`surfaces/screens/server.py`); this block neither reads nor trusts it.
"""
from __future__ import annotations

import json
import os
import re
import threading
from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

__all__ = ["ScreensPlugin", "make_plugin", "BLOCK_ID", "NAME_RE", "MAX_HTML_BYTES",
           "CONNECTED_TTL_S", "START_LEAD_S", "ALL"]

BLOCK_ID = "screens"
HOST_ID = "host"
REGISTER_INTENT_ID = "screens:register"
STATE_FILE = "screens.json"
CONNECTED_FILE = "connected.json"
ALL = "all"
# The same pattern as `gateway/screen_marker.py` and the surface's route.
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
ORIENTATIONS = ("landscape", "portrait")
MAX_SCREENS = 4
MAX_DIMENSION = 16384
MAX_HTML_BYTES = 256 * 1024
MAX_LABEL = 60
# Pages report every ~15 s; three missed reports and the screen is gone.
CONNECTED_TTL_S = 45.0
# Lead time of the shared start: the content has to load on every screen.
START_LEAD_S = 2.0
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<(script|style)\b.*?</\1>|<[^>]*>", re.IGNORECASE | re.DOTALL)


def _label(html: str) -> str:
    """What a screen shows, for the agent's overview: the title, else the
    first words of the visible text."""
    m = _TITLE.search(html)
    text = m.group(1) if m else _TAG.sub(" ", html)
    return " ".join(text.split())[:MAX_LABEL]


def _dimension(value: object) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = int(value)
    return value if 1 <= value <= MAX_DIMENSION else None


class ScreensPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._lock = threading.RLock()
        self._seen: dict[str, dict] = {}      # name -> size + last_seen
        self._shown: dict[str, dict] = {}     # name -> revision, label, start_at
        self._order_result: dict[str, list] = {}

    # ------------------------------------------------------------ lifecycle
    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        try:
            data = ctx.state.read(STATE_FILE)
        except (OSError, ValueError):
            data = {}
        shown = data.get("shown") if isinstance(data, dict) else None
        with self._lock:
            self._shown = ({n: dict(v) for n, v in shown.items()
                            if NAME_RE.match(str(n)) and isinstance(v, dict)}
                           if isinstance(shown, dict) else {})
            for name, entry in self._shown.items():
                self._emit(name, entry)

    def stop(self) -> None:
        pass

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        p = ev.payload if isinstance(ev.payload, Mapping) else {}
        if (ev.kind == "action" and p.get("intent_id") == REGISTER_INTENT_ID
                and p.get("kind") == "tap"):
            self._on_register(p.get("payload"))
        elif (ev.kind == "block_output" and p.get("from") == HOST_ID
                and isinstance(p.get("screen_order"), Mapping)):
            self._on_order(p["screen_order"])
        return ()

    # --------------------------------------------------------------- state
    def connected(self) -> list[dict]:
        """The connected screens, by name."""
        now = self._ctx.clock()
        with self._lock:
            return [{"name": n, "width": s["width"], "height": s["height"],
                     "orientation": s["orientation"]}
                    for n, s in sorted(self._seen.items())
                    if now - s["last_seen"] <= CONNECTED_TTL_S]

    def take_order_result(self) -> dict[str, list]:
        """What the newest order did, once: `played` (screen names that got a
        new revision), `not_connected` and `too_large` (targets that were
        refused). Empty when no order arrived since the last call. The call
        lane words its answer from this, not from what it parsed."""
        with self._lock:
            result, self._order_result = self._order_result, {}
        return result

    def screen_lines(self) -> list[str]:
        """One line per connected screen, for every call-lane turn."""
        lines = []
        with self._lock:
            for s in self.connected():
                shown = self._shown.get(s["name"])
                what = ("nothing" if not shown else
                        f"\"{shown['label']}\" (revision {shown['revision']})")
                lines.append(f"screen {s['name']}: {s['width']}x{s['height']} "
                             f"{s['orientation']}, showing {what}")
        return lines

    # ------------------------------------------------------------- actions
    def _on_register(self, inner: object) -> None:
        inner = inner if isinstance(inner, Mapping) else {}
        name = inner.get("name")
        width, height = _dimension(inner.get("width")), _dimension(inner.get("height"))
        orientation = inner.get("orientation")
        if (not isinstance(name, str) or not NAME_RE.match(name) or name == ALL
                or width is None or height is None or orientation not in ORIENTATIONS):
            return
        with self._lock:
            if name not in self._seen and len(self._seen) >= MAX_SCREENS:
                return
            self._seen[name] = {"width": width, "height": height,
                                "orientation": orientation,
                                "last_seen": self._ctx.clock()}
            self._publish_connected()

    def _publish_connected(self) -> None:
        """`connected.json` beside the screens' files: what `demo.sh status`
        reads (ADR 0037). A report older than `ttl_s` means gone."""
        screens = [{"name": n, "width": s["width"], "height": s["height"],
                    "orientation": s["orientation"], "last_seen": s["last_seen"]}
                   for n, s in sorted(self._seen.items())]
        # Under the session folder's `screens/`, not `ctx.state`: the state
        # root is `<session>/.blocks/screens/` (or a group's), and the kit's
        # reader looks at `<session>/screens/connected.json`.
        path = self._ctx.session_dir / "screens" / CONNECTED_FILE
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"ttl_s": CONNECTED_TTL_S, "screens": screens}),
                           encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass        # a status convenience only

    def _on_order(self, order: Mapping) -> None:
        raw = order.get("blocks")
        if not isinstance(raw, list):
            return
        start_at = self._ctx.clock() + START_LEAD_S
        with self._lock:
            result = self._order_result = {"played": [], "not_connected": [],
                                           "too_large": []}
            live = {s["name"] for s in self.connected()}
            for item in raw:
                if not (isinstance(item, (list, tuple)) and len(item) == 2
                        and all(isinstance(x, str) for x in item)):
                    continue
                target, html = item
                if len(html.encode("utf-8")) > MAX_HTML_BYTES:
                    result["too_large"].append(target)
                    continue
                names = sorted(live) if target == ALL else (
                    [target] if target in live else [])
                if not names:
                    result["not_connected"].append(target)
                for name in names:
                    if self._play(name, html, start_at) and name not in result["played"]:
                        result["played"].append(name)

    def _play(self, name: str, html: str, start_at: float) -> bool:
        """Whether the screen got a new revision."""
        previous = self._shown.get(name)
        entry = {"revision": (previous["revision"] if previous else 0) + 1,
                 "label": _label(html), "start_at": start_at}
        path = self._ctx.session_dir / "screens" / name / "index.html"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(html, encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            return False    # not stored, so not announced
        self._shown[name] = entry
        try:
            self._ctx.state.write(STATE_FILE, {"shown": self._shown})
        except OSError:
            pass        # the screen plays; only a restart would forget it
        self._emit(name, entry)
        return True

    def _emit(self, name: str, entry: Mapping) -> None:
        self._ctx.emit(ViewIntent(
            id=f"screen:{name}", block=self.id, kind="screen", audience="room",
            # Revisions count per session: the session id lets a page tell a
            # new session's revision 1 from a stale older revision.
            payload={"name": name, "revision": entry["revision"],
                     "label": entry["label"], "start_at": entry["start_at"],
                     "session": self._ctx.session_dir.name}))


def make_plugin() -> ScreensPlugin:
    return ScreensPlugin()
