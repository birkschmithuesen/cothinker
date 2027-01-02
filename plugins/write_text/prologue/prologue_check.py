#!/usr/bin/env python3
# CoThinker — prologue: parse, check, render (pure, no model, no network)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Checks the table agent's `szene.md` against the prologue's form rules.

`parse()` reads the file's shape (front matter, narration, dialogue lines,
ending) without judging it. `check()` measures it against the rules and
against `prolog-eingabe.json` (links, setting coverage, privacy, quote mode).
`render()` turns a `CheckResult` into the display/C2 shape, masking any
placeholder or name that slipped through. It never cuts the text -- length
is enforced only by `check()`'s `length`/`lines`/`dialogue_words` violations, upstream.

No I/O: every input is a string or a dict already in memory.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

from plugins.write_text.prologue.prologue_input import role_label

try:
    from plugins.write_text.prologue import language_guard as _guard
except ImportError:
    _guard = None

NARRATION_WORDS = (150, 300)     # the operator 01.11.: buffer -- the skills ask for 150-240, the check
                                 # only sends a repair round outside 150-300
NARRATION_SENTENCES = (6, 22)
LINES_RANGE = (4, 20)            # the operator 01.11.: dialogue may be longer, with buffer -- the skills ask
                                 # for 8-16, the check only rejects outside 4-20; render() shows up to 20
LINE_ROLES_MIN = 2
LINE_MAX_WORDS = 40              # skills ask for <= 30
DIALOGUE_WORDS_MAX = 200         # the operator feedback-154 (cue-sheet-feedback-2026-11-02.md row 154):
                                 # the dialogue lines TOGETHER, on top of each line's own 40-word cap
QUOTE_MAX_CHARS = 160
LINKS_MIN = 1
VERBATIM_MAX = 1
LINK_MATCH_RATIO = 0.6
MIN_CONTENT_LEN = 4
NAME_MIN_LEN = 3
STORY_OVERLAP_WORDS = 8

SOMEONE = {"de": "jemand", "en": "someone"}

_STOPWORDS = {
    "de": {"der", "die", "das", "und", "ist", "nicht", "ich", "ein", "eine", "eines", "einen",
           "einer", "einem", "mit", "für", "dem", "den", "sich", "auch", "wir", "sie", "wie",
           "aber", "noch", "nur", "schon", "wenn", "dass", "oder", "sind", "wird", "haben",
           "hier", "dort", "immer", "alle", "jede", "jeder", "jedes", "kann", "soll", "hat",
           "war", "sein", "ihre", "ihrer", "ihren", "lieber", "unserer", "diese", "dieser"},
    "en": {"the", "and", "that", "this", "with", "for", "are", "was", "have", "but", "they",
           "from", "will", "would", "could", "should", "their", "there", "about", "into"},
}

_VERBATIM_RE = re.compile(r"»([^»«]*)«")
_DIALOGUE_RE = re.compile(r"^([^\n:#(][^\n:]{0,39}):\s*(.+)$")
_BOLD_SPEAKER_RE = re.compile(r"^\*\*([^*:\n]{1,40}):\*\*")
_PLACEHOLDER_RE = re.compile(r"\bP\d+\b")
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
_ENDING_MARKS = ("…", "...")

METHOD_MARKERS = (
    "prolog-eingabe.json", "delegate_task", "SKILL", "kriterien.md", "kriterien.en.md", "genres.md",
    "genre-wahl.md", "quote_mode",
    "Am Tisch haben sich die Gäste gegenseitig interviewt, jede Person aus einer Rolle.",
    "At the table, the guests have interviewed each other, each person from one role.",
)

# Code-side, never blocking (llm-als-lektor.md: "Zählbares misst der Code"). Already
# folded (lowercase, diacritics stripped, same transform _fold() applies below) --
# kriterien.md's "Vermeide" list for "de", a reasonable English analogue for "en".
_CLICHES = {
    "de": ("plotzlich", "eine neue ara", "die zukunft ist jetzt", "sonnenaufgang", "stell dir vor", "wow"),
    "en": ("suddenly", "a new era", "the future is now", "sunrise", "imagine that", "wow"),
}


@dataclass
class Parsed:
    meta: dict
    links: list
    narration: str
    lines: list
    ending: bool
    extra: list


@dataclass
class CheckResult:
    parsed: Optional[Parsed]
    violations: list = field(default_factory=list)
    quote: Optional[str] = None
    links_verified: int = 0
    setting_cover: int = 0
    verbatim_unverified: int = 0
    lang_mismatch: bool = False
    lang_checked: bool = False
    cliche_count: int = 0
    repeat_word_count: int = 0
    over_length: int = 0
    dialogue_words: int = 0


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text)
    return _norm_ws(text)


def _split_front_matter(text: str):
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n?(.*)$", text, re.DOTALL)
    if not m:
        return {}, [], text
    meta: dict = {}
    links: list = []
    for raw in m.group(1).split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("link:"):
            value = line[len("link:"):].strip()
            if "|" in value:
                short, _, passage = value.partition("|")
                links.append((short.strip(), passage.strip()))
            continue
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, links, m.group(2)


def parse(text: str) -> Optional[Parsed]:
    if not text or not text.strip():
        return None
    meta, links, body = _split_front_matter(text)
    raw_lines = [l.strip() for l in body.split("\n")]
    nonblank = [l for l in raw_lines if l]
    ending = bool(nonblank) and nonblank[-1] in _ENDING_MARKS
    content_lines = nonblank[:-1] if ending else nonblank

    narration_parts: list = []
    lines_out: list = []
    extra: list = []
    seen_dialogue = False
    for line in content_lines:
        if line in _ENDING_MARKS:
            continue                                  # a stray marker, not at the end: ignored
        line = _BOLD_SPEAKER_RE.sub(r"\1:", line)     # "**Name:** text" is the same line as "Name: text"
        m = _DIALOGUE_RE.match(line)
        if m and m.group(1).strip():
            lines_out.append((m.group(1).strip(), m.group(2).strip()))
            seen_dialogue = True
            continue
        if line.startswith("#") or (line.startswith("(") and line.endswith(")")):
            extra.append(line)
            continue
        if seen_dialogue:
            extra.append(line)
        else:
            narration_parts.append(line)
    return Parsed(meta=meta, links=links, narration=" ".join(narration_parts),
                  lines=lines_out, ending=ending, extra=extra)


def _content_words(text: str, language: str) -> list:
    stop = _STOPWORDS.get(language, set())
    words = [w.lower() for w in _WORD_RE.findall(_fold(text))]
    return [w for w in words if len(w) >= MIN_CONTENT_LEN and w not in stop]


def _keys(words: list) -> set:
    return {w[:5] for w in words}


def _link_ratio(passage_keys: set, candidate: str, language: str) -> float:
    if not passage_keys:
        return 0.0
    cand_keys = _keys(_content_words(candidate, language))
    hit = sum(1 for k in passage_keys if k in cand_keys)
    return hit / len(passage_keys)


def _verbatim_source(inp: dict) -> str:
    """Raw material a »...« span may be quoted from: interview (debug-only, K10) and
    block_talk (the sort+setting block, the default's main raw source)."""
    return "\n".join(s for s in (inp.get("interview"), inp.get("block_talk")) if s)


def _verify_links(links: list, inp: dict) -> int:
    language = inp.get("language", "de")
    candidates = []
    for bullets in (inp.get("bullets") or {}).values():
        candidates.extend(bullets or [])
    for source in ("interview", "block_talk"):      # K10: interview is debug-only, block_talk is the default
        for raw_line in (inp.get(source) or "").split("\n"):
            line = raw_line.strip()
            if not line:
                continue
            _, _, text = line.partition(":")
            candidates.append(text.strip() or line)
    verified = 0
    for _short, passage in links:
        p_keys = _keys(_content_words(passage, language))
        if p_keys and any(_link_ratio(p_keys, c, language) >= LINK_MATCH_RATIO for c in candidates):
            verified += 1
    return verified


def _setting_cover(inp: dict, narration: str) -> int:
    language = inp.get("language", "de")
    narration_keys = _keys(_content_words(narration, language))
    cover = 0
    for item in inp.get("setting") or []:
        if item.get("id") not in ("wo", "beginn"):
            continue
        answer = item.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            continue
        answer_keys = _keys(_content_words(answer, language))
        if answer_keys and (answer_keys & narration_keys):
            cover += 1
    return cover


def _cliche_count(text: str, language: str) -> int:
    folded = _fold(text)
    return sum(folded.count(phrase) for phrase in _CLICHES.get(language, _CLICHES["de"]))


def _repeat_word_count(text: str, language: str) -> int:
    """How often a content word's key (`_keys()`'s 5-char fold, so it also
    catches a conjugated repeat like "baut ... Bau") reappears in the next
    sentence -- prolog-stil.md's own "Kontrolle vor dem Abgeben" item 2,
    as a logged count rather than a human re-reading the text."""
    sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
    count = 0
    prev_keys: Optional[set] = None
    for sentence in sentences:
        keys = _keys(_content_words(sentence, language))
        if prev_keys is not None:
            count += len(keys & prev_keys)
        prev_keys = keys
    return count


def _setting_logged_count(inp: dict) -> int:
    return sum(1 for item in (inp.get("setting") or [])
               if item.get("id") in ("wo", "beginn") and isinstance(item.get("answer"), str)
               and item["answer"].strip())


def _names(names: list) -> list:
    return [n for n in (names or []) if isinstance(n, str) and len(n) >= NAME_MIN_LEN]


def _role_name_values(roles: list) -> set:
    """A role's `short` and `given` ( MUST 3) -- invented role names,
    never real people, regardless of what a caller's `names` list holds (seat
    mode hands `check()` `personen.json` values that are the bare `short`,
    see the hub's `_bind_role()`)."""
    out: set = set()
    for r in roles or []:
        if not isinstance(r, dict):
            continue
        for key in ("short", "given"):
            v = r.get(key)
            if isinstance(v, str) and v:
                out.add(v)
    return out


def _contains_name(text: str, names: list) -> bool:
    for name in _names(names):
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.IGNORECASE):
            return True
    return False


def _word_runs(text: str, n: int) -> set:
    words = _WORD_RE.findall(_fold(text))
    if len(words) < n:
        return set()
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def _story_copy(body_text: str, inp: dict) -> bool:
    """the dramaturge's role `story` texts are read aloud, first person, at the
    table -- the audience already heard them. A run of >= 8 consecutive words the prologue
    shares with any role's `story`, normalized the same way as the rest of this module,
    means the prologue retold the introduction instead of using it as background only."""
    body_runs = _word_runs(body_text, STORY_OVERLAP_WORDS)
    if not body_runs:
        return False
    for role in inp.get("roles") or []:
        story = role.get("story")
        if isinstance(story, str) and story and _word_runs(story, STORY_OVERLAP_WORDS) & body_runs:
            return True
    return False


def check(text: str, inp: dict, names: list) -> CheckResult:
    parsed = parse(text)
    result = CheckResult(parsed=parsed)
    if parsed is None:
        return result

    violations: list = []
    body_text = " ".join([parsed.narration] + [t for _, t in parsed.lines])
    roles = inp.get("roles") or []
    # "given · short" is the asked-for form; the bare short stays valid so a
    # label slip never triggers a repair turn (a repair can rewrite the text).
    speaker_labels = {role_label(r) for r in roles if isinstance(r.get("short"), str)} \
        | {r["short"] for r in roles if isinstance(r.get("short"), str)}
    effective_names = [n for n in (names or []) if n not in _role_name_values(roles)]
    language = inp.get("language", "de")

    if _PLACEHOLDER_RE.search(body_text):
        violations.append("placeholder")
    if _contains_name(body_text, effective_names):
        violations.append("name")
    if _story_copy(body_text, inp):
        violations.append("story_copy")

    words = parsed.narration.split()
    sentences = len(re.findall(r"[.!?](?:\s|$)", parsed.narration))
    if not (NARRATION_WORDS[0] <= len(words) <= NARRATION_WORDS[1]) \
            or not (NARRATION_SENTENCES[0] <= sentences <= NARRATION_SENTENCES[1]):
        violations.append("length")

    n_lines = len(parsed.lines)
    distinct = {r for r, _ in parsed.lines}
    too_long = any(len(t.split()) > LINE_MAX_WORDS for _, t in parsed.lines)
    if not (LINES_RANGE[0] <= n_lines <= LINES_RANGE[1]) or len(distinct) < LINE_ROLES_MIN or too_long:
        violations.append("lines")

    dialogue_words = sum(len(t.split()) for _, t in parsed.lines)
    if dialogue_words > DIALOGUE_WORDS_MAX:
        violations.append("dialogue_words")

    if any(speaker_labels and r not in speaker_labels for r, _ in parsed.lines):
        violations.append("speaker")

    if not parsed.ending:
        violations.append("ending")

    if parsed.extra:
        violations.append("extra")

    lang_checked = _guard is not None
    lang_mismatch = False
    if lang_checked and body_text.strip():
        lang_mismatch = not _guard.matches(body_text, language)
        if lang_mismatch:
            violations.append("language")

    links_verified = _verify_links(parsed.links, inp)
    if links_verified < LINKS_MIN:
        violations.append("links")

    setting_cover = _setting_cover(inp, parsed.narration)
    if setting_cover < _setting_logged_count(inp):
        violations.append("setting")

    quote_mode = inp.get("quote_mode", "paraphrase")
    verbatim_unverified = 0
    if quote_mode == "marked":
        narration_spans = _VERBATIM_RE.findall(parsed.narration)
        line_spans = [m for _, t in parsed.lines for m in _VERBATIM_RE.findall(t)]
        total = len(narration_spans) + len(line_spans)
        if narration_spans or total > VERBATIM_MAX or any(len(s.split()) > 20 for s in line_spans + narration_spans):
            violations.append("verbatim")
        source_folded = _fold(_verbatim_source(inp))
        for span in line_spans:
            if _fold(span) not in source_folded:
                verbatim_unverified += 1
    else:
        if "»" in body_text or "«" in body_text:
            violations.append("verbatim")

    quote_raw = parsed.meta.get("quote")
    quote_ok = bool(quote_raw) and len(quote_raw) <= QUOTE_MAX_CHARS \
        and not _PLACEHOLDER_RE.search(quote_raw) and not _contains_name(quote_raw, effective_names) \
        and "»" not in quote_raw and "«" not in quote_raw \
        and _norm_ws(quote_raw) in _norm_ws(body_text)
    if quote_ok:
        result.quote = quote_raw
    else:
        violations.append("quote")

    method_text = " ".join([body_text, *parsed.extra])
    if any(marker in method_text for marker in METHOD_MARKERS):
        violations.append("method")

    result.violations = violations
    result.links_verified = links_verified
    result.setting_cover = setting_cover
    result.verbatim_unverified = verbatim_unverified
    result.lang_mismatch = lang_mismatch
    result.lang_checked = lang_checked
    result.cliche_count = _cliche_count(body_text, language)
    result.repeat_word_count = _repeat_word_count(body_text, language)
    result.over_length = max(0, len(words) - NARRATION_WORDS[1])
    result.dialogue_words = dialogue_words
    return result


def _role_short(inp: dict, role_id: Optional[str]) -> Optional[str]:
    for r in inp.get("roles") or []:
        if r.get("id") == role_id:
            return r.get("short")
    return None


def _mask(text: str, inp: dict) -> str:
    role_of = inp.get("role_of") or {}
    language = inp.get("language", "de")
    someone = SOMEONE.get(language, "someone")

    def repl(m: "re.Match") -> str:
        return _role_short(inp, role_of.get(m.group(0))) or someone

    text = _PLACEHOLDER_RE.sub(repl, text)
    for name in _names(inp.get("names")):
        text = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", someone, text, flags=re.IGNORECASE)
    return text


def _process_verbatim(text: str, inp: dict) -> tuple:
    """Verified »...« spans keep their marks (and a range); unverified ones
    lose the marks but keep the words."""
    source_folded = _fold(_verbatim_source(inp))
    out: list = []
    ranges: list = []
    last = 0
    for m in _VERBATIM_RE.finditer(text):
        out.append(text[last:m.start()])
        span = m.group(1)
        if _fold(span) in source_folded:
            start = sum(len(s) for s in out)
            out.append(m.group(0))
            ranges.append([start, start + len(m.group(0))])
        else:
            out.append(span)
        last = m.end()
    out.append(text[last:])
    return "".join(out), ranges


def render(result: CheckResult, inp: dict) -> dict:
    parsed = result.parsed
    if parsed is None:
        return {"narration": "", "lines": [], "ending": ""}

    narration, _ = _process_verbatim(_mask(parsed.narration, inp), inp)
    lines_out = []
    for role, text in parsed.lines[:LINES_RANGE[1]]:
        masked, verbatim_ranges = _process_verbatim(_mask(text, inp), inp)
        lines_out.append({"role": role, "text": masked, "verbatim": verbatim_ranges})

    return {"narration": narration, "lines": lines_out, "ending": "…" if parsed.ending else ""}
