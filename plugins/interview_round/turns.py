# CoThinker — plugins/interview_round/turns.py: turns of the interview at one table (seats mode)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Who asks and who answers at one table, turn by turn (seats mode).

Pure state machine, no sockets and no files: every method returns the list of
`(kind, payload)` results it produced and the block turns those into view
intents and core events. Kinds: `turn`, `questions`, `start_lock`, `seats`,
`picked` (view intents); `out` (a `block_output` payload); `archive` (a state
file `(name, data)` the block writes).

Ported from the previous one-day application's table hub (turn start and end,
the connected-seat ring, passing a turn, rewinding and resetting the round,
the start lock). One table runs one state machine:

* `ready` -> a turn starts -> `answering` -> Done -> `pass_on` -> the next
  turn starts at once when seats are connected (no phone has to tap Start).
* The answerer is the next CONNECTED seat after the previous turn's seat
  (the very first turn starts at the start seat, or the next connected seat
  after it); the asker is the connected seat right before the answerer. A
  seat without a phone is skipped at once; a seat that logs in later joins
  when the ring reaches it.
* The person of seat `k` is `P<k>`; its role (label, object, id) comes from
  the roles of the config. The question cards come from the flow's deck.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .flow import (AnswerEnd, Flow, IntroEnded, InterviewEnded, PulseTo,
                   QuestionDeck, QuestionsChanged)
from .seats import asker_seat, next_connected_seat, seats_payload

Result = Tuple[str, dict]

TURN_ACTIVE_STATES = frozenset({"listening", "detected", "not_recognised", "answering"})
OWN_QUESTION_ID = "own"   # the asker's third tap option: a control, never a deck card
DEFAULT_RING_SIZE = 5


@dataclass
class TableConfig:
    ring_size: int = DEFAULT_RING_SIZE
    start_seat: int = 1
    laps: Optional[int] = None
    max_s: float = 0.0
    start_from_desk: bool = False
    roles: Sequence[Mapping] = field(default_factory=list)
    icons: Mapping[str, str] = field(default_factory=dict)
    questions: Optional[Mapping] = None
    language: Optional[str] = None


def person_for_seat(seat: int) -> str:
    return f"P{seat}"


def seat_of_person(person: Optional[str], ring_size: int) -> Optional[int]:
    """`P3` -> 3; anything that is not a person of this ring -> None."""
    if not isinstance(person, str) or not person.startswith("P") or not person[1:].isdigit():
        return None
    seat = int(person[1:])
    return seat if 1 <= seat <= ring_size else None


def role_label(role: Mapping) -> str:
    """"given · short" when the role has a given name, "short" alone otherwise."""
    given = role.get("given")
    return f"{given} · {role['short']}" if given else role["short"]


def next_target(question_id: str, round_id: str, option_ids: Sequence[str], picks: Mapping[str, str]) -> str:
    """What to feed `Flow.on_swipe`: a Next (`q-N` of the current round) with a
    question picked in that round retires that card; everything else passes
    through (a stale `q-N` stays stale, so a double tap never advances twice)."""
    if question_id == round_id:
        picked = picks.get(round_id)
        if picked in option_ids:
            return picked
    return question_id


def valid_pick(msg: Mapping, round_id: str, option_ids: Sequence[str]) -> Optional[str]:
    """The picked card id, if the pick is for a card of the current round, or
    for the own-question control (never a card, but still worth broadcasting)."""
    if msg.get("question_id") != round_id:
        return None
    oid = msg.get("option_id")
    return oid if isinstance(oid, str) and (oid in option_ids or oid == OWN_QUESTION_ID) else None


class Turns:
    def __init__(self, cfg: TableConfig, now: Callable[[], float], block_id: str) -> None:
        self.cfg = cfg
        self.now = now
        self.block_id = block_id
        roles = [r for r in cfg.roles if isinstance(r.get("short"), str)]
        if roles and all(isinstance(r.get("seat_order"), int) for r in roles):
            roles = sorted(roles, key=lambda r: r["seat_order"])
        self.ring_size = len(roles) if roles else cfg.ring_size
        # the role ring starts at this table's start seat; the seat ring does too
        offset = (cfg.start_seat - 1) % self.ring_size if self.ring_size > 0 else 0
        self.start_offset = offset
        names = [r["short"] for r in roles]
        self.role_names: List[str] = names[offset:] + names[:offset] if names else []
        self.roles_by_short: Dict[str, Mapping] = {r["short"]: r for r in roles}
        self.persons = tuple(person_for_seat(s) for s in range(1, self.ring_size + 1))
        self._role_ids = frozenset(r["id"] for r in roles if isinstance(r.get("id"), str))
        self.connected: set = set()
        self.ever: set = set()
        self.start_locked = bool(cfg.start_from_desk)
        self.started = False          # the interview cue was entered at least once
        self.in_cue = False           # ... and the table is in it right now
        self.ended = False            # the interview is over; a later step owns the table
        self.turn_no = 0
        self.turn_state = "ready"
        self.turn_person: Optional[str] = None
        self.iv_turn_seat: Optional[int] = None
        self.picks: Dict[str, str] = {}
        self._spoken = False
        self._holder_recorded: Optional[str] = None
        self._ignored_starts = 0
        self._lock_rejections = 0
        self._clock_sent = False
        self._pending: Dict[Optional[str], List[str]] = {}
        self._raw_pos = 0
        self._out: List[Result] = []
        self.flow = self._new_flow()

    # --- helpers -------------------------------------------------------------
    def _new_flow(self) -> Flow:
        if self.cfg.questions is None:
            # no question data: turns and seats run, the deck is simply empty
            deck = QuestionDeck.from_data({"roles": {}, "generic": []})
        else:
            deck = QuestionDeck.from_data(self.cfg.questions, language=self.cfg.language,
                                          known_role_ids=self._role_ids or None)
        flow = Flow(deck, self.now, laps=self.cfg.laps, max_s=self.cfg.max_s,
                    ring_order=self._ring_order, persons=self.persons)
        self._clock_sent = False
        return flow

    def _ring_order(self) -> Tuple[str, ...]:
        """The people of the seats that have logged in so far, in the table's role
        order (starting at the start seat). With fewer than two the flow falls
        back to all the table's persons. The flow freezes this at the intro end."""
        n = self.ring_size
        seats = [((self.start_offset + i) % n) + 1 for i in range(n)]
        return tuple(person_for_seat(s) for s in seats if s in self.ever)

    def _push(self, kind: str, payload: dict) -> None:
        self._out.append((kind, payload))

    def _take(self) -> List[Result]:
        out, self._out = self._out, []
        return out

    def _out_event(self, **fields) -> None:
        self._push("out", {"from": self.block_id, **fields})

    def _role_for_seat(self, seat: Optional[int]) -> Optional[Mapping]:
        if seat is None:
            return None
        for role in self.roles_by_short.values():
            if role.get("seat_order") == seat:
                return role
        return None

    def _role_for(self, person: Optional[str]) -> Optional[Mapping]:
        return self._role_for_seat(seat_of_person(person, self.ring_size))

    def _role_id_for(self, person: Optional[str]) -> Optional[str]:
        role = self._role_for(person)
        return role.get("id") if role else None

    def _seat_object(self, seat: Optional[int]) -> Optional[str]:
        role = self._role_for_seat(seat)
        return role.get("object") if role else None

    def _object_for_turn(self, turn_no: int) -> Optional[str]:
        if not self.role_names:
            return None
        idx = (max(turn_no, 1) - 1) % len(self.role_names)
        role = self.roles_by_short.get(self.role_names[idx])
        return role.get("object") if role else None

    def _step_none(self) -> bool:
        """The interview is the table's step right now (or no step has started yet)."""
        return not self.ended and (self.in_cue or not self.started)

    # --- the seat ring -------------------------------------------------------
    def _ring_active(self) -> bool:
        """The ring walks over CONNECTED seats only, once the interview runs and
        every seat of the ring has a role."""
        return (self.in_cue and not self.ended and bool(self.ever) and bool(self.role_names)
                and all(self._role_for_seat(s) is not None for s in range(1, self.ring_size + 1)))

    def _iv_next_seat(self) -> Optional[int]:
        n = self.ring_size
        if not self.connected or n <= 0:
            return None
        if self.iv_turn_seat is None:
            first = self.start_offset + 1
            return first if first in self.connected else next_connected_seat(first, self.connected, n)
        return next_connected_seat(self.iv_turn_seat, self.connected, n)

    def _mic_seat(self) -> int:
        """The seat whose phone is mic right now. While a turn runs this is
        pinned to that turn's own position, connected or not; only while
        waiting for the next turn does an empty seat get skipped."""
        n = self.ring_size
        if n <= 0:
            return 1
        pending = self._step_none() and self.turn_state in ("ready", "pass_on")
        if self._ring_active():
            seat = self._iv_next_seat() if pending else self.iv_turn_seat
            if seat is not None:
                return seat
        turn_no = self.turn_no + 1 if pending else max(self.turn_no, 1)
        naive = ((turn_no - 1 + self.start_offset) % n) + 1
        if not pending or naive in self.connected:
            return naive
        skipped = next_connected_seat(naive, self.connected, n)
        return skipped if skipped is not None else naive

    def _asker_for_turn(self, turn_no: int) -> Optional[str]:
        ring = self.flow.ring()
        n = len(ring)
        if n == 0:
            return None
        return ring[(turn_no - 2) % n]

    # --- payloads ------------------------------------------------------------
    def _turn_mic_open(self) -> bool:
        """In seat mode an interview turn opens without the mic: the
        interviewee's Speak tap opens it."""
        if not self.connected or not self._step_none():
            return True
        return self._spoken

    def _start_role_label(self) -> Optional[str]:
        if not self.role_names:
            return None
        role = self.roles_by_short.get(self.role_names[0])
        return role_label(role) if role is not None else None

    def turn_payload(self) -> dict:
        lap = max(((max(self.turn_no, 1) - 1) // self.ring_size) + 1, 2)
        role = self._role_for(self.turn_person)
        obj, next_obj = self._object_for_turn(self.turn_no), self._object_for_turn(self.turn_no + 1)
        if self._ring_active():
            # the seat ring skips empty seats: hint the seats it really goes to
            pending = self.turn_state in ("ready", "pass_on")
            cur = self._iv_next_seat() if pending else self.iv_turn_seat
            nxt = next_connected_seat(cur, self.connected, self.ring_size) if cur else None
            obj, next_obj = self._seat_object(cur), self._seat_object(nxt)
        return {"state": self.turn_state, "lap": lap, "first": self.turn_no <= 1,
                "mic_open": self._turn_mic_open(),
                "person": self.turn_person,
                "expected_label": role_label(role) if role else None, "card": None,
                "object": obj, "next_object": next_obj,
                "start_role": self._start_role_label(),
                "past_role_finding": True}

    def _seats_payload(self) -> dict:
        n = self.ring_size
        roles = [self._role_for_seat(s) for s in range(1, n + 1)]
        objects = [r.get("object", "") if r else "" for r in roles]
        icons = [self.cfg.icons.get(o) or "" for o in objects]
        names = [r.get("given", "") if r else "" for r in roles]
        start = (self._mic_seat() if self._step_none() and self.turn_state in ("ready", "pass_on")
                 else None)
        return seats_payload(self.connected, n, objects, icons, names, start, self.ever)

    def _emit_turn(self) -> None:
        self._push("turn", self.turn_payload())

    def _emit_seats(self) -> None:
        self._push("seats", self._seats_payload())

    def _emit_questions(self) -> None:
        if self.cfg.questions is None:
            return                      # no question data: no question round to show
        self._push("questions", self.flow.round.payload())

    def _record_holder(self) -> None:
        """The mic holder: the turn owner while a turn runs, nobody otherwise.
        One `turn` block output per actual change."""
        holder = self.turn_person if self.turn_state in TURN_ACTIVE_STATES else None
        if holder == self._holder_recorded:
            return
        self._holder_recorded = holder
        self._push("out", {"turn": {"person": holder, "at": self.now()}})

    def _note_clock(self) -> None:
        started = self.flow.interview_started
        if started is not None and not self._clock_sent:
            self._clock_sent = True
            self._out_event(interview_clock={"started_at": started})

    # --- flow effects --------------------------------------------------------
    def _apply(self, effects) -> None:
        for e in effects:
            if isinstance(e, QuestionsChanged):
                self._emit_questions()
            elif isinstance(e, AnswerEnd):
                self._out_event(answer_end={
                    "question_id": e.question_id, "answer_id": e.answer_id, "asker": e.asker,
                    "interviewee": e.interviewee, "reason": e.reason, "t_start": e.t_start,
                    "t_end": e.t_end, "n_finals": e.n_finals, "n_words": e.n_words})
            elif isinstance(e, InterviewEnded):
                self._interview_ended(e)
            elif isinstance(e, (IntroEnded, PulseTo)):
                pass
        self._note_clock()

    def _interview_ended(self, e: InterviewEnded) -> None:
        self._out_event(interview_ended={"reason": e.reason, "last_answer_id": e.last_answer_id,
                                         "at": self.now()})
        self._leave_step()

    def _leave_step(self) -> None:
        """A later step owns the table: a turn still open is over, nobody holds the mic."""
        if self.ended:
            return
        self.ended = True
        if self.turn_state != "ready" or self.turn_person is not None:
            self.turn_state, self.turn_person = "ready", None
            self._emit_turn()
        self._record_holder()

    # --- presence ------------------------------------------------------------
    def set_presence(self, seat: int, connected: bool) -> List[Result]:
        if not isinstance(seat, int) or isinstance(seat, bool) or not 1 <= seat <= self.ring_size:
            return []
        if connected:
            self.connected.add(seat)
            self.ever.add(seat)
            # the start lock goes out BEFORE anything else, so a fresh phone already knows it
            self._push("start_lock", {"locked": self.start_locked})
            self._emit_seats()
            if self.in_cue or self.ended:
                self._emit_turn()
        else:
            self.connected.discard(seat)
            self._emit_seats()
        return self._take()

    # --- phase ---------------------------------------------------------------
    def enter(self) -> List[Result]:
        """The interview cue starts: release the start lock, show the first
        round, end the intro, and open the first turn at once."""
        if self.in_cue:
            return []
        self.started, self.in_cue, self.ended = True, True, False
        self._release_start_lock()
        self._emit_questions()
        n = self.ring_size
        first_seat = (((self.turn_no + 1 - 1 + self.start_offset) % n) + 1) if n > 0 else 1
        if self.flow.phase == "intro" and (first_seat in self.connected
                                           or (self.connected and self._ring_active())):
            self._apply(self.flow._freeze_ring())
        self._maybe_auto_start_next_turn()
        self._emit_turn()
        return self._take()

    def leave(self) -> List[Result]:
        """The table moves on to a later cue."""
        if not self.in_cue:
            return []
        self._leave_step()
        self.in_cue = False
        return self._take()

    def intro_done(self) -> List[Result]:
        """The introduction ended: the ring freezes and the interview clock starts."""
        if self.flow.phase == "intro":
            self._apply(self.flow._freeze_ring())
        return self._take()

    def _release_start_lock(self) -> None:
        if not self.start_locked:
            return
        self.start_locked = False
        self._push("start_lock", {"locked": False})
        self._push("archive", {"name": "start_lock.json", "data": {"locked": False}})

    # --- turns ---------------------------------------------------------------
    def turn_start(self) -> List[Result]:
        self._turn_start()
        return self._take()

    def _turn_start(self) -> None:
        if self.ended:
            return
        if self.turn_state not in ("ready", "pass_on"):
            # a stale phone Start after the turn already auto-opened: ignored
            self._ignored_starts += 1
            return
        if self.start_locked:
            self._lock_rejections += 1
            return
        self.turn_no += 1
        if self.flow.interview_started is None:
            self.flow.interview_started = self.now()
            self._note_clock()
        self._spoken = False                  # every new turn waits for its own Speak
        seat = self._iv_next_seat() if self._ring_active() else None
        person = person_for_seat(seat) if seat is not None else None
        if person is not None:
            # answerer = the next connected seat, asker = the connected seat before it
            self.iv_turn_seat = seat
            self.turn_person = person
            asker_seat_no = asker_seat(seat, self.connected, self.ring_size)
            asker = person_for_seat(asker_seat_no) if asker_seat_no is not None else None
        else:
            ring = self.flow.ring()
            self.turn_person = ring[(self.turn_no - 1) % len(ring)]
            asker = self._asker_for_turn(self.turn_no)
        self.turn_state = "answering"
        self._apply(self.flow.start_answering(self.turn_person, asker,
                                              role_id=self._role_id_for(self.turn_person)))
        self._record_holder()
        self._emit_turn()

    def turn_speak(self, seat: Optional[int]) -> List[Result]:
        """The interviewee's Speak tap opens the mic. Only the seat whose turn it is."""
        if (not self._step_none() or self.turn_state in ("ready", "pass_on") or self._spoken
                or seat is None or seat != self._mic_seat()):
            return []
        self._spoken = True
        self._emit_turn()
        return self._take()

    def turn_done(self) -> List[Result]:
        if self.turn_state == "answering":
            # a speaker's Done can land before the sentence is closed: whatever
            # is still collecting is flushed into the closing answer first
            self._flush_pending()
            self._apply(self.flow.end_turn())
            self.turn_state = "pass_on"
            self._record_holder()
            self._emit_turn()
            self._maybe_auto_start_next_turn()
        return self._take()

    def _maybe_auto_start_next_turn(self) -> None:
        """The previous speaker's Done opens the NEXT holder's mic at once. Only
        with seats connected, never once the interview is over. While the flow
        still reports its intro (no ring frozen yet), a next seat without a
        phone waits for the desk instead."""
        if not self.connected or not self._step_none() or self.flow.phase == "done":
            return
        if self.flow.phase == "intro":
            n = self.ring_size
            naive = ((self.turn_no + 1 - 1 + self.start_offset) % n) + 1 if n > 0 else 1
            if naive not in self.connected:
                return
        self._turn_start()

    def pass_turn(self) -> Tuple[List[Result], dict]:
        """The desk's emergency hand-over: close the open answer (kept, same as a
        real Done), hand the turn to the next person per the normal rotation."""
        if self.ended or self.flow.phase == "done":
            return self._take(), {"ok": False, "error": "interview_over"}
        from_seat = self._mic_seat()
        if self.turn_state == "answering":
            self._apply(self.flow.end_turn())
        self.turn_state, self.turn_person = "pass_on", None
        self._record_holder()
        self._emit_turn()
        self._maybe_auto_start_next_turn()
        to_seat = self._mic_seat()
        return self._take(), {"ok": True, "from_seat": from_seat, "to_seat": to_seat}

    # --- the question cards --------------------------------------------------
    def swipe(self, question_id: object) -> List[Result]:
        if self.ended:
            return []
        qid = question_id if isinstance(question_id, str) else ""
        r = self.flow.round
        target = next_target(qid, r.question_id, [o.id for o in r.options], self.picks)
        self._apply(self.flow.on_swipe(target))
        return self._take()

    def pick(self, msg: Mapping) -> List[Result]:
        r = self.flow.round
        oid = valid_pick(msg, r.question_id, [o.id for o in r.options])
        if oid is not None:
            self.picks[r.question_id] = oid
            self._push("picked", {"question_id": r.question_id, "option_id": oid})
        return self._take()

    # --- reset and rewind ----------------------------------------------------
    def reset(self) -> List[Result]:
        """Back to the interview start: a fresh flow and deck, no picks. The turn
        counter and the open turn stay where they are."""
        self._reset_interview()
        return self._take()

    def _reset_interview(self) -> None:
        self.flow = self._new_flow()
        self.ended = False
        self.picks = {}
        self._pending = {}
        self._record_holder()
        self._emit_questions()

    def rewind(self, into_role_finding: bool) -> List[Result]:
        """A move back to a cue before the interview (or the desk's back to the
        interview start): the flow, turn counter and picks are cleared, after
        the cleared state was archived. A no-op once the interview is over or
        before it ever ran."""
        if self.ended or not self.started:
            return []
        if self.flow.phase == "intro" and self.turn_no == 0:
            if into_role_finding:
                self.in_cue = False
            return []
        self._push("archive", {"name": f"interview.reset-{int(self.now() * 1000)}.json", "data": {
            "at": self.now(), "flow_phase": self.flow.phase, "round_no": self.flow.round_no,
            "turns": self.flow.turns, "turn_no": self.turn_no, "turn_state": self.turn_state,
            "picks": dict(self.picks)}})
        self._reset_interview()
        self.turn_no, self.turn_state, self.turn_person = 0, "ready", None
        self.iv_turn_seat = None          # the rewound interview restarts at its start seat
        if into_role_finding:
            self.in_cue = False
        else:
            self._emit_turn()
        return self._take()

    # --- what people said ----------------------------------------------------
    def utterance(self, speaker: Optional[str], text: object, fragment: bool) -> List[Result]:
        """One piece of speech. A `fragment` is confirmed text of a sentence that
        is still collecting; a complete utterance closes what was collected for
        this speaker and becomes one final."""
        if not self.started or not isinstance(text, str):
            return []
        key = speaker if isinstance(speaker, str) else None
        if fragment:
            if text.strip():
                self._pending.setdefault(key, []).append(text.strip())
            return []
        parts = self._pending.pop(key, []) + ([text.strip()] if text.strip() else [])
        self._commit(key, " ".join(parts))
        return self._take()

    def _flush_pending(self) -> None:
        for key in list(self._pending):
            self._commit(key, " ".join(self._pending.pop(key)))

    def _commit(self, speaker: Optional[str], text: str) -> None:
        if not text:
            return
        named = speaker if speaker in self.persons else None
        person = named if named is not None else self.flow.speaker_fallback()
        source = "stt" if named is not None else "flow"
        between = (not self.ended and self.turn_no >= 1 and self.turn_state not in TURN_ACTIVE_STATES)
        n_words = len(text.split())
        raw_from, self._raw_pos = self._raw_pos, self._raw_pos + len(text) + 1
        self._out_event(final={"person": person, "text": text, "between_turns": between})
        if not between:
            self._apply(self.flow.on_final(person, source, n_words, raw_from, self._raw_pos))
