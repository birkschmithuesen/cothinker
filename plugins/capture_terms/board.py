# CoThinker — plugins/capture_terms/board.py: the long format's term board
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Board mode's validation, ranking and autosave rules (ported from the
previous long-format application's term board, pure functions only -- no
database, no chat, no live model call).

The model's raw reply (`prompts/board.en.md`, schema below) is validated
against the transcript so far (`validate`): a term that is not literally
said is dropped, a meta/filler term (`is_meta_term`) is dropped, duplicates
by `key()` are merged into the first occurrence, a quote that is not a
literal transcript substring is cleared, and a reason that is a filler
sentence or lacks a supporting quote is cleared (`carries_reason`,
`is_filler_reason`). The merge chain (`predecessors`) is bookkeeping the
code alone keeps -- the model's own merge choice is prompt-enforced only
("meaning equivalence", not thematic closeness); the code just re-verifies
a claimed replacement against the board that was in force before this run
and never invents a chain of its own.

`sorted_entries` is the one ranking for both the rendered list and the
auto-saved top terms: status (favorite < candidate < dropped) -> -agreement
-> -mentions -> key(term).

Expected raw reply shape (`RAW_FIELDS`), one dict per term:
    term, mentions, agreement (-2..2), reason, quote, double_meaning,
    status ("favorite" | "candidate" | "dropped"), replaces (the term, as
    worded on the board before this run, that this entry replaces -- "" for
    none; the stored `predecessors` chain is derived from this by `validate`,
    never taken from the model as-is).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

STATUSES = ("favorite", "candidate", "dropped")
_RANK = {"favorite": 0, "candidate": 1, "dropped": 2}

#: A board with more terms than this is no longer a selection, it is a
#: transcript -- same cap as the previous application's board.
MAX_ROWS = 30
TOP_N = 5
AGREEMENT_MIN = -2
AGREEMENT_MAX = 2

#: Minimum content words a quote must carry beyond the term itself and
#: announcement/filler words for its reason to count as a real reason
#: rather than a lone leftover word from speech recognition.
MIN_REASON_CONTENT_WORDS = 2

RAW_FIELDS = ("term", "mentions", "agreement", "reason", "quote",
              "double_meaning", "status", "replaces")

_QUOTE_MARKS = str.maketrans({
    "„": '"', "“": '"', "”": '"', "»": '"', "«": '"',
    "‚": "'", "‘": "'", "’": "'",
})

#: Closed-class English words -- same restriction as table.py's
#: extract_words: this port's scope is the English extraction path only.
_STOPWORDS = frozenset("""
a about all also am an and any are as at be because been but by can could d
did do does for from had has have he her here him his how i if in into is it
its just ll like m me my no not now of oh ok okay on or our re s she so some
that the their them then there they this to too uh um us ve very we well were
what when where which who will with would yeah yes you your
one two three four five
""".split())

#: Words that are never a term of the group's own board -- announcement
#: and microphone/test talk.
_META_WORDS = frozenset("""
term terms word test tests testing microphone mic recording hello check
""".split())

#: Announcement-formula words ("the first term is X", "I'd suggest X") --
#: excluded from a reason's content-word count, same as the term itself.
_ANNOUNCEMENT_WORDS = frozenset("""
term terms word words suggest suggests suggestion propose proposes pick
take name first second third fourth fifth next last another number
""".split())

#: Filler reasons: say only THAT the term was named/collected/suggested.
_FILLER_PATTERNS = (
    re.compile(r"\b(is|was|are|were|gets|got)\b.{0,80}?\b(named|mentioned|listed|collected"
               r"|suggested|proposed|noted|brought up|put forward)\b"),
    re.compile(r"\bcame up\b"),
    re.compile(r"\b(suggests|proposes|names|mentions)\b"),
)
#: A reason marker turns a filler-pattern hit back into a real reason
#: ("is mentioned because ...").
_REASON_MARKER = re.compile(r"\b(because|since|so that|therefore)\b")

#: A raw `term` containing one of these would split into more than one
#: entry if it were ever written into a free-text term list -- reject it
#: as not-a-single-term rather than silently keep a comma-joined blob.
_LIST_SEPARATORS = re.compile(r"[,;\n/]")


def normalize(text: Optional[str]) -> str:
    """Whitespace runs collapsed to one space, typographic quotes to
    straight ones. Nothing else (same rule as the previous application's
    quote check) -- reused for both `key()` and the quote check below."""
    text = unicodedata.normalize("NFC", text or "").translate(_QUOTE_MARKS)
    return re.sub(r"\s+", " ", text).strip()


def key(text: Optional[str]) -> str:
    """The comparison key for a term: `normalize()` plus casefold."""
    return normalize(text).casefold()


def quote_supported(quote: str, transcript: str) -> bool:
    """Literal substring check after `normalize()` on both sides -- case
    sensitive on purpose, so a quote stays the group's own wording."""
    q = normalize(quote).strip("\"'")
    t = normalize(transcript)
    return bool(q) and bool(t) and q in t


def _in_transcript(term: str, transcript: str) -> bool:
    k = key(term)
    return bool(k) and k in key(transcript)


def _words(text: Optional[str]) -> list[str]:
    return re.findall(r"\w+", key(text))


def content_words(text: Optional[str], term: Optional[str]) -> list[str]:
    """`text`'s words, in order, with duplicates, minus the term's own
    words, stopwords, announcement words and meta words, and pure digits."""
    exclude = set(_words(term)) | _STOPWORDS | _ANNOUNCEMENT_WORDS | _META_WORDS
    return [w for w in _words(text) if w not in exclude and not w.isdigit()]


def carries_reason(entry: Mapping[str, object], transcript: str) -> bool:
    """The quote is a literal transcript substring AND carries at least
    `MIN_REASON_CONTENT_WORDS` content words beyond the term/announcement."""
    quote = str(entry.get("quote") or "").strip()
    return (bool(quote) and quote_supported(quote, transcript)
            and len(content_words(quote, entry.get("term"))) >= MIN_REASON_CONTENT_WORDS)


def is_filler_reason(text: Optional[str]) -> bool:
    """A reason that only says the term was named/collected/suggested,
    without a reason marker ("... because ...")."""
    k = key(text)
    return bool(k) and any(p.search(k) for p in _FILLER_PATTERNS) and not _REASON_MARKER.search(k)


def is_meta_term(term: Optional[str]) -> bool:
    """The term consists only of meta/stop words and digits, carrying at
    least one meta word ("test one two three")."""
    words = _words(term)
    return bool(words) and any(w in _META_WORDS for w in words) and all(
        w in _META_WORDS or w in _STOPWORDS or w.isdigit() for w in words)


def _strip_unsupported_reason(entry: dict, transcript: str) -> None:
    if entry["reason"] and (is_filler_reason(entry["reason"]) or not carries_reason(entry, transcript)):
        entry["reason"] = ""


def _as_int(value: object) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _single_term(raw: object) -> Optional[str]:
    """One term in fixed form (whitespace collapsed), or None when `raw` is
    empty or carries a list separator -- it would split into more than one
    entry if ever written into a free-text term list."""
    text = " ".join(str(raw or "").split())
    if not text or _LIST_SEPARATORS.search(text):
        return None
    return text


def _parse_entry(row: object) -> Optional[dict]:
    """One raw reply row in fixed form -- without the transcript check
    (`validate` does that). None when it carries no usable term."""
    if not isinstance(row, Mapping):
        return None
    term = _single_term(row.get("term"))
    if term is None:
        return None
    status = str(row.get("status") or "").strip().casefold()
    return {
        "term": term,
        "mentions": max(0, _as_int(row.get("mentions"))),
        "agreement": min(AGREEMENT_MAX, max(AGREEMENT_MIN, _as_int(row.get("agreement")))),
        "reason": str(row.get("reason") or "").strip(),
        "quote": str(row.get("quote") or "").strip(),
        "double_meaning": str(row.get("double_meaning") or "").strip(),
        "status": status if status in STATUSES else "candidate",
    }


def _predecessor_chain(raw: object, own_term: str) -> list[str]:
    """A predecessor chain read defensively: only strings that pass as one
    term, without the entry's own term, without duplicates (first wins),
    oldest first. Not a list: no chain."""
    if not isinstance(raw, list):
        return []
    chain: list[str] = []
    seen = {key(own_term)}
    for item in raw:
        term = _single_term(item) if isinstance(item, str) else None
        if term is None or key(term) in seen:
            continue
        seen.add(key(term))
        chain.append(term)
    return chain


def _chain(entries: list[dict], links: Sequence[object], previous: Sequence[Mapping]) -> None:
    """Fills in `predecessors` (merge chain) -- the code alone keeps this,
    the model's own merge choice is prompt-enforced only.

    An entry whose key was already on `previous` inherits that entry's
    chain. A row's `replaces` counts only when it names a `previous` entry
    that is not among this run's own entries and is not the entry itself;
    then that entry's chain plus its own term is appended, in the
    `previous` board's wording -- never the model's. Finally anything that
    is itself one of this run's own entries falls out of the chain (it
    already has its own line)."""
    by_key = {key(e["term"]): e for e in previous}
    own_keys = {key(e["term"]) for e in entries}
    for entry, link in zip(entries, links):
        k = key(entry["term"])
        chain = list(by_key[k].get("predecessors") or []) if k in by_key else []
        lk = key(link) if isinstance(link, str) else ""
        if lk and lk != k and lk in by_key and lk not in own_keys:
            chain += list(by_key[lk].get("predecessors") or []) + [by_key[lk]["term"]]
        chain = [v for v in _predecessor_chain(chain, entry["term"]) if key(v) not in own_keys]
        if chain:
            entry["predecessors"] = chain


def validate(raw: object, transcript: str, previous: Optional[Sequence[Mapping]] = None) -> list[dict]:
    """The raw reply against the transcript: nothing invented -- only terms
    that are literally said, quotes only literal. With `previous` (the
    board in force before this run) also the merge chain (`_chain`);
    without it, exactly first-run behaviour."""
    if not isinstance(raw, list):
        return []
    result: list[dict] = []
    links: list[object] = []
    seen: set[str] = set()
    for row in raw:
        entry = _parse_entry(row)
        if entry is None or not _in_transcript(entry["term"], transcript):
            continue
        if is_meta_term(entry["term"]):
            continue
        k = key(entry["term"])
        if k in seen:
            continue
        seen.add(k)
        if entry["quote"] and not quote_supported(entry["quote"], transcript):
            entry["quote"] = ""
        _strip_unsupported_reason(entry, transcript)
        links.append(row.get("replaces") if isinstance(row, Mapping) else None)
        result.append(entry)
        if len(result) >= MAX_ROWS:
            break
    _chain(result, links, previous or [])
    return result


def sorted_entries(entries: Sequence[Mapping]) -> list[dict]:
    """THE ranking (status rank -> -agreement -> -mentions -> key(term)) --
    for the rendered list and for the auto-saved top terms alike."""
    return sorted(entries, key=lambda e: (
        _RANK.get(e.get("status"), _RANK["candidate"]),
        -_as_int(e.get("agreement")),
        -_as_int(e.get("mentions")),
        key(e.get("term")),
    ))


def top_entries(entries: Sequence[Mapping], n: int = TOP_N) -> list[dict]:
    """The first `n` non-dropped entries in `sorted_entries` order."""
    return [e for e in sorted_entries(entries) if e.get("status") != "dropped"][:n]


def top_terms(entries: Sequence[Mapping], n: int = TOP_N) -> list[str]:
    return [e["term"] for e in top_entries(entries, n)]


@dataclass
class AutosaveState:
    """The autosave rule, ported without its chat/undo plumbing: the top
    terms save automatically after every board run, UNLESS the group has
    since set its own list by hand.

    `saved_terms` is the group's current term list (`None` until anything
    is ever saved); `autosave_wrote` is the value autosave itself last
    wrote. Autosave only ever writes when `saved_terms` is still exactly
    what it last wrote -- once the group's own value differs, autosave
    stops touching it, read the other way: the group's own list overriding
    the board IS this same guard."""
    saved_terms: Optional[list[str]] = None
    autosave_wrote: Optional[list[str]] = None

    def autosave(self, top: Sequence[str]) -> bool:
        """Writes `top` as the saved term list and returns True, unless
        `top` is empty or the group has set something else by hand."""
        terms = list(top)
        if not terms:
            return False
        if self.saved_terms is not None and self.saved_terms != self.autosave_wrote:
            return False
        if self.saved_terms == terms:
            return True
        self.saved_terms = terms
        self.autosave_wrote = terms
        return True

    def set_terms(self, terms: Sequence[str]) -> None:
        """The group sets its own list through the agent tool -- stops
        autosave until this value is cleared or matches the board again."""
        self.saved_terms = list(terms)


class BoardStore:
    """The board's state across a session's speech: the transcript so far,
    the current (validated) entries, and the autosave guard."""

    def __init__(self) -> None:
        self._entries: list[dict] = []
        self._transcript_parts: list[str] = []
        self._autosave = AutosaveState()

    def transcript(self) -> str:
        return " ".join(self._transcript_parts)

    def add_speech(self, text: str) -> None:
        text = (text or "").strip()
        if text:
            self._transcript_parts.append(text)

    def run(self, raw_reply: object) -> None:
        self._entries = validate(raw_reply, self.transcript(), self._entries)

    def entries(self) -> list[dict]:
        return sorted_entries(self._entries)

    def top_terms(self) -> list[str]:
        return top_terms(self._entries)

    def autosave(self) -> bool:
        return self._autosave.autosave(self.top_terms())

    def set_terms(self, terms: Sequence[str]) -> None:
        self._autosave.set_terms(terms)

    def saved_terms(self) -> Optional[list[str]]:
        return self._autosave.saved_terms
