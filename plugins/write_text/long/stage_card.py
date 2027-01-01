# CoThinker — plugins/write_text/long/stage_card.py: the stage card from a spoken discussion
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One short card written from the brainstorm so far, for the stage (its own screen area): one
model call, or nothing. The call gets the terms and questions of the earlier phases, the piece
card (setting, characters, story, agreements; open fields say so) and the transcript, the oldest
part cut first when it exceeds the budget (default 200 000 characters; config
`transcript_chars`). The model answers with the sentinel `NICHTS` when no card is due now (the
word is an internal code kept in both prompt languages; "nothing" in the group's language is a
real card). A failed call leaves the stage without a card; the group is not asked to react.

Not ported: the hosted-model streaming branch of the previous application (the model sits
behind the block's `llm` port) and its dashboard incident rows (the result carries warnings).
"""
from __future__ import annotations

from typing import Mapping, Optional

from . import scene

DEFAULT_TRANSCRIPT_CHARS = 200_000
NOTHING = "NICHTS"
TIMEOUT_S = 120.0

TEXTS = {
    "de": {"terms_questions": "Begriffe und Fragen (Phase 1-3):", "terms": "Begriffe: {value}",
           "questions": "Fragen: {value}", "card": "Stueckkarte:", "open": "(noch offen)",
           "transcript": "Mitschnitt des Brainstormings bisher:",
           "fields": (("setting", "Setting"), ("figures", "Figuren"), ("story", "Geschichte"))},
    "en": {"terms_questions": "Terms and questions (phases 1-3):", "terms": "Terms: {value}",
           "questions": "Questions: {value}", "card": "Piece card:", "open": "(still open)",
           "transcript": "Brainstorm transcript so far:",
           "fields": (("setting", "Setting"), ("figures", "Characters"), ("story", "Story"))},
}


def build_user_text(discussion: Mapping, budget: int, language: str) -> tuple[str, Optional[int]]:
    """(the user text, the transcript's original length if it was cut else None)."""
    t = TEXTS["de" if language == "de" else "en"]
    transcript = str(discussion.get("transcript") or "")
    cut_from = None
    if len(transcript) > budget:
        cut_from, transcript = len(transcript), transcript[-budget:]
    parts = []
    context = []
    if discussion.get("terms"):
        context.append(t["terms"].format(value=discussion["terms"]))
    if discussion.get("questions"):
        context.append(t["questions"].format(value=discussion["questions"]))
    if context:
        parts.append(t["terms_questions"] + "\n" + "\n".join(context))
    card = [f"{label}: {discussion.get(key) or t['open']}" for key, label in t["fields"]]
    card += [str(a) for a in discussion.get("agreements") or []]
    parts.append(t["card"] + "\n" + "\n".join(card))
    parts.append(t["transcript"] + "\n" + transcript)
    return "\n\n".join(parts), cut_from


def write_stage_card(fmt, ref: str) -> dict:
    discussion = fmt.discussions.get(ref)
    if discussion is None:
        return fmt.fail("unknown_discussion", str(ref))
    budget = fmt.transcript_chars
    user, cut_from = build_user_text(discussion, budget, fmt.prompt_language)
    warnings = [f"transcript_truncated: {cut_from} -> {budget} characters"] if cut_from else []
    system = scene.load_prompt("stage_card", fmt.prompt_language, fmt.frame)
    try:
        reply = fmt.complete("stage_card", system, user, TIMEOUT_S)
    except Exception as e:  # noqa: BLE001 -- the stage just gets no card
        return fmt.fail("llm_failed", type(e).__name__)
    card = (reply or "").strip()
    if not card or card.upper() == NOTHING:
        return fmt.ok({"ref": ref, "card": None}, warnings)
    fmt.queue({"from": fmt.block_id, "stage_card": {"ref": ref, "card": card}})
    return fmt.ok({"ref": ref, "card": card}, warnings)
