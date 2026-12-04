# CoThinker — interview-questions: model reply -> card k | own(text) | none
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Canonicalizes a model reply about which question an asker actually put
to an answerer: one of the shown cards (`"card"`), a different question
the asker composed (`"own"`), or none. Ported from the archive's
`workshop/own_question_match.py` (plan task E.3.12).

Text matching is directional, stemmed token coverage (`answer_similarity`)
plus a >= 2 shared content-token guard, so a short echo of a long card
never scores as a match by chance.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

CONFIDENCE_THRESHOLD = 0.7
CARD_MATCH = 0.6
OWN_MATCH = 0.6
MIN_SHARED_TOKENS = 2
OWN = "own"
NONE = "none"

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


@dataclass(frozen=True)
class Prediction:
    kind: str                       # "card" | "own" | "none"
    card_index: Optional[int] = None
    text: str = ""
    malformed: bool = False


def shared_tokens(a: str, b: str) -> int:
    return len({_stem(t) for t in _content_tokens(a)} & {_stem(t) for t in _content_tokens(b)})


def _similar(a: str, b: str, threshold: float) -> float:
    """The similarity if both bars hold, else 0.0."""
    if shared_tokens(a, b) < MIN_SHARED_TOKENS:
        return 0.0
    s = answer_similarity(a, b)
    return s if s >= threshold else 0.0


def same_question(a: str, b: str, threshold: float = OWN_MATCH) -> bool:
    return _similar(a, b, threshold) > 0.0


def card_match(text: str, cards: Sequence[str]) -> Optional[int]:
    """The one card `text` paraphrases, or None -- a tie is None, never a coin flip."""
    scores = [_similar(text, c, CARD_MATCH) for c in cards]
    if not scores:
        return None
    best = max(scores)
    if best <= 0.0 or scores.count(best) > 1:
        return None
    return scores.index(best)


def canonicalize(reply: Optional[dict], cards: Sequence[str], *,
                 confidence_threshold: float = CONFIDENCE_THRESHOLD) -> Prediction:
    if not isinstance(reply, dict):
        return Prediction(NONE, malformed=True)
    choice = str(reply.get("choice", "")).strip().lower()
    question = str(reply.get("question") or "").strip()
    conf = reply.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        return Prediction(NONE, malformed=True)
    if choice == NONE:
        return Prediction(NONE)
    if conf < confidence_threshold:
        return Prediction(NONE)
    if choice == OWN:
        if not question:
            return Prediction(NONE, malformed=True)
        idx = card_match(question, cards)
        return Prediction("card", idx) if idx is not None else Prediction(OWN, None, question)
    if choice.isdigit():
        k = int(choice)
        if 1 <= k <= len(cards):
            return Prediction("card", k - 1)
    return Prediction(NONE, malformed=True)


def display_text(pred: Prediction, cards: Sequence[str]) -> Optional[str]:
    if pred.kind == "card" and pred.card_index is not None and 0 <= pred.card_index < len(cards):
        return cards[pred.card_index]
    if pred.kind == OWN and pred.text:
        return pred.text
    return None


def parse_truth(truth: str) -> Tuple[str, Optional[int]]:
    if truth in (OWN, NONE):
        return truth, None
    if truth.startswith("card:") and truth[5:].isdigit():
        return "card", int(truth[5:])
    raise ValueError(f"bad truth {truth!r}")
