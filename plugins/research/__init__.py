# CoThinker — plugins/research: fact-checked web research as material (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `research` block (long format): a second material strand besides the
interviews. It proposes research questions from the piece's frame and
interview topics only -- never from transcript text, never from a name --
runs a bounded web search per question through a configured search service,
and keeps a claim only when its evidence is verified verbatim on the fetched
page (`shared.text_match.is_verbatim`, the same check `quote-anchoring`
uses). A claim without verified evidence is dropped, never shown, never
stored; if nothing survives, no research card is produced.

Config: `search_url`, `fetch_url` -- both instance-provided (ADR 0008 does
not fix a provider). Without either, every write tool returns the standard
envelope with `ok=False, error="not_configured: research"` and does nothing.

Consumes and emits no event.

Tools (envelope `{"ok", "data", "warnings", "rev", "error"}`; `ok=False`
always carries `error` as `"<code>: <detail>"`):
* `propose_research_questions(frame, topics)` (read-only): up to three
  research questions, built only from `frame` and `topics`.
* `run_research(question)`: one bounded search for `question`; the verified
  claims become material of the piece, each with its source URL.

State: one file, `state.json`, in this block's state folder (see `index.py`)."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec

from . import broker, collect, questions
from .index import Index

__all__ = ["ResearchPlugin", "make_plugin", "broker"]

BLOCK_ID = "research"


def _ok(data: dict, rev: Optional[int], warnings: Sequence[str] = ()) -> dict:
    return {"ok": True, "data": data, "warnings": list(warnings), "rev": rev, "error": None}


def _fail(error: str, rev: Optional[int] = None, warnings: Sequence[str] = ()) -> dict:
    return {"ok": False, "data": {}, "warnings": list(warnings), "rev": rev, "error": error}


class ResearchPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._index: Optional[Index] = None
        self._search_url: Optional[str] = None
        self._fetch_url: Optional[str] = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._index = Index(ctx.state)
        search_url, fetch_url = config.get("search_url"), config.get("fetch_url")
        self._search_url = search_url if isinstance(search_url, str) and search_url else None
        self._fetch_url = fetch_url if isinstance(fetch_url, str) and fetch_url else None

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        return ()

    def stop(self) -> None:
        pass

    # --- tools ----------------------------------------------------------------
    def tools(self) -> Sequence[ToolSpec]:
        return [
            ToolSpec("propose_research_questions",
                     "Propose up to three research questions built only from the piece's frame and its "
                     "interview topics -- never from transcript text and never from a name.",
                     {"type": "object", "properties": {
                         "frame": {"type": "object"},
                         "topics": {"type": "array", "items": {"type": "string"}}},
                      "required": ["frame", "topics"]}, self.propose_research_questions, read_only=True),
            ToolSpec("run_research",
                     "Run one bounded web search for a research question through the configured search "
                     "service, and keep only claims whose evidence is verified verbatim on the fetched page.",
                     {"type": "object", "properties": {"question": {"type": "string"}},
                      "required": ["question"]}, self.run_research),
        ]

    def propose_research_questions(self, frame: Mapping, topics: Sequence[str]) -> dict:
        if self._ctx.llm is None:
            return _fail("no_llm: research needs a model")
        try:
            picks = questions.propose(self._ctx.llm, frame, topics, self._ctx.language)
        except Exception as e:  # noqa: BLE001 -- a model failure is a tool result, not a crash
            return _fail(f"llm_failed: {type(e).__name__}")
        return _ok({"questions": picks}, self._index.read()["rev"])

    def run_research(self, question: str) -> dict:
        if not self._search_url or not self._fetch_url:
            return _fail("not_configured: research")
        out = collect.run(self._index, self._ctx.llm, self._ctx.language,
                          self._search_url, self._fetch_url, question)
        if "error" in out:
            return _fail(out["error"], self._index.read()["rev"])
        return _ok(out["data"], out["rev"])


def make_plugin() -> ResearchPlugin:
    return ResearchPlugin()
