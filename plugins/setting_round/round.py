# CoThinker — plugins/setting_round/round.py: the setting round state machine
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The setting round: a pure state machine, no I/O, no threads. `now()` is
injected and returns seconds (the same unit `BlockContext.clock` and every
other block in this repository use), so every value this module computes
(deadlines, slot start/end) is a plain epoch-seconds float, with no unit
conversion at the boundary.

Shape: entry -> discuss (`discuss_s`) -> query: q1 .. qN (`slot_s` each) ->
done. `enter()`, `on_next(at)`, `on_timer()`, `on_answer(qid, result)` each
return a list of effects for the block to act on (`Show` to emit as a view
intent, `AskModel` to submit a model job for, `RoundDone` once every
question has left `noting`). `on_timer()` is the one re-entry point for
every deadline this module tracks (the discuss/slot boundary and, for a
slot already ended, its `stt_lag_s` window-close) — the block calls it on
every `tick` CoreEvent; this module itself never schedules anything.

`mark_answered()` lets an external signal (this block's own background
setting-check, `check.py`) pre-log a question before its slot opens, so the
query steps past it; with no such signal the query still asks every
question.

`BlockRound` below owns the discuss/query round above and adds the hint
schedule (`HINT_FRACTIONS` of the whole block, each fired at most once,
only while still discussing): a staging point that already falls at or
after the query start never fires. `Hint.open` is the still-open question
ids per the latest setting-check result, or `None` if no check has landed
yet (pure time-only fallback; the final query then asks every question,
exactly as with no check at all).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

QID = re.compile(r"\A[a-z0-9_-]{1,32}\Z")
HINT_FRACTIONS: Tuple[float, ...] = (0.5, 0.75, 0.9)   # of the whole block

# The 90% hint reuses the 75% one verbatim: both say "still open", only the
# 50% one speaks before anything might be open yet.
HINT_TEXT = {
    "en": {
        1: "Think about your setting.",
        2: "Still open: {questions}",
        3: "Still open: {questions}",
    },
    "de": {
        1: "Denkt an euer Setting.",
        2: "Noch offen: {questions}",
        3: "Noch offen: {questions}",
    },
}


@dataclass(frozen=True)
class Question:
    id: str
    text: str


@dataclass(frozen=True)
class SettingParams:
    """Named parameters, one place. Seconds throughout."""
    discuss_s: float = 480.0
    slot_s: float = 24.0
    stt_lag_s: float = 2.0
    answer_timeout_s: float = 4.0
    answer_max_chars: int = 100
    context_max_chars: int = 6000


@dataclass(frozen=True)
class Show:
    """The round's view-intent payload, ready to emit as-is."""
    payload: dict


@dataclass(frozen=True)
class AskModel:
    """The window for `qid` closed with at least one utterance: ask the
    model for this slot's answer (`answer.py`)."""
    qid: str


@dataclass(frozen=True)
class RoundDone:
    """Every question left `noting`: the block emits its `block_output`."""


Effect = object  # Show | AskModel | RoundDone


@dataclass(frozen=True)
class AnswerResult:
    """What the block hands back to `on_answer()` once a model job settles.
    `ok=False`: no usable reply — the block never invents an answer out of
    a dead or malformed model call."""
    ok: bool
    answer: Optional[str] = None
    revise: Tuple[Tuple[str, str], ...] = ()


def trim(text: str, max_chars: int) -> str:
    """Cut at the last word boundary before `max_chars`."""
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    cut = text.rfind(" ", 0, max_chars)
    return text[:cut] if cut > 0 else text[:max_chars]


@dataclass
class _Slot:
    start: Optional[float] = None
    end: Optional[float] = None
    ended_by: Optional[str] = None      # "timer" | "next"
    text: str = ""                      # utterances collected while the window is open
    finals: int = 0


@dataclass
class _QState:
    question: Question
    status: str = "pending"             # pending | asking | noting | logged | open
    answer: Optional[str] = None
    open_reason: Optional[str] = None
    history: list = field(default_factory=list)   # [{"answer", "at", "source"}]
    slot: _Slot = field(default_factory=_Slot)
    revised: bool = False


class SettingRound:
    """One table's setting round."""

    def __init__(self, questions: List[Question], params: SettingParams,
                now: Callable[[], float]) -> None:
        if not questions:
            raise ValueError("need at least one question")
        self.params = params
        self.now = now
        self.order = [q.id for q in questions]
        self.q: Dict[str, _QState] = {q.id: _QState(q) for q in questions}
        self.phase = "pending"            # pending | discuss | query | done
        self.current_index: Optional[int] = None
        self.entered_at: Optional[float] = None
        self.discuss_deadline: Optional[float] = None
        self.query_started_at: Optional[float] = None
        self.completed_at: Optional[float] = None
        self._slot_deadline: Optional[float] = None
        self._pending_close: Dict[str, float] = {}       # qid -> close_due_s
        self._done_signaled = False

    # ------------------------------------------------------------------ entry
    def enter(self) -> List[Effect]:
        if self.phase != "pending":
            return []                     # idempotent
        self.phase = "discuss"
        self.entered_at = self.now()
        self.discuss_deadline = self.entered_at + self.params.discuss_s
        return [self._show()]

    def current_show(self) -> Show:
        return self._show()

    # ------------------------------------------------------------------ pre-answer
    def mark_answered(self, qid: str, answer: str) -> None:
        """Pre-log `qid` before its slot would open (an external setting-
        check signal). A no-op once the question is no longer `pending` —
        idempotent against a stale or repeated signal."""
        st = self.q.get(qid)
        if st is None or st.status != "pending":
            return
        self._log_answer(st, answer, source="check")

    def _next_open_index(self, start: int) -> Optional[int]:
        for i in range(start, len(self.order)):
            if self.q[self.order[i]].status != "logged":
                return i
        return None

    # ------------------------------------------------------------------ Next
    def on_next(self, at: str) -> List[Effect]:
        if at != self.at_label():
            return [self._show()]         # a stale render: re-send, no transition
        if self.phase == "discuss":
            return self._end_discuss(by="next")
        if self.phase == "query":
            return self._end_slot(by="next")
        return [self._show()]             # done: no-op, re-send

    # ------------------------------------------------------------------ timer
    def on_timer(self) -> List[Effect]:
        effects: List[Effect] = []
        now = self.now()
        due = sorted((qid for qid, t in self._pending_close.items() if now >= t),
                    key=lambda qid: self._pending_close[qid])
        for qid in due:
            del self._pending_close[qid]
            effects += self._close_window(qid)
        if self.phase == "discuss" and self.discuss_deadline is not None and now >= self.discuss_deadline:
            effects += self._end_discuss(by="timer")
        elif self.phase == "query" and self._slot_deadline is not None and now >= self._slot_deadline:
            effects += self._end_slot(by="timer")
        return effects

    # ------------------------------------------------------------------ speech
    def on_utterance(self, text: str) -> None:
        """Collects `text` into the slot whose window (asking, or still in
        its `stt_lag_s` close-out) is currently open; a no-op outside the
        query phase or between slots."""
        if self.current_index is None:
            return
        qid = self.order[self.current_index]
        st = self.q[qid]
        if st.status not in ("asking", "noting"):
            return
        if text:
            st.slot.text = (st.slot.text + "\n" + text) if st.slot.text else text
            st.slot.finals += 1

    # ------------------------------------------------------------------ model
    def on_answer(self, qid: str, result: AnswerResult) -> List[Effect]:
        st = self.q.get(qid)
        if st is None or st.status != "noting":
            return []                     # an abandoned/late result: discarded
        if not result.ok:
            st.status, st.open_reason = "open", "model_failed"
        else:
            answer = trim(result.answer, self.params.answer_max_chars) if result.answer else ""
            if not answer:
                st.status, st.open_reason = "open", "no_agreement"
            else:
                self._log_answer(st, answer, source="slot")
            for rid, ranswer in result.revise:
                trimmed = trim(ranswer, self.params.answer_max_chars) if ranswer else ""
                if trimmed:
                    self._apply_revision(qid, rid, trimmed)
        return [self._show()] + self._check_done()

    # ------------------------------------------------------------------ view
    def at_label(self) -> str:
        if self.phase in ("pending", "discuss"):
            return "setting:discuss"
        if self.phase == "done":
            return "setting:done"
        return f"setting:q{(self.current_index or 0) + 1}"

    def slot_text(self, qid: str) -> str:
        return self.q[qid].slot.text

    def question_text(self, qid: str) -> str:
        return self.q[qid].question.text

    def overview(self) -> List[dict]:
        """`{id, text, answer}` for every question, in order — the model
        request's "status of all questions" (`answer.py`)."""
        return [{"id": qid, "text": self.q[qid].question.text, "answer": self.q[qid].answer}
                for qid in self.order]

    # ------------------------------------------------------------------ internal: transitions
    def _end_discuss(self, by: str) -> List[Effect]:
        self.phase = "query"
        self.query_started_at = self.now()
        nxt = self._next_open_index(0)
        if nxt is None:                   # every question was pre-answered
            self.current_index = None
            self.phase = "done"
            return [self._show()] + self._check_done()
        self.current_index = nxt
        self._open_slot(self.order[nxt])
        return [self._show()]

    def _end_slot(self, by: str) -> List[Effect]:
        now = self.now()
        qid = self.order[self.current_index]
        st = self.q[qid]
        st.slot.end, st.slot.ended_by, st.status = now, by, "noting"
        self._pending_close[qid] = now + self.params.stt_lag_s
        nxt = self._next_open_index(self.current_index + 1)
        if nxt is not None:
            self.current_index = nxt
            self._open_slot(self.order[nxt])
        else:
            self.phase, self.current_index, self._slot_deadline = "done", None, None
        return [self._show()]

    def _open_slot(self, qid: str) -> None:
        now = self.now()
        self.q[qid].status = "asking"
        self.q[qid].slot.start = now
        self._slot_deadline = now + self.params.slot_s

    def _close_window(self, qid: str) -> List[Effect]:
        st = self.q[qid]
        if st.status != "noting":
            return []
        if st.slot.finals == 0:
            st.status, st.open_reason = "open", "silent"
            return [self._show()] + self._check_done()
        return [AskModel(qid)]

    def _log_answer(self, st: _QState, answer: str, *, source: str) -> None:
        st.history.append({"answer": answer, "at": self.now(), "source": source})
        st.answer, st.status, st.open_reason = answer, "logged", None

    def _apply_revision(self, in_slot_qid: str, target_id: str, answer: str) -> None:
        if target_id not in self.order:
            return
        idx_target, idx_asking = self.order.index(target_id), self.order.index(in_slot_qid)
        if idx_target >= idx_asking:
            return                        # "earlier" only
        st = self.q[target_id]
        if st.status != "logged":
            return                        # "already-logged questions of this round" only
        st.revised = True
        self._log_answer(st, answer, source="revise")

    def _has_noting(self) -> bool:
        return any(st.status == "noting" for st in self.q.values())

    def _check_done(self) -> List[Effect]:
        if self.phase == "done" and not self._has_noting() and not self._done_signaled:
            self._done_signaled = True
            self.completed_at = self.now()
            return [RoundDone()]
        return []

    def _show(self) -> Show:
        current = self.order[self.current_index] if self.current_index is not None else None
        if self.phase == "discuss":
            deadline = self.discuss_deadline
        elif self.phase == "query":
            deadline = self._slot_deadline
        else:
            deadline = None
        payload = {
            "phase": "discuss" if self.phase == "pending" else self.phase,
            "at": self.at_label(),
            "current": current,
            "n": (self.current_index + 1) if self.current_index is not None else None,
            "total": len(self.order),
            "deadline": deadline,
            "questions": [self._wire_question(qid) for qid in self.order],
        }
        return Show(payload)

    def _wire_question(self, qid: str) -> dict:
        st = self.q[qid]
        previous = [h["answer"] for h in st.history[:-1]] if len(st.history) > 1 else []
        return {"id": qid, "text": st.question.text, "status": st.status,
                "answer": st.answer, "revised": st.revised, "previous": previous}


# ---------------------------------------------------------------------- the block round

@dataclass(frozen=True)
class BlockParams:
    """One place, like `SettingParams`. `block_s` is the whole block
    (default 1200 = 20 min); the query loop (reusing `SettingRound`'s own
    discuss->query machinery) is triggered `tail_s` before the block ends,
    so the free-discussion phase itself lasts `block_s - tail_s`."""
    block_s: float = 1200.0
    tail_s: float = 120.0
    slot_s: float = 24.0
    stt_lag_s: float = 2.0
    answer_timeout_s: float = 4.0
    answer_max_chars: int = 100
    context_max_chars: int = 6000

    def discuss_s(self) -> float:
        return max(0.0, self.block_s - self.tail_s)


@dataclass(frozen=True)
class Hint:
    """Fires once each, at 50/75/90% of `block_s`, only while still
    discussing — a staging point that already falls at or after the query
    start never fires. `open` is the still-open question ids per the
    latest setting-check result, or `None` if no check has landed yet."""
    level: int
    open: Optional[List[str]]
    text: str


class BlockRound:
    """Owns the one clock for the whole block. Composes a plain
    `SettingRound` (phase names `discuss`/`query`/`done` reused as-is) for
    the question machinery and adds the hint schedule above it."""

    def __init__(self, questions: List[Question], params: BlockParams,
                now: Callable[[], float], language: str = "en") -> None:
        self.params = params
        self.now = now
        self.language = language if language in HINT_TEXT else "en"
        setting_params = SettingParams(
            discuss_s=params.discuss_s(), slot_s=params.slot_s, stt_lag_s=params.stt_lag_s,
            answer_timeout_s=params.answer_timeout_s, answer_max_chars=params.answer_max_chars,
            context_max_chars=params.context_max_chars)
        self.setting = SettingRound(questions, setting_params, now)
        self._block_entered_at: Optional[float] = None
        self._fired: set = set()
        self._checked = False

    # ------------------------------------------------------------------ entry
    def enter(self) -> List[Effect]:
        if self._block_entered_at is not None:
            return []                     # idempotent, like SettingRound.enter()
        self._block_entered_at = self.now()
        return self.setting.enter()

    # ------------------------------------------------------------------ timer
    def on_timer(self) -> List[Effect]:
        return self._due_hints() + self.setting.on_timer()

    # ------------------------------------------------------------------ pass-through
    def on_utterance(self, text: str) -> None:
        self.setting.on_utterance(text)

    def on_answer(self, qid: str, result: AnswerResult) -> List[Effect]:
        return self.setting.on_answer(qid, result)

    def current_show(self) -> Show:
        return self.setting.current_show()

    # ------------------------------------------------------------------ setting-check hook
    def on_setting_check(self, event: dict) -> None:
        """`event`: `{"items": [{"id", "state", "answer"}, ...], ...}` —
        every question listed every call, not just the ones that changed.
        Marks each answered id pre-logged (`mark_answered`), so the final
        query steps past it and hint levels 2/3 stop naming it; also
        switches `Hint.open` from `None` to a real (possibly empty) list
        from here on. Idempotent: replaying the same event (or one naming
        an id already logged) changes nothing further."""
        self._checked = True
        for item in event.get("items") or []:
            if (isinstance(item, dict) and isinstance(item.get("id"), str)
                    and item.get("state") == "answered" and isinstance(item.get("answer"), str)):
                self.setting.mark_answered(item["id"], item["answer"])

    # ------------------------------------------------------------------ internal: hints
    def _open_ids(self) -> List[str]:
        return [qid for qid in self.setting.order if self.setting.q[qid].status != "logged"]

    def _hint_text(self, level: int, open_ids: List[str]) -> str:
        names = ", ".join(self.setting.question_text(q) for q in open_ids) if open_ids else ""
        template = HINT_TEXT[self.language][level]
        return template.format(questions=names) if "{questions}" in template else template

    def _due_hints(self) -> List[Effect]:
        if self._block_entered_at is None:
            return []
        now = self.now()
        deadline = self.setting.discuss_deadline
        out: List[Effect] = []
        for level, frac in enumerate(HINT_FRACTIONS, start=1):
            if level in self._fired:
                continue
            due = self._block_entered_at + self.params.block_s * frac
            if deadline is not None and due > deadline:
                self._fired.add(level)    # the query will already be asking by then: skip, not late-fire
                continue
            if now >= due:
                self._fired.add(level)
                open_ids = self._open_ids()
                out.append(Hint(level=level, open=(open_ids if self._checked else None),
                                text=self._hint_text(level, open_ids)))
        return out


def make_questions(raw: List[dict]) -> List[Question]:
    """`[{"id", "text"}, ...]`, 1 to 8 of them, token ids."""
    if not isinstance(raw, list) or not (1 <= len(raw) <= 8):
        n = len(raw) if isinstance(raw, list) else "none"
        raise ValueError(f"need 1 to 8 questions, got {n}")
    out: List[Question] = []
    seen = set()
    for q in raw:
        qid = str(q["id"])
        if not QID.match(qid) or qid in seen:
            raise ValueError(f"bad or duplicate question id {qid!r}")
        seen.add(qid)
        out.append(Question(qid, str(q["text"])))
    return out
