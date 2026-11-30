# CoThinker — surfaces/guest_view/app.py: read-only guest results view
# (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The guest view (issue #111, issue #111 follow-up): a read-only surface
that renders only what the operator has released through the `release`
block (issue #102). A withdrawn or not-yet-released table never reaches
the guest. There is nothing for a guest to act on here --
`GuestViewSurface.actions()` always yields nothing, ported from the
previous standalone results page, read-only by design.

The `release` block now keeps one record per table (its own `ViewIntent`
per table, `id=f"release:{table}"`), so this surface renders a poster
grid across every currently published table -- `released_tables`
collects the latest `artefact` intent payload for each table, drops any
table whose latest record is withdrawn, and sorts the rest by table id.
`render_index` is the carousel/grid page (ported from the previous
one-day application's `render_list_page`/`render_entry`, closing
screen); `render_story` is one table's story, forced open, for
design-review fixtures that show the overlay content directly rather
than relying on the tap gesture `static/guest_view.js` wires up.

A surface never imports a block's package (see
`tests/test_import_boundaries.py`) -- it only reads the `ViewIntent`
payload shape the `release` block documents, never the block itself.
"""
from __future__ import annotations

from typing import Iterator, Mapping, Sequence

from shared.surface import UserAction, ViewIntent

RELEASE_BLOCK_ID = "release"

CLOSING_TITLE = "Danke! Das ist entstanden."
CLOSING_TASK = "Tippe auf ein Plakat für die ganze Geschichte."
STORY_HEADING = "Prolog"
POSTER_PENDING = "Plakat kommt noch"
BACK_LABEL = "Zurück"

EMPTY_HTML = (
    '<main class="guest-view guest-view--empty">\n'
    '<p>Nothing has been released yet.</p>\n'
    '</main>\n'
)


def released_tables(intents: Sequence[ViewIntent]) -> list[dict]:
    """Every currently published table's released record: the latest
    `artefact` intent payload the `release` block put for each table,
    dropping any table whose latest record has been withdrawn, sorted by
    table id."""
    latest: dict[str, dict] = {}
    for intent in intents:
        if intent.block != RELEASE_BLOCK_ID or intent.kind != "artefact":
            continue
        released = intent.payload.get("released")
        table = released.get("table") if released else None
        if table is not None:
            latest[table] = released
    return sorted((r for r in latest.values() if _is_released(r)), key=lambda r: r["table"])


def _is_released(released: Mapping) -> bool:
    return released.get("withdrawn_at") is None


def _table_label(nn: str) -> str:
    return f"Tisch {nn}"


def render_entry(table: Mapping, *, open: bool = False) -> str:
    """One `<article>` per table (ported from the previous one-day
    application's `render_entry`): the poster figure and caption always
    visible, the `.app-story` div hidden by CSS until tapped -- `open`
    forces it open instead, for a design-review fixture of one table's
    story content."""
    nn = table["table"]
    poster = table.get("poster") or {}
    artefact = poster.get("artefact")
    title = poster.get("title") or ""
    cls = "app-entry app-open" if open else "app-entry"
    parts = [f'<article class="{cls}" data-table="{nn}">', '  <figure class="app-poster">']
    if artefact:
        alt = title or _table_label(nn)
        parts.append(f'    <img class="app-poster-img" src="{artefact}" alt="{alt}" loading="lazy">')
    else:
        parts.append(f'    <div class="app-poster-placeholder" role="img" aria-label="{POSTER_PENDING}"></div>')
    parts.append('  </figure>')
    cap = [f'<span class="app-card-table">{_table_label(nn)}</span>']
    if title:
        cap.append(f'<span class="app-card-title">{title}</span>')
    parts.append(f'  <figcaption class="app-card-cap">{"".join(cap)}</figcaption>')
    parts.append('  <div class="app-story">')
    parts.append(f'    <p class="app-story-kicker">{_table_label(nn)}</p>')
    parts.append(f'    <h2 class="app-story-heading">{STORY_HEADING}</h2>')
    parts.append(f'    <p class="app-narration">{table["prologue"]}</p>')
    parts.append(f'    <blockquote class="app-quote">{table["quote"]}</blockquote>')
    parts.append(f'    <button type="button" class="app-back" data-action="back">{BACK_LABEL}</button>')
    parts.append('  </div>')
    parts.append('</article>')
    return "\n".join(parts)


def render_index(tables: Sequence[Mapping]) -> str:
    """The closing screen's poster carousel (ported from the previous
    one-day application's `render_list_page`): a header, then one entry
    per currently published table. No published table at all -> the same
    empty placeholder as a withdrawn or never-released result."""
    if not tables:
        return EMPTY_HTML
    entries = "\n".join(render_entry(t) for t in tables)
    return (
        '<header class="app-header">\n'
        f'<h1 class="app-title">{CLOSING_TITLE}</h1>\n'
        f'<p class="app-task">{CLOSING_TASK}</p>\n'
        '</header>\n'
        '<main class="guest-view guest-view--index" id="entries" data-mode="list">\n'
        f'{entries}\n'
        '</main>\n'
    )


def render_story(table: Mapping) -> str:
    """One table's story, forced open -- the overlay `render_entry`
    opens on tap, rendered directly for a design-review fixture."""
    return (
        '<main class="guest-view guest-view--story" id="entries" data-mode="list">\n'
        f'{render_entry(table, open=True)}\n'
        '</main>\n'
    )


def render_page(intents: Sequence[ViewIntent]) -> str:
    return render_index(released_tables(intents))


class GuestViewSurface:
    """A `Surface` (ADR 0006) over the current `IntentBoard`. Read-only:
    `actions()` always yields nothing, since a guest has nothing to act
    on here."""

    name = "guest_view"
    kinds = frozenset({"artefact"})

    def render(self, intents: Sequence[ViewIntent]) -> str:
        return render_page(intents)

    def actions(self) -> Iterator[UserAction]:
        return iter(())


def make_surface() -> GuestViewSurface:
    return GuestViewSurface()
