# CoThinker — plugins/dramaturgy_checks/judge.py: judge-model dramaturgy
# checks (issue #75)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The judge-model checks of the long format (issue #75): causal chain (a2),
Chekhov (a6), focus (a9), material fidelity (a10), piece requirements
(a11), turn (b1) and voice (c1) -- one LLM call each, graded by a judge
model that must not be the model that wrote the text.

Three guards run, in order, before any LLM call happens (`guard`):
  * judge model == writer model, case-insensitive, refuses outright
    (`judge_equals_writer`) -- a model must not grade its own text;
  * a judge path that needs a US-hosted provider refuses unless the
    group's consent is already recorded on the piece
    (`frame.model_consent`, written through the piece-model block's own
    `set_frame` tool -- this module only reads it) -- which judge path
    needs that consent is never guessed from a model name, it is the
    instance's own `judge_requires_consent` config flag
    (`model_consent_required`);
  * a scene past `max_rounds` revision rounds refuses further judge calls
    (`round_limit_reached`) -- an unbounded back-and-forth between judge
    and writer costs time and money without a backstop.

Past the guards, at most `MAX_FANOUT_PER_SCENE` of the seven checks run per
scene per call -- a resource bound against one run firing all seven checks
for every scene at once. The checks left unrun are named in the result's
`warnings`, not silently dropped.

Each check's system prompt is the shared `judge` prompt (the JSON reply
contract) followed by that check's own, specific instruction
(`prompts/<check>.{lang}.md`); the judge's reply is one JSON object
`{"findings": [...]}`, parsed the same way for every check
(`parse_judge_reply`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence

from shared.llm import LlmPort
from shared.modules import ToolSpec

from .mechanics import Finding

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"

#: The seven judge checks, in the fixed order fanout and round-robin both
#: use -- first in, first run.
CHECKS = (
    "a2_causal_chain", "a6_chekhov", "a9_focus", "a10_material_fidelity",
    "a11_piece_requirements", "b1_turn", "c1_voice",
)

#: Resource bound: at most this many checks run per scene per call.
MAX_FANOUT_PER_SCENE = 3

DEFAULT_MAX_ROUNDS = 2


class PieceReader(Protocol):
    def read(self) -> dict: ...


@dataclass(frozen=True)
class JudgeConfig:
    judge_model: str
    writer_model: str
    max_rounds: int = DEFAULT_MAX_ROUNDS
    judge_requires_consent: bool = False
    language: str = "en"


def _key(model: str) -> str:
    return (model or "").strip().casefold()


def load_prompt(name: str, language: str = "en") -> str:
    return (PROMPT_DIR / f"{name}.{language}.md").read_text(encoding="utf-8")


def check_system_prompt(check: str, language: str = "en") -> str:
    return load_prompt("judge", language) + "\n\n" + load_prompt(check, language)


def parse_judge_reply(raw: str, check: str) -> list[Finding]:
    """A judge reply is one JSON object `{"findings": [...]}`; anything
    that does not parse to that shape yields no findings rather than
    raising -- a malformed reply must not take the whole run down."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, Mapping):
        return []
    findings = []
    for item in data.get("findings", []) or []:
        if not isinstance(item, Mapping):
            continue
        text = item.get("text")
        if not text:
            continue
        findings.append(Finding(
            check=check, severity=str(item.get("severity", "hint")),
            scene=item.get("scene"), text=str(text)))
    return findings


def _scene_text(piece: dict, scene_id: int) -> str:
    for scene in piece.get("scenes", []):
        if scene.get("id") == scene_id:
            return " ".join(v for v in (scene.get("text") or {}).values() if v)
    return ""


def _user_message(piece: dict, scene_id: int, check: str) -> str:
    return json.dumps({
        "check": check,
        "scene": scene_id,
        "main_conflict": (piece.get("frame") or {}).get("main_conflict", ""),
        "text": _scene_text(piece, scene_id),
    }, ensure_ascii=False)


def guard(config: JudgeConfig, piece: Mapping) -> str | None:
    """The two static guards shared by every judge-model call on this
    piece: judge-vs-writer and model consent. Returns the error code, or
    None if the call may proceed."""
    if _key(config.judge_model) == _key(config.writer_model):
        return "judge_equals_writer"
    if config.judge_requires_consent and not (piece.get("frame") or {}).get("model_consent"):
        return "model_consent_required"
    return None


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def _ok(findings: Sequence[Finding], skipped: Sequence[str], rev: int) -> dict:
    return {"ok": True, "data": {"findings": [f.as_dict() for f in findings]},
            "warnings": [f"check_skipped_fanout_limit: {c}" for c in skipped],
            "rev": rev, "error": None}


class JudgeRunner:
    """Runs the judge-model checks for one piece, bound to one
    `PieceReader`, one `LlmPort` and one `JudgeConfig`. Holds the per-scene
    revision-round counter: `max_rounds` bounds a run across repeated
    calls to `run(scene)`, not a single call, so the counter must survive
    between them."""

    def __init__(self, reader: PieceReader, llm: LlmPort, config: JudgeConfig) -> None:
        self._reader = reader
        self._llm = llm
        self._config = config
        self._rounds: dict[int | None, int] = {}

    def run(self, scene: int | None = None) -> dict:
        piece = self._reader.read()
        rev = piece.get("rev", 0)
        cfg = self._config

        error = guard(cfg, piece)
        if error is not None:
            return _refused(error, rev)

        round_no = self._rounds.get(scene, 0) + 1
        if round_no > cfg.max_rounds:
            return _refused("round_limit_reached", rev)
        self._rounds[scene] = round_no

        if scene is not None:
            scene_ids = [scene]
        else:
            scene_ids = [s["id"] for s in piece.get("scenes", []) if not s.get("removed", False)]

        to_run, skipped = CHECKS[:MAX_FANOUT_PER_SCENE], CHECKS[MAX_FANOUT_PER_SCENE:]
        findings: list[Finding] = []
        for scene_id in scene_ids:
            for check in to_run:
                system = check_system_prompt(check, cfg.language)
                raw = self._llm.complete(system, _user_message(piece, scene_id, check))
                findings.extend(parse_judge_reply(raw, check))
        return _ok(findings, skipped, rev)


def make_tools(runner: JudgeRunner) -> list[ToolSpec]:
    return [
        ToolSpec(
            "run_judge_checks",
            "Run the judge-model dramaturgy checks (causal chain, Chekhov, "
            "focus, material fidelity, piece requirements, turn, voice) "
            "over one scene, or every scene if none is given.",
            {"type": "object", "properties": {"scene": {"type": "integer"}}},
            lambda scene=None: runner.run(scene)),
    ]
