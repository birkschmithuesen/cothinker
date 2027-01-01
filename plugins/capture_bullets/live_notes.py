# CoThinker — plugins/capture_bullets/live_notes.py: the one-day table's notes
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One model call per real answer of the one-day table format, live
(`notes_live`) and final (`notes_final`): turns one spoken interview
answer into at most two short notes, each paired with one wall word
(`pairing.pair_terms`), with mishearing correction baked into the final
prompt (`mishear.with_mishear_rule` for a prompt that is not baked yet).

The model call itself goes through `client`, a plain duck-typed object
with one method, `chat(model_id, system, user, schema, *, max_tokens=None)
-> reply` (`reply.text` is the raw JSON string) -- the block's own
constructor is handed one, the same way `plugins/decisions_tasks_questions`'s
decider gets its own client; this module never selects a backend or a
model id itself.
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from .pairing import _is_paired_term, pair_terms

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

NOTES_SCHEMA = {"type": "object",
                "properties": {
                    "bullets": {"type": "array", "items": {"type": "string"}},
                    "terms": {"type": "array", "items": {
                        "type": "object",
                        "properties": {"label": {"type": "string"}, "note": {"type": "integer"},
                                       "evidence": {"type": "string"}},
                        "required": ["label", "note", "evidence"],
                        "additionalProperties": False}},
                },
                "required": ["bullets", "terms"],
                "additionalProperties": False}
MAX_BULLETS_PER_ANSWER = 2

DEFAULT_REAL_MIN_WORDS = 4
DEFAULT_REAL_MIN_SPEECH_S = 4.0


def _load_prompt(name: str, language: str) -> str:
    suffix = "" if language == "de" else ".en"
    return (PROMPTS_DIR / f"{name}{suffix}.md").read_text(encoding="utf-8")


def notes_prompt(language: str = "en") -> str:
    return _load_prompt("notes_live", language)


def notes_final_prompt(language: str = "en") -> str:
    return _load_prompt("notes_final", language)


# --- a closed answer earns a note only when it carries enough content -----

def is_real_answer(full_text: str, speech_s: float, *,
                    min_words: int = DEFAULT_REAL_MIN_WORDS,
                    min_speech_s: float = DEFAULT_REAL_MIN_SPEECH_S) -> bool:
    """A closed answer counts as REAL when EITHER limit holds: enough
    content words or enough speech time; a two-word click-through ("yes
    no") still gets no note."""
    return len(_content_tokens(full_text)) >= min_words or speech_s >= min_speech_s


# --- a bullet never carries a grammatical subject for the speaker ---------

_SPEAKER_SUBJECT_RE = re.compile(r"^(?:The )?[Ss]peaker(?:'s)?\s+")
_SPEAKER_SUBJECT_RE_DE = re.compile(r"^(?:Der|Die)\s+(?:Sprecher(?:in)?|sprechende Person)\s+")


def strip_speaker_subject(bullet: str) -> str:
    """Strip a leading '(The) speaker'/"Speaker's" (English) or 'Der/Die
    Sprecher(in)'/'Die sprechende Person' (German) grammatical subject and
    re-capitalise what remains -- a deterministic guarantee of what the
    prompt already asks for, no extra model call."""
    stripped = _SPEAKER_SUBJECT_RE.sub("", bullet, count=1)
    if stripped == bullet:
        stripped = _SPEAKER_SUBJECT_RE_DE.sub("", bullet, count=1)
    if stripped == bullet or not stripped:
        return bullet
    return stripped[0].upper() + stripped[1:]


# --- the shown question is never a note ------------------------------------

QUESTION_ECHO_THRESHOLD = 0.6
READOUT_MIN_CONTENT_WORDS = 3
READOUT_COVERAGE = 1.0

_ECHO_STOPWORDS = frozenset("""
a an the is are was were be been being am to of for and or in on at by with it its this that these those
who whom what where when how why which do does did done you your yours i my me we our us they their them
he she her his him there here someone something somebody speaker interviewee has have had having used
previously now today then still so as if not no
der die das den dem des ein eine einen einem einer eines ist sind war waren sein bist bin zu von fuer fur für
und oder in im am an auf mit es sie er ihr ihre ihren du dein deine dich dir ich mein meine mich mir wir
uns unser was wer wo wann wie warum welche welcher welches hat haben hatte hatten jemand etwas jetzt heute
noch schon so als wenn nicht kein keine sprechende person
""".split())
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _stem(token: str) -> str:
    for suffix in ("ing", "ed", "es", "en", "er", "s", "e", "n"):
        if len(token) > 4 and token.endswith(suffix):
            return token[:-len(suffix)]
    return token


def _content_tokens(text: str) -> List[str]:
    return [_stem(t) for t in _WORD_RE.findall((text or "").lower())
            if t not in _ECHO_STOPWORDS]


def _fuzzy_in(token: str, pool) -> bool:
    return token in pool or any(difflib.SequenceMatcher(None, token, p).ratio() >= 0.8 for p in pool)


def _coverage(text: str, question: str) -> float:
    """Share of `text`'s distinct content words found (fuzzily) in `question`."""
    mine, theirs = set(_content_tokens(text)), set(_content_tokens(question))
    if not mine:
        return 0.0
    return sum(_fuzzy_in(t, theirs) for t in mine) / len(mine)


def question_echo_score(bullet: str, question: str) -> float:
    """0..1: how much `bullet` is just `question` again."""
    a, b = " ".join(_content_tokens(bullet)), " ".join(_content_tokens(question))
    if not a or not b:
        return 0.0
    return min(difflib.SequenceMatcher(None, a, b).ratio(), _coverage(bullet, question))


def _new_content_word_count(bullet: str, question: str) -> int:
    mine, theirs = set(_content_tokens(bullet)), set(_content_tokens(question))
    return sum(not _fuzzy_in(t, theirs) for t in mine)


def drop_question_echoes(bullets: List[str], questions: List[str], *,
                          threshold: float = QUESTION_ECHO_THRESHOLD) -> List[str]:
    """A bullet is dropped only if, against at least one shown question, it
    adds at most one content word beyond what the question already said.
    `threshold` is unused by this rule and kept only for callers that
    pass it; `question_echo_score` stays available for other uses."""
    return [b for b in bullets
            if not any(_new_content_word_count(b, q) <= 1 for q in questions)]


def is_question_readout(text: str, questions: List[str]) -> bool:
    """True for a final that only repeats a shown question (the asker
    reading it aloud, misattributed to the interviewee)."""
    if len(set(_content_tokens(text))) < READOUT_MIN_CONTENT_WORDS:
        return False
    return any(_coverage(text, q) >= READOUT_COVERAGE for q in questions)


# --- post-processing shared by the live and the final call ----------------

NOTE_EDIT_MIN_RATIO = 0.6


def postprocess_notes(bullets: List[str], terms: List[dict], questions: List[str], *,
                       prev_bullets: Sequence[str] = (), prev_terms: Sequence[dict] = ()) -> Tuple[List[str], List[dict]]:
    """Strip a speaker subject (index-preserving), drop question echoes
    TOGETHER with their terms (a discarded note discards its term), and
    let a note edited in place -- same index, similar text -- keep its
    previous term (stable pairing, calm screen). Returns (shown bullets,
    paired terms)."""
    if not bullets:
        return list(bullets or []), []
    stripped = [strip_speaker_subject(b) for b in bullets]
    kept = [i for i, b in enumerate(stripped) if drop_question_echoes([b], questions)]
    shown = [stripped[i] for i in kept]
    paired = {t["note"]: t for t in pair_terms(list(terms or []), kept)}
    prev_by_note = {t.get("note"): t for t in (prev_terms or []) if isinstance(t, dict) and t.get("label")}
    for j, note in enumerate(shown):
        prev = prev_by_note.get(j)
        if prev is None or j >= len(prev_bullets):
            continue
        if difflib.SequenceMatcher(None, prev_bullets[j].lower(), note.lower()).ratio() >= NOTE_EDIT_MIN_RATIO:
            paired[j] = {"label": prev["label"], "note": j, "evidence": prev.get("evidence", "")}
    out, seen = [], set()
    for j in sorted(paired):
        word = paired[j]["label"].casefold()
        if word in seen:
            continue
        seen.add(word)
        out.append(paired[j])
    return shown, out


# --- the one model call ----------------------------------------------------

def call_notes(client, model_id: str, user: str, *, system: str,
                max_tokens: Optional[int] = None) -> Tuple[Optional[List[str]], Optional[List[dict]], str]:
    """(bullets or None, terms or None, outcome); outcome is "ok", "format"
    (the reply does not match `NOTES_SCHEMA`) or "error" (the client
    raised). `bullets` is capped at `MAX_BULLETS_PER_ANSWER`, blanks
    dropped, in order; `terms` is `pairing.pair_terms`'s own answer onto
    the kept bullets."""
    try:
        reply = client.chat(model_id, system, user, NOTES_SCHEMA, max_tokens=max_tokens)
    except Exception:  # noqa: BLE001 -- any client failure is "error", never raised
        return None, None, "error"
    try:
        obj = json.loads(reply.text)
    except (ValueError, AttributeError, TypeError):
        return None, None, "format"
    if not isinstance(obj, dict):
        return None, None, "format"
    bullets = obj.get("bullets")
    if not isinstance(bullets, list) or not all(isinstance(b, str) for b in bullets):
        return None, None, "format"
    terms = obj.get("terms", [])
    if not isinstance(terms, list) or not all(_is_paired_term(t) for t in terms):
        return None, None, "format"
    kept = [i for i, b in enumerate(bullets) if b.strip()][:MAX_BULLETS_PER_ANSWER]
    return [bullets[i].strip() for i in kept], pair_terms(terms, kept), "ok"
