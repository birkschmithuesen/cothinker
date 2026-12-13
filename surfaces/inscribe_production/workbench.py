# CoThinker — InScribe production surface: the Workbench and Script tabs
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The bodies of the Workbench (`parts/stand`) and Script (`parts/textbuch`)
tabs (issue #347), read-only, from the group's room intents via
`progress.py`. Structure after the original long-format Workbench: a
heading, a hint, one `<details>` per phase, only the current one open.
Phase 1 adds the terms' reasons and double meanings, phase 2 the interview
guide with its link to the guide page (issue #358)."""
from __future__ import annotations

import hashlib
import html
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.phases import PhaseSpec
from shared.surface import ViewIntent

from . import guide as guide_views
from . import page, progress

#: production phase id -> the section its Workbench block shows
SECTIONS = {"terms": "terms", "questions": "questions", "interviews": "interviews",
            "frame": "piece", "selection": "selection", "cards": "cards", "script": "script"}

e = html.escape


def _terms(intents, exists, text) -> str:
    terms = progress.terms_of(intents)
    line = f'<p class="wb-terms">{e(", ".join(terms))}</p>' if terms else ""
    details = "".join(
        f'<dt>{e(d["term"])}</dt>'
        + (f'<dd>{e(d["reason"])}</dd>' if d["reason"] else "")
        + (f'<dd class="zeit">{e(d["double_meaning"])}</dd>' if d["double_meaning"] else "")
        for d in progress.term_details_of(intents))
    return line + (f'<dl class="wb-begriffe">{details}</dl>' if details else "")


def _questions(intents, exists, text) -> str:
    qs = progress.questions_of(intents)
    return ('<ol class="wb-questions">' + "".join(f"<li>{e(q)}</li>" for q in qs) + "</ol>") if qs else ""


def _interviews(intents, exists, text) -> str:
    out = []
    for n, iv in enumerate(progress.interviews_of(intents), 1):
        label = progress.interview_label(iv, n, text)
        shorts = progress.short_forms(iv)
        summary = text["interview_short"].format(name=label, shorts=" · ".join(shorts)) if shorts else label
        findings = "".join(f'<li><b>{e(f["topic"])}</b> <q>{e(f["quote"])}</q></li>'
                           for f in iv["findings"] if f["topic"] or f["quote"])
        out.append(f'<details class="wb-interview"><summary>{e(summary)}</summary>'
                   f'<p>{e(iv["summary"])}</p>'
                   + (f'<ul class="wb-findings">{findings}</ul>' if findings else "")
                   + "</details>")
    return "".join(out)


def _piece(intents, exists, text) -> str:
    piece = progress.piece_of(intents)
    if not piece:
        return ""
    frame = piece.get("frame") or {}
    cast = ", ".join(c.get("name", "") for c in piece.get("cast") or [])
    scenes = "".join(f"<li>{e(s.get('title', ''))}</li>" for s in piece.get("scenes") or [])
    return (f'<h3 class="wb-piece-title">{e(piece.get("title", ""))}</h3>'
            f'<p>{e(text["place"])}: {e(frame.get("place", ""))} · '
            f'{e(text["time"])}: {e(frame.get("time", ""))}</p>'
            f'<p>{e(text["cast"])}: {e(cast)}</p>'
            + (f'<p>{e(text["scenes"])}:</p><ol class="wb-scenes">{scenes}</ol>' if scenes else ""))


def _selection(intents, exists, text) -> str:
    return ""        # no block emits the interview selection yet (spec §4.3)


def _cards(intents, exists, text) -> str:
    piece = progress.piece_of(intents)
    scenes = (piece or {}).get("scenes") or []
    items = "".join(f"<li>{e(text['card'].format(n=s.get('order'), title=s.get('title', '')))}</li>"
                    for s in scenes)
    return f'<ul class="wb-cards">{items}</ul>' if items else ""


def _script(intents, exists, text) -> str:
    files = progress.script_of(intents, exists)
    links = "".join(f'<li><a href="files/{e(f.name, quote=True)}">{e(f.name)}</a></li>' for f in files)
    return f'<ul class="wb-script">{links}</ul>' if links else ""


_RENDER = {"terms": _terms, "questions": _questions, "interviews": _interviews, "piece": _piece,
           "selection": _selection, "cards": _cards, "script": _script}


def workbench_html(group_id: str, phases: Sequence[PhaseSpec], current: str, language: str,
                   intents: Sequence[ViewIntent], exists: Callable[[str], bool],
                   guide: progress.Guide | None = None) -> str:
    """`guide` (the interview-questions block's guide, `progress.guide_of`)
    joins the questions block whenever it exists."""
    text = page.page_text(language)["workbench"]
    now = [p.id for p in phases].index(current)
    blocks = []
    for index, phase in enumerate(phases):
        section = SECTIONS.get(phase.id)
        render = _RENDER.get(section)
        body = render(intents, exists, text) if render else ""
        if section == "questions" and guide is not None:
            body += guide_views.workbench_block(guide, language)
        body = body or f'<p class="wb-empty">{e(text["empty"])}</p>'
        done = '<span class="wb-done">✓</span>' if index < now else ""
        blocks.append(
            f'<details class="wb-phase" data-phase="{index + 1}"{" open" if index == now else ""}>'
            f'<summary>{index + 1} · {e(page._title(phase.titles, language))}{done}</summary>'
            f'{body}</details>')
    return (f'<div class="wb"><h2 class="wb-title">{e(group_id)}</h2>'
            f'<p class="wb-hint">{e(text["hint"])}</p>{"".join(blocks)}</div>')


def _edit_view(text: dict, language: str, scenes: Sequence[Mapping]) -> str:
    """The script view's edit part for one language (state `script-edit-<language>`): one form per
    scene with the current text; the page script posts it as `chat/edit`, which becomes the
    group's `UserAction(kind="edit", payload={"scene", "language", "text"})`."""
    forms = []
    for scene in scenes:
        number = scene.get("id")
        if not isinstance(number, int) or isinstance(number, bool):
            continue
        current = (scene.get("text") or {}).get(language, "") if isinstance(scene.get("text"), Mapping) else ""
        forms.append(
            f'<form class="tb-edit-form" data-scene="{number}" data-language="{e(language, quote=True)}">'
            f'<label>{e(scene.get("title", ""))}'
            f'<textarea name="text" lang="{e(language, quote=True)}">{e(current)}</textarea></label>'
            f'<button type="submit">{e(text["edit_save"])}</button>'
            f'<button type="button" data-action="finalize">{e(text["edit_finalise"])}</button>'
            f'<p class="tb-edit-note" role="status" hidden></p></form>')
    if not forms:
        return ""
    return (f'<details class="tb-edit" id="tb-edit-{e(language, quote=True)}" '
            f'data-language="{e(language, quote=True)}" data-saved="{e(text["edit_saved"], quote=True)}" '
            f'data-finalised="{e(text["edit_finalised"], quote=True)}" '
            f'data-error="{e(text["edit_error"], quote=True)}">'
            f'<summary>{e(text["edit_heading"].format(language=language.upper()))}</summary>'
            f'<p class="tb-edit-hint">{e(text["edit_hint"])}</p>{"".join(forms)}</details>')


def script_html(group_id: str, language: str, intents: Sequence[ViewIntent],
                artefact_dir: Path, scenes: Sequence[Mapping] = ()) -> str:
    """`scenes` are the piece's live scenes as piece-model reports them (`id`, `order`, `title`,
    `text` per language); the edit forms are built from them, keyed by `id`."""
    text = page.page_text(language)["script"]
    files = progress.script_of(intents, lambda n: (artefact_dir / n).is_file())
    md = [f for f in files if f.format == "md"]
    chosen = next((f for f in md if f.language == language), md[0] if md else None)
    content = (f'<h2 class="tb-title">{e(text["heading"].format(title=group_id))}</h2>'
               # "#stand" opens the Workbench through the page's hash routing
               f'<p class="wege"><a href="#stand">{e(text["where_we_are"])}</a></p>')
    if chosen is None:
        content += f'<p class="tb-empty">{e(text["empty"])}</p>'
    else:
        body = page.card_markdown((artefact_dir / chosen.name).read_text(encoding="utf-8"))
        links = "".join(f'<li><a href="files/{e(f.name, quote=True)}">{e(f.name)}</a></li>'
                        for f in files)
        content += (f'<div class="tb-text">{body}</div>'
                    f'<h3>{e(text["downloads"])}</h3><ul class="tb-downloads">{links}</ul>')
        overview = ((progress.piece_of(intents) or {}).get("scenes")) or []
        if overview:
            content += (f'<h3>{e(text["scenes"])}</h3><ol class="tb-scenes">'
                        + "".join(f"<li>{e(s.get('title', ''))}</li>" for s in overview) + "</ol>")
    if scenes:
        by_order = sorted(scenes, key=lambda s: s.get("order") if isinstance(s.get("order"), int) else 0)
        content += "".join(_edit_view(text, lang, by_order)
                           for lang in sorted({f.language for f in md} | {language}
                                              | set(page.page_languages())))
    content += f'<p class="hinweis-druck leer">{e(text["print_hint"])}</p>'
    stamp = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    return f'<div class="tb" data-stempel="{stamp}">{content}</div>'
