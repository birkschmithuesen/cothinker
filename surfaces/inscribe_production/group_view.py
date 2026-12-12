# CoThinker — InScribe production surface: a group's chat log and intent log
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""What the page of one group shows over time.

The runtime keeps the current intents on its board (`runtime.intents`). The
page needs two things the board does not keep: a chat history (the group's
own messages plus every bot prompt, in order, with stable ids) and a numbered
log of intent updates for the event stream. `GroupView.sync()` derives both
by comparing the board with what it has already seen; it is cheap and called
by every request that reads.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Mapping

from shared.session_runtime import PHASE_BAR
from shared.surface import ViewIntent

from . import phase_complete, progress
from .extensions import ExtensionSet
from .guide import chat_text as guide_chat_text
from .intro import phase_intro
from .page import _title, for_group, is_cothinker, options_of, page_text, safe_html

BOT = "bot"
GROUP = "gruppe"      # the class name the static styles use for the group's own bubbles


def _signature(intent: ViewIntent) -> str:
    return json.dumps([intent.kind, intent.audience, intent.payload],
                      sort_keys=True, default=str)


class GroupView:
    def __init__(self, runtime, extensions: ExtensionSet) -> None:
        self._runtime = runtime
        self._extensions = extensions
        self._lock = threading.RLock()
        self._signatures: dict[str, str] = {}
        self._message_of_intent: dict[str, int] = {}
        self.messages: list[dict] = []
        self.events: list[dict] = []
        self.revision = 0
        self.started = False
        self._introduced: str | None = None
        self._guide_posted = False
        self._hint_posted = False
        self._entry_signature: str | None = None   # what the group had when this phase began
        self._offered = 0                          # stage of the last offer; negative: "change something first"
        self._rejected_signature: str | None = None

    # -- derive from the board -------------------------------------------------
    def _introduce_phase(self) -> None:
        """One intro bubble per phase entry: whenever the phase bar's current
        phase differs from the one introduced last (forward or back)."""
        bar = self.intent(PHASE_BAR)
        current = bar.payload.get("current") if bar and isinstance(bar.payload, Mapping) else None
        if not isinstance(current, str) or current == self._introduced:
            return
        self._introduced = current
        self._retire_offers()
        self._entry_signature = self._material_signature()
        cfg = self._runtime.cfg
        text = phase_intro(cfg.template.phases, current, cfg.language)
        if text:
            self._append(BOT, text, [])

    def _retire_offers(self) -> None:
        """The phase changed: an open phase-complete offer no longer applies,
        so its buttons go (a tap on the phase bar must not leave them pressable)."""
        for message in self.messages:
            if message.get("shortcut") is not None and message["knoepfe"]:
                message["knoepfe"] = []
                self.revision += 1
                message["rev"] = self.revision

    def _offer_guide(self) -> None:
        """One interview-guide bubble per group, in the recording phase, as
        soon as the interview-questions block's guide exists: normally right
        after that phase's intro (issue #358, as in the original build)."""
        if self._guide_posted or self._introduced is None:
            return
        cfg = self._runtime.cfg
        spec = next((p for p in cfg.template.phases if p.id == self._introduced), None)
        if spec is None or progress.RECORDING_BLOCK not in spec.blocks:
            return
        guide = progress.guide_of(Path(cfg.session_dir), cfg.language)
        if guide is None:
            return
        self._guide_posted = True
        self._append(BOT, guide_chat_text(guide, cfg.language), [])

    def sync(self) -> None:
        with self._lock:
            self._introduce_phase()
            self._offer_guide()
            for intent in self.visible_intents():
                signature = _signature(intent)
                if self._signatures.get(intent.id) == signature:
                    continue
                self._signatures[intent.id] = signature
                message_id = self._chat_message(intent)
                self.events.append({
                    "id": len(self.events) + 1, "intent": intent.id,
                    "kind": intent.kind, "block": intent.block,
                    "audience": intent.audience, "payload": intent.payload,
                    # the fields the stream script reads: a finished line,
                    # its text, and the chat message it became (if any)
                    "zustand": "fertig", "post_id": message_id,
                    "text": (intent.payload.get("text") or "")
                            if isinstance(intent.payload, Mapping)
                            and isinstance(intent.payload.get("text"), str) else "",
                })
            self._offer_next_phase()

    def _chat_message(self, intent: ViewIntent) -> int | None:
        """Updates or appends the bubble of a chat intent; its id, else None."""
        if (intent.id == PHASE_BAR or intent.kind not in ("prompt", "choice_list")
                or not isinstance(intent.payload, Mapping) or is_cothinker(intent)
                or self._extensions.claiming(intent) is not None):
            return None
        if intent.kind == "prompt":
            text, buttons = str(intent.payload.get("text") or ""), []
        else:
            text = str(intent.payload.get("title") or "")
            buttons = [(o["label"], o["value"]) for o in options_of(intent.payload)]
        existing = self._message_of_intent.get(intent.id)
        if existing is not None:
            message = self._message(existing)
            self.revision += 1
            message.update(text=text, html=safe_html(text), knoepfe=buttons, rev=self.revision)
            return existing
        message = self._append(BOT, text, buttons, intent_id=intent.id)
        self._message_of_intent[intent.id] = message["id"]
        return message["id"]

    def _append(self, von: str, text: str, buttons, intent_id: str | None = None,
                typ: str = "text", shortcut: int | None = None) -> dict:
        if buttons and not self._hint_posted:
            # shown once, before the first message that carries shortcuts
            self._hint_posted = True
            self._append(BOT, self._text("phase_complete")["hint"], [], typ="system")
        message = {"id": len(self.messages) + 1, "von": von, "typ": typ, "text": text,
                   "html": safe_html(text), "knoepfe": list(buttons), "rev": 0,
                   "intent_id": intent_id, "shortcut": shortcut}
        self.messages.append(message)
        return message

    # -- the phase-complete message and its two shortcuts (issue #397) ----------
    def _text(self, section: str) -> Mapping[str, str]:
        return page_text(self._runtime.cfg.language)[section]

    def _material(self) -> dict:
        cfg = self._runtime.cfg
        return phase_complete.material(self.visible_intents(), cfg.session_dir, cfg.language,
                                       self._text("phase_complete"), self._text("workbench"))

    def _material_signature(self) -> str:
        return phase_complete.signature(self._material())

    def _phase_name(self, number: int) -> str:
        cfg = self._runtime.cfg
        return f"{number} · {_title(cfg.template.phases[number - 1].titles, cfg.language)}"

    def _offer_next_phase(self) -> None:
        """Once per stage, as soon as the board holds what the next stage takes
        and the group has produced something since it entered this phase."""
        cfg = self._runtime.cfg
        ids = [p.id for p in cfg.template.phases]
        if self._introduced not in ids:
            return
        signature = self._material_signature()
        if self._offered < 0 and signature != self._rejected_signature:
            self._offered = 0                 # the group changed something: the offer may return once
        if signature == self._entry_signature:
            return
        current = ids.index(self._introduced) + 1
        stage = phase_complete.next_stage(current, phase_complete.ready(
            self.visible_intents(), cfg.session_dir, cfg.language))
        if stage is None or abs(self._offered) == stage:
            return
        text = self._text("phase_complete")
        self._offered = stage
        body = phase_complete.summary(current, stage, self._phase_name, self._material(), text)
        buttons = [(text["continue"].format(name=self._phase_name(stage)),
                    f"{phase_complete.CONTINUE}:{stage}"),
                   (text["change"], f"{phase_complete.STAY}:{stage}")]
        self._append(BOT, body, buttons, shortcut=stage)

    def _current_number(self) -> int:
        """1-based number of the phase the group is in now."""
        current = self._runtime.phases.current().id
        return [p.id for p in self._runtime.cfg.template.phases].index(current) + 1

    def take_shortcut(self, message_id: int, data: str) -> tuple[str, int] | None:
        """Uses up the shortcuts of a phase-complete message: `(kind, stage)`,
        or None when the message has none or `data` is not one of its buttons."""
        with self._lock:
            message = self.message(message_id)
            if (not message or message.get("shortcut") is None
                    or data not in [d for _, d in message["knoepfe"]]):
                return None
            kind, _, stage = data.partition(":")
            if (kind in (phase_complete.CONTINUE, phase_complete.CONFIRM)
                    and int(stage) <= self._current_number()):
                return None                   # stale: the group is already there or beyond
            message["knoepfe"] = []
            self.revision += 1
            message["rev"] = self.revision
            return kind, int(stage)

    def decline_offer(self, stage: int, answer: str = "stay") -> None:
        """"Change something first" (or "Change something" of the final check):
        the offer rests until the group changes something; `answer` is the
        key of the bot's reply in the phase_complete texts."""
        with self._lock:
            self.sync()
            self._offered = -abs(stage)
            self._rejected_signature = self._material_signature()
            self._append(BOT, self._text("phase_complete")[answer], [])

    def ask_final(self, stage: int) -> None:
        """The final check before `stage`: "Is this final?" with its two buttons.
        Nothing moves until the group presses the first one."""
        with self._lock:
            self.sync()
            text = self._text("phase_complete")
            self._append(BOT, text["final_ask"],
                         [(text["final_ok"], f"{phase_complete.CONFIRM}:{stage}"),
                          (text["final_change"], f"{phase_complete.REVISE}:{stage}")],
                         shortcut=stage)

    def say_phase_moved(self, number: int) -> None:
        with self._lock:
            self._append(BOT, self._text("phase_complete")["moved"].format(
                name=self._phase_name(number)), [])

    def _message(self, message_id: int) -> dict:
        return self.messages[message_id - 1]

    def claim_start(self) -> bool:
        """True exactly once: for the first caller to ask."""
        with self._lock:
            first, self.started = not self.started, True
            return first

    # -- the group's own messages and lookups --------------------------------
    def add_group_message(self, text: str) -> int:
        with self._lock:
            self.sync()          # replies synced later get later ids
            return self._append(GROUP, text, [])["id"]

    def message(self, message_id: int) -> dict | None:
        with self._lock:
            return self._message(message_id) if 1 <= message_id <= len(self.messages) else None

    def visible_intents(self) -> list[ViewIntent]:
        """The board's intents the group may see (never the operator's)."""
        return [i for i in self._runtime.intents.current() if for_group(i)]

    def intent(self, intent_id: str) -> ViewIntent | None:
        for intent in self.visible_intents():
            if intent.id == intent_id:
                return intent
        return None

    # -- what the pages read -----------------------------------------------------
    def public(self, message: Mapping) -> dict:
        return {k: message[k] for k in ("id", "von", "typ", "text", "html", "knoepfe")}

    def state(self, after: int = 0, since: int = 0) -> dict:
        """The poll answer: messages after id `after`, messages of id <= `after`
        changed after revision `since`, and the counters."""
        with self._lock:
            self.sync()
            fresh = [self.public(m) for m in self.messages if m["id"] > after]
            changed = [self.public(m) for m in self.messages
                       if m["id"] <= after and m["rev"] > since]
            return {"nachrichten": fresh, "geaendert": changed,
                    "letzte": len(self.messages), "aenderung": self.revision}

    def events_from(self, last_seen: int) -> list[dict]:
        with self._lock:
            self.sync()
            return [e for e in self.events if e["id"] > last_seen]
