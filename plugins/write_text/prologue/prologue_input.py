#!/usr/bin/env python3
# CoThinker — prologue: the hub's input builder (prolog-eingabe.json)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Builds `tisch-NN/prolog-eingabe.json` (the prologue's input contract) --
the ONE file the table agent reads for the prologue. Code selects the byte
ranges and caps; the model never sees `personen.json` or any other table
file. `personen.json` is never opened here, not even to check it
exists (acceptance 8).

`final_bullets()` is the one seam onto S6's real `stichpunkte.json` shape;
adapt only this function if that shape moves.

`sort` (sort spec §8.3): the sort step's contrast pairs and its own talk;
present only when `sortieren.json` exists.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable, Optional

from shared.instance import InstanceError

from plugins.write_text.prologue import languages, textfiles, themes_file
from plugins.write_text.prologue.label_filter import Bindings, content_text, row_person
from plugins.write_text.prologue.table_files import TableFiles

LogFn = Callable[[str], None]


def _stderr_log(msg: str) -> None:
    print(msg, file=sys.stderr)


RAW_MAX_CHARS = 20000
TALK_MAX_CHARS = 6000
MIN_FINAL_WORDS = 6
SORT_TALK_MAX_CHARS = 9000          # klaerung-2026-10-27 §2: 10 min of talk must reach the prologue
BLOCK_TALK_MAX_CHARS = 400000       # K10 (the operator 2026-10-28): the whole sort+setting block, raw; a
                                     # safety limit only, never a "keep it short" budget like the above

# MUST 3: `setting_questions.<lang>.json`'s own ids (the operator
# 02.11., "haus" dropped) mapped onto the discussion evaluator's W-words --
# the five of the seven W-words this card's merged Q5 evaluator can answer the
# old setting round's own five questions with. "what"/"what_for" have no setting-
# round id at all and so never get an override from this map.
_SETTING_ID_TO_W = {"wo": "where", "beginn": "how", "zeit": "when", "wer": "who", "warum": "why"}

# The built-in stand-in for the five setting questions when `rahmen.json` is
# missing and the instance ships no `setting_questions.<lang>.json`
# (`load_setting_questions` below prefers that file); this is what
# "the five questions, answer: null" degrades to. Keyed by language --
# the table's `language` decides which set is used, never
# the transcript's.

# MUST 1 decision: this stays the FINAL hard fallback, not a
# `.lastgood.json` copy -- it is what `load_setting_questions` returns when the
# file is missing outright or broken AND there has never been a good load (no
# in-memory or on-disk last-good copy either), i.e. the one case where nothing
# recorded on disk can help. A once-good `setting_questions.<lang>.json` that
# later breaks on an edit falls back to ITS OWN last-good copy instead (MUST 3),
# never silently all the way down to this literal text.
FALLBACK_QUESTIONS = {
    "de": (
        ("wo", "Wo spielt es?"),
        ("wer", "Wer ist dabei?"),
        ("zeit", "Welche Tageszeit?"),
        ("beginn", "Wie beginnt es?"),
        ("ton", "Welcher Ton?"),
    ),
    "en": (
        ("wo", "Where does it take place?"),
        ("wer", "Who is there?"),
        ("zeit", "What time of day?"),
        ("beginn", "How does it begin?"),
        ("ton", "What tone?"),
    ),
}


def final_bullets(obj) -> dict:
    """S6's `stichpunkte.json` (the bullets step's own file: `{"final": {answer_id:
    {"person", "bullets"}}}`) -> `{person: [bullets...]}`, in the order the
    answers finished. Any other shape yields `{}` rather than raising --
    `stichpunkte.json` missing/empty is a named failure case."""
    out: dict = {}
    if not isinstance(obj, dict):
        return out
    for entry in (obj.get("final") or {}).values():
        if not isinstance(entry, dict):
            continue
        person, bullets = entry.get("person"), entry.get("bullets")
        if not isinstance(person, str) or not isinstance(bullets, list):
            continue
        out.setdefault(person, []).extend(b for b in bullets if isinstance(b, str))
    return out


def _parse_roles(text: str, language: str) -> list:
    data = json.loads(text)
    roles = data.get("roles") or []
    seen: set = set()
    for role in roles:
        short = role.get("short")
        if not isinstance(short, str) or not short or ":" in short or short in seen:
            raise ValueError(f"roles.{language}.json: bad or duplicate short {short!r}")
        seen.add(short)
    return roles


def load_roles(language: str, repo: Optional[Path] = None, *, lastgood_dir: Optional[Path] = None,
               log: LogFn = _stderr_log, present_seats: Optional[set] = None) -> list:
    """`roles.<language>.json`. Raises on a missing/duplicate
    `short` or one containing ':' (acceptance 19) -- a fast, loud failure, not
    a silent wrong display label -- unless a previous good load (or an on-disk
    `roles.<language>.json.lastgood.json`) exists, in which case that stays live
    instead (MUST 2/3: hot-reload on disk, never a broken table).

    `present_seats` (only the people at the table): when given, only roles whose `seat_order` is in this set are returned --
    the prologue casts only the people actually at the table. None (the default, and
    every caller outside `build()`: the hub's role assignment needs the full roster
    before any seat has even connected) returns every role, unfiltered, same as before
    this card. Filtered on a copy, never on textfiles' cached list."""
    path = languages.roles_path(language, repo)
    roles = textfiles.get(path, lambda text: _parse_roles(text, language),
                          lastgood_dir=lastgood_dir, log=log)
    if present_seats is not None:
        roles = [r for r in roles if r.get("seat_order") in present_seats]
    return roles


def role_label(role: dict) -> str:
    """"given · short" (the operator feedback 2026-10-28 MUST 1) when the
    role has an invented given name, "short" alone otherwise -- `given` is empty in
    product data today (content comes from the dramaturge/the operator), so this degrades for free.

    NOT WIRED into the real prologue path for MUST 1 (2026-10-29):
    the prologue skill still only tells the table agent about
    `short`, and `prologue_check.py`'s speaker validator (`role_shorts` at
    ~L233/L253, consulted by `_role_short()`/`_mask()`) only ever accepts bare `short`
    values. Calling this from `build()`/the agent path without updating BOTH of those
    in the same change breaks the prologue: any speaker line written as "given · short"
    fails the `check()` as a "speaker" violation. Wire all three together in one later
    card, not separately."""
    given = role.get("given")
    return f"{given} · {role['short']}" if given else role["short"]


def _parse_setting_questions(text: str) -> list:
    data = json.loads(text)
    if not (isinstance(data, list) and data):
        raise ValueError("setting_questions: need a non-empty list")
    return [(q.get("id"), q.get("text")) for q in data if isinstance(q, dict)]


def load_setting_questions(language: str, repo: Optional[Path] = None, *,
                           lastgood_dir: Optional[Path] = None, log: LogFn = _stderr_log) -> list:
    """`setting_questions.<language>.json` if the instance ships it
    (`[{"id", "text"}, ...]`); the built-in `FALLBACK_QUESTIONS` otherwise, or
    the last good copy if a once-good file breaks on an edit."""
    try:
        path = languages.setting_questions_path(language, repo)
    except InstanceError:
        return list(FALLBACK_QUESTIONS.get(language, FALLBACK_QUESTIONS["de"]))
    try:
        return textfiles.get(path, _parse_setting_questions, lastgood_dir=lastgood_dir, log=log)
    except (OSError, ValueError):
        return list(FALLBACK_QUESTIONS.get(language, FALLBACK_QUESTIONS["de"]))


def _format_line(person: Optional[str], text: str) -> str:
    return f"{person or '?'}: {text}"


def _read_raw_rows(table_dir: Path) -> list:
    """`[(byte_start, byte_end, person, text), ...]`, UTF-8 byte offsets as
    `TableFiles.append_raw` wrote them. A row the label filter excluded
    (`label_filter.py`) is left out; a mixed row
    contributes its kept words only. A row whose label resolved only AFTER it
    was written (`person` still null) is attributed retroactively via
    `rollen.json`'s `by_label` (spec sec. 5.3 step 5), stream-aware where
    `by_label_stream` exists."""
    path = table_dir / "rohtranskript.jsonl"
    rows: list = []
    if not path.is_file():
        return rows
    bindings = Bindings.load(table_dir)
    offset = 0
    for raw_line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        n = len(raw_line.encode("utf-8"))
        line = raw_line.rstrip("\n")
        if line.strip():
            try:
                obj = json.loads(line)
            except ValueError:
                obj = None
            if isinstance(obj, dict):
                text = content_text(obj, bindings)
                if text is not None:
                    rows.append((offset, offset + n, row_person(obj, bindings), text))
        offset += n
    return rows


def _format_lines(rows: list) -> str:
    return "\n".join(_format_line(p, t) for _, _, p, t in rows)


def _cap_interview(rows: list, limit: int) -> str:
    text = _format_lines(rows)
    if len(text.encode("utf-8")) <= limit:
        return text
    long_enough = [r for r in rows if len(r[3].split()) >= MIN_FINAL_WORDS]
    by_length = sorted(long_enough, key=lambda r: -len(r[3]))
    kept: list = []
    size = 0
    for row in by_length:
        n = len(_format_line(row[2], row[3]).encode("utf-8")) + 1
        if size + n > limit:
            continue
        kept.append(row)
        size += n
    kept.sort(key=lambda r: r[0])
    return _format_lines(kept)


def _cap_talk(rows: list, limit: int) -> str:
    kept: list = []
    size = 0
    for row in reversed(rows):                        # newest kept
        n = len(_format_line(row[2], row[3]).encode("utf-8")) + 1
        if size + n > limit:
            break
        kept.append(row)
        size += n
    kept.reverse()
    return _format_lines(kept)


def _cap_block_talk(rows: list, limit: int) -> tuple:
    """The sort+setting block's complete raw talk, in order (K10). `limit` is a safety
    ceiling only, not a budget to spend -- it should never bite in practice; the second
    element is True when it did, so `build()` can log it."""
    text = _format_lines(rows)
    if len(text.encode("utf-8")) <= limit:
        return text, False
    return _cap_talk(rows, limit), True


def _contrast_pairs(run_dir, nn: str, begriffe) -> list:
    """the table's contrast pairs from `wand-themen.json`'s applied round
    (`themes_file.py`), replacing the old, now-dead sortieren.json
    `_sort_pairs()` (turned that round off). Read-only: the hub never writes
    wand-themen.json, only the wall process does. A `snapshot` alone (ready but not yet
    applied at the Go into Q5) does not count -- only `applied` feeds the prologue. Missing
    file / no applied result / no contrasts all degrade to `[]`, never a crash."""
    scope = themes_file.ThemesFile(run_dir).read().get(nn)
    if scope is None or scope.applied is None:
        return []
    labels = {}
    if isinstance(begriffe, dict):
        for t in begriffe.get("terms") or []:
            if isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("term"), str):
                labels[t["id"]] = t["term"]
    out = []
    for c in scope.applied.contrasts:
        # FALLBACK_DEGRADE: a term id missing from begriffe.json surfaces as the raw id
        # rather than crashing or dropping the pair -- visibly not a real label, never
        # silently passed off as one.
        out.append({"a": labels.get(c["a"], c["a"]), "b": labels.get(c["b"], c["b"]),
                    "evidence_a": c["evidence_a"], "evidence_b": c["evidence_b"]})
    return out


def _sort_pairs(obj) -> list:
    out = []
    for p in (obj.get("pairs") or []) if isinstance(obj, dict) else []:
        if isinstance(p, dict) and isinstance(p.get("a"), str) and isinstance(p.get("b"), str):
            out.append({"a": p["a"], "b": p["b"],
                        "persons_a": [x for x in (p.get("persons_a") or []) if isinstance(x, str)],
                        "persons_b": [x for x in (p.get("persons_b") or []) if isinstance(x, str)],
                        "question": p.get("question")})
    return out


def _sort_echo(obj) -> list:
    """A: `sortieren.json.echo` -> the prologue input's own `sort.echo`
    (short summaries of the group's follow-up talk during the sort step). `pair` (card
    this card) is the contrast pair's index this addition continues, read None-safe --
    an old snapshot written before this card, or one written with the switch off, has no
    `pair` key at all, and that must read exactly like an explicit null, never raise."""
    out = []
    for e in (obj.get("echo") or []) if isinstance(obj, dict) else []:
        if isinstance(e, dict) and isinstance(e.get("text"), str):
            pair = e.get("pair")
            pair = pair if isinstance(pair, int) and not isinstance(pair, bool) else None
            out.append({"text": e["text"], "persons": [p for p in (e.get("persons") or []) if isinstance(p, str)],
                        "pair": pair})
    return out


def _read_role_of(table_dir: Path, *, present_shorts: Optional[set] = None):
    path = table_dir / "rollen.json"                  # assumption: not a hub-owned file yet
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    role_of = {k: v for k, v in data.items()
              if k not in ("by_label", "by_label_stream", "manual")}  # internal, never reaches the agent
    if present_shorts is not None:
        # the desk's Skip roles can bind a role to a placeholder even when
        # that role's own seat never connected (rollen.json still names it) -- the same
        # attendance filter as load_roles()'s `present_seats`, keyed by the role's own short
        # since role_of's values ARE those shorts (see _bind_role in hub.py).
        role_of = {k: v for k, v in role_of.items() if v in present_shorts}
    return role_of


def build(run_dir, nn: str, quote_mode: str = "paraphrase", *, repo: Optional[Path] = None,
         interview_raw: bool = False, block_talk_max_chars: int = BLOCK_TALK_MAX_CHARS) -> dict:
    files = TableFiles(run_dir, nn)
    d = files.dir
    rahmen = files.read_json("rahmen.json")
    sprache = files.read_json("sprache.json")
    stichpunkte = files.read_json("stichpunkte.json", {})
    begriffe = files.read_json("begriffe.json", {})
    seats = files.read_json("seats.json")
    # feedback-152/154: "attendance" = this table's logged-in seats right
    # now (seats.json's "connected") -- None (no seats.json at all: an
    # older run, or a fixture that never wrote it) means no attendance info, so no filtering,
    # same behavior as before this card.
    present_seats = ({s for s in (seats.get("connected") or []) if isinstance(s, int)}
                     if isinstance(seats, dict) else None)

    language = None
    if isinstance(sprache, dict):
        language = sprache.get("language")
    if not language and isinstance(rahmen, dict):
        language = rahmen.get("language")
    language = language or "de"

    rows = _read_raw_rows(d)
    entry_offset = rahmen.get("entry_offset") if isinstance(rahmen, dict) else None
    if not isinstance(entry_offset, int):
        entry_offset = rows[-1][1] if rows else 0      # no setting round entry yet: all is interview
    sortieren = files.read_json("sortieren.json")
    sort_offset = sortieren.get("entry_offset") if isinstance(sortieren, dict) else None
    if isinstance(sort_offset, int):
        interview_rows = [r for r in rows if r[0] < sort_offset]
        sort_rows = [r for r in rows if sort_offset <= r[0] < entry_offset]
        sort = {"pairs": _sort_pairs(sortieren), "talk": _cap_talk(sort_rows, SORT_TALK_MAX_CHARS),
               "echo": _sort_echo(sortieren)}
        block_start = sort_offset
    else:
        interview_rows = [r for r in rows if r[0] < entry_offset]
        sort = None
        block_start = entry_offset
    talk_rows = [r for r in rows if r[0] >= entry_offset]
    block_rows = [r for r in rows if r[0] >= block_start]
    block_talk, block_talk_capped = _cap_block_talk(block_rows, block_talk_max_chars)
    if block_talk_capped:
        print(f"prologue_input: block_talk hit its {block_talk_max_chars}-byte safety cap "
              f"(table {nn})", file=sys.stderr)

    # MUST 3: setting-answer is switched off the live path (always
    # leaves `answer: None`, `open_reason: "model_failed"` now) -- the prologue's
    # binding setting comes from the Q5 evaluator's own confirmed/open W answers
    # instead (`stichpunkte.json["discussion_w_final"]`, written by
    # the hub's table object). Additive only: it fills `answer`
    # ONLY where rahmen.json's own answer is still None, so a question rahmen.json
    # already answered (or a fixture/replay that never writes discussion_w_final at
    # all) is completely unaffected.
    discussion_w_final = stichpunkte.get("discussion_w_final") if isinstance(stichpunkte, dict) else None
    if not isinstance(discussion_w_final, dict):
        discussion_w_final = {}

    def _w_answer(qid: Optional[str]) -> Optional[str]:
        w = _SETTING_ID_TO_W.get(qid) if isinstance(qid, str) else None
        if w is None:
            return None
        candidates = [a for a in (discussion_w_final.get(w) or []) if isinstance(a, str) and a.strip()]
        return "; ".join(candidates) if candidates else None

    questions = rahmen.get("questions") if isinstance(rahmen, dict) else None
    setting: list = []
    if isinstance(questions, list) and questions:
        for q in questions:
            answer = q.get("answer")
            if answer is None:
                answer = _w_answer(q.get("id"))
            item = {"id": q.get("id"), "question": q.get("text"), "answer": answer}
            if q.get("open_reason") in ("model_failed", "stt_down"):
                slot = q.get("slot") or {}
                raw_from, raw_to = slot.get("raw_from"), slot.get("raw_to")
                if isinstance(raw_from, int) and isinstance(raw_to, int):
                    item["said"] = _format_lines([r for r in rows if raw_from <= r[0] < raw_to])
            setting.append(item)
    else:
        setting = [{"id": qid, "question": text, "answer": _w_answer(qid)}
                   for qid, text in load_setting_questions(language, repo, lastgood_dir=Path(run_dir))]

    terms: list = []
    if isinstance(begriffe, dict):
        terms = [t.get("term") for t in (begriffe.get("terms") or [])
                 if isinstance(t, dict) and isinstance(t.get("term"), str)]

    roles = load_roles(language, repo, lastgood_dir=Path(run_dir), present_seats=present_seats)
    present_shorts = {r["short"] for r in roles} if present_seats is not None else None

    out = {
        "schema": 1,
        "table": nn,
        "language": language,
        "quote_mode": quote_mode,
        "roles": roles,
        "role_of": _read_role_of(d, present_shorts=present_shorts),
        "setting": setting,
        "setting_talk": _cap_talk(talk_rows, TALK_MAX_CHARS),
        "bullets": final_bullets(stichpunkte),           # K10: short already, no cap needed for Opus
        "block_talk": block_talk,                         # K10: the sort+setting block, raw and complete
        "pairs": _contrast_pairs(run_dir, nn, begriffe),
        "additions": sort["echo"] if sort else [],
        "sort": sort,
        "terms": terms,
        # (S5b), E-5-16: the Q5 continuous evaluator's frozen final state
        # (the hub's table object) -- confirmed/open answers only, a
        # rejected one never reaches here. Additive: absent (older/other tables) -> {}.
        "discussion": stichpunkte.get("discussion_w_final", {}) if isinstance(stichpunkte, dict) else {},
    }
    if interview_raw:
        out["interview"] = _cap_interview(interview_rows, RAW_MAX_CHARS)   # debug only (K10, default off)
    return out


def write_input(ctx, params) -> None:
    run_dir = ctx.dir.parent
    inp = build(run_dir, ctx.table, params.quote_mode,
               interview_raw=params.interview_raw, block_talk_max_chars=params.block_talk_max_chars)
    TableFiles(run_dir, ctx.table).write_json("prolog-eingabe.json", inp)
