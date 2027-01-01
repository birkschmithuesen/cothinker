# CoThinker — plugins/write_text/long/scene.py: scene text (prose) and prompt loading
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Scene text as a story passage (text kind `prose`), and the prompt files both text kinds read.

Ported from the previous long-format application's scene module: the model answers with header
lines (`TITEL`/`TITLE`, `KURZ`/`SHORT`, `ZUSAMMENFASSUNG`/`SUMMARY`, `ANDERS GEMACHT`/`DONE
DIFFERENTLY`) and then the scene text; `parse_reply` reads them. Every written passage is a new
version carrying its summary and what the model did differently; earlier versions stay.

Not ported: the streaming path of the previous application's hosted model, the long-prompt token
budget ladder, the overview run (`entwurf`) and the length frame (next issue).
"""
from __future__ import annotations

from pathlib import Path
from typing import Mapping, Optional

from . import script

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts" / "long"
FRAME_SLOT = "{{rahmen}}"

_HEADER_LINES = 6
_TITLE = ("TITEL", "TITLE")
_SHORT = ("KURZ", "SHORT")
_SUMMARY = ("ZUSAMMENFASSUNG", "SUMMARY")
_DIFFERENT = ("ANDERS GEMACHT", "DONE DIFFERENTLY")
_NOTHING = ("nichts", "keine abweichung", "keine", "-", "nichts anders",
            "nothing", "none", "no deviation", "nothing different")

PROSE_TEXTS = {
    "de": {"previous": "Bisheriger Text dieser Szene, er soll ueberarbeitet werden:",
           "write": "Schreib Szene {number}.", "rewrite": "Schreib Szene {number} neu. {note}"},
    "en": {"previous": "Previous text of this scene, to be revised:",
           "write": "Write scene {number}.", "rewrite": "Rewrite scene {number}. {note}"},
}


def load_prompt(name: str, language: str, frame: str = "") -> str:
    """`prompts/long/<name>.<language>.md`, falling back to the other language. A `{{rahmen}}`
    slot (the group's frame text) is filled from `frame`; without a frame its line is dropped."""
    for lang in (language if language in ("de", "en") else "en", "en", "de"):
        path = PROMPT_DIR / f"{name}.{lang}.md"
        if path.exists():
            text = path.read_text(encoding="utf-8")
            break
    else:
        raise FileNotFoundError(f"prompt {name!r} not found")
    if frame.strip():
        return text.replace(FRAME_SLOT, frame.strip())
    return "\n".join(line for line in text.split("\n") if FRAME_SLOT not in line)


def system_prompt(kind: str, language: str, frame: str = "") -> str:
    """The writer's system text: the scene or stage-script prompt plus the theatre tells."""
    base = load_prompt("scene" if kind == "prose" else "stagescript", language, frame)
    system = base.rstrip() + "\n\n" + load_prompt("theater_tells", language, frame).strip()
    return system + ("\n\n" + script.OUTPUT_SCHEMA_LINE if kind != "prose" else "")


def _header_value(line: str, key: str) -> Optional[str]:
    bare = line.strip().lstrip("*#`> ").strip()
    if not bare.upper().startswith(key):
        return None
    rest = bare[len(key):].lstrip("*` ")
    if not rest.startswith(":"):
        return None
    return rest[1:].strip().strip("*` ").strip()


def _first_value(line: str, keys: tuple[str, ...]) -> Optional[str]:
    for key in keys:
        value = _header_value(line, key)
        if value is not None:
            return value
    return None


def parse_reply(text: str) -> tuple[Optional[str], Optional[str], Optional[str], Optional[str], str]:
    """(title, short, summary, done_differently, scene text). Everything but the text may be
    None; without any header the whole reply is the scene. "done differently: nothing" is None."""
    lines = text.splitlines()
    title = short = summary = different = None
    start = 0
    for i, line in enumerate(lines[:_HEADER_LINES]):
        if not line.strip():
            start = i + 1
            continue
        value = _first_value(line, _TITLE)
        if value is not None and title is None:
            title, start = value, i + 1
            continue
        value = _first_value(line, _SHORT)
        if value is not None and short is None:
            short, start = value, i + 1
            continue
        value = _first_value(line, _SUMMARY)
        if value is not None and summary is None:
            summary, start = value, i + 1
            continue
        value = _first_value(line, _DIFFERENT)
        if value is not None and different is None:
            different, start = value, i + 1
            continue
        break
    body = "\n".join(lines[start:]).strip()
    if different and different.strip().lower().strip(".") in _NOTHING:
        different = None
    return (title or None), (short or None), (summary or None), (different or None), body


def build_user_text(book: script.ScriptBook, rec: Mapping, language: str, prompt_language: str,
                    note: Optional[str] = None) -> str:
    t, p = script.texts_for(prompt_language), PROSE_TEXTS["de" if prompt_language == "de" else "en"]
    parts = [t["card"] + "\n" + script.card_text(rec["card"], rec["number"], rec["title"], prompt_language)]
    others = [f"{s['number']}. {s['title'] or ''} -- {s['card'].get('about', '')}" for s in book.ordered()
              if s["card"] and s["number"] != rec["number"]]
    if others:
        parts.insert(0, t["others"] + "\n" + "\n".join(others))
    previous = (rec["texts"].get(language) or "").strip()
    if previous:
        parts.append(p["previous"] + "\n" + previous)
    if note:
        parts.append(p["rewrite"].format(number=rec["number"], note=note.strip()))
    else:
        parts.append(p["write"].format(number=rec["number"]))
    return "\n\n".join(parts)


def write_prose(fmt, number: int, *, note: Optional[str] = None, language: Optional[str] = None) -> dict:
    """One model call: the scene as a story passage, stored as a new version."""
    rec = fmt.book.scene(number)
    language = language or fmt.primary
    pending = script.merged_notes(rec, note)
    user = build_user_text(fmt.book, rec, language, fmt.prompt_language, pending)
    try:
        raw = fmt.complete("prosa", system_prompt("prose", fmt.prompt_language, fmt.frame), user, 600.0)
    except Exception as e:  # noqa: BLE001 -- a model failure never half-writes a scene
        return fmt.fail("llm_failed", type(e).__name__)
    title, short, summary, different, body = parse_reply(raw)
    if not body:
        return fmt.fail("empty_text", "the model's reply held no scene text")
    previous = rec["texts"].get(language)
    warnings = fmt.writing_warnings(rec, language)
    if title and not rec["title"]:
        rec["title"] = title
    fmt.book.set_text(rec, language, body, script.SOURCE, summary=summary, done_differently=different,
                      model=fmt.model_used)
    warnings += fmt.book.reopen_others(rec, [language])
    fmt.consume_notes(rec)
    fmt.emit_text(number, language, body, script.SOURCE)
    fmt.book.save()
    if not summary:
        warnings.append("no_summary: the model's reply had no summary line")
    return fmt.written(rec, language, previous, warnings, short=short)
