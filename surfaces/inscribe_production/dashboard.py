# CoThinker — InScribe production surface: the operator dashboard
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The operator's view across every group of a production (issue #110):
phase, status, recording state and grounding findings per group, plus a
ticker of operator notes.

A read-only consumer of `audience == "operator"` intents already on each
group's `IntentBoard` (never `room`, never `person:*` — those belong to the
group page, see `page.for_group`). Nothing here calls `runtime.act()`; the
dashboard cannot change a group's state (see the `app.py` module docstring
for the complementary rule on the group side).

`create_app(host)` builds its own small FastAPI app, separate from the
group page's (`app.py`): the two can be mounted together or served apart,
which stays an operator deployment decision rather than one this module
makes. One operator token (`SessionHost.verify_operator_token`) reaches
every group, unlike a group's own `link_token`; a wrong token and no
dashboard configured at all answer with the same 404, never a different
status that would tell the two apart.

Deviation from the ported plan's wording ("static dashboard files
(extracted)"): the previous long-format application's dashboard scraped a
database for call statistics, cost tracking and incident windows that have
no equivalent in this architecture, so there is nothing byte-for-byte
portable to extract — a CSS string is authored fresh below instead of
being added, falsely, to `static/SOURCES.toml`'s "previous-implementation"
provenance manifest.
"""
from __future__ import annotations

import html
import time
from dataclasses import dataclass
from typing import Mapping, Sequence

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from shared.block_registry import load_block
from shared.blocks import Block, BlockContext
from shared.llm import LlmPort
from shared.modules import StateStore
from shared.surface import ViewIntent

from shared.phases import PhaseSpec

from .page import _title
from .session_host import Group, SessionHost

#: The id the status-line block's `mode = "group"` emits the operator's
#: status intent under (`blocks/status_line/__init__.py`).
STATUS_INTENT_ID = "status:operator"
#: The kind of an operator note (a facilitator remark), the ticker's content.
NOTE_KIND = "prompt"

_CSS = (
    "body{background:#120f10;color:#f0e6d8;font-family:-apple-system,"
    '"Segoe UI",Roboto,sans-serif;margin:0;padding:1.5rem}'
    "h1{font-size:1.3rem}"
    "ul.dashboard-groups{list-style:none;margin:0;padding:0;display:grid;"
    "gap:1rem;grid-template-columns:repeat(auto-fit,minmax(16rem,1fr))}"
    "ul.dashboard-groups>li{background:#1c1719;border:1px solid #3a3134;"
    "border-radius:.7rem;padding:1rem}"
    "ul.dashboard-groups h2{margin:0 0 .5rem;font-size:1.1rem}"
    "ul.ticker-entries{list-style:none;margin:0;padding:0}"
    "ul.ticker-entries>li{border-bottom:1px solid #3a3134;padding:.5rem 0}"
    ".ticker-group{color:#a79c90;margin-right:.5rem}"
    ".leer{color:#a79c90}"
)


def for_operator(intent: ViewIntent) -> bool:
    """Whether the dashboard may show an intent: the operator's only."""
    return intent.audience == "operator"


def _operator_intents(group: Group) -> list[ViewIntent]:
    return [i for i in group.runtime.intents.current() if for_operator(i)]


def _status_payload(intents: Sequence[ViewIntent]) -> Mapping[str, object]:
    for intent in intents:
        if intent.id == STATUS_INTENT_ID and intent.kind == "status" \
                and isinstance(intent.payload, Mapping):
            return intent.payload
    return {}


def _int_count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _findings_count(value: object) -> int | None:
    """The number of grounding findings only — never a finding's own text,
    quote or summary, whatever shape a future grounding block gives it.
    The dashboard is a beamer-safe summary, not a transcript view."""
    if isinstance(value, Mapping):
        return _int_count(value.get("count"))
    return _int_count(value)


def _phase_text(payload: Mapping[str, object], phases: Sequence[PhaseSpec] = (),
                language: str = "en") -> str:
    """The phase's name from the template; the bare id only for a phase the
    template does not list."""
    phase = payload.get("phase")
    if not isinstance(phase, str) or not phase:
        return "no phase yet"
    for spec in phases:
        if spec.id == phase:
            return _title(spec.titles, language) or phase
    return phase


def _status_text(payload: Mapping[str, object]) -> str:
    rev = payload.get("piece_rev")
    return f"piece revision {rev}" if rev is not None else "no draft yet"


def _recording_text(payload: Mapping[str, object]) -> str:
    count = _int_count(payload.get("interviews"))
    if count is None:
        return "no interviews recorded yet"
    return f"{count} interview{'' if count == 1 else 's'} recorded"


def _findings_text(payload: Mapping[str, object]) -> str:
    count = _findings_count(payload.get("findings"))
    if count is None:
        return "no grounding findings yet"
    return f"{count} grounding finding{'' if count == 1 else 's'}"


@dataclass(frozen=True)
class GroupRow:
    group_id: str
    phase_text: str
    status_text: str
    recording_text: str
    findings_text: str


def _group_row(group: Group, language: str = "en") -> GroupRow:
    payload = _status_payload(_operator_intents(group))
    phases = group.runtime.cfg.template.phases
    return GroupRow(group.group_id, _phase_text(payload, phases, language), _status_text(payload),
                    _recording_text(payload), _findings_text(payload))


def _ticker_entries(groups: Sequence[Group], translate) -> list[tuple[str, str]]:
    entries = []
    for group in groups:
        for intent in _operator_intents(group):
            if intent.kind != NOTE_KIND or not isinstance(intent.payload, Mapping):
                continue
            text = intent.payload.get("text")
            if isinstance(text, str) and text.strip():
                entries.append((group.group_id, translate(text)))
    return entries


def _shell(title: str, body: str) -> str:
    e = html.escape
    return (
        "<!doctype html>\n"
        f'<html lang="en"><head><meta charset="utf-8">\n'
        f"<title>{e(title)}</title>\n"
        f"<style>{_CSS}</style></head>\n<body>\n"
        f"<h1>{e(title)}</h1>\n{body}\n"
        "</body></html>\n")


def _dashboard_html(rows: Sequence[GroupRow]) -> str:
    e = html.escape
    if not rows:
        return _shell("Operator dashboard", '<p class="leer">No groups are running.</p>')
    items = "".join(
        f'<li data-group="{e(r.group_id, quote=True)}">'
        f"<h2>{e(r.group_id)}</h2>"
        f'<p class="dashboard-phase">{e(r.phase_text)}</p>'
        f'<p class="dashboard-status">{e(r.status_text)}</p>'
        f'<p class="dashboard-recording">{e(r.recording_text)}</p>'
        f'<p class="dashboard-findings">{e(r.findings_text)}</p>'
        "</li>"
        for r in rows)
    return _shell("Operator dashboard", f'<ul class="dashboard-groups">{items}</ul>')


def _ticker_html(entries: Sequence[tuple[str, str]]) -> str:
    e = html.escape
    if not entries:
        return _shell("Operator ticker", '<p class="leer">No operator notes yet.</p>')
    items = "".join(
        f'<li data-group="{e(group_id, quote=True)}">'
        f'<span class="ticker-group">{e(group_id)}</span>{e(text)}</li>'
        for group_id, text in entries)
    return _shell("Operator ticker", f'<ul class="ticker-entries">{items}</ul>')


def _translation_block(operator_language: str | None, llm: LlmPort | None,
                       state: StateStore | None) -> Block | None:
    """The translation block (`blocks/translation`), reached the way any
    surface reaches a block -- `shared.block_registry.load_block`, never a
    direct `blocks.*` import -- started just enough to serve its
    operator-text cache. None when translation is not configured."""
    if not operator_language or llm is None or state is None:
        return None
    block = load_block("translation")
    block.start(BlockContext(
        instance=None, session_dir=state.root, state=state, agent=None, llm=llm,
        language=operator_language, clock=time.time, emit=lambda intent: None,
        artefact=lambda name, text: None), {"operator_language": operator_language})
    return block


def create_app(host: SessionHost, *, operator_language: str | None = None,
               llm: LlmPort | None = None, state: StateStore | None = None) -> FastAPI:
    """`operator_language`/`llm`/`state` are optional together: without all
    three, ticker text is served exactly as the group's blocks wrote it."""
    app = FastAPI(title="InScribe production operator dashboard",
                  docs_url=None, redoc_url=None)
    translation = _translation_block(operator_language, llm, state)

    def html_response(body: str) -> HTMLResponse:
        return HTMLResponse(body, headers={"Cache-Control": "no-store"})

    def translate(text: str) -> str:
        if translation is None:
            return text
        return translation.translate_operator_text(text, operator_language)

    def require_operator(token: str) -> None:
        if not host.verify_operator_token(token):
            raise HTTPException(status_code=404, detail="not found")

    @app.get("/", response_class=HTMLResponse)
    def index():
        return html_response(_shell(
            "InScribe production", '<p>The operator dashboard is at its own token.</p>'))

    @app.get("/dashboard/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        require_operator(token)
        rows = [_group_row(g, operator_language or "en") for g in host.groups()]
        return html_response(_dashboard_html(rows))

    @app.get("/dashboard/{token}/ticker", response_class=HTMLResponse)
    def ticker(token: str):
        require_operator(token)
        entries = _ticker_entries(host.groups(), translate)
        return html_response(_ticker_html(entries))

    return app
