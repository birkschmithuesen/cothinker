# CoThinker — InScribe production surface: example content on a group's board
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Seeds a group's board with the intents the production blocks emit, in
their payload shapes, for the design gate and the tests (issue #347).

The payloads are written literally: a surface may not import `blocks.*`
(tests/test_import_boundaries.py). `tests/test_fixture.py` pins each one to
the block's own view function. `FixtureLlm` and `fixture_loader` let the
design gate and the tests run the real interview-round and condense blocks
without a model."""
from __future__ import annotations

import json
import time
import tomllib
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.plugin_registry import load_plugin
from shared.surface import ViewIntent

from . import progress

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "progress.toml"
FIXTURE_BLOCK = "fixture"
QUESTIONS_LIST_ID = "questions"
PIECE_INTENT = "piece:summary"
#: the interview-questions block's heading for questions without a term
OTHER_HEADING = "Other"
#: the headings of the interview-questions block's guide file (build_guide)
GUIDE_HEADINGS = ("How you start:", "Your questions:", "How you close:")
#: Section of the fixture -> the production phase that produces it.
SECTION_PHASE = {"terms": "terms", "questions": "questions", "interviews": "interviews",
                 "piece": "frame", "script": "script"}


def load(path: Path = FIXTURE) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def terms_payload(terms: Sequence[str], details: Sequence[Mapping] = ()) -> dict:
    extra = {d["term"]: {k: d[k] for k in ("reason", "double_meaning") if d.get(k)}
             for d in details}
    return {"terms": [{"term": t, **extra.get(t, {})} for t in terms], "selectable": False}


def questions_payload(questions: Sequence[str], terms: Sequence[str] | None = None) -> dict:
    """Without `terms` one untitled group; with them, the interview-questions
    block's grouping: by term in order of first appearance, then the
    questions without a term under `OTHER_HEADING`."""
    rows = [{"id": f"q{n}", "text": q, "state": "accepted"} for n, q in enumerate(questions, 1)]
    if terms is None:
        groups = [{"heading": "", "rows": rows}]
    else:
        order: list[str] = []
        by_term: dict[str, list] = {}
        other: list = []
        for row, term in zip(rows, terms, strict=True):
            if term:
                if term not in by_term:
                    by_term[term] = []
                    order.append(term)
                by_term[term].append(row)
            else:
                other.append(row)
        groups = [{"heading": t, "rows": by_term[t]} for t in order]
        if other:
            groups.append({"heading": OTHER_HEADING, "rows": other})
    return {"list_id": QUESTIONS_LIST_ID, "title": "Questions", "groups": groups,
            "counter": {"open": 0, "accepted": len(rows), "rejected": 0, "edited": 0,
                        "total": len(rows)},
            "allow_edit": True, "done_label": "Done"}


def guide_markdown(questions: Sequence[str], opening: str = "", closing: str = "") -> str:
    """The guide file the interview-questions block writes (its build_guide)."""
    parts = []
    if opening:
        parts.append(f"## {GUIDE_HEADINGS[0]}\n{opening}")
    parts.append("\n".join([f"## {GUIDE_HEADINGS[1]}",
                            *(f"{n}. {q}" for n, q in enumerate(questions, 1))]))
    if closing:
        parts.append(f"## {GUIDE_HEADINGS[2]}\n{closing}")
    return "\n\n".join(parts)


def interviews_payload(interviews: Sequence[Mapping]) -> dict:
    listed = [{"id": iv["id"], "name": iv["name"], "summary": iv["summary"],
               "findings": [dict(f) for f in iv["findings"]]} for iv in interviews]
    last = listed[-1]
    return {"mode": "interview", "summary": last["summary"], "findings": last["findings"],
            "interview": {"id": last["id"], "name": last["name"]}, "interviews": listed}


def piece_payload(piece: Mapping) -> dict:
    return {"rev": 1, "title": piece["title"], "frame": dict(piece["frame"]),
            "cast": [{"id": c["id"], "name": c.get("name", "")} for c in piece["cast"]],
            "scenes": [{"order": s["order"], "phase": s["phase"], "title": s["title"],
                        "has_gap": bool(s.get("has_gap", False))} for s in piece["scenes"]]}


def script_name(language: str) -> str:
    return f"script-{language}.md"


def script_payload(language: str) -> dict:
    name = script_name(language)
    return {"name": name, "artefact": name, "kind": "script", "language": language, "format": "md"}


def _phase_index(group, phase_id: str) -> int:
    return [p.id for p in group.runtime.cfg.template.phases].index(phase_id)


def seed(group, phase_id: str, data: Mapping) -> None:
    """Puts every section produced at or before `phase_id` on the group's
    board and removes the others; safe to call in any order, any number of
    times."""
    board = group.runtime.intents
    upto = _phase_index(group, phase_id)
    language = group.language
    artefacts = Path(group.runtime.cfg.session_dir) / "artefacts"
    sections = {
        "terms": (progress.TERMS_BOARD, "choice_list",
                  lambda: terms_payload(data["terms"], data.get("term_details", ()))),
        "questions": (progress.QUESTIONS, "choice_list",
                      lambda: questions_payload(data["questions"], data.get("question_terms"))),
        "interviews": (progress.INTERVIEWS, "artefact", lambda: interviews_payload(data["interviews"])),
        "piece": (PIECE_INTENT, "artefact", lambda: piece_payload(data["piece"])),
        "script": (f"{progress.SCRIPT_PREFIX}{language}:md", "artefact", lambda: script_payload(language)),
    }
    for section, (intent_id, kind, build) in sections.items():
        if _phase_index(group, SECTION_PHASE[section]) <= upto:
            board.put(ViewIntent(id=intent_id, block=FIXTURE_BLOCK, kind=kind,
                                 audience="room", payload=build()))
        else:
            board.remove(intent_id)
    status_id = f"{progress.RECORDING_BLOCK}:status"
    if data.get("recording") and _phase_index(group, SECTION_PHASE["interviews"]) <= upto:
        board.put(ViewIntent(id=status_id, block=progress.RECORDING_BLOCK, kind="status",
                             audience="room", payload={progress.RECORDING_KEY: True}))
    else:
        board.remove(status_id)
    script_file = artefacts / script_name(language)
    if _phase_index(group, SECTION_PHASE["script"]) <= upto:
        seed_piece_scenes(group, data["piece"]["scenes"], language)
        artefacts.mkdir(parents=True, exist_ok=True)
        script_file.write_text(data["script_md"], encoding="utf-8")
    elif script_file.exists():
        script_file.unlink()
    guide_file = progress.guide_path(group.runtime.cfg.session_dir, language)
    if _phase_index(group, SECTION_PHASE["questions"]) <= upto:
        guide_file.parent.mkdir(parents=True, exist_ok=True)
        guide_file.write_text(guide_markdown(data["questions"], data.get("guide_opening", ""),
                                             data.get("guide_closing", "")), encoding="utf-8")
    elif guide_file.exists():
        guide_file.unlink()


def seed_piece_scenes(group, scenes: Sequence[Mapping], language: str) -> None:
    """Puts the example scenes into the group's real piece-model (its own tools and its own
    text event, as a running session does), once; the Script tab's edit forms read them there."""
    runtime = group.runtime
    if runtime.call_tool("read_piece", {"view": "summary"})["data"].get("scenes"):
        return
    for scene in scenes:
        runtime.call_tool("add_scene", {"title": scene["title"]})
    from . import page
    # one text per language the page has copy for, so every edit form opens prefilled
    languages = [language, *(l for l in page.page_languages() if l != language)]
    for number, scene in enumerate(scenes, 1):
        for lang in languages:
            runtime.dispatch("block_output", {"from": "write-text", "text": {
                "scene": number, "language": lang, "source": "agent",
                "text": f"{scene['title'].upper()}: example text."}})


def seed_notes(group, notes: Sequence[str], ages_min: Sequence[float] = (),
               now: float | None = None, tech: Sequence[str] = ()) -> None:
    """Operator notes. With `ages_min` (one per note, minutes before `now`)
    each note carries its writer's time `at`, the ticker's time source."""
    if ages_min and len(ages_min) != len(notes):
        raise ValueError(f"ages_min needs one age per note: {len(ages_min)} ages for {len(notes)} notes")
    stamp = time.time() if now is None else now
    for n, text in enumerate(notes, 1):
        payload = {"text": text}
        if ages_min:
            payload["at"] = stamp - ages_min[n - 1] * 60
        if n <= len(tech) and tech[n - 1]:
            payload["tech"] = tech[n - 1]
        group.runtime.intents.put(ViewIntent(id=f"note:{n}", block=FIXTURE_BLOCK, kind="prompt",
                                             audience="operator", payload=payload))


class FixtureLlm:
    """An `LlmPort` for the interview write-up: a fixed English summary and
    one finding whose quote is the first six words of the first segment (a
    verbatim substring, so condense keeps it)."""

    SUMMARY = ("The group talked with the interviewee about their daily work "
               "and the moments that matter to them.")

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        segments = json.loads(user).get("segments") or [{"text": ""}]
        quote = " ".join(str(segments[0].get("text", "")).split()[:6])
        return json.dumps({"summary": self.SUMMARY, "findings": [
            {"topic": "daily work", "short": "daily work", "quote": quote}]})


class _Idle:
    api_version = 1

    def __init__(self, block_id: str) -> None:
        self.id = block_id

    def start(self, ctx, config) -> None:
        pass

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def fixture_loader(real: frozenset[str] = frozenset({"interview-round", "condense", "piece-model"})
                   ) -> Callable[[str], object]:
    """The block loader of the design gate and the flow tests: the real
    block for each package in `real`, an idle one for every other."""
    return lambda package: load_plugin(package) if package in real else _Idle(package)
