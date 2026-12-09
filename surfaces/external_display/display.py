# CoThinker — surfaces/external_display: the surface object
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`ExternalDisplay`: the `Surface` (ADR 0006) behind the wall, floor and room pages.

It is handed the room runtime's intents (`render`, called by `SessionRuntime.render`) or
reads them itself from a board source, and answers the pages' polls: the wall state, the
floor's seats, the cue, the room mode, and a projection view of a meeting's graph and
timer. The operator's start button comes back as a `UserAction`.

Intents it renders (audience `room`; any other audience is ignored):

- real runtime intents: `phase:bar` (status) gives the cue, `queue:room` (queue) the speak
  queue, any `timer` intent the projection's timer, any `graph` intent its graph, `share`
  and `status` intents the projection's side notes, `topic:<id>` status intents the graph
  when no `graph` intent exists;
- the workshop's per-table intents (`seats:<nn>`, `terms:<nn>`, `table:<nn>`, `room:start`,
  `room:mode`, see render.py). The runtime does not emit these by itself: the room that owns
  the tables puts them on the board (`room_source.room_intents` builds the seat and step
  ones from a running room).

`prompt` and `choice_list` are accepted kinds the projections have no picture for; each
is logged once per kind and then skipped."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Optional, Sequence

from shared.instance import InstanceConfig
from shared.surface import UserAction, ViewIntent
from surfaces.external_display import render as rnd
from surfaces.external_display.layout import Layout, load_layout

NAME = "external-display"
KINDS = frozenset({"graph", "timer", "status", "artefact", "queue", "share", "prompt",
                   "choice_list"})
# Kinds some projection has a picture for; the rest of KINDS is logged and skipped.
SHOWN_KINDS = frozenset({"graph", "timer", "status", "artefact", "queue", "share"})
OPERATOR = "operator"
START_INTENT = rnd.ROOM_START

_log = logging.getLogger("external_display")


def cue_payload(intents, layout) -> dict:
    """`{"index", "hint"}`: the cue's place in the phase bar and its hint line ("" when the
    layout maps it to none; no `hint` when the layout does not know the cue, so the page keeps
    what the tables say). From the `goodbye` milestone on the headline is the goodbye line, as
    on the previous page. `{}` without a phase bar."""
    cue = rnd.cue_state(intents, layout)
    if cue["cue_index"] is None:
        return {}
    out = {"index": cue["cue_index"]}
    if cue["goodbye"]:
        out["hint"] = "goodbye"
    elif cue["mapped"]:
        out["hint"] = cue["hint"] if isinstance(cue["hint"], str) else ""
    return out


class ExternalDisplay:
    name = NAME
    kinds = KINDS

    def __init__(self, board_source, layout: Layout, *, roles: Iterable = (),
                 object_icons: Optional[dict] = None,
                 colours: Optional[Mapping[str, str]] = None,
                 poster_source: Optional[Callable[[str], Optional[bytes]]] = None,
                 on_action: Callable[[UserAction], None] | None = None,
                 clock: Callable[[], float] = time.time,
                 log: Callable[[str], None] = _log.warning) -> None:
        """`board_source`: a callable returning the current intents, an object with
        `current()` (an `IntentBoard`), or None to use what `render` last received."""
        self._source = board_source
        self.layout = layout
        self._clock = clock
        self._log = log
        self._colours = dict(colours or {})
        self._poster_source = poster_source
        self._on_action = on_action
        self._lock = threading.RLock()
        self._rendered: list[ViewIntent] = []
        self._logged_kinds: set[str] = set()
        self._queued: deque[UserAction] = deque()
        self._started_at: Optional[float] = None
        self._wall = rnd.WallState(layout, roles=roles, object_icons=object_icons)
        self._seq = 0
        self._last_wall: Optional[str] = None

    # --- Surface ------------------------------------------------------------------------
    def render(self, intents: Sequence[ViewIntent]) -> None:
        with self._lock:
            self._rendered = [i for i in intents if i.audience == "room"]
            self._check_kinds(intents)

    def actions(self) -> Iterator[UserAction]:
        with self._lock:
            taken = list(self._queued)
            self._queued.clear()
        return iter(taken)

    # --- intents --------------------------------------------------------------------------
    def intents(self) -> list[ViewIntent]:
        """The intents the pages are drawn from: the board source's, else the last rendered,
        plus the room start the operator pressed here if the board has none."""
        source = self._source
        if source is None:
            current = list(self._rendered)
        else:
            current = list(source() if callable(source) else source.current())
            self._check_kinds(current)
        current = [i for i in current if i.audience == "room"]
        if self._started_at is not None and not any(i.id == START_INTENT for i in current):
            current.append(ViewIntent(id=START_INTENT, block=NAME, kind="status", audience="room",
                                      payload={"at": self._started_at}))
        return current

    def _check_kinds(self, intents: Iterable[ViewIntent]) -> None:
        for intent in intents:
            if intent.kind not in SHOWN_KINDS and intent.kind not in self._logged_kinds:
                self._logged_kinds.add(intent.kind)
                self._log(f"external display: no projection shows intents of kind "
                          f"{intent.kind!r}; skipped")

    # --- the operator --------------------------------------------------------------------
    def start(self, person: str = OPERATOR) -> UserAction:
        """The explicit start of the room: latched here for the wall and posted as a
        `tap` on `room:start`, to `on_action` if given, else to `actions()`."""
        now = self._clock()
        with self._lock:
            if self._started_at is None:
                self._started_at = round(now * 1000.0)
            action = UserAction(START_INTENT, "tap", person, {"at": self._started_at}, now)
            if self._on_action is None:
                self._queued.append(action)
        if self._on_action is not None:
            self._on_action(action)
        return action

    # --- what the pages poll ----------------------------------------------------------------
    def wall_state(self) -> dict:
        """The wall's picture. `seq` rises whenever the picture changes (the page redraws
        only then)."""
        with self._lock:
            now_ms = int(self._clock() * 1000)
            state = self._wall.update(self.intents(), now_ms=now_ms)
            key = json.dumps(state, sort_keys=True, default=str)
            if key != self._last_wall:
                self._last_wall = key
                self._seq += 1
            return {**state, "seq": self._seq}

    def floor_seats(self) -> dict:
        with self._lock:
            return rnd.floor_seats(self.intents())

    def cue(self) -> dict:
        """The cue poll (`cue_payload`)."""
        with self._lock:
            return cue_payload(self.intents(), self.layout)

    def page_layout(self) -> dict:
        """The room the pages lay themselves out in (`Layout.page_geometry`)."""
        return self.layout.page_geometry()

    def poster_bytes(self, nn: str) -> Optional[bytes]:
        """Table `nn`'s composed poster PNG from the poster source, None when there is none
        (or no source, or a source that fails)."""
        if self._poster_source is None or not re.fullmatch(r"\d{2}", nn or ""):
            return None
        try:
            data = self._poster_source(nn)
        except Exception as e:  # noqa: BLE001 -- a broken source is a missing poster
            self._log(f"external display: poster {nn} unreadable: {type(e).__name__}")
            return None
        return data if isinstance(data, bytes) and data else None

    @property
    def colours(self) -> dict:
        """The design-token colours (immutable after construction, read without the lock)."""
        return self._colours

    def room_mode(self) -> dict:
        with self._lock:
            return rnd.room_mode(self.intents(), self.layout, self._colours)

    def seat_qr_gate(self) -> dict:
        """The floor's seat QR codes show from the room start on, as the previous desk
        opened its gate with the start (measurements C-4)."""
        with self._lock:
            started = any(i.id == START_INTENT for i in self.intents())
        return {"schema": 1, "state": "open" if started else "closed"}

    def projection(self) -> dict:
        """A meeting's graph and timer (and side notes) as the projection page draws them:
        `{"timer": payload|None, "graph": {"nodes", "edges"}|None, "status": [..],
        "share": payload|None, "now_ms": int}`."""
        with self._lock:
            intents = self.intents()
            now_ms = int(self._clock() * 1000)
        timer = next((i.payload for i in intents if i.kind == "timer"), None)
        graph = next((i.payload for i in intents if i.kind == "graph"), None)
        if graph is None:
            topics = [i.payload for i in intents
                      if i.kind == "status" and i.id.startswith("topic:")
                      and isinstance(i.payload, dict)]
            if topics:
                graph = {"nodes": [{"id": str(t.get("id", n)),
                                    "label": str(t.get("title") or t.get("label") or "")}
                                   for n, t in enumerate(topics)], "edges": []}
        status = [{"id": i.id, "payload": i.payload} for i in intents
                  if i.kind == "status" and not i.id.startswith(("topic:", "phase:", "room:",
                                                                  "seats:", "table:"))]
        share = next((i.payload for i in intents if i.kind == "share"), None)
        return {"timer": timer, "graph": graph, "status": status, "share": share,
                "now_ms": now_ms}


def token_colours(instance: InstanceConfig | None, log: Callable[[str], None] = _log.warning
                  ) -> dict[str, str]:
    """The default theme's colour tokens (`surfaces/design/tokens.yaml`, ADR 0023), with the
    instance's own `look/tokens.yaml` laid over them when it has one. `{}` (pages keep their
    default colour) when the tokens cannot be read."""
    from surfaces.design.build import DEFAULT_TOKENS_PATH, deep_merge, load_tokens
    try:
        tokens = load_tokens(DEFAULT_TOKENS_PATH)
        root = getattr(instance, "root", None)
        look = Path(root) / "look" / "tokens.yaml" if root is not None else None
        if look is not None and look.is_file():
            tokens = deep_merge(tokens, load_tokens(look))
    except (OSError, ValueError) as e:
        log(f"external display: design tokens unreadable ({type(e).__name__}); "
            f"transitions keep the page's default colour")
        return {}
    colour = ((tokens.get("themes") or {}).get("default") or {}).get("color") or {}
    return {k: v for k, v in colour.items() if isinstance(k, str) and isinstance(v, str)}


def attach(runtime, instance: InstanceConfig | None = None, *, board_source=None,
          **kw) -> ExternalDisplay | None:
    """Attach an External Display to a session runtime whose template lists it under
    `surfaces` or `optional_surfaces`; None when the template does not.

    Without `board_source`, the display draws what `runtime.render()` pushes to it and is
    registered on `runtime.surfaces`: the page polls run on other threads and must not read
    the runtime's intent board, which the runtime mutates under its own lock. With a
    `board_source` (e.g. `room_source.room_intents`), the display pulls intents from it
    instead and is not registered on `runtime.surfaces` — registering it too would let a
    poll (holding the display's lock, then taking the source's) and `runtime.render()`
    (holding the runtime's lock, then taking the display's) invert the lock order."""
    template = runtime.cfg.template
    if NAME not in tuple(template.surfaces) + tuple(template.optional_surfaces):
        return None
    kw.setdefault("colours", token_colours(instance))
    display = ExternalDisplay(board_source, load_layout(instance), **kw)
    if board_source is None:
        runtime.surfaces.append(display)
    return display
