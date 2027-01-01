# CoThinker — plugins/condense/discussion.py: the W-word discussion state machine
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The one-day format's "discussion" mode: a per-table state machine tracking
answers to seven W-questions (who/what/where/when/why/what_for/how) across a
live discussion, updated by four ops (confirm/reject/new/replace) the model
returns after each evaluated turn.

Ported from the one-day format's own discussion evaluator; the wall term
board (`workshop.terms.TermStore`, naming/merging/renaming wall terms
alongside the W-ops) is out of scope here (issue #63's scope: discussion
evaluation and feedback points, no wall term board) and is not ported.

State matching has no ids on either side (model or tracked) -- answers are
matched by fuzzy text similarity (`answer_similarity`): the share of one
side's distinct, stemmed content words found (exactly or fuzzily) in the
other, whichever direction scores higher.
"""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

W_WORDS = ("who", "what", "where", "when", "why", "what_for", "how")
OPS = ("confirm", "reject", "new", "replace")

SCHEMA = {
    "type": "object",
    "properties": {
        "ops": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "w": {"type": "string", "enum": list(W_WORDS)},
                    "op": {"type": "string", "enum": list(OPS)},
                    "answer": {"type": "string"},
                    "replaces": {"type": ["string", "null"]},
                },
                "required": ["w", "op", "answer", "replaces"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["ops"],
    "additionalProperties": False,
}

_STOPWORDS = frozenset("""
a an the is are was were be been being to of for and or in on at by with it its this that these
those who whom what where when how why which do does did done you your yours i my me we our us
they their them he she her his him there here someone something somebody speaker has have had
having not no around about also still so if as
""".split())
_WORD_RE = re.compile(r"[a-z0-9]+")


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).strip()


def _content_tokens(text: str) -> List[str]:
    return [t for t in _WORD_RE.findall(_normalize(text)) if t not in _STOPWORDS and len(t) > 1]


def _stem(token: str) -> str:
    for suffix in ("ing", "ed", "es", "er", "e", "s"):
        if len(token) > 4 and token.endswith(suffix):
            return token[:-len(suffix)]
    return token


def _fuzzy_in(token: str, pool: Sequence[str]) -> bool:
    return token in pool or any(difflib.SequenceMatcher(None, token, p).ratio() >= 0.8 for p in pool)


def _coverage(tokens: Sequence[str], pool: Sequence[str]) -> float:
    if not tokens:
        return 0.0
    return sum(_fuzzy_in(t, pool) for t in tokens) / len(tokens)


def answer_similarity(a: str, b: str) -> float:
    """Directional coverage, taken in both directions (either side can be
    the shorter paraphrase) -- the share of one side's distinct, stemmed
    content words found (exactly or fuzzily) in the other, whichever
    direction scores higher."""
    ta = [_stem(t) for t in _content_tokens(a)]
    tb = [_stem(t) for t in _content_tokens(b)]
    if not ta or not tb:
        return 0.0
    return max(_coverage(ta, tb), _coverage(tb, ta))


MATCH_THRESHOLD = 0.5
# A replace TARGET must match an existing answer closely -- "two people" vs
# "three people" share half their content words and would pass MATCH_THRESHOLD.
REVIVE_THRESHOLD = 0.8


@dataclass
class Answer:
    text: str
    status: str  # "open" | "confirmed" | "rejected"
    history: List[str] = field(default_factory=lambda: [])
    # Set only by apply_op('replace') on the OLD answer it supersedes, to the
    # NEW answer's text -- this is the seam rows_for_display() uses to render
    # "replaced" distinctly from a plain rejection.
    replaced_by: Optional[str] = None


@dataclass
class WState:
    answers: List[Answer] = field(default_factory=list)


@dataclass
class OpResult:
    applied: bool
    strawman: bool = False
    # Why an op was NOT applied (or "revived" when a rejected answer came back).
    reason: Optional[str] = None


def new_state() -> Dict[str, WState]:
    return {w: WState() for w in W_WORDS}


def _find_match(wstate: WState, text: str, *, exclude: Optional[Answer] = None,
                threshold: float = MATCH_THRESHOLD) -> Optional[Answer]:
    best, best_score = None, 0.0
    for a in wstate.answers:
        if a is exclude:
            continue
        score = answer_similarity(a.text, text)
        if score > best_score:
            best, best_score = a, score
    return best if best_score >= threshold else None


def _revive(wstate: WState, match: Answer, *, record: bool = True) -> None:
    """Switching BACK to an answer that was rejected/replaced earlier
    ("two -> three -> back to two") revives it (status open, history entry)
    and marks the answer that had replaced it -- the current open
    counter-answer -- as replaced by the revived one."""
    counter_text = match.replaced_by
    match.status = "open"
    if record:
        match.history.append("revived")
    match.replaced_by = None
    if not counter_text:
        return
    for other in wstate.answers:
        if other is match or other.status == "rejected":
            continue
        if answer_similarity(other.text, counter_text) >= MATCH_THRESHOLD:
            other.status = "rejected"
            other.history.append("rejected")
            other.replaced_by = match.text


def apply_op(state: Dict[str, WState], w: str, op: str, answer: str, *,
            replaces: Optional[str] = None) -> OpResult:
    """Mutates `state` in place. `strawman` flags a `reject`/`replace`
    naming an answer that was never tracked (still applied, but flagged
    separately from a correctly-scored rejection). `new`/`confirm`/`replace`
    onto an already REJECTED answer revives it instead of being swallowed or
    duplicated; every not-applied op carries a `reason`."""
    if w not in state:
        return OpResult(applied=False, reason="unknown_w")
    wstate = state[w]
    if op == "new":
        match = _find_match(wstate, answer)
        if match is not None:
            if match.status == "rejected":
                _revive(wstate, match)
                return OpResult(applied=True, reason="revived")
            return OpResult(applied=False, reason=f"duplicate_of:{match.status}")
        a = Answer(text=answer, status="open", history=["open"])
        wstate.answers.append(a)
        return OpResult(applied=True)
    if op == "confirm":
        match = _find_match(wstate, answer)
        reason = None
        if match is None:
            match = Answer(text=answer, status="open", history=["open"])
            wstate.answers.append(match)
        elif match.status == "rejected":
            _revive(wstate, match, record=False)   # history gets "confirmed" below
            reason = "revived"
        match.status = "confirmed"
        match.history.append("confirmed")
        return OpResult(applied=True, strawman=False, reason=reason)
    if op == "reject":
        match = _find_match(wstate, answer)
        strawman = match is None
        if match is None:
            match = Answer(text=answer, status="open", history=["open"])
            wstate.answers.append(match)
        match.status = "rejected"
        match.history.append("rejected")
        return OpResult(applied=True, strawman=strawman)
    if op == "replace":
        old = _find_match(wstate, replaces or "")
        target = _find_match(wstate, answer, exclude=old, threshold=REVIVE_THRESHOLD)
        if old is not None and answer_similarity(old.text, answer) >= REVIVE_THRESHOLD:
            return OpResult(applied=False, reason="replace_onto_itself")
        strawman = old is None
        if old is not None:
            old.status = "rejected"
            old.history.append("rejected")
            old.replaced_by = answer
        if target is not None:
            reason = None
            if target.status == "rejected":
                target.status = "open"
                target.history.append("revived")
                target.replaced_by = None
                reason = "revived"
            return OpResult(applied=True, strawman=strawman, reason=reason)
        new_a = Answer(text=answer, status="open", history=["open"])
        wstate.answers.append(new_a)
        return OpResult(applied=True, strawman=strawman)
    return OpResult(applied=False, reason="unknown_op")


def _state_to_payload(state: Dict[str, WState]) -> dict:
    return {w: [{"text": a.text, "status": a.status} for a in st.answers] for w, st in state.items()}


def build_user(mode: str, state: Dict[str, WState], *, turn_texts: Sequence[str],
              history_text: Optional[str] = None) -> str:
    payload: dict = {"current_state": _state_to_payload(state)}
    if mode == "full":
        payload["discussion_so_far"] = history_text or ""
    else:
        payload["latest_turns"] = list(turn_texts)
    return json.dumps(payload, ensure_ascii=False)


def parse_ops(raw: str) -> List[dict]:
    """The model's `{"ops": [...]}` reply -> a list of well-formed op dicts
    (`w` in `W_WORDS`, `op` in `OPS`, `answer` a string); anything else
    (unparseable JSON, a missing/non-list `ops`, a malformed item) is
    dropped rather than failing the whole reply."""
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return []
    ops = data.get("ops") if isinstance(data, dict) else None
    if not isinstance(ops, list):
        return []
    out = []
    for op in ops:
        if not isinstance(op, dict):
            continue
        w, opname, answer = op.get("w"), op.get("op"), op.get("answer")
        if w not in W_WORDS or opname not in OPS or not isinstance(answer, str):
            continue
        out.append({"w": w, "op": opname, "answer": answer, "replaces": op.get("replaces")})
    return out


@dataclass
class WRow:
    """One W-word's display row.
    `status`:
      - "none": no answer at all yet.
      - "open": exactly one unconfirmed candidate.
      - "disagreement": 2+ unconfirmed candidates.
      - "standing": at least one confirmed answer.
    `replaced`: answers a `replace` op superseded -- kept OUT of `struck`,
    which stays reserved for a plain reject, so a renderer can show the two
    distinctly."""
    w: str
    status: str
    bold: List[str]
    struck: List[str]
    open_texts: List[str]
    replaced: List[Dict[str, str]]


def rows_for_display(state: Dict[str, WState]) -> List[WRow]:
    """confirmed -> bold, rejected -> struck (kept visible), open candidates
    shown as themselves; disagreement iff 2+ open candidates and none
    confirmed yet (a confirm resolves the disagreement). A `replace` op's
    superseded answer (`Answer.replaced_by` set) goes into `replaced`
    instead of `struck` -- same underlying status="rejected", different
    display."""
    rows: List[WRow] = []
    for w in W_WORDS:
        wstate = state[w]
        bold = [a.text for a in wstate.answers if a.status == "confirmed"]
        struck = [a.text for a in wstate.answers if a.status == "rejected" and a.replaced_by is None]
        replaced = [{"text": a.text, "replaced_by": a.replaced_by}
                   for a in wstate.answers if a.status == "rejected" and a.replaced_by is not None]
        open_texts = [a.text for a in wstate.answers if a.status == "open"]
        if bold:
            status = "standing"
        elif len(open_texts) >= 2:
            status = "disagreement"
        elif open_texts:
            status = "open"
        else:
            status = "none"
        rows.append(WRow(w=w, status=status, bold=bold, struck=struck, open_texts=open_texts,
                         replaced=replaced))
    return rows


def finalize_for_prologue(state: Dict[str, WState]) -> Dict[str, List[str]]:
    """Confirmed and still-open candidates survive into the prologue input;
    a rejected/struck answer never does."""
    return {w: [a.text for a in state[w].answers if a.status != "rejected"] for w in W_WORDS}


def row_to_payload(row: WRow) -> dict:
    return {"w": row.w, "status": row.status, "bold": row.bold, "struck": row.struck,
            "open": row.open_texts, "replaced": row.replaced}
