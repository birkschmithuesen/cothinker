# CoThinker — plugins/write_text/long/passes.py: the language pass and the post pass
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The language pass (four mechanically counted machine-writing patterns) and the post pass that
turns an over-budget or over-pattern scene into one rewrite note.

Ported from the previous long-format application's language-pass and post-pass modules.

**The language pass counts, it never judges.** Four regex counters, no model call: dash
inflation, "not X, but Y" sentences, adjective triples ("cold, empty, and silent") and a
conclusion/moral sentence in a text's last two sentences. Counting on speech only: speaker heads
and stage directions are stripped first, the same split `script.py`'s other readers use, so a
prop list in a stage direction is never read as an adjective triple.

**The post pass runs once, never in a loop.** It runs after a scene already has text (the
caller's job, not this module's -- `run_post_pass` takes an already-written scene); if the scene
is over its length-frame budget or over a language-pass limit, it builds one rewrite note and
makes exactly one more writing run through `revise.write_with_note`. If that run drops a quote
that was on the scene's confirmed card, its result is discarded and the previous version comes
back -- a pass that smooths a verbatim interview line takes the group something it collected
itself, and no automated pass is allowed to do that silently.

Not ported: a profile-held language-pass switch separate from the length frame's (this block
gates the language pass with the same `length_frame.active`, plus its own `language_pass.active`)
and the previous application's dashboard incident rows -- this block reports everything in its
own return value and warnings instead.
"""
from __future__ import annotations

import re
from typing import Mapping, Optional, Sequence

from . import lengths, revise

# --- the language pass ------------------------------------------------------------------------

_SPEAKER_HEAD = re.compile(r"(?m)^[^\n:]{1,40}:")
_STAGE_DIRECTION = re.compile(r"\([^()]*\)")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

#: In so many sentences at the end a conclusion sentence is looked for -- two, because a
#: conclusion often sits behind one last image.
CONCLUSION_WINDOW_SENTENCES = 2

#: The four counters' names, in one fixed order for counting, limits, the note and overflows.
NAMES = ("dashes", "not_but", "adj_triple", "conclusion")

#: Em/en dash or the ASCII double dash between word characters -- not a single hyphen
#: ("well-known") and not a dash at a line's start (a list marker there).
_DASH = re.compile(r"(?<=\w)\s*(?:[—–]|--)\s*(?=\w)")

_NOT_BUT_EN = re.compile(
    r"\bnot\s+(?:just\s+|only\s+|merely\s+|simply\s+)?"
    r"[^,.;:!?()]{2,40},?\s+but\s+(?:also\s+|rather\s+|instead\s+)?"
    r"(?!(?:i|you|he|she|it|we|they|there)\b)\w",
    re.IGNORECASE,
)
_NOT_BUT_DE = re.compile(r"\bnicht\s+[^,.;:!?()]{2,40},\s*sondern\s+\w", re.IGNORECASE)

#: Case-sensitive on purpose: "was John, Mary, and Sue" is a list of names, and names are
#: capitalised.
_ADJ_TRIPLE_EN = re.compile(
    r"\b(?:is|was|are|were|felt|feels|seemed|seems|looked|looks|becomes|became)"
    r"\s+(?:so\s+|very\s+|too\s+|much\s+)?"
    r"[a-z]{3,},\s+[a-z]{3,},\s+(?:and\s+|or\s+)?[a-z]{3,}\b"
)
_ADJ_TRIPLE_DE = re.compile(
    r"\b(?:ist|war|sind|waren|wirkt|wirkte|klingt|klang|bleibt|blieb|wurde)"
    r"\s+(?:so\s+|sehr\s+|zu\s+)?"
    r"[a-zäöüß]{3,},\s+[a-zäöüß]{3,}\s*,?\s+(?:und\s+|oder\s+)?[a-zäöüß]{3,}\b"
)

_CONCLUSION_EN = (
    re.compile(r"\b(?:we all|everyone|everybody|people)\s+"
               r"(?:should|must|need to|have to|ought to)\b", re.IGNORECASE),
    re.compile(r"\b(?:maybe|perhaps)\b[^.!?]{0,60}?\b(?:is|are)\s+"
               r"(?:just\s+|simply\s+|really\s+)?(?:about|where|what)\b", re.IGNORECASE),
    re.compile(r"\bthat(?:'s|’s| is)\s+(?:just\s+|simply\s+)?(?:how|what)\s+"
               r"(?:it|life|things|we|they)\b", re.IGNORECASE),
)
_CONCLUSION_DE = (
    re.compile(r"\b(?:wir alle|jeder|man)\s+(?:sollte|sollten|muss|muessen|müssen)\b", re.IGNORECASE),
    re.compile(r"\bvielleicht\b(?:[^.!?]{0,60}?\bist\s+"
               r"(?:einfach\s+|eben\s+|wirklich\s+)?(?:da|dort|wo|was|das)\b"
               r"|\s+ist\s+(?:[\wäöüß]+\s+){1,2}?"
               r"(?:einfach|eben|wirklich|nur)\s+(?:da|dort|wo|was|das)\b)", re.IGNORECASE),
    re.compile(r"\bso\s+ist\s+(?:das|es|das leben)\b", re.IGNORECASE),
)


def strip_speech(text: Optional[str]) -> str:
    """Speaker heads and stage directions removed -- counted is what is spoken, the same
    boundary `script.py` draws elsewhere. Prose without speaker heads (`text_kind = "prose"`)
    comes back unchanged."""
    return _SPEAKER_HEAD.sub(" ", _STAGE_DIRECTION.sub(" ", text or ""))


def _sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_END.split((text or "").strip()) if s.strip()]


def raw_counts(text: Optional[str], language: str) -> dict[str, int]:
    """The unscaled hit count per counter -- the number that goes into a result."""
    naked = strip_speech(text)
    not_but = _NOT_BUT_DE if language == "de" else _NOT_BUT_EN
    adj_triple = _ADJ_TRIPLE_DE if language == "de" else _ADJ_TRIPLE_EN
    conclusion = _CONCLUSION_DE if language == "de" else _CONCLUSION_EN
    tail = " ".join(_sentences(naked)[-CONCLUSION_WINDOW_SENTENCES:])
    return {
        "dashes": len(_DASH.findall(naked)),
        "not_but": len(not_but.findall(naked)),
        "adj_triple": len(adj_triple.findall(naked)),
        "conclusion": sum(1 for pattern in conclusion if pattern.search(tail)),
    }


def counts(text: Optional[str], language: str) -> dict[str, float]:
    """The numbers the limits are measured against: the first three per 1000 words, the
    conclusion sentence as an absolute count (it is a position in the text, not a rate)."""
    raw = raw_counts(text, language)
    words = lengths.count_words(strip_speech(text))
    per_thousand = (words / 1000.0) if words else 0.0
    out = {"conclusion": float(raw["conclusion"])}
    for name in ("dashes", "not_but", "adj_triple"):
        out[name] = (raw[name] / per_thousand) if per_thousand else 0.0
    return {name: out[name] for name in NAMES}


#: Defaults if the config names none -- written out so a reader sees the numbers without opening
#: the config.
DEFAULT_LIMITS: dict[str, float] = {"dashes": 6.0, "not_but": 2.0, "adj_triple": 2.0, "conclusion": 1}

_LIMIT_KEYS: dict[str, str] = {"dashes": "dashes_per_1000", "not_but": "not_but_per_1000",
                               "adj_triple": "adj_triple_per_1000", "conclusion": "conclusion_per_text"}


def limits(config: Mapping) -> dict[str, float]:
    cfg = (config or {}).get("language_pass") or {}
    out = {}
    for name in NAMES:
        value = cfg.get(_LIMIT_KEYS[name], DEFAULT_LIMITS[name]) if isinstance(cfg, Mapping) else DEFAULT_LIMITS[name]
        out[name] = float(value) if not isinstance(value, bool) and isinstance(value, (int, float)) else DEFAULT_LIMITS[name]
    return out


def language_pass_active(config: Mapping) -> bool:
    cfg = (config or {}).get("language_pass")
    return bool(cfg.get("active", False)) if isinstance(cfg, Mapping) else False


def overflows(values: Mapping[str, float], limit_values: Mapping[str, float]) -> list[str]:
    """Which counters reach their limit -- in `NAMES` order. Reaching, not exceeding: the limit is
    the number at which it becomes noticeable. A limit of 0 turns a counter off."""
    return [name for name in NAMES
            if float(values.get(name, 0)) >= float(limit_values.get(name, 0)) and float(limit_values.get(name, 0)) > 0]


_NOTE_HEAD = {
    "de": "Ueberarbeite den Text sprachlich. Dieselben Ereignisse, dieselbe Reihenfolge, dieselben "
          "Figuren, dasselbe Ende -- geaendert wird nur, wie es dasteht:",
    "en": "Revise the text's language. Same events, same order, same characters, same ending -- "
          "only how it is written changes:",
}
_NOTE_QUOTES = {
    "de": "Woertliche Zitate aus den Interviews bleiben Wort fuer Wort stehen -- auch die "
          "Brueche, Wiederholungen und Fuellwoerter darin. Sie sind die Information, nicht der "
          "Fehler.",
    "en": "Literal quotes from the interviews stay word for word -- including their breaks, "
          "repetitions and filler words. They are the information, not the mistake.",
}
_NOTE_LINES = {
    "de": {"dashes": "Weniger Gedankenstriche. Wo einer steht, geht meist ein Punkt, ein Komma "
                     "oder gar kein Zeichen.",
          "not_but": "Keine Saetze der Form \"nicht X, sondern Y\". Sag gleich Y.",
          "adj_triple": "Keine Dreierketten aus Eigenschaftswoertern. Eines genuegt, oder ein Bild "
                       "statt aller drei.",
          "conclusion": "Kein Fazit und keine Moral am Schluss. Der letzte Satz sagt nicht, worum "
                       "es ging."},
    "en": {"dashes": "Fewer dashes. Where one stands, a period, a comma, or no mark at all "
                     "usually fits instead.",
          "not_but": "No sentences of the form \"not X, but Y\". Just say Y.",
          "adj_triple": "No adjective triples. One is enough, or an image instead of all three.",
          "conclusion": "No conclusion and no moral at the end. The last sentence does not say "
                       "what it was all about."},
}


def language_note(names: Sequence[str], language: str) -> str:
    """The rewrite note from the reported counters, or "" without any. It is a revision, not a
    rewrite: no new-text marker, so the writer sees the stored text and changes only how it
    reads."""
    lang = "de" if language == "de" else "en"
    reported = [n for n in NAMES if n in set(names)]
    if not reported:
        return ""
    lines = [_NOTE_HEAD[lang]] + [f"- {_NOTE_LINES[lang][n]}" for n in reported]
    lines.append(_NOTE_QUOTES[lang])
    return "\n".join(lines)


# --- quote retention ----------------------------------------------------------------------
# A simplified stand-in for the previous application's `zitat.pruefe`: whitespace runs and the
# typographic quote marks are normalised and nothing else -- described, not guessed, in its own
# docstring in the frozen source, so this block can match it without the module itself.

_WHITESPACE = re.compile(r"\s+")
_TYPOGRAPHIC_QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


def _normalise_quote(text: str) -> str:
    return _WHITESPACE.sub(" ", (text or "").translate(_TYPOGRAPHIC_QUOTES)).strip()


def quote_present(quote: str, text: Optional[str]) -> bool:
    quote = _normalise_quote(quote)
    return bool(quote) and quote in _normalise_quote(text or "")


def quotes_in(text: Optional[str], quotes: Sequence[str]) -> list[str]:
    return [q for q in quotes if quote_present(q, text)]


def lost_quotes(before: Optional[str], after: Optional[str], quotes: Sequence[str]) -> list[str]:
    """Which of `quotes` stood in `before` and no longer stand in `after`. Only what stood there
    before: a quote the scene never carried cannot be lost by rewriting it."""
    quotes = list(quotes)
    had = set(quotes_in(before, quotes))
    has = set(quotes_in(after, quotes))
    return [q for q in quotes if q in had and q not in has]


# --- the post pass -----------------------------------------------------------------------------

def scene_form(rec: Mapping) -> str:
    """The length frame has no separate "form" field in this block (the previous application's
    `szene.form`/`form_vorschlag` do not exist here); the scene card's kind -- description,
    spoken, instructions, moment -- stands in for it."""
    return str((rec.get("card") or {}).get("kind") or "")


def scene_quotes(rec: Mapping) -> list[str]:
    """The scene's confirmed interview quotes -- this block's stand-in for the previous
    application's database of checked quotes: the card is the one place this block already holds
    quotes the group confirmed for the scene."""
    return [q["quote"] for q in (rec.get("card") or {}).get("quotes", []) if (q or {}).get("quote")]


def assess(fmt, number: int, language: Optional[str] = None) -> dict:
    """What is to complain about in this scene -- a read-only check, no writing run. `{"budget",
    "words", "too_long", "counts", "overflows"}`; without an active length frame the budget is 0
    and nothing is reported."""
    rec = fmt.book.scene(number)
    language = language or fmt.primary
    empty = {"budget": 0, "words": 0, "too_long": False, "counts": {}, "overflows": []}
    if rec is None or not lengths.active(fmt.config):
        return empty
    text = rec["texts"].get(language) or ""
    budget = lengths.budget_for(rec["number"], scene_form(rec), lengths.seed(fmt.config), 1.0, fmt.config)
    words = lengths.count_words(text)
    values: dict[str, float] = {}
    reported: list[str] = []
    if language_pass_active(fmt.config):
        values = counts(text, language)
        reported = overflows(values, limits(fmt.config))
    return {"budget": budget, "words": words, "too_long": lengths.too_long(words, budget, fmt.config),
            "counts": values, "overflows": reported}


def _note(too_long_flag: bool, reported: Sequence[str], language: str) -> str:
    parts = []
    if too_long_flag:
        parts.append(revise.shorten_note(revise.DEFAULT_FACTOR, language))
    extra = language_note(reported, language)
    if extra:
        parts.append(extra)
    return "\n\n".join(parts)


def run_post_pass(fmt, number: int, language: Optional[str] = None) -> Optional[dict]:
    """The one pass after a scene already has text: nothing without an active length frame,
    nothing without something to report, otherwise exactly one more writing run.

    If the new version drops a quote the scene's card confirmed, it is discarded: the scene's
    text, versions and `final` flag go back to what they were, and any event already queued for
    this run is dropped with them -- the group never sees a smoothed-over quote. Returns `None`
    when the pass did not run at all; otherwise `{"note", "discarded", "words_before",
    "words_after", "budget", "overflows", "still_too_long"}`."""
    rec = fmt.book.scene(number)
    language = language or fmt.primary
    if rec is None or not lengths.active(fmt.config):
        return None
    before_text = rec["texts"].get(language) or ""
    if not before_text.strip():
        return None
    stand = assess(fmt, number, language)
    note = _note(stand["too_long"], stand["overflows"], fmt.prompt_language)
    if not note:
        return None

    before_versions = list(rec["versions"].get(language, []))
    before_final = rec["final"].get(language)
    outbox_mark = len(fmt._outbox)
    quotes = scene_quotes(rec)

    try:
        result = revise.write_with_note(fmt, number, note, language)
    except Exception:  # noqa: BLE001 -- the pass is an extra; a failure leaves the scene as is
        return {"note": note, "discarded": True, "words_before": stand["words"], "words_after": stand["words"],
                "budget": stand["budget"], "overflows": stand["overflows"], "still_too_long": stand["too_long"]}
    if not result["ok"]:
        return {"note": note, "discarded": True, "words_before": stand["words"], "words_after": stand["words"],
                "budget": stand["budget"], "overflows": stand["overflows"], "still_too_long": stand["too_long"]}

    after_text = rec["texts"].get(language) or ""
    lost = lost_quotes(before_text, after_text, quotes)
    if lost:
        rec["versions"][language] = before_versions
        rec["texts"][language] = before_text
        rec["final"][language] = before_final
        del fmt._outbox[outbox_mark:]
        fmt.book.save()
        return {"note": note, "discarded": True, "words_before": stand["words"], "words_after": stand["words"],
                "budget": stand["budget"], "overflows": stand["overflows"], "still_too_long": stand["too_long"]}

    after_words = lengths.count_words(after_text)
    return {"note": note, "discarded": False, "words_before": stand["words"], "words_after": after_words,
            "budget": stand["budget"], "overflows": stand["overflows"],
            "still_too_long": lengths.too_long(after_words, stand["budget"], fmt.config)}
