# CoThinker — plugins/interview_round/flow.py: rounds, asker, interviewee and the question deck
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The interview flow of one table: rounds, who asks, who answers, when an
answer ends, and the deck that deals the question cards.

Pure: no I/O, no threads; the clock is injected (`now()`, seconds). The block
feeds events in and applies the effects that come back. Ported from the
previous one-day application; the deck is built from parsed data
(`QuestionDeck.from_data`) instead of a file, so there is no hot reload here.

* A round is what the `questions` intent shows: question id, asker,
  interviewee, the cards. A swipe means "next": it ends the open answer,
  retires the swiped card and opens the next round with rotated roles.
* Round 0 (`q-0`) is the intro round: nobody asks; `interviewee` is whoever
  is introducing themselves, so the phone pulses that name.
* An answer opens with the interviewee's first final (or any final whose
  speaker the STT could not name) and ends when the asker speaks again with
  enough words, or with a swipe or a turn end.
* The chain ends after `laps x ring` turns (laps default: the deck's number
  of sets) or by the desk. `max_s` is display/drift only: a timer never ends
  the interview.

The word thresholds are assumed values, to be checked in a rehearsal.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

TABLE_SIZE = 5
PERSONS: tuple = tuple(f"P{i}" for i in range(1, TABLE_SIZE + 1))
MIN_ASKER_WORDS = 3       # assumption: shorter asker finals are backchannel ("mhm")
MIN_ANSWER_WORDS = 5      # assumption: an answer needs substance before the asker can end it
PULSE_MIN_WORDS = 3       # assumption: shorter partials flap between speakers
OPTION_ID = re.compile(r"\A[A-Za-z0-9_-]{1,32}\Z")
CATEGORIES = frozenset({"montag", "nervt", "traum", "widerstand", "haus"})
STATUSES = frozenset({"draft", "approved"})


@dataclass(frozen=True)
class Option:
    id: str
    text: str


@dataclass(frozen=True)
class Round:
    question_id: str
    asker: Optional[str]
    interviewee: Optional[str]
    options: Tuple[Option, ...]
    theme: Optional[str] = None
    last: bool = False            # the interview's last turn
    role_id: Optional[str] = None  # the answerer's role, set only for a per-role deck

    def payload(self) -> dict:
        """The `questions` payload (`last`, `role_id` are additive)."""
        return {"question_id": self.question_id,
                "options": [{"id": o.id, "text": o.text} for o in self.options],
                "asker": self.asker, "interviewee": self.interviewee, "theme": self.theme,
                "last": self.last, "role_id": self.role_id}


@dataclass(frozen=True)
class QuestionsChanged:
    round: Round
    stale: bool = False


@dataclass(frozen=True)
class PulseTo:
    person: str


@dataclass(frozen=True)
class AnswerEnd:
    question_id: str
    answer_id: str
    asker: Optional[str]
    interviewee: Optional[str]
    reason: str              # "asker" | "swipe" | "turn_done"
    t_start: float
    t_end: float
    raw_from: int            # span of the answer's finals in the raw transcript
    raw_to: int
    n_finals: int
    n_words: int


@dataclass(frozen=True)
class IntroEnded:
    enrolled: Tuple[str, ...]


@dataclass(frozen=True)
class InterviewEnded:
    last_answer_id: Optional[str]
    reason: str              # "turns" | "time"


Effect = Union[QuestionsChanged, PulseTo, AnswerEnd, IntroEnded, InterviewEnded]


@dataclass(frozen=True)
class QuestionSet:
    id: Optional[str]
    theme: Optional[str]
    options: Tuple[Option, ...]


class _Pool:
    """One set's cards. A swiped card is retired, the other shown cards go to
    the back; when fewer than `per_round` remain, the pool refills from the
    whole set in file order."""

    def __init__(self, question_set: QuestionSet, per_round: int) -> None:
        self.id = question_set.id
        self.theme = question_set.theme
        self.per_round = per_round
        self._all = list(question_set.options)
        self._pool = list(question_set.options)

    @property
    def size(self) -> int:
        return len(self._all)

    def shown(self) -> Tuple[Option, ...]:
        return tuple(self._pool[:self.per_round])

    def next_round(self, swiped_id: Optional[str]) -> Tuple[Option, ...]:
        shown = self._pool[:self.per_round]
        kept = [o for o in shown if o.id != swiped_id]
        self._pool = self._pool[self.per_round:] + kept
        if len(self._pool) < self.per_round:
            have = {o.id for o in self._pool}
            self._pool += [o for o in self._all if o.id not in have]
        return self.shown()


class _CardPool:
    """One pool's cards (a role's own pool, or the shared generic pool) for
    a per-role deck. `unseen` holds ids never dealt yet, in file order; `seen`
    holds ids dealt before but not asked (swiped), oldest-shown first;
    `asked` holds ids retired by a swipe, in the order they were asked. An
    asked card never returns to `unseen`/`seen`."""

    def __init__(self, options: Sequence[Option]) -> None:
        self._by_id = {o.id: o for o in options}
        self.unseen: List[str] = [o.id for o in options]
        self.seen: List[str] = []
        self.asked: List[str] = []
        self.total = len(options)

    def option(self, card_id: str) -> Option:
        return self._by_id[card_id]

    def mark_shown(self, card_id: str) -> None:
        """Dealt this round, not swiped: moves to (or back to) the end of `seen`."""
        if card_id in self.unseen:
            self.unseen.remove(card_id)
        elif card_id in self.seen:
            self.seen.remove(card_id)
        else:
            return
        self.seen.append(card_id)

    def mark_asked(self, card_id: str) -> None:
        for bucket in (self.unseen, self.seen):
            if card_id in bucket:
                bucket.remove(card_id)
        self.asked.append(card_id)


class _RolePools:
    """Dealer for a per-role question file: every round deals `per_round`
    cards mixed from the answering role's own pool and the shared generic
    pool.

    `per_round` is 2 (one role question plus one generic): the asker's two tap
    targets must never both come from the role pool, so `_deal` visits each
    configured pool round-robin, one card at a time, rather than draining one
    pool's unseen cards before the other ever gets a turn. Within one pool,
    unseen cards come before seen ones, and only once a pool's own unseen and
    seen cards are exhausted does the generic pool's asked bucket repeat; role
    cards never repeat for this table. A pool already exhausted is skipped,
    never blocking the other pool's turn."""

    def __init__(self, generic: _CardPool, roles: Dict[str, _CardPool], per_round: int) -> None:
        self.generic = generic
        self.roles = roles
        self.per_round = per_round
        self.total = generic.total + sum(p.total for p in roles.values())
        self._shown: Tuple[Tuple[Optional[str], str], ...] = ()  # (role_id or None, card_id)

    def _pool_for(self, key: Optional[str]) -> _CardPool:
        return self.generic if key is None else self.roles[key]

    def shown(self, role_id: Optional[str]) -> Tuple[Option, ...]:
        return self._deal(role_id)

    def next_round(self, swiped_id: Optional[str], role_id: Optional[str]) -> Tuple[Option, ...]:
        for key, card_id in self._shown:
            pool = self._pool_for(key)
            if card_id == swiped_id:
                pool.mark_asked(card_id)
            else:
                pool.mark_shown(card_id)
        return self._deal(role_id)

    def _deal(self, role_id: Optional[str]) -> Tuple[Option, ...]:
        role_pool = self.roles.get(role_id) if role_id is not None else None
        pools: List[Tuple[Optional[str], _CardPool]] = []
        if role_pool is not None:
            pools.append((role_id, role_pool))
        pools.append((None, self.generic))
        queues = {key: list(pool.unseen) + list(pool.seen) for key, pool in pools}
        picked: List[Tuple[Optional[str], str]] = []
        i = 0
        while len(picked) < self.per_round and any(queues[key] for key, _ in pools):
            key, _pool = pools[i % len(pools)]
            if queues[key]:
                picked.append((key, queues[key].pop(0)))
            i += 1
        if len(picked) < self.per_round:
            picked += [(None, cid) for cid in self.generic.asked[:self.per_round - len(picked)]]
        picked = picked[:self.per_round]
        self._shown = tuple(picked)
        return tuple(self._pool_for(key).option(cid) for key, cid in picked)


class QuestionDeck:
    """Deals three cards per round, either (v1) from an ordered list of
    question sets -- lap 1 deals only from set 1, lap 2 only from set 2,
    and so on; after the last set's lap the deck keeps dealing from the
    last set -- or (v2) from a per-role pool mixed with a shared generic
    pool, see `_RolePools`. `lap` is the number of dealt turns per set,
    frozen once via `start_interview()`; v2 decks have no sets and ignore
    it. `from_data()` tells the shapes apart by a top-level `"roles"` key."""

    def __init__(self, options: Sequence[Option], per_round: int = 3) -> None:
        self._init_sets([QuestionSet(None, None, tuple(options))], per_round)

    @classmethod
    def from_sets(cls, sets: Sequence[QuestionSet], per_round: int = 3) -> "QuestionDeck":
        self = cls.__new__(cls)
        self._init_sets(sets, per_round)
        return self

    def _init_sets(self, sets: Sequence[QuestionSet], per_round: int) -> None:
        if not sets:
            raise ValueError("need at least one question set")
        all_ids = [o.id for s in sets for o in s.options]
        for s in sets:
            if len(s.options) < per_round:
                raise ValueError(f"a set needs at least {per_round} questions, got {len(s.options)}")
        if len(set(all_ids)) != len(all_ids):
            raise ValueError("question ids must be unique across sets")
        bad = [i for i in all_ids if not OPTION_ID.match(i)]
        if bad:
            raise ValueError(f"question ids must be tokens: {bad[:3]}")
        self.per_round = per_round
        self._sets = [_Pool(s, per_round) for s in sets]
        self._v2: Optional[_RolePools] = None
        self._lap: Optional[int] = None
        self.status: Optional[str] = None

    def _init_roles(self, generic: Sequence[Option], roles: Dict[str, Sequence[Option]],
                    per_round: int, *, known_role_ids: Optional[frozenset] = None) -> None:
        if known_role_ids is not None:
            unknown = sorted(set(roles) - set(known_role_ids))
            if unknown:
                raise ValueError(f"unknown role id: {unknown}")
        all_ids = [o.id for o in generic] + [o.id for opts in roles.values() for o in opts]
        if len(set(all_ids)) != len(all_ids):
            raise ValueError("question ids must be unique across roles and generic")
        bad = [i for i in all_ids if not OPTION_ID.match(i)]
        if bad:
            raise ValueError(f"question ids must be tokens: {bad[:3]}")
        for role_id, opts in roles.items():
            if len(opts) + len(generic) < per_round:
                raise ValueError(f"role {role_id!r} + generic pool need at least {per_round} "
                                 f"cards combined, got {len(opts) + len(generic)}")
        self.per_round = per_round
        self._sets = None
        self._lap = None
        self.status = None
        self._v2 = _RolePools(_CardPool(generic),
                              {role_id: _CardPool(opts) for role_id, opts in roles.items()}, per_round)

    @classmethod
    def from_data(cls, data: Mapping, *, language: Optional[str] = None,
                  known_role_ids: Optional[frozenset] = None) -> "QuestionDeck":
        """Builds a deck from the parsed question file (a mapping). `language`,
        when given, must match the data's own `"language"` field: a table must
        never deal another language's question set. `known_role_ids`, when
        given, are the valid ids of a per-role deck's `"roles"` keys."""
        if not isinstance(data, Mapping):
            raise ValueError("question data must be a mapping")
        if language is not None and data.get("language") != language:
            raise ValueError(f"language {data.get('language')!r}, table is {language!r}")
        status = data.get("status")
        if status is not None and status not in STATUSES:
            raise ValueError(f"unknown status: {status!r}")
        if "roles" in data and "generic" in data:
            generic = [Option(str(q["id"]), str(q["text"])) for q in data["generic"]]
            roles = {role_id: [Option(str(q["id"]), str(q["text"])) for q in qs]
                     for role_id, qs in data["roles"].items()}
            deck = cls.__new__(cls)
            # 2, not 3 -- the asker's screen shows exactly 2 real cards: one role + one generic.
            deck._init_roles(generic, roles, per_round=2, known_role_ids=known_role_ids)
        else:
            raw_sets = (data["sets"] if "sets" in data
                        else [{"id": None, "theme": None, "questions": data["questions"]}])
            sets = []
            for raw in raw_sets:
                options = []
                for q in raw["questions"]:
                    category = q.get("category")
                    if category is not None and category not in CATEGORIES:
                        raise ValueError(f"unknown category: {category!r}")
                    options.append(Option(str(q["id"]), str(q["text"])))
                sets.append(QuestionSet(raw.get("id"), raw.get("theme"), tuple(options)))
            deck = cls.from_sets(sets)
        deck.status = status
        return deck

    @property
    def size(self) -> int:
        return self._v2.total if self._v2 is not None else sum(p.size for p in self._sets)

    @property
    def n_sets(self) -> int:
        return 1 if self._v2 is not None else len(self._sets)

    def start_interview(self, lap: int) -> None:
        if self._v2 is None:
            self._lap = lap

    def theme_for(self, round_no: int) -> Optional[str]:
        if self._v2 is not None:
            return None
        return self._sets[self._index_for(round_no)].theme

    def shown(self, round_no: int = 0, role_id: Optional[str] = None) -> Tuple[Option, ...]:
        if self._v2 is not None:
            return self._v2.shown(role_id)
        return self._sets[self._index_for(round_no)].shown()

    def next_round(self, swiped_id: Optional[str], round_no: int = 0,
                   role_id: Optional[str] = None) -> Tuple[Option, ...]:
        if self._v2 is not None:
            return self._v2.next_round(swiped_id, role_id)
        return self._sets[self._index_for(round_no)].next_round(swiped_id)

    def _index_for(self, round_no: int) -> int:
        if self._lap is None or round_no <= 0:
            return 0
        return min((round_no - 1) // self._lap, len(self._sets) - 1)


class Flow:
    def __init__(self, deck: QuestionDeck, now: Callable[[], float], *,
                 min_asker_words: int = MIN_ASKER_WORDS,
                 min_answer_words: int = MIN_ANSWER_WORDS, pulse_min_words: int = PULSE_MIN_WORDS,
                 laps: Optional[int] = None, max_s: float = 0.0,
                 ring_order: Optional[Callable[[], Sequence[str]]] = None,
                 persons: Sequence[str] = PERSONS) -> None:
        self.deck = deck
        self.now = now
        self.min_asker_words = min_asker_words
        self.min_answer_words = min_answer_words
        self.pulse_min_words = pulse_min_words
        self.laps = laps
        self.max_s = max_s
        # The caller supplies the table's own role order (not whoever happened to
        # introduce first); no callback -> the fixed `persons` tuple.
        self.ring_order = ring_order
        self.persons: Tuple[str, ...] = tuple(persons)
        self.turns: Optional[int] = None          # frozen at the intro end
        self.interview_started: Optional[float] = None
        self._last_answer_id: Optional[str] = None
        self.phase = "intro"
        self.round_no = 0
        self.introduced: List[str] = []
        self.enrolled: List[str] = []
        self.enroll_pending: set = set()
        self.intro_person: Optional[str] = None
        self.last_pulse: Optional[str] = None
        self._ring: Tuple[str, ...] = self.persons
        self._answer: Optional[dict] = None
        self._answers = 0
        # Lap 1 opens each person's own answering round (`start_answering`)
        # right after their own turn, before every seat has enrolled -- `phase`
        # alone stays "intro" until then. `on_final` needs the round's own
        # open/closed state, not just `phase`, to know whether an answer may open.
        self._round_open = False
        self.round = Round("q-0", None, None, deck.shown(), deck.theme_for(0))

    # --- who ---
    def ring(self) -> Tuple[str, ...]:
        """Rotation order: frozen at the intro end. Before that, the injected
        `ring_order` when it names at least two people, else the fixed
        `persons` tuple -- never derived from who introduced first."""
        if self.phase == "interview":
            return self._ring
        if self.ring_order is not None:
            order = tuple(self.ring_order())
            if len(order) >= 2:
                return order
        return self.persons

    def speaker_fallback(self) -> Optional[str]:
        """Who a voice the STT could not name is shown under. Nobody once the
        interview is done: later talk is not filed under the last interviewee."""
        if self.phase == "done":
            return None
        return self.intro_person if self.phase == "intro" else self.round.interviewee

    def answer_open(self) -> bool:
        return self._answer is not None

    # --- events ---
    def on_swipe(self, question_id: str) -> List[Effect]:
        if self.phase == "done":
            return []                            # later steps belong to the caller
        ids = {o.id for o in self.round.options}
        if question_id not in ids and question_id != self.round.question_id:
            return [QuestionsChanged(self.round, stale=True)]
        swiped = question_id if question_id in ids else None
        if self.phase == "intro":
            return self._end_intro(swiped, deal=True)
        effects: List[Effect] = []
        end = self._close_answer("swipe")
        if end is not None:
            effects.append(end)
        if self.round.last:
            self.phase = "done"
            reason = "turns" if self.turns is not None and self.round_no >= self.turns else "time"
            effects.append(InterviewEnded(self._last_answer_id, reason))
            return effects
        effects.append(QuestionsChanged(self._next_round(swiped, deal=True)))
        return effects

    def on_final(self, person: Optional[str], source: str, n_words: int,
                 raw_from: int, raw_to: int) -> List[Effect]:
        """One STT final. `source` is "stt" when the label named a person,
        "flow" when the caller fell back to `speaker_fallback()`."""
        if (self.phase != "interview" and not self._round_open) or n_words <= 0:
            return []
        r = self.round
        a = self._answer
        if source == "stt" and person is not None and person == r.asker:
            if (a is not None and n_words >= self.min_asker_words
                    and a["n_words"] >= self.min_answer_words):
                return [self._close_answer("asker")]
            if a is not None:                    # stays inside the answer, but its words
                self._extend(a, 0, raw_to)       # do not count toward the answer's length
            return []
        if a is None:
            if source == "stt" and person != r.interviewee:
                return []                        # a known third person opens nothing
            self._answers += 1
            self._answer = {"id": f"a-{self._answers}", "t_start": self.now(), "raw_from": raw_from,
                            "raw_to": raw_to, "n_finals": 1, "n_words": n_words}
            return []
        self._extend(a, n_words, raw_to)
        return []

    def on_speaker(self, person: Optional[str], source: str, n_words: int, final: bool) -> List[Effect]:
        """A known speaker took over (a final, or a partial with enough words)."""
        if self.phase == "done":
            return []
        if source != "stt" or person not in self.persons:
            return []
        if not final and n_words < self.pulse_min_words:
            return []
        if person == self.last_pulse:
            return []
        self.last_pulse = person
        return [PulseTo(person)]

    def on_vad(self, speaking: bool) -> List[Effect]:
        """Confirmation from the phone's VAD: pulse the flow's guess."""
        if not speaking:
            return []
        who = self.speaker_fallback()
        if who is None:
            return []
        self.last_pulse = who
        return [PulseTo(who)]

    def on_intro(self, person: str) -> List[Effect]:
        if person not in self.persons:
            return []
        if person not in self.introduced:
            self.introduced.append(person)
        if self.phase != "intro":
            return []          # a late joiner: name kept by the caller, ring unchanged
        self.intro_person = person
        self.enroll_pending.add(person)
        return []              # no placeholder round: the real round opens via start_answering()

    def on_enroll_result(self, person: str, ok: bool) -> List[Effect]:
        """A success does not wait for the rest of the table: the caller opens
        THIS person's own turn right away (`start_answering`). Only the LAST of
        the table's seats still freezes the ring and ends lap 1."""
        self.enroll_pending.discard(person)
        if ok and person not in self.enrolled:
            self.enrolled.append(person)
        if self.phase == "intro" and len(self.enrolled) == len(self.persons):
            return self._freeze_ring()
        return []

    def start_answering(self, interviewee: str, asker: Optional[str], *,
                        role_id: Optional[str] = None) -> List[Effect]:
        """Deals this turn's cards and opens its Round only now, at the answering
        turn. Lap 1: called once the just-detected role's window closes. Lap 2+:
        called at the turn start, interviewee and asker already known from the
        frozen ring. The caller computes `interviewee`/`asker`/`role_id`; this
        mirrors `_next_round()` but takes them as given instead of deriving them
        from `self._ring`/`round_no`."""
        self.round_no += 1
        options = (self.deck.next_round(None, self.round_no, role_id=role_id) if self.round_no > 1
                   else self.deck.shown(self.round_no, role_id=role_id))
        last = self.turns is not None and self.round_no >= self.turns   # never from time
        self.round = Round(f"q-{self.round_no}", asker, interviewee, options,
                           self.deck.theme_for(self.round_no), last, role_id)
        # this round is now open for answering, regardless of `phase` -- lap 1
        # calls this while `phase` is still "intro".
        self._round_open = True
        return [QuestionsChanged(self.round)]

    def end_turn(self) -> List[Effect]:
        """The turn's Done while answering -- closes the open answer (like a
        swipe would) and, on the chain's last turn, ends the interview exactly
        as `on_swipe` does. Unlike a swipe, it deals no new round: the next
        turn's round opens separately, via `start_answering()`, once the caller
        knows who it is for."""
        self._round_open = False
        effects: List[Effect] = []
        end = self._close_answer("turn_done")
        if end is not None:
            effects.append(end)
        if self.round.last:
            self.phase = "done"
            reason = "turns" if self.turns is not None and self.round_no >= self.turns else "time"
            effects.append(InterviewEnded(self._last_answer_id, reason))
        return effects

    def tick(self) -> List[Effect]:
        # Timers are information only: `max_s` running out never marks a round
        # `last`; the interview ends by the desk (or an explicit `laps` count).
        # `max_s` stays for the display/drift only.
        return []

    def _time_up(self) -> bool:
        """Display only: never feeds a state change."""
        return (self.max_s > 0 and self.interview_started is not None
                and self.now() - self.interview_started >= self.max_s)

    # --- internal ---
    def _end_intro(self, swiped_id: Optional[str], deal: bool) -> List[Effect]:
        effects = self._freeze_ring()
        self.intro_person = None
        return effects + [QuestionsChanged(self._next_round(swiped_id, deal))]

    def _freeze_ring(self) -> List[Effect]:
        """The ring/turns-count half of `_end_intro`, without dealing a round:
        the round for whoever just enrolled opens separately via
        `start_answering()`."""
        self._ring = self.ring()
        self.deck.start_interview(len(self._ring))
        self.phase = "interview"
        self.turns = (self.laps or self.deck.n_sets) * len(self._ring)
        if self.interview_started is None:      # the clock starts at the first introduction
            self.interview_started = self.now()
        return [IntroEnded(tuple(sorted(self.enrolled)))]

    def _next_round(self, swiped_id: Optional[str], deal: bool) -> Round:
        self.round_no += 1
        ring = self._ring
        options = (self.deck.next_round(swiped_id, self.round_no) if deal
                   else self.deck.shown(self.round_no))
        last = self.turns is not None and self.round_no >= self.turns   # never from time
        self.round = Round(f"q-{self.round_no}", ring[(self.round_no - 1) % len(ring)],
                           ring[self.round_no % len(ring)], options, self.deck.theme_for(self.round_no), last)
        return self.round

    def _close_answer(self, reason: str) -> Optional[AnswerEnd]:
        a, self._answer = self._answer, None
        if a is None:
            return None
        r = self.round
        self._last_answer_id = a["id"]
        return AnswerEnd(r.question_id, a["id"], r.asker, r.interviewee, reason, a["t_start"],
                         self.now(), a["raw_from"], a["raw_to"], a["n_finals"], a["n_words"])

    @staticmethod
    def _extend(a: dict, n_words: int, raw_to: int) -> None:
        a["raw_to"] = raw_to
        a["n_finals"] += 1
        a["n_words"] += n_words
