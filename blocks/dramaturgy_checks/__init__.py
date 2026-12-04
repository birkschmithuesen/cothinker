# CoThinker — blocks/dramaturgy_checks: deterministic dramaturgy checks
# (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The deterministic dramaturgy checks of the long format (issue #74): name
stability, figures that speak without existing in the cast (or never
appear), planned cast vs speakers, first appearance, Chekhov candidates,
form distribution, speaking share, focus on the main conflict, card
fidelity, and quote evidence -- all without a model call, so they catch
mechanical problems before a judge model is ever asked.

Three read-only tools for the agent: `check_mechanics(scene?)`,
`check_card_fidelity(scene)`, `check_quote(scene, quote)`. Each returns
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
"""
from __future__ import annotations

from collections import Counter
from typing import Mapping, Protocol, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from .card_fidelity import card_fidelity_findings
from .evidence import check_quote as _check_quote
from .mechanics import all_findings, from_piece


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


class DramaturgyChecksBlock:
    id = "dramaturgy-checks"
    api_version = BLOCK_API_VERSION

    def __init__(self) -> None:
        self._ctx: BlockContext | None = None
        self._reader: PieceReader | None = None

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._reader = config.get("piece_reader")

    def tools(self) -> list[ToolSpec]:
        if self._reader is None:
            return []
        return make_tools(self._reader)

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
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

    def stop(self) -> None:
        self._ctx = None


def make_block() -> DramaturgyChecksBlock:
    return DramaturgyChecksBlock()
