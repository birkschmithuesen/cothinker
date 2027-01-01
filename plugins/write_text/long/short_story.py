# CoThinker — plugins/write_text/long/short_story.py: the frame phase's short-story draft
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`write_short_story`: one model call that drafts the whole piece as a short story, in sections
that later become the scenes' texts, instead of writing scene by scene from the start.

Ported from the previous long-format application's short-story module: one call sees the
group's setting, characters and story (the same piece-card fields `stage_card.py` already reads)
and writes ONE short story; **how many sections**, a planned scene sequence decides (one section
per planned scene, in order) if one exists, otherwise the model picks (typically three to seven).
Each section starts with a heading and a mandatory one-line summary; `split_sections` reads them
back deterministically.

Gated by config `short_story` (`{"active": false}` by default, the previous application's
`[prosa_entwurf] aktiv`): this tool does not exist in the gateway's tool list unless a piece turns
it on.

**Streaming is replaced by an intent.** The previous application streamed the draft to a web
channel token by token while it was being written; this port makes one ordinary model call like
every other write-text tool and announces the finished draft with a `status` intent instead
(`STORY_INTENT`) -- nothing partial is shown.

Not ported: the length frame's own budget block in this draft's prompt (`kurzgeschichte.
budget_eintraege`/`block_prosa`) -- `lengths.py`'s budgets stand on their own for now; wiring them
into this draft's prompt is a later increment, once this phase also tracks a per-scene form. The
previous application's thread, lock and dashboard incident rows are not ported either: like every
other write-text tool, this one call is synchronous and reports its own warnings.
"""
from __future__ import annotations

import re
from typing import Mapping, Optional

from shared.surface import ViewIntent

from . import scene, stage_card

STORY_INTENT = "write-text:short_story"

TIMEOUT_S = 900.0

_HEADING = re.compile(r"^\s*(?:#{1,4}\s*)?(?:(?:ABSCHNITT|SECTION|PART)\s*)?(\d{1,2})[.):]\s*(.+?)\s*$",
                      re.IGNORECASE)
_SUMMARY = {"de": re.compile(r"^\s*Zusammenfassung\s*:\s*(.+)$", re.IGNORECASE),
           "en": re.compile(r"^\s*Summary\s*:\s*(.+)$", re.IGNORECASE)}

_SECTION_COUNT_LINE = {
    "de": "\nSchreib genau {count} Abschnitte -- einen je geplanter Szene, in deren Reihenfolge.",
    "en": "\nWrite exactly {count} sections -- one per planned scene, in their order.",
}
_DIRECTION_LINE = {"de": "\nDie Gruppe sagt dazu: {direction}", "en": "\nThe group says about it: {direction}"}
_TASK = {"de": "Euer Auftrag:\nSchreib die Geschichte am Stueck.", "en": "Your task:\nWrite the story in one go."}


def split_sections(text: str) -> list[dict]:
    """`[{"title", "summary", "text"}, ...]`, deterministic and forgiving: a heading starts a new
    section, the first `Summary:`/`Zusammenfassung:` line under it belongs to it, everything else
    is its text. A section without text (a heading alone) is dropped."""
    sections: list[tuple[str, str, list[str]]] = []
    for line in (text or "").splitlines():
        hit = _HEADING.match(line)
        if hit is not None and len(hit.group(2)) <= 80:
            sections.append((hit.group(2).strip(" .:—-"), "", []))
            continue
        if not sections:
            continue
        title, summary, body = sections[-1]
        if not summary:
            matched = _SUMMARY["de"].match(line) or _SUMMARY["en"].match(line)
            if matched is not None:
                sections[-1] = (title, matched.group(1).strip(), body)
                continue
        body.append(line)
    out = []
    for title, summary, body in sections:
        prose = "\n".join(body).strip()
        if prose:
            out.append({"title": title, "summary": summary, "text": prose})
    return out


def build_user_text(discussion: Mapping, section_count: Optional[int], direction: Optional[str],
                    language: str) -> str:
    lang = "de" if language == "de" else "en"
    t = stage_card.TEXTS[lang]
    card = [f"{label}: {discussion.get(key) or t['open']}" for key, label in t["fields"]]
    card += [str(a) for a in discussion.get("agreements") or []]
    parts = [t["card"] + "\n" + "\n".join(card)]
    task = _TASK[lang]
    if section_count:
        task += _SECTION_COUNT_LINE[lang].format(count=section_count)
    if direction and direction.strip():
        task += _DIRECTION_LINE[lang].format(direction=direction.strip())
    parts.append(task)
    return "\n\n".join(parts)


def system_prompt(language: str, frame: str = "") -> str:
    base = scene.load_prompt("short_story", language, frame)
    return base.rstrip() + "\n\n" + scene.load_prompt("theater_tells", language, frame).strip()


def write_short_story(fmt, discussion_ref: str, direction: Optional[str] = None) -> dict:
    if not fmt.short_story_active:
        return fmt.fail("not_active", "the short-story draft is not enabled for this piece")
    discussion = fmt.discussions.get(discussion_ref)
    if discussion is None:
        return fmt.fail("unknown_discussion", str(discussion_ref))
    section_count = len(fmt.book.scenes) or None
    user = build_user_text(discussion, section_count, direction, fmt.prompt_language)
    try:
        raw = fmt.complete("short_story", system_prompt(fmt.prompt_language, fmt.frame), user, TIMEOUT_S)
    except Exception as e:  # noqa: BLE001 -- a model failure never half-writes the draft
        return fmt.fail("llm_failed", type(e).__name__)
    sections = split_sections(raw or "")
    if not sections:
        return fmt.fail("empty_story", "the model's reply held no usable sections")
    warnings = []
    if section_count and len(sections) != section_count:
        warnings.append(f"section_count_mismatch: {len(sections)} sections for {section_count} planned scenes")
    fmt.ctx.emit(ViewIntent(id=STORY_INTENT, block=fmt.block_id, kind="status", audience="room",
                            payload={"sections": len(sections)}))
    fmt.queue({"from": fmt.block_id, "short_story": {"sections": sections}})
    fmt.book.journal.append(f"short story draft: {len(sections)} sections")
    fmt.book.save()
    return fmt.ok({"sections": sections}, warnings)
