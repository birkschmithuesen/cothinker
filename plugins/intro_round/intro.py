# CoThinker — plugins/intro_round/intro.py: fixed seat-order introduction round
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`IntroRound`: one person at a time introduces themselves, in a fixed
order set once at construction (the previous one-day implementation's
"Vorstellen" round) -- never the tap-to-claim queue an open-discussion
block drives. Pure, no I/O; the clock is injected (`now()`, seconds).

Ported from the previous one-day implementation's own pure introduction
round module; the state machine (`on_speak`/`on_done`/`tick`/`skip`/
`add_late`/`payload`) is unchanged. `force_end()` is new here: the block
host's own answer to an operator moving the room on while the round is
still running (the previous implementation only ever discarded its round
object at that point, with no equivalent pure effect of its own)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple, Union

DEFAULT_PER_PERSON_S = 60.0    # the previous implementation's own CLI default
DEFAULT_BLINK_S = 1.5          # long enough to read as a signal, short enough not to stall the room


@dataclass(frozen=True)
class MicGranted:
    person: str


@dataclass(frozen=True)
class MicReleased:
    person: str
    expired: bool   # True: the own timer ran out; False: a real Done tap (or an operator end)


@dataclass(frozen=True)
class AdvancedTo:
    person: Optional[str]   # None once every seat has introduced itself


@dataclass(frozen=True)
class IntroRoundEnded:
    pass


Effect = Union[MicGranted, MicReleased, AdvancedTo, IntroRoundEnded]


class IntroRound:
    """`order`: fixed seat order, earliest seat first, built once when the
    round starts. `per_person_s`: each person's own speaking time. `blink_s`:
    how long the expired ring stays red before the desk/surface auto-advances
    -- display only, the round itself never acts on it beyond `tick()`
    recording `expired_at`."""

    def __init__(self, order: Tuple[str, ...], now: Callable[[], float], per_person_s: float,
                blink_s: float = DEFAULT_BLINK_S) -> None:
        self.order = tuple(order)
        self.now = now
        self.per_person_s = per_person_s
        self.blink_s = blink_s
        self.idx = 0
        self.speaking: Optional[str] = None
        self.started_at: Optional[float] = None
        self.expired_at: Optional[float] = None
        self.done: List[str] = []
        self.skipped: List[str] = []   # passed over by the desk/a dead phone, never re-queued

    @property
    def current(self) -> Optional[str]:
        """Whose turn it is to tap Speak -- or who already holds it. None once the whole
        order is through (IntroRoundEnded already fired)."""
        return self.order[self.idx] if self.idx < len(self.order) else None

    @property
    def finished(self) -> bool:
        return self.idx >= len(self.order)

    def remaining_s(self, now: Optional[float] = None) -> Optional[float]:
        """None while nobody is speaking -- there is nothing to count down."""
        if self.speaking is None or self.started_at is None:
            return None
        t = self.now() if now is None else now
        return self.per_person_s - (t - self.started_at)

    def on_speak(self, person: str) -> List[Effect]:
        """A no-op for anyone but the current seat, or while someone already holds the
        mic -- the fixed order is the only way in, never a second claim on top."""
        if person != self.current or self.speaking is not None:
            return []
        self.speaking = person
        self.started_at = self.now()
        self.expired_at = None
        return [MicGranted(person)]

    def on_done(self, person: str) -> List[Effect]:
        if person != self.speaking:
            return []
        return self._finish(expired=False)

    def tick(self) -> List[Effect]:
        """Timers are information only: the own time running out (and its blink) is
        shown on the surface, but never ends the turn on its own -- only Done, a
        skip or a forced end do (`on_done`/`skip`/`force_end`). Still arms
        `expired_at` once, so the display can tell "over time" apart."""
        if self.speaking is None:
            return []
        remaining = self.remaining_s()
        if remaining is not None and remaining <= 0 and self.expired_at is None:
            self.expired_at = self.now()
        return []

    def _finish(self, *, expired: bool) -> List[Effect]:
        person = self.speaking
        self.done.append(person)
        self.speaking, self.started_at, self.expired_at = None, None, None
        self.idx += 1
        effects: List[Effect] = [MicReleased(person, expired), AdvancedTo(self.current)]
        if self.finished:
            effects.append(IntroRoundEnded())
        return effects

    def skip(self) -> List[Effect]:
        """Pass over the CURRENT seat, whether or not it ever tapped Speak -- the
        desk's "Next person" control and a dead-phone auto-skip. A seat already
        mid-turn finishes like a Done tap (its words count); one that never spoke
        goes to `skipped`. No re-queue either way: it stays in `order`, so
        `add_late()` never appends it again in this round."""
        if self.current is None:
            return []
        if self.speaking is not None:
            return self._finish(expired=False)
        self.skipped.append(self.current)
        self.idx += 1
        effects: List[Effect] = [AdvancedTo(self.current)]
        if self.finished:
            effects.append(IntroRoundEnded())
        return effects

    def force_end(self) -> List[Effect]:
        """The operator ends the round right now, independent of whose turn it is or
        how many are left -- every seat not yet done (the one speaking included)
        is marked skipped, and the round is finished. Unlike `skip()`, this never
        lets a mid-turn seat finish as done: the round is over before it gets the
        chance. A no-op once the round is already finished."""
        if self.finished:
            return []
        effects: List[Effect] = []
        if self.speaking is not None:
            effects.append(MicReleased(self.speaking, False))
            self.speaking, self.started_at, self.expired_at = None, None, None
        self.skipped.extend(p for p in self.order[self.idx:] if p not in self.done)
        self.idx = len(self.order)
        effects.append(IntroRoundEnded())
        return effects

    def add_late(self, person: str) -> List[Effect]:
        """A seat that (re)connects during the round but was not among the seats the
        round started with is appended to its end -- never lost just because it
        missed that one moment. If the round had already run through everyone it
        DID know about (`finished`), appending reopens it for exactly this
        latecomer. A no-op for a seat already in `order` -- due later, mid-turn, or
        already spoken; `order` membership alone decides, `done` is a subset of
        it."""
        if person in self.order:
            return []
        self.order = self.order + (person,)
        return [AdvancedTo(self.current)]

    def payload(self) -> dict:
        """The room-facing `vorstellen:room` view intent's payload -- additive, so
        an older surface ignores a field it does not know."""
        return {"order": list(self.order), "current": self.current, "speaking": self.speaking,
                "started_at": self.started_at, "per_person_s": self.per_person_s,
                "done": list(self.done), "skipped": list(self.skipped)}
