# CoThinker — blocks/export/needs.py: the group's needs list (set, props, technology, costume)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The group's own needs list: four fixed sections (set, props, technology,
costume), each a list of items with a `done` flag and their order.

Ported from the previous application's `repo.bedarf()` /
`ersetze_unerledigte_bedarf_punkte()`: editing a section replaces its
unfinished items with a new list the group gave; items already marked
done stay (an edit is never a silent undo of work already done).
"""
from __future__ import annotations

from typing import Mapping, Sequence

SECTIONS = ("set", "props", "tech", "costume")
HEADINGS = {"set": "Set", "props": "Props", "tech": "Technology", "costume": "Costume"}


def empty_needs() -> dict:
    return {"sections": {section: [] for section in SECTIONS}}


def replace_unfinished(items: Sequence[Mapping], texts: Sequence[str]) -> list[dict]:
    """Items already `done` are kept in their place; the rest of the
    section becomes `texts`, in the given order, each `done: False`."""
    kept = [dict(item) for item in items if item.get("done")]
    added = [{"text": str(text), "done": False} for text in texts]
    return [{"text": item["text"], "done": bool(item.get("done", False)), "order": order}
            for order, item in enumerate(kept + added)]


def set_section(needs: Mapping, section: str, texts: Sequence[str]) -> dict:
    if section not in SECTIONS:
        raise ValueError(f"unknown_section: {section}")
    sections = {name: list(rows) for name, rows in (needs.get("sections") or {}).items()}
    for name in SECTIONS:
        sections.setdefault(name, [])
    sections[section] = replace_unfinished(sections[section], texts)
    return {"sections": sections}


def render(needs: Mapping, language: str) -> str:
    """The current needs list as Markdown, one section per heading, in
    `SECTIONS` order; an empty section still gets its heading, so the
    group sees at a glance which lists have nothing in them yet."""
    sections = needs.get("sections") or {}
    lines = ["# Needs", ""]
    for name in SECTIONS:
        lines.append(f"## {HEADINGS[name]}")
        items = sections.get(name) or []
        if not items:
            lines.append("(nothing yet)")
        for item in items:
            box = "x" if item.get("done") else " "
            lines.append(f"- [{box}] {item.get('text', '')}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def artefact_name(language: str) -> str:
    return f"needs-{language}.md"
