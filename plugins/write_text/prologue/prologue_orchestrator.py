#!/usr/bin/env python3
# CoThinker — prologue: fixed-code orchestrator ("Speed A")
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""a fixed Python orchestrator that drives the three role
profiles (stoffentwickler, lektor, writer) directly, in order, passing files -- instead of
leaving an LLM (the main profile and its `prolog` skill) to
decide the sequence itself via `delegate_task(rolle=...)`. Selected by
`COTHINKER_PROLOGUE_ORCH=code` (default stays `agent`, i.e.
`prologue_run_profiles.ProfileOrchestratedRun`), only underneath
`COTHINKER_PROLOGUE_PATH=profiles` (`scene.py`'s `make_run`).

Pipeline, matching the `prolog` skill's own Ablauf exactly, in code:

    stoffentwickler -> premise check (lektor) -> 2 writer drafts, parallel
    -> check_prologue per draft, as soon as it lands -> batched lektor per
    CLEAN draft, as soon as its own check passed (never waiting on the
    sibling draft) -> winner in code -> revision ONLY if the winner went
    through the editor AND has >= 1 valid "no" -> recheck, keep the better.

Each role is reached as its own `hermes -p <profile> --in <table_dir> -z
<task>` subprocess (`hermes_role_call()`, the default `RoleCaller`) --
never a shared session, never the main profile. Tests inject a fake `RoleCaller`
instead; this module never shells out to a real Hermes session in a test.

Reuses, never reimplements: `prologue_check.check()`/`parse()`
(the form/privacy check), `prologue_premise.parse_premises()`/
`choose_pair()`/`chosen_conditions()`/`render_genre_wahl()` (premise
parsing and the checker's own pure selection logic),
`prologue_editor.questions_for()`/`quote_verbatim()`/`summarize()`/
`recommendations_text()` (the editor's question catalogue and pure
scoring). Only the batched reply's own JSON shape (one call answers every
question for a draft at once B1 -- `prologue_editor.
ask_question()` answers one question per network call, a different wire
shape) needed a parser of its own (`parse_editor_reply()`).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from shared import instance as _instance

from plugins.write_text.prologue import prologue_check as pc
from plugins.write_text.prologue import prologue_editor as ped
from plugins.write_text.prologue import prologue_premise as ppm
from plugins.write_text.prologue.chat import parse_first_json
from plugins.write_text.prologue.prologue_editor import EditorAnswer
from plugins.write_text.prologue.prologue_seam import PrologueParams, RunCodePipeline, RunContext, State, Trace, WriteInput

# `hermes -z` exits 0 on an HTTP 4xx, so the output is scanned for these markers.
FAILURE_MARKERS = ("API call failed", "HTTP 4")

DRAFT_FILES = ("entwurf-1.md", "entwurf-2.md")
SCENE_FILE = "szene.md"
REVISE_FILE = "szene-revise.md"
PREMISES_FILE = "praemissen.md"
GENRE_WAHL_FILE = "genre-wahl.md"
GEWINNER_FILE = "gewinner.json"         # MUST 1+2: the poster's new early trigger
GEWINNER_FORMAT = "prolog-winner/1"

# The registered Hermes profile name `hermes -p` resolves for each role,
# env-overridable (a session may register these under a different name --
# docs/messungen/2026-10-30-lektor-effort.md: `t971-verify-<role>`, a
# per-verification clone). Defaults match the directory's own role
# suffix (profile "stoffentwickler" -> "stoffentwickler"), the
# same name `delegate_task(rolle=...)` already uses.
ROLE_PROFILE_DEFAULT = {"stoffentwickler": "stoffentwickler", "lektor": "lektor", "writer": "writer"}
ROLE_PROFILE_ENV = {"stoffentwickler": "ROLE_PROFILE_STOFFENTWICKLER",
                    "lektor": "ROLE_PROFILE_LEKTOR", "writer": "ROLE_PROFILE_WRITER"}
ROLE_REASONING = {"stoffentwickler": "medium", "lektor": "medium", "writer": "medium"}

# Per-step budgets (the operator's own measurements / 2026-10-30:
# stoffentwickler 99-181s, premise check 22-42s): generous headroom, not a
# tight estimate -- a role that is genuinely stuck still hits `giveup_s`
# via the hub's own GIVEUP backstop (scene.py SceneHook.tick()).
STOFFENTWICKLER_TIMEOUT_S = 220.0
PREMISE_CHECK_TIMEOUT_S = 90.0
WRITER_TIMEOUT_S = 160.0
LEKTOR_TIMEOUT_S = 60.0
REVISE_TIMEOUT_S = 90.0
REVISE_FLOOR_S = 90.0        # same floor prologue_time.DEFAULT_FLOOR_S uses


def role_profile(role: str) -> str:
    return _instance.getenv(ROLE_PROFILE_ENV[role]) or ROLE_PROFILE_DEFAULT[role]


def role_profile_dir(role: str) -> Path:
    return _instance.load().profile(role)


@dataclass
class RoleCallResult:
    ok: bool
    text: str = ""
    ms: float = 0.0
    reason: str = ""


# (role, task_text, work_dir, timeout_s) -> RoleCallResult
RoleCaller = Callable[[str, str, Path, float], RoleCallResult]


def hermes_role_call(role: str, task: str, work_dir: Path, timeout_s: float) -> RoleCallResult:
    """The production `RoleCaller`: one `hermes -p <profile> --in <work_dir>
    -z <task>` subprocess, the role's own config.yaml/skill applying (model,
    toolset, auto-loaded craft skill) -- never the main profile's session, never
    the table agent's history. Never raises: every failure (timeout, a
    non-zero exit, the `HTTP 4xx`-but-exit-0 pitfall AGENTS.md documents)
    becomes `ok=False` with a `reason`."""
    t0 = time.monotonic()
    profile = role_profile(role)
    try:
        proc = subprocess.run(
            ["hermes", "-p", profile, "--in", str(work_dir), "-z", task,
             "--reasoning", ROLE_REASONING.get(role, "medium")],
            capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return RoleCallResult(ok=False, reason="timeout", ms=round((time.monotonic() - t0) * 1000, 1))
    except OSError as e:
        return RoleCallResult(ok=False, reason=f"error_{type(e).__name__}",
                              ms=round((time.monotonic() - t0) * 1000, 1))
    ms = round((time.monotonic() - t0) * 1000, 1)
    out = proc.stdout or ""
    if proc.returncode != 0:
        return RoleCallResult(ok=False, text=out, reason=f"exit_{proc.returncode}", ms=ms)
    if any(marker in out for marker in FAILURE_MARKERS):
        return RoleCallResult(ok=False, text=out, reason="failure_marker", ms=ms)
    return RoleCallResult(ok=True, text=out, ms=ms)


def roles_for_premise(premise_roles_text: str, all_roles: list) -> list:
    """Scope correction 2026-10-31: the writer gets the FULL
    role dicts (incl. `story`, verbatim) for every role a premise's free-
    text `roles:` field names -- matched by each role's own `short`,
    case-insensitive substring. Falls back to every role when nothing
    matches: an unparseable or unexpected `roles:` value must never leave
    the writer without any character background at all."""
    folded = (premise_roles_text or "").lower()
    matched = [r for r in all_roles if isinstance(r.get("short"), str) and r["short"].lower() in folded]
    return matched or list(all_roles)


def bullets_for_premise(premise_roles_text: str, all_roles: list, role_of: Optional[dict], bullets: dict) -> dict:
    """`inp["bullets"]` (keyed by placeholder P1..Pn) narrowed to the placeholders
    playing a premise's named roles, resolved via `inp["role_of"]` (placeholder ->
    role short/display name). Falls back to EVERY bullet -- never guesses, never
    drops the field silently -- when `role_of` is missing/null or no placeholder
    resolves to a needed role (writer guest material, scope update 2, 2026-10-31)."""
    bullets = bullets if isinstance(bullets, dict) else {}
    if not isinstance(role_of, dict):
        return dict(bullets)
    shorts = {r["short"].lower() for r in roles_for_premise(premise_roles_text, all_roles)
             if isinstance(r.get("short"), str)}
    selected = {ph: bullets[ph] for ph, display in role_of.items()
               if ph in bullets and isinstance(display, str) and any(s in display.lower() for s in shorts)}
    return selected or dict(bullets)


def stoffentwickler_task_text(input_path: Path) -> str:
    return (
        "Lies prolog-eingabe.json in deinem Arbeitsordner und schreibe daraus fünf Prämissen "
        f"nach praemissen.md, wie in deinem Skill stoffentwicklung beschrieben. Eingabe: "
        f"{input_path}. Antworte danach: done."
    )


def premise_check_task_text(language: str, material: dict, premises: list) -> str:
    """The prompt's content verbatim (SKILL.md step 2: "mit dem Inhalt von
    the instance's prologue_premise_check prompt") plus the JSON input --
    the lektor's own skill (`lektorat`, "## Prämissen-Check") expects
    exactly this shape handed to it."""
    prompt = ppm.load_prompt(language)
    user = json.dumps({"material": material or {}, "premises": [ppm._premise_payload(p) for p in premises]},
                      ensure_ascii=False)
    return prompt + "\n\n" + user


def parse_ranking_reply(text: str) -> Optional[list]:
    try:
        obj = parse_first_json(text)
        ranking = obj.get("ranking")
        return ranking if isinstance(ranking, list) else None
    except Exception:                          # noqa: BLE001 -- degrade to choose_pair()'s own fallback
        return None


def writer_payload(premise, language: str, quote_mode: str, inp: dict, conditions: str) -> dict:
    """`inp` is the hub's whole `prolog-eingabe.json` (already in scope as `run_pipeline()`'s
    own `inp`) -- `guest_material` lifts the table's setting answers, the premise's own
    bullets (`bullets_for_premise()`), contrast pairs and additions into the writer call, so
    `szene-schreiben/stil.md`'s "Material zuerst, nichts dazudichten" rule has something to
    draw on (writer guest material, scope update 2, 2026-10-31). Deliberately NOT
    `inp["block_talk"]`: the operator's call -- too large, pulls focus off the chosen premise, and
    this profile runs on the expensive Fable model."""
    all_roles = inp.get("roles") or []
    return {
        "language": language, "quote_mode": quote_mode,
        "premise": {"id": premise.id, "genre": premise.genre, "future": premise.future,
                    "conflict": premise.conflict, "roles": premise.roles,
                    "first_deviation": premise.first_deviation, "ending": premise.ending,
                    "quotes": list(premise.quotes)},
        "genre": premise.genre,
        "conditions_for_writer": conditions or "",
        "roles": roles_for_premise(premise.roles, all_roles),
        "guest_material": {
            "setting": inp.get("setting") or [],
            "bullets": bullets_for_premise(premise.roles, all_roles, inp.get("role_of"), inp.get("bullets") or {}),
            "pairs": inp.get("pairs") or [],
            "additions": inp.get("additions") or [],
        },
    }


def writer_task_text(draft_filename: str, payload: dict) -> str:
    extra = f" Auflage: {payload['conditions_for_writer']}" if payload.get("conditions_for_writer") else ""
    return (
        "Schreibe eine Szene nach deinem Skill szene-schreiben aus dieser Prämisse und diesem "
        f"Genre.{extra} `story` je Rolle ist nur Hintergrund -- zitiere oder erzähle sie nie nach "
        f". `guest_material` (Setting-Antworten, Stichpunkte der Rollen, "
        f"Kontrastpaare, Ergänzungen) ist Tischmaterial -- daraus kommen Bilder und Gegenstände, "
        f"nicht aus der eigenen Fantasie. Schreibe das Ergebnis nach {draft_filename}. "
        f"Eingabe (JSON):\n" + json.dumps(payload, ensure_ascii=False)
    )


def writer_revise_task_text(winner_text: str, recommendations: str) -> str:
    return (
        "Überarbeite diesen Prolog nach den Empfehlungen, wie in deinem Skill szene-schreiben "
        "beschrieben -- ändere nur, was die Empfehlungen nennen, lass den Rest wie er ist. "
        f"Schreibe das Ergebnis nach {REVISE_FILE}.\n\nText:\n{winner_text}\n\nEmpfehlungen:\n"
        + (recommendations or "(keine)")
    )


def lektor_editor_task_text(draft_text: str, genre: Optional[str], language: str) -> str:
    questions = ped.questions_for(genre, language)
    payload = {"prolog": draft_text, "genre": genre or "",
              "fragen": [{"id": qid, "text": text} for qid, text in questions]}
    return ("Beantworte jede Frage zu diesem Prolog-Entwurf einzeln, wie in deinem Skill lektorat "
            "beschrieben. Eingabe (JSON):\n" + json.dumps(payload, ensure_ascii=False))


def _build_count_answer(qid: str, entry: dict, draft_text: str, language: str) -> EditorAnswer:
    count, quotes = entry.get("count"), entry.get("quotes")
    if (not isinstance(count, int) or isinstance(count, bool) or count < 0
            or not isinstance(quotes, list) or len(quotes) != count
            or not all(isinstance(q, str) for q in quotes)):
        return EditorAnswer(qid, "error", token="bad_shape")
    joined = " | ".join(quotes)
    if not all(ped.quote_verbatim(q, draft_text) for q in quotes):
        return EditorAnswer(qid, "invalid", quote=joined, count=count, token="quote_not_verbatim")
    if count > 2:
        return EditorAnswer(qid, "no", quote=joined, recommendation=ped._count_recommendation(language), count=count)
    return EditorAnswer(qid, "yes", quote=joined, count=count)


def _build_yesno_answer(qid: str, entry: dict, draft_text: str) -> EditorAnswer:
    answer, quote, recommendation = entry.get("answer"), entry.get("quote"), entry.get("recommendation")
    if answer not in ("yes", "no") or not isinstance(quote, str) or not isinstance(recommendation, str):
        return EditorAnswer(qid, "error", token="bad_shape")
    if not ped.quote_verbatim(quote, draft_text):
        return EditorAnswer(qid, "invalid", quote=quote, recommendation=recommendation, token="quote_not_verbatim")
    return EditorAnswer(qid, answer, quote=quote, recommendation=recommendation)


def _parse_json_array(content: str) -> Optional[list]:
    """Same scan `chat.parse_first_json()` uses (whole text,
    then every position from which the REST parses) but for a bare JSON
    ARRAY reply -- `parse_first_json()` itself only ever returns a dict
    and raises otherwise, which the lektorat skill's batched answer
    (`[{"question_id": ..., ...}, ...]`) never is."""
    text = (content or "").strip()
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
        for i, ch in enumerate(text):
            if ch not in "{[":
                continue
            try:
                obj = json.loads(text[i:].strip())
            except ValueError:
                continue
            break
    return obj if isinstance(obj, list) else None


def parse_editor_reply(text: str, draft_text: str, language: str) -> list:
    """One batched JSON array (B1: one call per draft, not
    one per question) -> `[EditorAnswer, ...]`. A malformed reply (not
    JSON, not a list) degrades to `[]` -- the same "the prologue must
    never fail because of the editor" contract `prologue_editor.run_round`
    already keeps, just at the array level instead of per-question."""
    arr = _parse_json_array(text)
    if arr is None:
        return []
    count_ids = ped.count_ids(language)
    out = []
    for entry in arr:
        if not isinstance(entry, dict):
            continue
        qid = entry.get("question_id")
        if not isinstance(qid, str):
            continue
        if qid in count_ids or "count" in entry:
            out.append(_build_count_answer(qid, entry, draft_text, language))
        else:
            out.append(_build_yesno_answer(qid, entry, draft_text))
    return out


@dataclass
class DraftResult:
    draft_id: int
    ok: bool = False                           # the writer call itself succeeded
    text: str = ""
    check: Optional[pc.CheckResult] = None
    genre: Optional[str] = None
    lektor_answers: Optional[list] = None       # None: the editor never ran for this draft


@dataclass
class WinnerDecision:
    draft_id: Optional[int]
    used_lektor: bool
    no_count: Optional[int] = None
    answers: list = field(default_factory=list)


def pick_winner(results: list) -> Optional[WinnerDecision]:
    """Pure (SKILL.md steps 4+6): a draft with violations is eliminated
    outright; exactly one survivor wins without the editor; two (or more)
    survivors are compared on their own `summary.no` -- fewer wins, a tie
    goes to the lower draft id. `None` only when not even one draft
    produced a usable (parseable) scene at all."""
    usable = [r for r in results if r.ok and r.check is not None and r.check.parsed is not None]
    if not usable:
        return None
    clean = [r for r in usable if not r.check.violations]
    if len(clean) <= 1:
        pool = clean if clean else usable
        winner = min(pool, key=lambda r: (len(r.check.violations), r.draft_id))
        return WinnerDecision(draft_id=winner.draft_id, used_lektor=False)
    scored = []
    for r in clean:
        summary = ped.summarize(r.lektor_answers or [])
        scored.append((summary["no"], r.draft_id, r.lektor_answers or []))
    scored.sort(key=lambda t: (t[0], t[1]))
    no_count, draft_id, answers = scored[0]
    return WinnerDecision(draft_id=draft_id, used_lektor=True, no_count=no_count, answers=answers)


def needs_revision(decision: Optional[WinnerDecision], *, remaining_s: float,
                   floor_s: float = REVISE_FLOOR_S) -> bool:
    """THE KNOWN BUG FIX (2026-10-31 real run: a draft was
    revised despite the editor returning zero "no" answers): revision
    runs ONLY if the winner actually went through the editor (an
    elimination winner never did) AND has >= 1 valid "no" answer, AND
    there is still enough time budget left for one more writer call plus
    a recheck. Decided here, in code -- never left to a model
    instruction."""
    if decision is None or not decision.used_lektor or not decision.no_count:
        return False
    return remaining_s >= floor_s


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def build_gewinner(winner: DraftResult, *, language: str, picked_at_ms: int) -> dict:
    """MUST 1+2: the poster's new early trigger, analogous to
    `freigabe.json` but written as soon as the winner is picked in code -- BEFORE the
    optional revision round, so the poster stays on the winner's FIRST-draft text even
    when a revision later changes `szene.md`. `title` is the writer's own front-matter
    field (`prologue_check.parse()`'s generic `key: value` meta, never validated here --
    the poster step validates it on read); `None` when the draft
    carries none, so the poster's own title call stays its fallback (MUST 1)."""
    parsed = winner.check.parsed if winner.check is not None else None
    narration = parsed.narration if parsed is not None else ""
    lines = [{"role": role, "text": text} for role, text in (parsed.lines if parsed is not None else [])]
    title = parsed.meta.get("title") if parsed is not None else None
    return {"format": GEWINNER_FORMAT, "picked_at": picked_at_ms, "language": language,
           "title": title if isinstance(title, str) else None,
           "prologue": {"narration": narration, "lines": lines}}


def write_gewinner(ctx: RunContext, winner: DraftResult, *, picked_at_ms: int) -> None:
    obj = build_gewinner(winner, language=ctx.language, picked_at_ms=picked_at_ms)
    _atomic_write(ctx.dir / GEWINNER_FILE, json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


def _names(ctx: RunContext) -> list:
    try:
        return list(json.loads((ctx.dir / "personen.json").read_text(encoding="utf-8")).values())
    except (OSError, ValueError):
        return []


def _check_trace_fields(result: pc.CheckResult) -> dict:
    return {
        "violations": len(result.violations), "lang_mismatch": int(result.lang_mismatch),
        "lang_checked": int(result.lang_checked), "links_verified": result.links_verified,
        "verbatim_unverified": result.verbatim_unverified,
        "placeholder_leak": int("placeholder" in result.violations or "name" in result.violations),
        "cliche_count": result.cliche_count, "repeat_word_count": result.repeat_word_count,
        "over_length": result.over_length,
    }


@dataclass
class PipelineOutcome:
    ready: bool
    reason: str = ""
    revised: bool = False
    steps: list = field(default_factory=list)          # [{"step","ok","ms","detail"}, ...] -- messlauf.md
    trace_fields: dict = field(default_factory=dict)    # scene-derived fields, ready only


def _step(steps: list, name: str, t0: float, ok: bool, detail: str = "") -> None:
    steps.append({"step": name, "ok": ok, "ms": round((time.monotonic() - t0) * 1000, 1), "detail": detail})


def run_pipeline(ctx: RunContext, params: PrologueParams, *, caller: Optional[RoleCaller] = None,
                 now: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time) -> PipelineOutcome:
    """The whole deterministic pipeline, synchronous: CODE decides every
    step and every file; each role call is its own process, carrying only
    that step's own data. Runs inside one background thread
    (`scene.py`'s `_run_code_pipeline_thread`) -- this function
    itself performs all the I/O a `Run` is never allowed to (see
    prologue_seam.py's own docstring)."""
    caller = caller or hermes_role_call
    steps: list = []
    t_start = now()

    def remaining() -> float:
        return params.giveup_s - (now() - t_start)

    try:
        inp = json.loads(ctx.input_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return PipelineOutcome(ready=False, reason="no_input", steps=steps)
    language = inp.get("language", "de")
    names = _names(ctx)

    t0 = now()
    r = caller("stoffentwickler", stoffentwickler_task_text(ctx.input_path), ctx.dir, STOFFENTWICKLER_TIMEOUT_S)
    _step(steps, "stoffentwickler", t0, r.ok, r.reason)
    if not r.ok:
        return PipelineOutcome(ready=False, reason="stoffentwickler_failed", steps=steps)

    premises = ppm.parse_premises(_read(ctx.dir / PREMISES_FILE))
    if len(premises) < 2:
        return PipelineOutcome(ready=False, reason="no_premises", steps=steps)

    t0 = now()
    r = caller("lektor", premise_check_task_text(language, inp, premises), ctx.dir, PREMISE_CHECK_TIMEOUT_S)
    _step(steps, "premise_check", t0, r.ok, r.reason)
    ranking = parse_ranking_reply(r.text) if r.ok else None
    choice = ppm.choose_pair(premises, ranking)
    conditions = ppm.chosen_conditions(choice.chosen, ranking)
    _atomic_write(ctx.dir / GENRE_WAHL_FILE, ppm.render_genre_wahl(choice.chosen))
    if len(choice.chosen) < 2:
        return PipelineOutcome(ready=False, reason="no_premise_pair", steps=steps)

    quote_mode = inp.get("quote_mode", "paraphrase")
    t_drafts = now()
    draft_calls: dict = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {}
        for premise, condition, filename in zip(choice.chosen, conditions, DRAFT_FILES):
            payload = writer_payload(premise, language, quote_mode, inp, condition)
            task = writer_task_text(filename, payload)
            futures[pool.submit(caller, "writer", task, ctx.dir, WRITER_TIMEOUT_S)] = filename
        for fut, filename in futures.items():
            draft_calls[filename] = fut.result()
    for filename, r in draft_calls.items():
        _step(steps, f"writer_{filename}", t_drafts, r.ok, r.reason)

    results: dict = {}
    lektor_futures: dict = {}
    with ThreadPoolExecutor(max_workers=2) as lektor_pool:
        for i, filename in enumerate(DRAFT_FILES, 1):
            call = draft_calls.get(filename)
            if call is None or not call.ok:
                results[i] = DraftResult(draft_id=i, ok=False)
                continue
            text = _read(ctx.dir / filename)
            parsed = pc.parse(text)
            check_result = pc.check(text, inp, names) if parsed is not None else pc.CheckResult(parsed=None)
            genre = parsed.meta.get("genre") if parsed is not None else None
            results[i] = DraftResult(draft_id=i, ok=True, text=text, check=check_result, genre=genre)
            if parsed is not None and not check_result.violations:
                rendered = ped.render_prologue_text(parsed)
                task = lektor_editor_task_text(rendered, genre, language)
                lektor_futures[i] = (lektor_pool.submit(caller, "lektor", task, ctx.dir, LEKTOR_TIMEOUT_S), rendered)
        for i, (fut, rendered) in lektor_futures.items():
            t0 = now()
            r = fut.result()
            _step(steps, f"lektor_draft_{i}", t0, r.ok, r.reason)
            if r.ok:
                results[i].lektor_answers = parse_editor_reply(r.text, rendered, language)

    decision = pick_winner(list(results.values()))
    if decision is None:
        return PipelineOutcome(ready=False, reason="no_usable_draft", steps=steps)

    winner = results[decision.draft_id]
    write_gewinner(ctx, winner, picked_at_ms=int(wall() * 1000))
    final_text = winner.text
    revised = False

    if needs_revision(decision, remaining_s=remaining()):
        t0 = now()
        recs = ped.recommendations_text(decision.answers)
        r = caller("writer", writer_revise_task_text(winner.text, recs), ctx.dir, REVISE_TIMEOUT_S)
        _step(steps, "writer_revise", t0, r.ok, r.reason)
        if r.ok:
            revised_text = _read(ctx.dir / REVISE_FILE)
            revised_check = pc.check(revised_text, inp, names) if revised_text.strip() else None
            if revised_check is not None and revised_check.parsed is not None:
                new_violations = set(revised_check.violations) - set(winner.check.violations)
                if not new_violations:
                    final_text, revised = revised_text, True

    _atomic_write(ctx.dir / SCENE_FILE, final_text)
    final_check = pc.check(final_text, inp, names)
    return PipelineOutcome(ready=True, revised=revised, steps=steps, trace_fields=_check_trace_fields(final_check))


def render_messlauf(steps: list, *, total_ms: float, revised: bool) -> str:
    """`PipelineOutcome.steps` -> `messlauf.md` (follow-up):
    one line per step (name, ok/fail, its own `ms`, the `detail` reason on
    failure), then the run's total wall time and the final `revised` bool.
    Pure, never touches a file itself -- the caller decides the path."""
    lines = ["# Messlauf", ""]
    for s in steps:
        status = "ok" if s.get("ok") else "FAIL"
        detail = f" ({s['detail']})" if s.get("detail") else ""
        lines.append(f"- {s['step']}: {status} {s['ms']}ms{detail}")
    lines.append("")
    lines.append(f"Total: {total_ms}ms")
    lines.append(f"Revised: {revised}")
    return "\n".join(lines) + "\n"


class CodeOrchestratedRun:
    """The `Run` protocol (prologue_seam.py) implementation for
    `COTHINKER_PROLOGUE_ORCH=code`: the ENTIRE pipeline above runs inside ONE
    background thread (`RunCodePipeline`, scene.py's
    `_run_code_pipeline_thread`), kept pure here exactly like
    `ProfileOrchestratedRun` -- `start()`/`on_tick()` never touch a file or
    a network call themselves."""

    def __init__(self, params: PrologueParams, now: Callable[[], float], ctx: RunContext) -> None:
        self.p, self.now, self.ctx = params, now, ctx
        self.t0 = 0.0
        self.route = "code"
        self.done = False
        self.late_sent = False

    def _elapsed(self) -> float:
        return self.now() - self.t0

    def start(self) -> list:
        self.t0 = self.now()
        return [WriteInput(), RunCodePipeline(timeout_s=self.p.giveup_s)]

    def on_turn_done(self, kind: str, ok: bool) -> list:
        return []                                  # this path never sends a SendTurn

    def on_tick(self, drafts: set, scene, raw_text: str = "") -> list:
        if self.done:
            return []
        out: list = []
        if not self.late_sent and self._elapsed() >= self.p.late_s:
            self.late_sent = True
            out.append(State("late"))
        if self._elapsed() >= self.p.giveup_s:
            self.done = True
            out.append(State("failed"))
            out.append(self._trace("prologue_failed"))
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

    def on_pipeline_done(self, outcome: PipelineOutcome) -> list:
        if self.done:
            return []
        self.done = True
        if not outcome.ready:
            return [State("failed"), self._trace("prologue_failed")]
        return [State("ready"), self._trace("prologue_ready", outcome.trace_fields)]

    def _trace(self, cause_type: str, fields: Optional[dict] = None) -> Trace:
        row = {"event": "prologue", "cause_type": cause_type,
              "duration_ms": round(self._elapsed() * 1000), "route": self.route}
        if fields:
            row.update(fields)
        return Trace(row)
