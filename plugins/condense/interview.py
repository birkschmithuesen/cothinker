# CoThinker — plugins/condense/interview.py: long-format interview condensation
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The long format's interview condensation: one summary plus a handful of
findings, each anchored by exactly one verbatim quote.

Ported from the previous long-format application's interview condenser.
Shares the "minutes" mode's two baseline checks (`blocks.condense`'s module
docstring): a quote that is not a verbatim substring of a segment is
dropped, and the condensed text's language must match the session language
(quotes themselves are never language-checked). Because a finding here
carries exactly one quote rather than a list, a dropped quote drops the
whole finding -- a finding without its anchor is a claim about a person
with nothing behind it, not a partial result.

Two extra rules from the source, both folded into the SAME single retry as
the existing checks (never a second retry):
  * a quote that passes the verbatim check but is shorter than
    `MIN_QUOTE_WORDS` words is a "fragment" -- a bare word or two that only
    makes sense next to a question that is not shown here. A fragment
    triggers the retry just like a failed verbatim check, with its own
    nudge in the retry prompt.
  * `SHORT_MAX_WORDS` caps each finding's `short` field in the prompt text,
    but is not mechanically enforced here -- an over-length `short` is
    logged, never a reason to discard an otherwise valid finding.
The retry is chosen over the first attempt only when it is a strict
improvement: more verbatim-passing findings, or the same number with fewer
fragments (and, if the language was wrong, only once it is right).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from plugins.condense.quotes import CONDENSE_MIN_LEN, verbatim_quotes
from shared.language_guard import matches_language
from shared.llm import LlmPort
from shared.text_match import is_verbatim

MIN_QUOTE_WORDS = 4
SHORT_MAX_WORDS = 8

_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
DEFAULT_PROMPT = "interview.{lang}.md"

VERBATIM_RETRY_HINT = (
    "\n\nIMPORTANT, second attempt: in the first attempt, a quote did not "
    "match the transcript word for word. Copy every quote CHARACTER FOR "
    "CHARACTER from the transcript -- no smoothing, no shifted comma, no "
    "removed filler words, no spelling correction. A shorter quote that is "
    "exactly right beats a longer one you touched up."
)
FRAGMENT_RETRY_HINT = (
    "\n\nIMPORTANT, second attempt: at least one quote in the first attempt "
    "was too short to be understood outside its finding (one or two words, "
    "like a bare yes/no). Where the transcript allows it, choose a longer, "
    "self-contained passage that still makes sense on its own -- still "
    "verbatim, no omissions."
)


@dataclass(frozen=True)
class InterviewFinding:
    topic: str
    short: str
    quote: str


@dataclass(frozen=True)
class InterviewCondensed:
    summary: str
    findings: tuple


def load_prompt(language: str, template: str = DEFAULT_PROMPT) -> str:
    return (_PROMPTS_DIR / template.format(lang=language)).read_text(encoding="utf-8")


def _user_message(segments: Sequence[Mapping], language: str) -> str:
    return json.dumps({
        "language": language,
        "segments": [{"id": s.get("id"), "text": s["text"]} for s in segments],
    }, ensure_ascii=False)


def _parse_reply(raw: str) -> dict:
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    findings = data.get("findings")
    out_findings = []
    for f in findings if isinstance(findings, list) else ():
        if not isinstance(f, dict):
            continue
        out_findings.append({
            "topic": str(f.get("topic") or "").strip(),
            "short": str(f.get("short") or "").strip(),
            "quote": str(f.get("quote") or "").strip(),
        })
    return {"summary": str(data.get("summary") or "").strip(), "findings": out_findings}


def _is_fragment(quote: str) -> bool:
    return len(quote.split()) < MIN_QUOTE_WORDS


def _score(findings: Sequence[Mapping], texts: Sequence[str]) -> tuple:
    passed = fragments = 0
    for f in findings:
        quote = f["quote"]
        if quote and any(is_verbatim(quote, t, CONDENSE_MIN_LEN) for t in texts):
            passed += 1
            if _is_fragment(quote):
                fragments += 1
    return passed, fragments


def _language_ok(summary: str, findings: Sequence[Mapping], language: str) -> bool:
    prose = summary
    for f in findings:
        if f["quote"]:
            prose = prose.replace(f["quote"], " ")
    return not prose.strip() or matches_language(prose, language)


def condense_interview(segments: Sequence[Mapping], language: str, llm: LlmPort, *,
                       system: Optional[str] = None,
                       log: Optional[Callable[[str], None]] = None) -> InterviewCondensed:
    """Condenses `segments` (mappings with "id", "text", the whole
    interview in spoken order) into one `InterviewCondensed`. Raises
    whatever `llm.complete` raises."""
    system = system if system is not None else load_prompt(language)
    texts = [s["text"] for s in segments]
    user = _user_message(segments, language)
    reply = _parse_reply(llm.complete(system, user))
    passed, fragments = _score(reply["findings"], texts)
    lang_ok = _language_ok(reply["summary"], reply["findings"], language)
    total = len(reply["findings"])
    if passed < total or fragments or not lang_ok:
        hint = ("" if passed == total else VERBATIM_RETRY_HINT) + ("" if not fragments else FRAGMENT_RETRY_HINT)
        reply2 = _parse_reply(llm.complete(system + hint, user))
        passed2, fragments2 = _score(reply2["findings"], texts)
        lang_ok2 = _language_ok(reply2["summary"], reply2["findings"], language)
        if (int(lang_ok2), passed2, -fragments2) > (int(lang_ok), passed, -fragments):
            reply, lang_ok = reply2, lang_ok2
    if not lang_ok:
        if log:
            log("interview_wrong_language")
        return InterviewCondensed(summary="", findings=())
    findings = []
    for f in reply["findings"]:
        if not f["quote"]:
            continue
        kept = verbatim_quotes([f["quote"]], texts, log)
        if not kept:
            continue
        short = f["short"] or f["topic"]
        if log and len(short.split()) > SHORT_MAX_WORDS:
            log("interview_short_too_long")
        findings.append(InterviewFinding(topic=f["topic"], short=short, quote=kept[0]))
    return InterviewCondensed(summary=reply["summary"], findings=tuple(findings))
