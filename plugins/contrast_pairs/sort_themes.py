# CoThinker — plugins/contrast_pairs/sort_themes.py: the one pairs model call
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""3-5 contrast pairs "A vs B", each with one provoking open question, from
a table's final bullets (issue #96).

The table's strongest CONTRASTS, not a consensus summary: terms everyone
agrees on need no discussion. Each pair also carries a NEUTRAL
`search_key` (concept pair only, English, no names, no quotes), matched
locally against the dossier (`dossier.py`) for up to two attached facts.

ONE model call per table, budget-capped by the caller: `run()` takes an
already-built prompt and an injectable `call(system, user) -> str`, so a
test can supply a fixed reply instead of a network call. Persons are
already placeholder ids (`P1`, `P2`, ...) by the time they reach this
module -- no name ever does.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional

from plugins.contrast_pairs.sort import Material, SortParams, ThemesResult

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PLACEHOLDER = re.compile(r"\bP\d+\b")
BULLET_LINE = re.compile(r"^\[(\d+)\] (P\d+): ")
EVIDENCE_STR = re.compile(r"^\[?(\d+)\]?$")
QUOTE_CHARS = ('"', "'", "„", "“", "”", "«", "»")
SEARCH_KEY_MAX_WORDS = 12
SHARED_LABEL = {"de": "Mehrfach genannt", "en": "Mentioned more than once"}
CLAUSE_BREAKS = (",", ";", ":", "–", "—", " - ", "(")
QUESTION_MIN_CHARS = 20          # a trimmed question keeps at least this much before the "?"

SCHEMA = {"type": "object",
          "properties": {"pairs": {"type": "array", "items": {
              "type": "object",
              "properties": {"a": {"type": "string"},
                             "b": {"type": "string"},
                             "persons_a": {"type": "array", "items": {"type": "string"}},
                             "persons_b": {"type": "array", "items": {"type": "string"}},
                             "evidence_a": {"type": "array", "items": {"type": "integer"}},
                             "evidence_b": {"type": "array", "items": {"type": "integer"}},
                             "stakes": {"type": "integer"},
                             "stakes_why": {"type": "string"},
                             "kind": {"type": "string", "enum": ["contrast", "internal"]},
                             "question": {"type": "string"},
                             "search_key": {"type": "string"}},
              "required": ["a", "b", "persons_a", "persons_b", "evidence_a", "evidence_b", "stakes",
                           "stakes_why", "kind", "question", "search_key"],
              "additionalProperties": False}}},
          "required": ["pairs"], "additionalProperties": False}


def parse_first_json(text: str) -> object:
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found in reply")
    obj, _ = json.JSONDecoder().raw_decode(text, start)
    return obj


def _cut(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    cut = head.rfind(" ")
    return (head[:cut] if cut > 0 else text[:limit]).rstrip(" ,;:-–")


def trim_question(q: str, limit: int) -> str:
    """Shorten a too-long question to <= `limit` chars, still ending with
    "?" (a length issue never drops a pair). Cut at the last clause
    boundary, else the last word boundary, else hard."""
    q = " ".join(q.split())
    if len(q) <= limit:
        return q
    body = q.rstrip("?").rstrip()
    room = limit - 1
    strip = " ,;:-–—("
    cut = -1
    for e in range(min(room, len(body)), -1, -1):
        if any(body.startswith(b, e) for b in CLAUSE_BREAKS) \
                and len(body[:e].rstrip(strip)) >= QUESTION_MIN_CHARS:
            cut = e
            break
    if cut < 0:
        for e in range(min(room, len(body)), -1, -1):
            if body[e:e + 1] == " " and len(body[:e].rstrip(strip)) >= QUESTION_MIN_CHARS:
                cut = e
                break
    if cut < 0:
        cut = room
    return body[:cut].rstrip(strip) + "?"


def request_text(material: Material, names: dict, max_chars: int, language: str = "en") -> str:
    """Round-robin over persons (never one person's whole run of bullets
    first), the ranked shared terms as an unnumbered tail line."""
    lists = {p: list(bs) for p, bs in material.persons.items() if bs}
    lines: List[str] = []
    size = 0
    longest = max((len(v) for v in lists.values()), default=0)
    tail = ""
    if material.shared:
        tail = f"{SHARED_LABEL.get(language, SHARED_LABEL['en'])}: {', '.join(material.shared)}"
    budget = max_chars - (len(tail) + 1 if tail else 0)
    for i in range(longest):
        for p, bs in lists.items():
            if i >= len(bs):
                continue
            line = f"[{len(lines) + 1}] {p}: {' '.join(bs[i].split())}"
            if size + len(line) + 1 > budget:
                continue
            lines.append(line)
            size += len(line) + 1
    if tail:
        lines.append(tail)
    return "\n".join(lines)[:max_chars]


def bullet_index(text: str) -> Dict[int, str]:
    """Bullet number -> person placeholder, parsed from exactly the text
    the model saw (first occurrence of a number wins)."""
    out: Dict[int, str] = {}
    for line in text.splitlines():
        m = BULLET_LINE.match(line)
        if m:
            out.setdefault(int(m.group(1)), m.group(2))
    return out


def _is_question(text: str) -> bool:
    return len(text) > 1 and text.endswith("?")


def _valid_search_key(key: object) -> Optional[str]:
    """Concept pair only, in English, no names, no quotes, no table
    content beyond the two concepts. Dropped -- never cleaned -- on a
    placeholder, a quote character, or over `SEARCH_KEY_MAX_WORDS` words."""
    if not isinstance(key, str):
        return None
    cut = " ".join(key.split())
    if not cut:
        return None
    if PLACEHOLDER.search(cut):
        return None
    if any(c in cut for c in QUOTE_CHARS):
        return None
    if len(cut.split(" ")) > SEARCH_KEY_MAX_WORDS:
        return None
    return cut


def _side_evidence(raw_list: object, claimed: List[str], index: Dict[int, str]) -> List[int]:
    """Bullet numbers a side cites that exist AND belong to a role the
    model listed on that side. Deduped, ordered."""
    out: List[int] = []
    if not isinstance(raw_list, list):
        return out
    for item in raw_list:
        if isinstance(item, bool):
            continue
        if isinstance(item, int):
            n = item
        elif isinstance(item, str) and EVIDENCE_STR.match(item.strip()):
            n = int(EVIDENCE_STR.match(item.strip()).group(1))
        else:
            continue
        if n in index and index[n] in claimed and n not in out:
            out.append(n)
    return out


def _roles(numbers: List[int], index: Dict[int, str]) -> List[str]:
    roles: List[str] = []
    for n in numbers:
        if index[n] not in roles:
            roles.append(index[n])
    return roles


def select_pairs(cands: List[dict], themes_max: int) -> List[dict]:
    """Contrasts first: the highest-stakes one, then the broadest, then
    the rest by stakes+breadth. Internal pairs (one person's own tension)
    only fill up to 3 shown pairs in total, never ahead of a contrast."""
    contrast = [c for c in cands if c["kind"] == "contrast"]
    internal = [c for c in cands if c["kind"] == "internal"]
    chosen: List[dict] = []
    if contrast:
        first = min(contrast, key=lambda c: (-c["stakes"], -c["breadth"], c["_i"]))
        rest = [c for c in contrast if c is not first]
        chosen.append(first)
        if rest:
            second = min(rest, key=lambda c: (-c["breadth"], -c["stakes"], c["_i"]))
            chosen.append(second)
            rest = [c for c in rest if c is not second]
            chosen += sorted(rest, key=lambda c: (-(c["stakes"] + c["breadth"]), -c["stakes"], c["_i"]))
    room = 3 - len(contrast)
    if room > 0:
        chosen += sorted(internal, key=lambda c: (-c["stakes"], c["_i"]))[:room]
    return chosen[:themes_max]


def validate(obj: object, persons: List[str], params: SortParams, language: str, *,
             index: Optional[Dict[int, str]] = None,
             dossier_entries: Optional[list] = None) -> ThemesResult:
    """Candidates the model proposed, dropped whole-pair on any MUST
    violation (empty side, identical sides, not a question, an unknown
    placeholder, no evidence on one side, an unsafe search key), then
    selected and capped. `dossier_entries` defaults to `dossier.load()`'s
    result for the running instance; a test passes its own fixture list."""
    index = index or {}
    raw = obj.get("pairs") if isinstance(obj, dict) else None
    if not isinstance(raw, list):
        return ThemesResult("none", [], "format")
    known = set(persons)
    cands: List[dict] = []
    for i, p in enumerate(raw):
        if not isinstance(p, dict):
            continue
        a, b, q = p.get("a"), p.get("b"), p.get("question")
        if not isinstance(a, str) or not a.strip() or not isinstance(b, str) or not b.strip():
            continue
        if not isinstance(q, str):
            continue
        a_cut, b_cut = _cut(a, params.title_max_chars), _cut(b, params.title_max_chars)
        if not a_cut or not b_cut or a_cut.casefold() == b_cut.casefold():
            continue
        q_cut = " ".join(q.split())
        if not q_cut or not _is_question(q_cut):
            continue
        texts = [a_cut, b_cut, q_cut]
        if any(m not in known for s in texts for m in PLACEHOLDER.findall(s)):
            continue
        claimed_a = [x for x in (p.get("persons_a") or []) if isinstance(x, str) and x in known]
        claimed_b = [x for x in (p.get("persons_b") or []) if isinstance(x, str) and x in known]
        ev_a = _side_evidence(p.get("evidence_a"), claimed_a, index)
        ev_b = _side_evidence(p.get("evidence_b"), claimed_b, index)
        both = set(ev_a) & set(ev_b)
        ev_a, ev_b = [n for n in ev_a if n not in both], [n for n in ev_b if n not in both]
        if not ev_a or not ev_b:
            continue
        persons_a, persons_b = _roles(ev_a, index), _roles(ev_b, index)
        breadth = len(set(persons_a) | set(persons_b))
        kind = "internal" if breadth == 1 else "contrast"
        search_key = _valid_search_key(p.get("search_key"))
        if search_key is None:
            continue
        stakes = p.get("stakes")
        if not isinstance(stakes, int) or isinstance(stakes, bool) or not 0 <= stakes <= 3:
            stakes = 0
        why = p.get("stakes_why")
        question = q_cut
        if len(question) > params.line_max_chars:
            question = trim_question(q_cut, params.line_max_chars)
        cands.append({"a": a_cut, "b": b_cut, "persons_a": persons_a, "persons_b": persons_b,
                      "evidence_a": ev_a, "evidence_b": ev_b, "kind": kind, "stakes": stakes,
                      "stakes_why": _cut(why, 200) if isinstance(why, str) else "",
                      "breadth": breadth, "question": question,
                      "question_fix": "trim" if question != q_cut else None,
                      "search_key": search_key, "_i": i})
    out = select_pairs(cands, params.themes_max)
    if not out:
        return ThemesResult("none", [], "format")
    table = dossier_entries if dossier_entries is not None else _dossier_entries()
    for t in out:
        t["facts"] = _dossier_match(t["search_key"], table)
        del t["_i"]
    return ThemesResult("shown", out, None)


def _dossier_entries() -> list:
    from plugins.contrast_pairs import dossier
    return dossier.load(None)


def _dossier_match(search_key: str, entries: list) -> list:
    from plugins.contrast_pairs import dossier
    return dossier.match(search_key, entries)


def system_prompt(language: str, params: SortParams) -> str:
    path = PROMPTS_DIR / f"sort_themes.{language}.md"
    if not path.is_file():
        path = PROMPTS_DIR / "sort_themes.en.md"
    return path.read_text(encoding="utf-8").replace("{themes_max}", str(params.themes_max))


def run(call: Callable[[str, str], str], material: Material, params: SortParams, language: str,
        persons: List[str]) -> ThemesResult:
    """The one model call this block makes per table. `call(system, user)
    -> str` is injectable so a test can supply a fixed reply instead of a
    network call. A reply that fails to parse as JSON never raises --
    it comes back as the `format` reason, same as a validation failure."""
    text = request_text(material, {}, params.input_max_chars, language)
    index = bullet_index(text)
    reply = call(system_prompt(language, params), text)
    try:
        obj = parse_first_json(reply)
    except ValueError:
        return ThemesResult("none", [], "format")
    return validate(obj, persons, params, language, index=index)
