# CoThinker — plugins/capture_bullets/echo.py: the sort step's rolling echo
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""During the one-day format's sort step the group keeps talking after
the interviews end; this rolling echo decides when that talk holds a
genuinely NEW thought worth showing as an additional bullet point.

A check happens once `step_s` of NEW talk (talk since the last check) has
accumulated, or once a pause of `pause_s` interrupts it, whichever comes
first. The window sent to the model is the last `window_s` of talk, a
rolling lookback -- older talk ages out, it is never fully cleared the
way an accumulate-then-reset buffer would be. The model also gets every
bullet already emitted this sort step and returns `{"new": bool, "bullet":
str|null}`: only `new: true` ever reaches the surface, so a paraphrase or
a repeat of an existing addition is dropped even when the window that
produced it also contains fresh talk.
"""
from __future__ import annotations

import json
from typing import List, Optional, Sequence, Tuple

DEFAULT_ECHO_STEP_S = 15.0
DEFAULT_ECHO_WINDOW_S = 45.0
DEFAULT_ECHO_PAUSE_S = 3.0
DEFAULT_ECHO_MIN_WORDS = 8

ECHO_SCHEMA = {"type": "object",
               "properties": {"new": {"type": "boolean"}, "bullet": {"type": ["string", "null"]},
                              "pair": {"type": ["integer", "null"]}},
               "required": ["new", "bullet", "pair"],
               "additionalProperties": False}

_EXISTING_LABEL = {"de": "BISHERIGE ERGAENZUNGEN (schon gezeigt, nicht wiederholen):",
                    "en": "EXISTING ADDITIONS (already shown, do not repeat):"}
_EXISTING_NONE = {"de": "(noch keine)", "en": "(none yet)"}
_PAIRS_LABEL = {"de": "KONTRASTPAARE (ordne zu, falls der Gedanke eine Seite ergaenzt):",
                "en": "CONTRAST PAIRS (assign if the thought adds to one side):"}
_PAIRS_NONE = {"de": "(noch keine)", "en": "(none yet)"}
_NEW_LABEL = {"de": "NEUER AUSSCHNITT:", "en": "NEW EXCERPT:"}


def _build_user_text(existing: Sequence[str], window_text: str, language: str,
                      pairs: Optional[Sequence[dict]] = None) -> str:
    """`pairs` is None to leave out the CONTRAST PAIRS section entirely; an
    empty sequence still shows the section, as "(none yet)", so the model
    never invents a pair where none exist yet."""
    lang = language if language in _NEW_LABEL else "en"
    lines = [_EXISTING_LABEL[lang]]
    lines += [f"- {b}" for b in existing] if existing else [_EXISTING_NONE[lang]]
    if pairs is not None:
        lines += ["", _PAIRS_LABEL[lang]]
        lines += [f"{i}: {p['a']} <-> {p['b']} ({p['question']})" for i, p in enumerate(pairs)] \
            if pairs else [_PAIRS_NONE[lang]]
    lines += ["", _NEW_LABEL[lang], window_text]
    return "\n".join(lines)


def call_echo(client, model_id: str, user: str, *, system: str, schema: dict = ECHO_SCHEMA,
               max_tokens: Optional[int] = None) -> Tuple[Optional[str], Optional[int], str]:
    """(bullet or None, pair or None, outcome) -- `bullet` (and `pair` with
    it) is None whenever the model says `"new": false`, even if it also
    returned a non-null `bullet`: only a genuinely new thought is ever
    shown. `pair` is whatever integer the model named, unvalidated against
    the actual pair list -- the caller alone knows how many pairs it
    offered."""
    try:
        reply = client.chat(model_id, system, user, schema, max_tokens=max_tokens)
    except Exception:  # noqa: BLE001 -- any client failure is "error", never raised
        return None, None, "error"
    try:
        obj = json.loads(reply.text)
    except (ValueError, AttributeError, TypeError):
        return None, None, "format"
    if not isinstance(obj, dict):
        return None, None, "format"
    is_new, bullet, pair = obj.get("new"), obj.get("bullet"), obj.get("pair")
    if not isinstance(is_new, bool) or (bullet is not None and not isinstance(bullet, str)):
        return None, None, "format"
    if pair is not None and (isinstance(pair, bool) or not isinstance(pair, int)):
        return None, None, "format"
    if isinstance(bullet, str) and not bullet.strip():
        bullet = None
    if not is_new or bullet is None:
        return None, None, "ok"
    return bullet, pair, "ok"


class RollingEcho:
    """The rolling buffer and fire decision, one per active sort step.

    `add_final(at, person, text)` on every new utterance; `maybe_check(at)`
    on every segment boundary (a pause). Returns the (trigger, window_text)
    to send through `call_echo` when a check actually fires, `None`
    otherwise -- the buffer itself is pruned to `window_s` only on a fire,
    not reset: talk survives, unlike an accumulate-then-clear buffer.
    """

    def __init__(self, *, step_s: float = DEFAULT_ECHO_STEP_S, window_s: float = DEFAULT_ECHO_WINDOW_S,
                 pause_s: float = DEFAULT_ECHO_PAUSE_S, min_words: int = DEFAULT_ECHO_MIN_WORDS) -> None:
        self.step_s, self.window_s, self.pause_s, self.min_words = step_s, window_s, pause_s, min_words
        self._buffer: List[Tuple[float, Optional[str], str]] = []
        self._new_words_since_check = 0
        self._step_started_at: Optional[float] = None
        self._last_final_at: Optional[float] = None
        self.emitted: List[str] = []

    def add_final(self, at: float, person: Optional[str], text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        self._buffer.append((at, person, text))
        if self._step_started_at is None:
            self._step_started_at = at
        self._new_words_since_check += len(text.split())
        self._last_final_at = at

    def maybe_check(self, at: float) -> Optional[dict]:
        if self._new_words_since_check < self.min_words:
            return None
        elapsed_pause = at - self._last_final_at if self._last_final_at is not None else 0.0
        elapsed_step = at - self._step_started_at if self._step_started_at is not None else 0.0
        if elapsed_pause < self.pause_s and elapsed_step < self.step_s:
            return None
        trigger = "pause" if elapsed_pause >= self.pause_s else "step"
        cutoff = at - self.window_s
        self._buffer = [e for e in self._buffer if e[0] >= cutoff]
        persons = sorted({p for _, p, _ in self._buffer if p})
        text = " ".join(t for _, _, t in self._buffer)
        self._new_words_since_check = 0
        self._step_started_at = self._last_final_at = None
        return {"trigger": trigger, "text": text, "persons": persons, "existing": list(self.emitted)}

    def note_emitted(self, bullet: str) -> None:
        self.emitted.append(bullet)
