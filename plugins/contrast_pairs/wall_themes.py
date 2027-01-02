# CoThinker — plugins/contrast_pairs/wall_themes.py: themes + contrasts for the wall
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One model round: group the current terms into themes and find
contrasts between them, in a single call (issue #96). Rendering the wall
itself (External Display) is a separate surface, out of scope here --
this module only validates the model's reply into a `graph` view intent's
payload.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
MAX_THEMES = 5
MAX_CONTRASTS = 3
THEME_NAME_MAX = 40

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["themes", "contrasts"],
          "properties": {
              "themes": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                          "required": ["name", "terms"],
                          "properties": {"name": {"type": "string"},
                                         "terms": {"type": "array", "items": {"type": "string"}}}}},
              "contrasts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                             "required": ["a", "b", "evidence_a", "evidence_b"],
                             "properties": {k: {"type": "string"} for k in ("a", "b", "evidence_a", "evidence_b")}}}}}


@dataclass(frozen=True)
class TermIn:
    wid: str
    label: str
    quotes: tuple          # verbatim excerpts


@dataclass(frozen=True)
class Material:
    terms: tuple           # TermIn, scope order; key k<i+1> = terms[i]
    language: str = ""     # languages.SUPPORTED code theme names are written in; "" -> default
    context: str = ""      # what the terms are about

    def key_of(self, wid) -> str:
        for i, t in enumerate(self.terms):
            if t.wid == wid:
                return f"k{i + 1}"
        raise KeyError(wid)

    def wid_of(self, key) -> Optional[str]:
        if not isinstance(key, str) or not key.startswith("k") or not key[1:].isdigit():
            return None
        i = int(key[1:]) - 1
        return self.terms[i].wid if 0 <= i < len(self.terms) else None

    def text(self) -> str:
        lines: List[str] = []
        for i, t in enumerate(self.terms):
            lines.append(f"k{i + 1}: {t.label}")
            lines.extend(f'  - "{q}"' for q in t.quotes)
        return "\n".join(lines)


@dataclass(frozen=True)
class RoundResult:
    input_ids: tuple
    themes: tuple          # tuple[dict(id, name, term_ids)]
    contrasts: tuple       # tuple[dict(a, b, evidence_a, evidence_b)]
    at_ms: int

    def to_json(self) -> dict:
        return {"input_ids": list(self.input_ids),
                "themes": [dict(t, term_ids=list(t["term_ids"])) for t in self.themes],
                "contrasts": [dict(c) for c in self.contrasts], "at_ms": self.at_ms}


LANGUAGE_NAMES = {"en": "English", "de": "German", "bg": "Bulgarian"}
DEFAULT_LANGUAGE = "en"


def language_name(code: Optional[str]) -> str:
    return LANGUAGE_NAMES.get(code or "", LANGUAGE_NAMES[DEFAULT_LANGUAGE])


def request_text(material: Material) -> str:
    """The user message: the run language the theme names are written
    in, then the terms."""
    head = f"Theme language: {language_name(material.language)}"
    if material.context:
        head += f"\nContext: {material.context}"
    return f"{head}\n\n{material.text()}"


def validate_round(raw: object, material: Material, *, scope: str, now_ms: int,
                    nearest: Callable[[str, list], int]) -> Optional[RoundResult]:
    """Drops a theme with no name, a person placeholder in its name, or
    no usable term; a leftover term goes to `nearest(wid, themes)`'s
    theme. Drops a contrast whose evidence is not a verbatim quote of the
    term it names, or that reuses a term already used by an earlier one."""
    if not isinstance(raw, dict) or not isinstance(raw.get("themes"), list):
        return None
    themes: List[dict] = []
    placed: set = set()
    for t in raw["themes"]:
        if len(themes) >= MAX_THEMES:
            break
        if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"].strip():
            continue
        keys = t.get("terms") if isinstance(t.get("terms"), list) else []
        ids = [w for w in (material.wid_of(k) for k in keys) if w is not None and w not in placed]
        ids = list(dict.fromkeys(ids))
        if not ids:
            continue
        placed.update(ids)
        themes.append({"id": f"{scope}-t{len(themes) + 1}", "name": t["name"].strip()[:THEME_NAME_MAX],
                       "term_ids": ids})
    if not themes:
        return None
    for term in material.terms:
        if term.wid not in placed:
            themes[nearest(term.wid, themes)]["term_ids"].append(term.wid)
            placed.add(term.wid)
    quotes = {t.wid: set(t.quotes) for t in material.terms}
    contrasts: List[dict] = []
    used: set = set()
    for c in raw.get("contrasts") or []:
        if len(contrasts) >= MAX_CONTRASTS or not isinstance(c, dict):
            continue
        a, b = material.wid_of(c.get("a")), material.wid_of(c.get("b"))
        if a is None or b is None or a == b or a in used or b in used:
            continue
        if c.get("evidence_a") not in quotes[a] or c.get("evidence_b") not in quotes[b]:
            continue
        used.update((a, b))
        contrasts.append({"a": a, "b": b, "evidence_a": c["evidence_a"], "evidence_b": c["evidence_b"]})
    return RoundResult(input_ids=tuple(sorted(t.wid for t in material.terms)), themes=tuple(themes),
                       contrasts=tuple(contrasts), at_ms=now_ms)


def system_prompt() -> str:
    # One prompt for every run language: `request_text` names the theme language.
    return (PROMPTS_DIR / "wall_themes.en.md").read_text(encoding="utf-8")


def run(call: Callable[[str, str], str], material: Material, *, scope: str, now_ms: int,
        nearest: Callable[[str, list], int]) -> Optional[RoundResult]:
    """The one model call this block makes per wall-themes round.
    `call(system, user) -> str` is injectable so a test can supply a
    fixed reply instead of a network call."""
    from plugins.contrast_pairs.sort_themes import parse_first_json
    if not material.terms:
        return None
    reply = call(system_prompt(), request_text(material))
    try:
        obj = parse_first_json(reply)
    except ValueError:
        return None
    return validate_round(obj, material, scope=scope, now_ms=now_ms, nearest=nearest)
