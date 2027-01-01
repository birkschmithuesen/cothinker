# CoThinker — plugins/write_text/long/revise.py: revision and shortening on request
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Revising a scene on the group's instruction, and shortening it by a factor.

The revision is the same writing run with the scene's current text and the instruction in the
prompt (`script.write_script` / `scene.write_prose` with a note); the previous text stays as an
earlier version in the book, and piece-model keeps the version the block hands it. A new text is
never final: the scene is open again until it is accepted.

Shortening is never done by cutting in code: the model gets the stored text and a note ("shorten
by about N percent, same events, same order") and writes the tighter version.

Not ported: the previous application's revision orchestration (its buttons, dialog state and the
check run before showing a revision). The length frame's own quarter-factor plan and its post
pass (a rewrite note the block builds for itself, not the group) live in `lengths.py`/`passes.py`;
the short-story draft's own shortening lives in `short_story.py`.
"""
from __future__ import annotations

from typing import Optional, Sequence

from . import scene, script

# Stored "earlier versions" fields of the previous application join the text versions with this
# separator; kept so such fields can still be read.
VERSION_SEPARATOR = "\n\n----- fruehere Fassung -----\n\n"

DEFAULT_FACTOR = 0.75

_SHORTEN_NOTE = {
    "de": "Kuerze diese Szene um etwa {percent} Prozent. Dieselben Ereignisse, dieselbe Reihenfolge, "
          "dieselben Figuren, dasselbe Ende -- nur knapper: weniger Wiederholung, kuerzere Repliken, "
          "nichts Neues dazu.",
    "en": "Shorten this scene by about {percent} percent. Same events, same order, same characters, same "
          "ending -- just tighter: less repetition, shorter lines, nothing new added.",
}


def shorten_note(factor: float, language: str) -> str:
    return _SHORTEN_NOTE["de" if language == "de" else "en"].format(percent=round((1 - factor) * 100))


def set_aside_versions(texts: Sequence[str]) -> str:
    """Earlier versions in one field, oldest first, separated by `VERSION_SEPARATOR`."""
    return VERSION_SEPARATOR.join(t.strip() for t in texts if (t or "").strip())


def write_with_note(fmt, number: int, note: str, language: Optional[str]) -> dict:
    """The one writing run behind a note-driven rewrite (revision, shortening, the length frame's
    post pass): the scene or script writer, whichever `text_kind` this piece uses."""
    if fmt.text_kind == "prose":
        return scene.write_prose(fmt, number, note=note, language=language)
    return script.write_script(fmt, number, note=note, language=language)


def revise_text(fmt, number: int, instruction: str, language: Optional[str] = None) -> dict:
    rec = fmt.book.scene(number)
    if rec is None:
        return fmt.fail("unknown_scene", str(number))
    t = script.texts_for(fmt.prompt_language)
    if script.is_cancel(instruction):
        return fmt.ok({"scene": number, "revised": False, "message": t["cancelled"].format(number=number)},
                      ["cancelled: the scene stays as it is"])
    if script.is_question_or_unclear(instruction):
        # a question or an empty message is no instruction: ask what should change, write nothing
        has_text = bool((rec["texts"].get(language or fmt.primary) or "").strip())
        message = (t["stand_done"] if has_text else t["stand_open"]).format(number=number) + " " \
            + t["what_change"].format(number=number)
        return fmt.ok({"scene": number, "revised": False, "message": message},
                      ["unclear_instruction: nothing was written"])
    result = write_with_note(fmt, number, instruction, language)
    if result["ok"]:
        result["data"]["revised"] = True
        if not (rec["versions"].get(language or fmt.primary) or [])[:-1]:
            result["warnings"].append("no_earlier_text: the scene had no text yet; written from scratch")
    return result


def _words(text: Optional[str]) -> int:
    return len((text or "").split())


def shorten_scene(fmt, number: int, factor: Optional[float] = None, language: Optional[str] = None) -> dict:
    factor = DEFAULT_FACTOR if factor is None else factor
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not 0 < factor < 1:
        return fmt.fail("bad_args", "factor must be between 0 and 1 (0.75 shortens by a quarter)")
    rec = fmt.book.scene(number)
    if rec is None:
        return fmt.fail("unknown_scene", str(number))
    language = language or fmt.primary
    before = rec["texts"].get(language)
    if not (before or "").strip():
        return fmt.ok({"scene": number, "shortened": False},
                      ["nothing_to_shorten: the scene has no text yet"])
    result = write_with_note(fmt, number, shorten_note(factor, fmt.prompt_language), language)
    if result["ok"]:
        result["data"].update({"shortened": True, "factor": factor, "words_before": _words(before),
                               "words_after": _words(result["data"]["text"])})
    return result
