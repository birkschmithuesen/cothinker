# CoThinker — plugins/dramaturgy_checks: deterministic dramaturgy checks
# (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The dramaturgy checks of the long format: the deterministic checks
(issue #74) -- name stability, figures that speak without existing in the
cast (or never appear), planned cast vs speakers, first appearance,
Chekhov candidates, form distribution, speaking share, focus on the main
conflict, card fidelity, and quote evidence -- all without a model call,
so they catch mechanical problems before a judge model is ever asked; and
the judge-model and whole-piece checks (issue #75, `judge.py`,
`piece_check.py`) on top of them.

Read-only tools for the agent: `check_mechanics(scene?)`,
`check_card_fidelity(scene)`, `check_quote(scene, quote)` always; plus
`run_judge_checks(scene?)` and `check_piece()` once `start`'s config names
a `judge_model` and `ctx.llm` is set (`judge.py`'s module docstring has the
guards this adds). Each check tool returns
`data.findings = [{"check", "severity", "scene", "text"}]`.

This block never imports `blocks.piece_model` (the import-boundary rule,
`tests/test_import_boundaries.py`): it reads the piece through a `reader`
object given to `make_tools`/`start` (any object with a `.read() -> dict`,
structurally the same contract as `piece_model.store.PieceStore`), wired in
by the host that also wires the piece-model block -- not by a Python
import. `start`'s `config["piece_reader"]` is that reader; a block without
one exposes no tools, same as `piece_status`'s "no_llm" pattern elsewhere
in this repo.

Events consumed: `block_output` from the piece-model block's generic
tool-call event (`{"from": "piece-model", "tool_call": {"tool":
"save_scene_text", ...}}`, emitted by `shared.blocks.BlockHost.call_tool`
for every successful write): re-reads the piece and emits a `status` view
intent `checks:<scene>` per live scene with its finding counts by
severity.

Config `mode = "prologue"` (issue #100, rule of two) switches this block to
the one-day format's second check instead: the prologue check
(`.prologue.prologue_findings`, itself a thin wrapper of
`blocks.write_text.prologue.prologue_check`). It reacts to a `block_output`
carrying the `write-text:scene_state` intent once its payload's `state` is
"ready", re-reads the current prologue text through `config["prologue_reader"]`
(the same reader-object pattern as `piece_reader`, never a direct import of
`blocks.write_text`'s table files) and emits a `status` view intent
`checks:prologue` with finding counts by severity -- once per text version,
tracked the same way `piece_reader` reactions are keyed to a `rev`. A block
configured without `mode = "prologue"` keeps the long format's behaviour
(mechanics/card_fidelity/quote tools, the piece-model reaction) unchanged.
"""
from __future__ import annotations

from collections import Counter
from typing import Mapping, Protocol, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from .card_fidelity import card_fidelity_findings
from .evidence import check_quote as _check_quote
from .judge import DEFAULT_MAX_ROUNDS, JudgeConfig, JudgeRunner
from .judge import make_tools as make_judge_tools
from .mechanics import all_findings, from_piece
from .piece_check import make_tools as make_piece_check_tools
from .prologue import prologue_findings

PROLOGUE_SCENE_INTENT = "write-text:scene_state"
PROLOGUE_STATUS_INTENT = "checks:prologue"


class PieceReader(Protocol):
    def read(self) -> dict: ...


def _scene_by_id(piece: dict, scene_id: int) -> dict | None:
    for scene in piece.get("scenes", []):
        if scene.get("id") == scene_id:
            return scene
    return None


def _ok(findings, piece: dict) -> dict:
    return {"ok": True, "data": {"findings": [f.as_dict() for f in findings]},
            "warnings": [], "rev": piece.get("rev", 0), "error": None}


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def check_mechanics(reader: PieceReader, scene: int | None = None) -> dict:
    piece = reader.read()
    findings = all_findings(from_piece(piece))
    if scene is not None:
        findings = [f for f in findings if f.scene == scene]
    return _ok(findings, piece)


def check_card_fidelity(reader: PieceReader, scene: int) -> dict:
    piece = reader.read()
    target = _scene_by_id(piece, scene)
    if target is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    points = [p for p in target.get("points", []) if isinstance(p, str)]
    text = " ".join(v for v in (target.get("text") or {}).values() if v)
    return _ok(card_fidelity_findings(points, text, scene), piece)


def check_quote(reader: PieceReader, scene: int, quote: str) -> dict:
    piece = reader.read()
    target = _scene_by_id(piece, scene)
    if target is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    material = " ".join(v for v in (target.get("text") or {}).values() if v)
    return _ok(_check_quote(quote, material, scene), piece)


def make_tools(reader: PieceReader) -> list[ToolSpec]:
    return [
        ToolSpec(
            "check_mechanics",
            "Deterministic dramaturgy checks over the piece (or one scene).",
            {"type": "object", "properties": {"scene": {"type": "integer"}}},
            lambda scene=None: check_mechanics(reader, scene),
            read_only=True),
        ToolSpec(
            "check_card_fidelity",
            "A scene's card against its own written text: contradictions, missing required keywords.",
            {"type": "object", "properties": {"scene": {"type": "integer"}},
             "required": ["scene"]},
            lambda scene: check_card_fidelity(reader, scene),
            read_only=True),
        ToolSpec(
            "check_quote",
            "Whether a quote occurs verbatim in a scene's written text.",
            {"type": "object", "properties": {
                "scene": {"type": "integer"}, "quote": {"type": "string"}},
             "required": ["scene", "quote"]},
            lambda scene, quote: check_quote(reader, scene, quote),
            read_only=True),
    ]


class DramaturgyChecksPlugin:
    id = "dramaturgy-checks"
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: PluginContext | None = None
        self._reader: PieceReader | None = None
        self._judge_runner: JudgeRunner | None = None
        self._judge_config: JudgeConfig | None = None
        self._mode: str | None = None
        self._prologue_reader = None
        self._last_prologue_version: int | None = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._mode = config.get("mode")
        if self._mode == "prologue":
            self._prologue_reader = config.get("prologue_reader")
            return
        self._reader = config.get("piece_reader")
        self._judge_runner = None
        self._judge_config = None
        judge_model = config.get("judge_model")
        if self._reader is not None and judge_model and ctx.llm is not None:
            # `writer_model` lives under [blocks.write-text] in the instance
            # config, this block's own config only under [blocks.dramaturgy-
            # checks] -- `config.get` is the test-only fallback for a bare
            # dict with no `InstanceConfig` behind it.
            writer_model = config.get("writer_model")
            if not writer_model and ctx.instance is not None:
                writer_model = ctx.instance.plugin_config("write-text").get("writer_model")
            self._judge_config = JudgeConfig(
                judge_model=str(judge_model), writer_model=str(writer_model or ""),
                max_rounds=int(config.get("max_rounds", DEFAULT_MAX_ROUNDS)),
                judge_requires_consent=bool(config.get("judge_requires_consent", False)),
                language=ctx.language)
            self._judge_runner = JudgeRunner(self._reader, ctx.llm, self._judge_config)

    def tools(self) -> list[ToolSpec]:
        if self._mode == "prologue" or self._reader is None:
            return []
        tools = make_tools(self._reader)
        if self._judge_runner is not None:
            tools += make_judge_tools(self._judge_runner)
            tools += make_piece_check_tools(self._reader, self._ctx.llm, self._judge_config)
        return tools

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "prologue":
            return self._on_prologue_output(ev)
        if self._reader is None or ev.kind != "block_output":
            return ()
        if ev.payload.get("from") != "piece-model":
            return ()
        tool_call = ev.payload.get("tool_call")
        if not isinstance(tool_call, Mapping) or tool_call.get("tool") != "save_scene_text":
            return ()

        piece = self._reader.read()
        view = from_piece(piece)
        by_scene: dict[int, Counter] = {}
        for finding in all_findings(view):
            if finding.scene is not None:
                by_scene.setdefault(finding.scene, Counter())[finding.severity] += 1
        for scene_id in view.scene_ids:
            self._ctx.emit(ViewIntent(
                id=f"checks:{scene_id}", block=self.id, kind="status", audience="room",
                payload={"scene": scene_id, "counts": dict(by_scene.get(scene_id, {}))}))
        return ()

    def _on_prologue_output(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._prologue_reader is None or ev.kind != "block_output":
            return ()
        if ev.payload.get("from") != "write-text" or ev.payload.get("intent_id") != PROLOGUE_SCENE_INTENT:
            return ()
        body = ev.payload.get("payload")
        if not isinstance(body, Mapping) or body.get("state") != "ready":
            return ()

        raw = self._prologue_reader.read()
        version = raw.get("version")
        if version is None or version == self._last_prologue_version:
            return ()
        self._last_prologue_version = version

        findings = prologue_findings(raw.get("text", ""), raw.get("inp") or {}, raw.get("names") or [])
        counts = Counter(f.severity for f in findings)
        self._ctx.emit(ViewIntent(
            id=PROLOGUE_STATUS_INTENT, block=self.id, kind="status", audience="room",
            payload={"version": version, "counts": dict(counts)}))
        return ()

    def stop(self) -> None:
        self._ctx = None


def make_plugin() -> DramaturgyChecksPlugin:
    return DramaturgyChecksPlugin()
