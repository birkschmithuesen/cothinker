# CoThinker — plugins/condense/phase_summary.py: end-of-phase and end-of-discussion summaries
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The long format's two end-of-stretch summaries, both written once from
the segments accumulated since the stretch began, ported from the previous
long-format application's two separate modules into one here because both
do the same job (replace a raw dump of what was said with a short written
summary) on the same kind of input:

  * `summarize_phase`: a structured summary of a work phase that just
    ended -- three flat lists (decisions / discarded / open points),
    rendered as a headed text and hard-capped at `PHASE_SUMMARY_MAX_CHARS`
    characters (truncated at the last line break before the cap, never
    mid-word).
  * `summarize_discussion`: a free-text note distilling a background
    discussion that just ended, soft-capped at
    `DISCUSSION_SUMMARY_MAX_WORDS` words (logged, never enforced -- the
    source's own rule: an over-length note is an unsightly line, not a
    reason to discard a result). A reply that is one of `NOTHING_SENTINELS`
    means nothing was worth keeping. Any quoted ("...") passage that is not
    a verbatim substring of the segments is stripped out of its line (the
    rest of the line survives); if too little text remains on that line
    (`MIN_QUOTE_LINE_LETTERS`), the whole line is dropped instead.

Neither summary tracks which phase/discussion is open or stores anything
across calls -- that bookkeeping belongs to the caller (the block or, once
built, the template that wires `config["state_scope"]`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from plugins.condense.quotes import CONDENSE_MIN_LEN
from shared.llm import LlmPort
from shared.text_match import is_verbatim

PHASE_SUMMARY_MAX_CHARS = 1500
DISCUSSION_SUMMARY_MAX_WORDS = 150
MIN_QUOTE_LINE_LETTERS = 12
NOTHING_SENTINELS = frozenset({"nichts", "none", "nothing"})

_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PHASE_PROMPT = "phase_summary.{lang}.md"
DISCUSSION_PROMPT = "discussion_summary.{lang}.md"

_QUOTE_PATTERN = re.compile(r'"([^"]+)"|“([^”]+)”|„([^“”]+)[“”]')


def load_phase_prompt(language: str) -> str:
    return (_PROMPTS_DIR / PHASE_PROMPT.format(lang=language)).read_text(encoding="utf-8")


def load_discussion_prompt(language: str) -> str:
    return (_PROMPTS_DIR / DISCUSSION_PROMPT.format(lang=language)).read_text(encoding="utf-8")


def _phase_user_message(segments: Sequence[Mapping], language: str) -> str:
    return json.dumps({
        "language": language,
        "segments": [{"id": s.get("id"), "text": s["text"]} for s in segments],
    }, ensure_ascii=False)


def _parse_phase_reply(raw: str) -> dict:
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
    return {k: data.get(k) for k in ("decisions", "discarded", "open_points")}


def _section(header: str, items) -> str:
    lines = [str(i).strip() for i in (items or ()) if str(i).strip()]
    if not lines:
        return ""
    return header + "\n" + "\n".join(f"- {line}" for line in lines)


def _truncate(text: str, limit: int) -> str:
    """Hard cap at `limit` characters, at the last line break before the
    cap when there is one past the halfway point -- never mid-word."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    newline = cut.rfind("\n")
    if newline > limit // 2:
        cut = cut[:newline]
    return cut.rstrip() + "\n…"


def build_phase_summary_text(reply: Mapping, heading: str) -> str:
    sections = [
        _section("Decided:", reply.get("decisions")),
        _section("Discarded:", reply.get("discarded")),
        _section("Open:", reply.get("open_points")),
    ]
    text = "\n\n".join([heading] + [s for s in sections if s])
    return _truncate(text, PHASE_SUMMARY_MAX_CHARS)


def summarize_phase(segments: Sequence[Mapping], language: str, llm: LlmPort, heading: str, *,
                    system: Optional[str] = None,
                    log: Optional[Callable[[str], None]] = None) -> str:
    """One model call over `segments` (the phase's accumulated turns),
    turned into the phase's summary text under `heading`. No retry (the
    source has none): a missing or malformed field is simply an empty
    list. Raises whatever `llm.complete` raises."""
    system = system if system is not None else load_phase_prompt(language)
    reply = _parse_phase_reply(llm.complete(system, _phase_user_message(segments, language)))
    return build_phase_summary_text(reply, heading)


def _quote_text(match: "re.Match") -> str:
    return next(g for g in match.groups() if g is not None)


def _strip_quote(line: str, match: "re.Match") -> str:
    rest = line[:match.start()] + line[match.end():]
    rest = re.sub(r"\(\s*[,;:]?\s*\)", "", rest)
    rest = re.sub(r"[ \t]{2,}", " ", rest)
    rest = re.sub(r"\s+([,.;:!?)])", r"\1", rest)
    rest = re.sub(r"[:,]\s*([.;!?])", r"\1", rest)
    return rest.strip()


def _filter_quotes(reply_text: str, texts: Sequence[str]) -> str:
    text = (reply_text or "").strip()
    if text.casefold() in NOTHING_SENTINELS:
        return ""
    lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        changed = False
        for match in reversed(list(_QUOTE_PATTERN.finditer(line))):
            quote = _quote_text(match)
            if any(is_verbatim(quote, t, CONDENSE_MIN_LEN) for t in texts):
                continue
            line = _strip_quote(line, match)
            changed = True
        if changed and len(re.findall(r"[^\W\d_]", line)) < MIN_QUOTE_LINE_LETTERS:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _discussion_user_message(segments: Sequence[Mapping]) -> str:
    """The isolated transcript only, no other context -- the source's own
    rule: this call must not see anything but what was actually said."""
    return "\n".join(s["text"] for s in segments)


def _parse_discussion_reply(raw: str) -> str:
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return ""
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return ""
    text = data.get("text") if isinstance(data, dict) else None
    return text if isinstance(text, str) else ""


def summarize_discussion(segments: Sequence[Mapping], language: str, llm: LlmPort, *,
                         system: Optional[str] = None,
                         log: Optional[Callable[[str], None]] = None) -> str:
    """One model call over `segments` (the discussion's full transcript),
    filtered for verbatim quotes. Raises whatever `llm.complete` raises."""
    system = system if system is not None else load_discussion_prompt(language)
    texts = [s["text"] for s in segments]
    raw = llm.complete(system, _discussion_user_message(segments))
    text = _filter_quotes(_parse_discussion_reply(raw), texts)
    if log and len(text.split()) > DISCUSSION_SUMMARY_MAX_WORDS:
        log("discussion_summary_too_long")
    return text
