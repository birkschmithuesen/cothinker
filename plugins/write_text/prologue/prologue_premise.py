#!/usr/bin/env python3
# CoThinker — prologue: the premise step (story developer writes five, Opus checker picks two)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""the table agent writes FIVE premises to `praemissen.md`
(rules: the prologue skill's `genres.md` items (1)-(8)), then
ONE Opus call -- FRESH context, only this module's own prompt plus the
premises and the table's material, never the table agent's session or
history -- ranks them and keeps exactly two with different genres. CODE
(`choose_pair()`, pure) resolves the model's ranking into a pair and
`render_genre_wahl()` writes `genre-wahl.md` in the exact format
`genres.md`'s own "Aufzeichnen" section already documents, so the rest of
the pipeline (which reads that file) is unchanged.

Model route: a direct POST to `/v1/messages` on the local plan proxy --
the same route the other plan-proxy callers use -- NOT the
agent-seam/session pattern `shared/agent.py` wires for the table
agent's own turns. The checker
is a single stateless structured-output call, not an agent turn; sharing
a session would also share the table agent's history, which the card
explicitly forbids. `run_premise_check()`'s signature has no parameter
that could carry one -- pinned by the premise tests.

Every failure (unreachable proxy, timeout, invalid JSON, a ranking that
does not name exactly two premises to keep) degrades to `choose_pair()`
picking premises 1 and 2 as written, in file order -- the prologue must
never block on this step.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from shared import instance as _instance

from plugins.write_text.prologue import prologue_editor as ped
from plugins.write_text.prologue.chat import parse_first_json

DEFAULT_BASE = "http://127.0.0.1:28764"                 # the plan proxy
DEFAULT_MODEL = "claude-opus-5-5"
ENV_MODEL = "PROLOGUE_PREMISE_MODEL"
# the operator measured 2026-10-30 (one real call through the plan proxy): 42s wall,
# 12.6k input tokens, 3.8k output tokens, and max_tokens=4000 truncated the
# JSON -- 16000 is the floor, not a comfortable budget.
DEFAULT_MAX_TOKENS = 16000
DEFAULT_TIMEOUT_S = 90.0

_HEADING_RE = re.compile(r"^##\s")
_FIELD_RE = re.compile(r"^(\w+):\s*(.*)$")


@dataclass
class Premise:
    """One premise, as `praemissen.md` carries it. `order` is its 1-based
    file position -- the fallback's own tie-breaker when `id:` is missing
    or malformed, independent of whatever `id` value the agent wrote."""

    id: str
    order: int
    genre: str = ""
    future: str = ""
    conflict: str = ""
    roles: str = ""
    first_deviation: str = ""
    ending: str = ""
    quotes: list = field(default_factory=list)


def parse_premises(text: str) -> list:
    """`praemissen.md`'s shape: one block per `## ...` heading (the heading
    text itself is for human legibility only, never parsed), `key: value`
    lines inside -- `quote:` repeatable, every other key keeps its last
    value. A block without a usable `genre:` is noise (a stray heading, an
    aborted draft), not a premise, and is dropped."""
    blocks: list = []
    current: Optional[list] = None
    for line in (text or "").split("\n"):
        if _HEADING_RE.match(line):
            if current is not None:
                blocks.append(current)
            current = []
            continue
        if current is not None and line.strip():
            current.append(line.strip())
    if current is not None:
        blocks.append(current)

    out: list = []
    for i, block in enumerate(blocks, 1):
        fields: dict = {}
        quotes: list = []
        for line in block:
            m = _FIELD_RE.match(line)
            if not m:
                continue
            key, value = m.group(1), m.group(2).strip()
            if key == "quote":
                if value:
                    quotes.append(value)
            else:
                fields[key] = value
        if not fields.get("genre"):
            continue
        out.append(Premise(id=fields.get("id") or str(i), order=i, genre=fields["genre"],
                           future=fields.get("future", ""), conflict=fields.get("conflict", ""),
                           roles=fields.get("roles", ""), first_deviation=fields.get("first_deviation", ""),
                           ending=fields.get("ending", ""), quotes=quotes))
    return out


def render_genre_wahl(chosen: list) -> str:
    """`genre-wahl.md`'s exact shape (`genres.md`'s "Aufzeichnen" section):
    `## Entwurf 1`/`## Entwurf 2`, each with `genre:`/`conflict:`/`quote:`.
    CODE writes this now; the format is unchanged so the
    rest of the pipeline, which only reads this file, needs no change."""
    parts = []
    for i, p in enumerate(chosen[:2], 1):
        quote = p.quotes[0] if p.quotes else ""
        parts.append(f"## Entwurf {i}\ngenre: {p.genre}\nconflict: {p.conflict}\nquote: {quote}")
    return "\n\n".join(parts) + "\n"


@dataclass
class Choice:
    """`choose_pair()`'s pure result. `by`: "checker" (two keep=true, two
    genres, taken as-is) | "next_best" (two keep=true shared a genre, the
    second was swapped for the next-best entry with a different genre) |
    "fallback" (no usable ranking at all: premises 1+2, file order)."""

    chosen: list = field(default_factory=list)
    by: str = "fallback"
    keep_count: int = 0


def _valid_ranking(ranking, by_id: dict) -> bool:
    if not isinstance(ranking, list) or not ranking:
        return False
    for r in ranking:
        if not isinstance(r, dict) or not isinstance(r.get("keep"), bool):
            return False
        if str(r.get("premise")) not in by_id:
            return False
    return True


def choose_pair(premises: list, ranking: Optional[list]) -> Choice:
    """Pure, never raises. `premises`: `parse_premises()`'s own list, file
    order. `ranking`: the checker's parsed `ranking` field, or `None`."""
    fallback = Choice(chosen=list(premises[:2]), by="fallback")
    if len(premises) < 2:
        return fallback
    by_id = {p.id: p for p in premises}
    if ranking is None or not _valid_ranking(ranking, by_id):
        return fallback
    kept = [r for r in ranking if r.get("keep") is True]
    if len(kept) != 2:
        return Choice(chosen=fallback.chosen, by="fallback", keep_count=len(kept))
    a, b = by_id[str(kept[0]["premise"])], by_id[str(kept[1]["premise"])]
    if ped.genre_slug(a.genre) != ped.genre_slug(b.genre):
        return Choice(chosen=[a, b], by="checker", keep_count=2)
    # Same genre: keep `a` (the first kept entry), scan the full ranking
    # (its list order is the model's own preference order) for the next
    # entry whose genre differs, keep=true or not.
    for r in ranking:
        candidate = by_id.get(str(r.get("premise")))
        if candidate is None or candidate.id in (a.id, b.id):
            continue
        if ped.genre_slug(candidate.genre) != ped.genre_slug(a.genre):
            return Choice(chosen=[a, candidate], by="next_best", keep_count=2)
    return Choice(chosen=fallback.chosen, by="fallback", keep_count=2)


def chosen_conditions(chosen: list, ranking: Optional[list]) -> list:
    """The checker's own `conditions_for_writer` for the chosen premises, in
    `chosen`'s order, "" where there is none (no ranking at all -- the
    fallback path -- or no matching/non-string entry). item
    2: "their conditions_for_writer go into the writer brief for draft 1
    and 2." Pure; never raises on a malformed ranking entry."""
    if not ranking:
        return ["" for _ in chosen]
    by_id = {}
    for r in ranking:
        if isinstance(r, dict):
            by_id[str(r.get("premise"))] = r.get("conditions_for_writer")
    out = []
    for p in chosen:
        value = by_id.get(p.id)
        out.append(value.strip() if isinstance(value, str) else "")
    return out


@dataclass
class PremiseCheckOutcome:
    premises: list = field(default_factory=list)
    ranking: Optional[list] = None
    skipped: Optional[str] = None     # None | "no_premises" | "invalid_json" | "error_<Type>"
    ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0


def load_prompt(language: str) -> str:
    """The system prompt text, a leading `#`-heading (title only, for
    the operator reading the file, not for the model) stripped. Resolved lazily
    (repo split 3.10): no instance means this must not resolve at import time."""
    name = "prompts/prologue_premise_check.en.md" if language == "en" else "prompts/prologue_premise_check.md"
    path = _instance.load().content(name)
    lines = path.read_text(encoding="utf-8").split("\n")
    while lines and (not lines[0].strip() or lines[0].strip().startswith("#")):
        lines.pop(0)
    return "\n".join(lines).strip()


def _premise_payload(p: Premise) -> dict:
    return {"id": p.id, "genre": p.genre, "future": p.future, "conflict": p.conflict,
           "roles": p.roles, "first_deviation": p.first_deviation, "ending": p.ending,
           "quotes": list(p.quotes)}


def _build_user(material: dict, premises: list) -> str:
    """FRESH context, nothing else: the table's own material (bullets,
    block_talk, setting, roles -- never `interview`, debug-only and the one
    field `prologue_input` itself gates) and the premises, as the agent
    wrote them. No session, no history -- there is no parameter here that
    could carry one (the premise tests pin it)."""
    return json.dumps({"material": material or {}, "premises": [_premise_payload(p) for p in premises]},
                      ensure_ascii=False)


def proxy_model_call(system: str, user: str, model: str, base_url: str, timeout_s: float,
                     max_tokens: int) -> tuple:
    """One POST to `/v1/messages` on the plan proxy -- the route the other plan-proxy
    callers use too. Returns
    `(text, usage)`; raises on any transport/HTTP failure -- the caller
    (`run_premise_check()`) turns that into the degraded-mode outcome, this
    function itself never degrades anything."""
    body = {"model": model, "max_tokens": max_tokens, "system": system,
            "messages": [{"role": "user", "content": user}]}
    req = urllib.request.Request(
        base_url.rstrip("/") + "/v1/messages",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"content-type": "application/json", "x-api-key": "dummy",
                 "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read()
    obj = json.loads(raw.decode("utf-8"))
    text = "".join(b.get("text", "") for b in (obj.get("content") or [])
                   if isinstance(b, dict) and b.get("type") == "text")
    return text, (obj.get("usage") or {})


def run_premise_check(premises_text: str, material: dict, *, language: str = "de",
                      call: Optional[Callable] = None, model: Optional[str] = None,
                      base_url: str = DEFAULT_BASE, timeout_s: float = DEFAULT_TIMEOUT_S,
                      max_tokens: int = DEFAULT_MAX_TOKENS,
                      trace: Optional[Callable[..., None]] = None) -> PremiseCheckOutcome:
    """Never raises: every failure becomes `skipped` on the returned
    outcome. `call(system, user, model, base_url, timeout_s, max_tokens) ->
    (text, usage)` is the one injection point (tests: a fake; production:
    `proxy_model_call`) -- deliberately NOT an agent port or a session, so
    there is nowhere for the table agent's history to enter."""
    premises = parse_premises(premises_text)
    if not premises:
        return PremiseCheckOutcome(premises=[], skipped="no_premises")
    call = call or proxy_model_call
    model = model or DEFAULT_MODEL
    system = load_prompt(language)
    user = _build_user(material, premises)
    t0 = time.monotonic()
    try:
        text, usage = call(system, user, model, base_url, timeout_s, max_tokens)
    except Exception as e:                                # noqa: BLE001 -- degrade, never raise onward
        ms = round((time.monotonic() - t0) * 1000, 1)
        _record(trace, model, ms, f"error_{type(e).__name__}", user, None, None)
        return PremiseCheckOutcome(premises=premises, skipped=f"error_{type(e).__name__}", ms=ms)
    ms = round((time.monotonic() - t0) * 1000, 1)
    tokens_in = int((usage or {}).get("input_tokens") or 0)
    tokens_out = int((usage or {}).get("output_tokens") or 0)
    try:
        obj = _parse_reply(text)
        ranking = obj["ranking"]
        if not isinstance(ranking, list):
            raise ValueError("ranking is not a list")
    except Exception:                                      # noqa: BLE001
        _record(trace, model, ms, "invalid_json", user, text, None)
        return PremiseCheckOutcome(premises=premises, skipped="invalid_json", ms=ms,
                                   tokens_in=tokens_in, tokens_out=tokens_out)
    _record(trace, model, ms, "ok", user, text, obj)
    return PremiseCheckOutcome(premises=premises, ranking=ranking, ms=ms,
                               tokens_in=tokens_in, tokens_out=tokens_out)


_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n(.*?)\n\s*```\s*$", re.S)


def _parse_reply(text: str) -> dict:
    """The checker's JSON object. Measured at the dress rehearsal: Opus wraps the
    object in a ```json fence; `parse_first_json` then tries `{...}\n```` and
    fails on the trailing fence. Strip the fence first, then the shared rule."""
    m = _FENCE_RE.match(text or "")
    return parse_first_json(m.group(1) if m else text)


def _record(trace, model: str, ms: float, outcome: str, user: str, raw, parsed) -> None:
    """One `trace.jsonl` row per checker call (module `prologue-premise`), so a
    failed check can be read back later. Never raises."""
    if trace is None:
        return
    try:
        trace(module="prologue-premise", model=model, outcome=outcome, duration_s=round(ms / 1000.0, 3),
              input_text=user, output_raw=raw, output_parsed=parsed)
    except Exception:                                      # noqa: BLE001
        pass


class PremiseChecker:
    """Bundles the call/model/base_url a premise-check round needs, so the
    driver (`scene.py`) can hold one and call `.run()` per table
    without re-reading configuration each time -- same shape
    `prologue_editor.EditorRunner` gives for the Lektor round."""

    def __init__(self, *, call: Optional[Callable] = None, model: Optional[str] = None,
                base_url: str = DEFAULT_BASE, max_tokens: int = DEFAULT_MAX_TOKENS,
                 trace: Optional[Callable[..., None]] = None) -> None:
        self.trace = trace
        self.call = call
        self.model = model or os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        self.base_url = base_url
        self.max_tokens = max_tokens

    def run(self, premises_text: str, material: dict, *, language: str = "de",
           timeout_s: float) -> PremiseCheckOutcome:
        return run_premise_check(premises_text, material, language=language, call=self.call,
                                 model=self.model, base_url=self.base_url, timeout_s=timeout_s,
                                 max_tokens=self.max_tokens, trace=self.trace)


def default_checker(trace: Optional[Callable[..., None]] = None) -> PremiseChecker:
    """The plan proxy, direct (no API key needed -- it accepts a dummy)."""
    return PremiseChecker(trace=trace)
