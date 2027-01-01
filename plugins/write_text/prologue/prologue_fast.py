#!/usr/bin/env python3
# CoThinker — prologue: fast direct pipeline ("fast" path)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The same roles as the legacy path (story developer + premise checker,
two writers, editor, revision), but every role is ONE direct Messages-API
call on the plan proxy instead of a Hermes agent session that reads its
files with tool calls. The writer's whole brief (method sections, criteria,
genres, the ten examples, style rules) goes into the system prompt, so
every writer -- draft 1, draft 2 and the revision -- gets exactly the same
brief, and nothing has to be looked up at run time.

Pipeline (code decides every step, no LLM orchestrator):

    premises (Opus, structured)  ->  2 writers in parallel (Fable)
    -> code check per draft -> editor questions for both drafts in one
    parallel pool (Opus, the existing `prologue_editor` catalogue)
    -> winner in code -> one revision by a writer if the winner has a valid
    "no" and the budget allows -> editor re-asks only the failed questions
    -> keep the revision only if it is not worse.

Selected by `COTHINKER_PROLOGUE_PATH=fast` (`scene.py` `make_run`).
Every call leaves one `trace.jsonl` row; the run leaves one latency row
with `route: fast` and the per-step timings.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from shared import instance as _instance

from plugins.write_text.prologue import languages
from plugins.write_text.prologue import prologue_check as pc
from plugins.write_text.prologue import prologue_editor as ped
from plugins.write_text.prologue import prologue_orchestrator as po
from plugins.write_text.prologue import prologue_premise as ppm
from plugins.write_text.prologue.chat import parse_first_json
from plugins.write_text.prologue.prologue_seam import PrologueParams, RunCodePipeline, RunContext, State, Trace, WriteInput

PLAN_URL = os.environ.get("PROLOGUE_EDITOR_PLAN_URL") or "http://127.0.0.1:28764"
PREMISE_MODEL = _instance.getenv("FAST_PREMISE_MODEL") or "claude-opus-5-5"
WRITER_MODEL = _instance.getenv("FAST_WRITER_MODEL") or "claude-fable-5-1"
EDITOR_MODEL = _instance.getenv("FAST_EDITOR_MODEL") or ped.DEFAULT_MODEL
PREMISE_EFFORT = _instance.getenv("FAST_PREMISE_EFFORT") or "low"
WRITER_EFFORT = _instance.getenv("FAST_WRITER_EFFORT") or "low"
EDITOR_WORKERS = int(_instance.getenv("FAST_EDITOR_WORKERS") or "20")

PREMISE_TIMEOUT_S = 90.0
WRITER_TIMEOUT_S = 150.0
EDITOR_TIMEOUT_S = 45.0
# Hard deadline (seconds since the button): the best CHECKED text ships by then.
# The revision (one writer call, measured 10-49 s, plus a re-ask, 6-8 s) only
# starts if at least REVISE_MIN_S remain, and its calls are cut at the deadline.
DEADLINE_S = float(_instance.getenv("FAST_DEADLINE_S") or "118")
REVISE_MIN_S = float(_instance.getenv("FAST_REVISE_MIN_S") or "35")
RECHECK_S = 9.0

DRAFT_FILES = ("entwurf-1.md", "entwurf-2.md")
SCENE_FILE = "szene.md"
REVISE_FILE = "szene-revise.md"
PREMISES_FILE = "praemissen.md"
GENRE_WAHL_FILE = "genre-wahl.md"


def skill_dir() -> Path:
    return _instance.load().profile("main") / "skills"


# The method sections a writer needs: everything before the orchestration
# sections (premises, commissioning, choosing, ...), which belong to the code here.
_WRITER_STOP = {"en": "## Writing premises", "de": "## Prämissen schreiben"}


# ---------------------------------------------------------------- model call
@dataclass
class CallResult:
    ok: bool
    text: str = ""
    secs: float = 0.0
    usage: dict = field(default_factory=dict)
    error: str = ""


def plan_call(model: str, system: str, user: str, *, effort: Optional[str], max_tokens: int,
              timeout_s: float, schema: Optional[dict] = None) -> CallResult:
    """One POST to `/v1/messages` on the plan proxy. Never raises."""
    body: dict = {"model": model, "max_tokens": max_tokens,
                  "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                  "messages": [{"role": "user", "content": user}]}
    cfg: dict = {}
    if effort:
        cfg["effort"] = effort
    if schema is not None:
        cfg["format"] = {"type": "json_schema", "schema": schema}
    if cfg:
        body["output_config"] = cfg
    req = urllib.request.Request(PLAN_URL.rstrip("/") + "/v1/messages",
                                 data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"content-type": "application/json", "x-api-key": "dummy",
                                          "anthropic-version": "2023-06-01"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            obj = json.loads(resp.read().decode("utf-8"))
    except Exception as e:                                   # noqa: BLE001 -- a failed call is a result
        return CallResult(ok=False, secs=round(time.monotonic() - t0, 2), error=type(e).__name__)
    text = "".join(b.get("text", "") for b in (obj.get("content") or [])
                   if isinstance(b, dict) and b.get("type") == "text")
    return CallResult(ok=bool(text.strip()), text=text, secs=round(time.monotonic() - t0, 2),
                      usage=obj.get("usage") or {}, error="" if text.strip() else "empty")


Caller = Callable[..., CallResult]


# ---------------------------------------------------------------- prompts
def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _strip_front_matter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4:].lstrip("\n")
    return text


def writer_system(language: str) -> str:
    """The writer's full brief, the same for every writer call of a run."""
    code = language if language in _WRITER_STOP else languages.MASTER
    skill = _strip_front_matter(_read(languages.skill_path(code)))
    stop = skill.find(_WRITER_STOP[code])
    if stop != -1:
        skill = skill[:stop]
    skill = re.sub(r"<!--.*?-->\n?", "", skill, flags=re.S)
    parts = [
        "You are the writer of a short stage prologue. Below is your complete brief: the method, "
        "the criteria, the genres, human-written examples (take the technique, never the content) "
        "and the style rules. Everything you need is here; you have no files and no tools.",
        "# METHOD\n" + skill.strip(),
        "# CRITERIA\n" + _read(languages.kriterien_path(code)).strip(),
        "# GENRES\n" + _read(languages.genres_path(code)).strip(),
        "# EXAMPLES\n" + _read(skill_dir() / "prologue" / "beispiele.en.md").strip(),
        "# STYLE\n" + _strip_front_matter(_read(languages.style_path(code))).strip(),
    ]
    return "\n\n".join(parts)


PREMISE_SCHEMA = {
    "type": "object",
    "properties": {
        "premises": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "genre": {"type": "string"},
                    "future": {"type": "string"},
                    "conflict": {"type": "string"},
                    "roles": {"type": "string"},
                    "ending": {"type": "string"},
                    "quotes": {"type": "array", "items": {"type": "string"}},
                    "keep": {"type": "boolean"},
                    "reason": {"type": "string"},
                    "conditions_for_writer": {"type": "string"},
                },
                "required": ["genre", "future", "conflict", "roles", "ending", "quotes", "keep", "reason",
                             "conditions_for_writer"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["premises"],
    "additionalProperties": False,
}


def premise_system(language: str) -> str:
    code = language if language in ("en", "de") else languages.MASTER
    checker = ppm.load_prompt(code)
    cut = checker.find("Out of the five premises") if code == "en" else checker.find("Von den fünf Prämissen")
    if cut != -1:
        checker = checker[:cut]
    return "\n\n".join([
        "You are the story developer AND the premise checker for a short stage prologue. First draft "
        "four premises, each with its own genre, following the genre guide below. Then judge them as "
        "the checker described below would, without favouring your own first idea, and mark EXACTLY "
        "TWO with keep=true: the two best, with different genres, best first in the list. Use the "
        "German genre identifier from the genre table as `genre`, spelled exactly as there. Every "
        "`quotes` entry is copied verbatim from the material (`bullets` or `block_talk`).",
        "# GENRE GUIDE\n" + _read(languages.genres_path(code)).strip(),
        "# CRITERIA FOR THE PROLOGUE\n" + _read(languages.kriterien_path(code)).strip(),
        "# THE CHECKER'S QUESTIONS\n" + checker.strip(),
    ])


def _genre_questions(genre: str, language: str) -> str:
    return " ".join(text for _, text in ped.genre_questions(genre, language)) or ""


def writer_user(inp: dict, premise: dict, language: str) -> str:
    genre = premise.get("genre", "")
    lines = [
        "Input (prolog-eingabe.json):",
        json.dumps(inp, ensure_ascii=False),
        "",
        f"YOUR GENRE: {genre}. Write exactly `genre: {genre}` in the header.",
        f"Genre check questions you must satisfy: {_genre_questions(genre, language)}",
        "",
        "PREMISE for this prologue (one premise, one conflict pair):",
        f"- future: {premise.get('future', '')}",
        f"- conflict: {premise.get('conflict', '')}",
        f"- roles: {premise.get('roles', '')}",
        f"- ending idea: {premise.get('ending', '')}",
        f"- supporting quotes: {' | '.join(premise.get('quotes') or [])}",
    ]
    if premise.get("conditions_for_writer"):
        lines.append(f"- condition from the premise check: {premise['conditions_for_writer']}")
    lines += ["",
              "Write the prologue now per the method sections \"Characters\" through \"Format\" and the "
              "style rules, in the input's language. Check it against the style rules' final check "
              "before you answer. Answer with the file content only, starting with the line `---`."]
    return "\n".join(lines)


def revise_user(inp: dict, scene_text: str, genre: str, recommendations: str, language: str) -> str:
    return "\n".join([
        "Input (prolog-eingabe.json):",
        json.dumps(inp, ensure_ascii=False),
        "",
        f"GENRE: {genre}. Genre check questions: {_genre_questions(genre, language)}",
        "",
        "Current prologue:",
        scene_text.strip(),
        "",
        "The editor recommends these changes:",
        recommendations.strip() or "(none)",
        "",
        "Write a revised version that implements these recommendations and otherwise changes the text as "
        "little as possible (genre, form, length and quotes stay as the method says). Answer with the "
        "file content only, starting with the line `---`.",
    ])


def _clean_file_text(text: str) -> str:
    """The prologue file out of a reply: drop a code fence and anything before the
    first `---` line."""
    t = (text or "").strip()
    m = re.match(r"^```[a-z]*\n(.*?)\n```$", t, re.S)
    if m:
        t = m.group(1).strip()
    i = t.find("---")
    if i > 0:
        t = t[i:]
    return t.rstrip() + "\n"


# ---------------------------------------------------------------- premises
def choose_two(premises: list) -> list:
    """keep=true first (in list order), then the rest; the second must have a
    different genre than the first whenever any premise allows that."""
    ordered = [p for p in premises if p.get("keep")] + [p for p in premises if not p.get("keep")]
    if not ordered:
        return []
    first = ordered[0]
    second = next((p for p in ordered[1:] if ped.genre_slug(p.get("genre")) != ped.genre_slug(first.get("genre"))),
                  ordered[1] if len(ordered) > 1 else None)
    return [first, second] if second else [first]


def render_premises_md(premises: list) -> str:
    out = []
    for i, p in enumerate(premises, 1):
        out.append(f"## Prämisse {i}\nid: {i}\ngenre: {p.get('genre', '')}\nfuture: {p.get('future', '')}\n"
                   f"conflict: {p.get('conflict', '')}\nroles: {p.get('roles', '')}\nending: {p.get('ending', '')}\n"
                   + "".join(f"quote: {q}\n" for q in (p.get('quotes') or []))
                   + f"keep: {str(bool(p.get('keep'))).lower()}\nreason: {p.get('reason', '')}\n"
                   + f"conditions_for_writer: {p.get('conditions_for_writer', '')}\n")
    return "\n".join(out)


def render_genre_wahl(chosen: list) -> str:
    parts = []
    for i, p in enumerate(chosen, 1):
        q = (p.get("quotes") or [""])[0]
        parts.append(f"## Entwurf {i}\ngenre: {p.get('genre', '')}\nconflict: {p.get('conflict', '')}\nquote: {q}")
    return "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------- pipeline
@dataclass
class FastOutcome:
    ready: bool
    reason: str = ""
    revised: bool = False
    steps: list = field(default_factory=list)
    trace_fields: dict = field(default_factory=dict)


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _names(ctx: RunContext, inp: dict) -> list:
    try:
        stored = json.loads((ctx.dir / "personen.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    figures = {v for r in (inp.get("roles") or []) for v in (r.get("short"), r.get("given")) if v}
    return [v for v in stored.values() if isinstance(v, str) and v not in figures
            and v != "Anonymous" and not v.startswith("Anonymous ")]


def _record(trace, module: str, model: str, r: CallResult, user: str, system: str = "") -> None:
    if trace is None:
        return
    try:
        trace(module=module, model=model, outcome="ok" if r.ok else f"error:{r.error}", duration_s=r.secs,
              input_text=user, output_raw=r.text, output_parsed=None,
              tokens_in=int(r.usage.get("input_tokens") or 0), tokens_out=int(r.usage.get("output_tokens") or 0),
              cache_read=int(r.usage.get("cache_read_input_tokens") or 0), system=system)
    except Exception:                                        # noqa: BLE001
        pass


def run_fast_pipeline(ctx: RunContext, params: PrologueParams, *, call: Optional[Caller] = None,
                      editor_client=None, trace: Optional[Callable[..., None]] = None,
                      now: Callable[[], float] = time.monotonic,
                      wall: Callable[[], float] = time.time) -> FastOutcome:
    call = call or plan_call
    t_start = now()
    steps: list = []

    def elapsed() -> float:
        return now() - t_start

    def step(name: str, t0: float, ok: bool, detail: str = "") -> None:
        steps.append({"step": name, "ok": ok, "s": round(now() - t0, 1), "at": round(elapsed(), 1), "detail": detail})

    try:
        inp = json.loads(ctx.input_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return FastOutcome(ready=False, reason="no_input")
    language = inp.get("language") or "de"
    names = _names(ctx, inp)
    material = {k: v for k, v in inp.items() if k not in ("interview",)}

    # 1. premises (story developer + checker in one structured call)
    t0 = now()
    p_user = "Material (prolog-eingabe.json):\n" + json.dumps(material, ensure_ascii=False)
    r = call(PREMISE_MODEL, premise_system(language), p_user, effort=PREMISE_EFFORT, max_tokens=8000,
             timeout_s=PREMISE_TIMEOUT_S, schema=PREMISE_SCHEMA)
    _record(trace, "prologue-fast-premises", PREMISE_MODEL, r, p_user, premise_system(language))
    premises: list = []
    if r.ok:
        try:
            premises = [p for p in (parse_first_json(r.text).get("premises") or []) if isinstance(p, dict)]
        except Exception:                                    # noqa: BLE001
            premises = []
    step("premises", t0, bool(premises), r.error)
    chosen = choose_two(premises)
    if not chosen:
        chosen = [{"genre": "", "future": "", "conflict": "", "roles": "", "ending": "", "quotes": []}] * 2
    if len(chosen) == 1:
        chosen = [chosen[0], chosen[0]]
    if premises:
        _atomic_write(ctx.dir / PREMISES_FILE, render_premises_md(premises))
        _atomic_write(ctx.dir / GENRE_WAHL_FILE, render_genre_wahl(chosen))

    # 2. two writers in parallel, the same brief
    w_system = writer_system(language)
    t0 = now()
    drafts: dict = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {}
        for i, prem in enumerate(chosen[:2], 1):
            u = writer_user(inp, prem, language)
            futs[i] = (pool.submit(call, WRITER_MODEL, w_system, u, effort=WRITER_EFFORT, max_tokens=16000,
                                   timeout_s=WRITER_TIMEOUT_S), u)
        for i, (fut, u) in futs.items():
            wr = fut.result()
            _record(trace, f"prologue-fast-writer-{i}", WRITER_MODEL, wr, u, w_system)
            if wr.ok:
                text = _clean_file_text(wr.text)
                _atomic_write(ctx.dir / DRAFT_FILES[i - 1], text)
                drafts[i] = text
            step(f"writer_{i}", t0, wr.ok, wr.error)
    checked: dict = {}
    for i, text in drafts.items():
        res = pc.check(text, inp, names)
        if res.parsed is not None:
            checked[i] = res
    if not checked:
        return FastOutcome(ready=False, reason="no_usable_draft", steps=steps)

    # 3. editor: every question for every clean draft, one parallel pool
    client = editor_client if editor_client is not None else ped.PlanClient()
    clean = {i: c for i, c in checked.items() if not c.violations}
    pool_ids = clean or checked
    t0 = now()
    entries = [(i, ped.render_prologue_text(c.parsed), (c.parsed.meta or {}).get("genre")) for i, c in pool_ids.items()]
    sel = ped.run_selection_round(entries, client=client, model=EDITOR_MODEL, max_workers=EDITOR_WORKERS,
                                  timeout_s=EDITOR_TIMEOUT_S, language=language, trace=trace, module="prologue-fast")
    step("editor", t0, True)
    no_by: dict = {}
    for i, _, _ in entries:
        o = sel.by_draft.get(i)
        no_by[i] = sum(1 for a in (o.answers if o else []) if a.status == "no") if (o and not o.skipped) else 99
    winner = min(no_by, key=lambda i: (len(checked[i].violations), no_by[i], i))
    win_text = drafts[winner]
    win_check = checked[winner]
    win_genre = (win_check.parsed.meta or {}).get("genre") or ""
    answers = sel.by_draft[winner].answers if winner in sel.by_draft else []
    failed_ids = [a.question_id for a in answers if a.status == "no"]

    # item 2 (fb 259-2): gewinner.json as soon as the winner is picked in
    # code -- BEFORE the optional revision round, same early trigger
    # prologue_orchestrator.py's slow path already writes so
    # poster.py's early job starts in parallel with the revision instead of waiting for
    # szene.md.
    po.write_gewinner(ctx, po.DraftResult(draft_id=winner, ok=True, text=win_text, check=win_check,
                                         genre=win_genre), picked_at_ms=int(wall() * 1000))

    # 4. one revision by a writer, only if it fits the budget
    final_text, revised, revise_skip = win_text, False, ""
    recs = ped.recommendations_text(answers)
    if failed_ids and recs and DEADLINE_S - elapsed() >= REVISE_MIN_S:
        t0 = now()
        u = revise_user(inp, win_text, win_genre, recs, language)
        rr = call(WRITER_MODEL, w_system, u, effort=WRITER_EFFORT, max_tokens=16000,
                  timeout_s=max(5.0, DEADLINE_S - elapsed() - RECHECK_S))
        _record(trace, "prologue-fast-revise", WRITER_MODEL, rr, u, w_system)
        step("revise", t0, rr.ok, rr.error)
        if rr.ok:
            rev_text = _clean_file_text(rr.text)
            _atomic_write(ctx.dir / REVISE_FILE, rev_text)
            rev_check = pc.check(rev_text, inp, names)
            if rev_check.parsed is not None and len(rev_check.violations) <= len(win_check.violations):
                t0 = now()
                again = ped.run_round(tuple(failed_ids), ped.render_prologue_text(rev_check.parsed), win_genre,
                                      client=client, model=EDITOR_MODEL, max_workers=EDITOR_WORKERS,
                                      timeout_s=max(3.0, min(EDITOR_TIMEOUT_S, DEADLINE_S - elapsed())),
                                      language=language, trace=trace, module="prologue-fast")
                no_after = sum(1 for a in again.answers if a.status == "no") if not again.skipped else 99
                step("editor_recheck", t0, not again.skipped, f"no {len(failed_ids)}->{no_after}")
                if no_after <= len(failed_ids):
                    final_text, revised = rev_text, True
                    win_check = rev_check
                else:
                    revise_skip = "worse"
            else:
                revise_skip = "check"
        else:
            revise_skip = "revise_" + (rr.error or "failed")
    elif failed_ids:
        revise_skip = "late"

    _atomic_write(ctx.dir / SCENE_FILE, final_text)
    fields = {"violations": len(win_check.violations), "selected": winner, "revised": int(revised),
              "editor_no_1": no_by.get(1, -1), "editor_no_2": no_by.get(2, -1), "drafts_found": len(drafts),
              "links_verified": win_check.links_verified, "repeat_word_count": win_check.repeat_word_count,
              "cliche_count": win_check.cliche_count}
    if revise_skip:
        fields["revise_skip"] = revise_skip
    for s in steps:
        fields[f"t_{s['step']}_s"] = s["s"]
    return FastOutcome(ready=True, revised=revised, steps=steps, trace_fields=fields)


class FastRun:
    """`Run` protocol for `COTHINKER_PROLOGUE_PATH=fast`: the whole pipeline runs in one
    background thread (`RunCodePipeline`, performed by `scene.py`)."""

    pipeline = staticmethod(run_fast_pipeline)

    def __init__(self, params: PrologueParams, now: Callable[[], float], ctx: RunContext) -> None:
        self.p, self.now, self.ctx = params, now, ctx
        self.t0 = 0.0
        self.route = "fast"
        self.done = False
        self.late_sent = False

    def _elapsed(self) -> float:
        return self.now() - self.t0

    def start(self) -> list:
        self.t0 = self.now()
        return [WriteInput(), RunCodePipeline(timeout_s=self.p.giveup_s)]

    def on_turn_done(self, kind: str, ok: bool) -> list:
        return []

    def on_tick(self, drafts: set, scene, raw_text: str = "") -> list:
        if self.done:
            return []
        out: list = []
        if not self.late_sent and self._elapsed() >= self.p.late_s:
            self.late_sent = True
            out.append(State("late"))
        if self._elapsed() >= self.p.giveup_s:
            self.done = True
            out += [State("failed"), self._trace("prologue_failed")]
        return out

    def on_editor_done(self, outcome) -> list:
        return []

    def on_drafts_read(self, texts: dict) -> list:
        return []

    def on_select_editor_done(self, outcome) -> list:
        return []

    def on_pairwise_done(self, outcome) -> list:
        return []

    def on_premises_read(self, text: str) -> list:
        return []

    def on_premise_check_done(self, outcome) -> list:
        return []

    def on_pipeline_done(self, outcome) -> list:
        if self.done:
            return []
        self.done = True
        if not outcome.ready:
            return [State("failed"), self._trace("prologue_failed", {"reason_" + (outcome.reason or "x"): 1})]
        return [State("ready"), self._trace("prologue_ready", outcome.trace_fields)]

    def _trace(self, cause_type: str, fields: Optional[dict] = None) -> Trace:
        row = {"event": "prologue", "cause_type": cause_type, "duration_ms": round(self._elapsed() * 1000),
               "route": self.route}
        if fields:
            row.update(fields)
        return Trace(row)
