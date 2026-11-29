# CoThinker — surfaces/guest_view/app.py: read-only guest results view
# (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The guest view (issue #111): a read-only surface that renders only what
the operator has released through the `release` block (issue #102). A
withdrawn or not-yet-released artefact never reaches the guest; both
render the same empty placeholder. There is nothing for a guest to act
on here -- `GuestViewSurface.actions()` always yields nothing, ported
from the previous standalone results page, read-only by design.

A surface never imports a block's package (see
`tests/test_import_boundaries.py`) -- it only reads the `ViewIntent`
payload shape the `release` block documents, never the block itself.
"""
from __future__ import annotations

from typing import Iterator, Optional, Sequence

from shared.surface import UserAction, ViewIntent

RELEASE_BLOCK_ID = "release"

EMPTY_HTML = (
    '<main class="guest-view guest-view--empty">\n'
    '<p>Nothing has been released yet.</p>\n'
    '</main>\n'
)


def latest_released(intents: Sequence[ViewIntent]) -> Optional[dict]:
    """The most recent `artefact` intent payload's `released` record put by
    the `release` block, or None if it has never put one."""
    for intent in reversed(intents):
        if intent.block == RELEASE_BLOCK_ID and intent.kind == "artefact":
            return intent.payload.get("released")
    return None


def _is_released(released: Optional[dict]) -> bool:
    return released is not None and released.get("withdrawn_at") is None


def render_released(released: Optional[dict]) -> str:
    if not _is_released(released):
        return EMPTY_HTML
    return (
        '<main class="guest-view guest-view--released">\n'
        f'<p class="guest-view-version">{released["version"]}</p>\n'
        f'<blockquote class="guest-view-quote">{released["quote"]}</blockquote>\n'
        f'<p class="guest-view-prologue">{released["prologue"]}</p>\n'
        '</main>\n'
    )


def render_page(intents: Sequence[ViewIntent]) -> str:
    return render_released(latest_released(intents))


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
