# CoThinker — design gate: render viewport per surface page (issue #308)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The viewport a sign-off render of an External Display page needs: the page's own canvas,
taken from the room's layout, so the picture shows the page and nothing else."""
from __future__ import annotations

from surfaces.external_display.layout import Layout


PROJECTION_VIEWPORT = (1280, 800)   # a meeting's timer or graph: a plain screen, not the panorama


def page_viewport(page: str, layout: Layout, view: str | None = None) -> tuple[int, int]:
    """(width, height) in px of the `wall` or `floor` page for this layout; `view` is the
    projection view (`graph`, `timer`) of the `wall` page, which is a screen of its own."""
    if view:
        return PROJECTION_VIEWPORT
    if page == "floor":
        floor = layout.page_geometry()["floor"]
        return round(floor["width_m"] * layout.px_per_m), round(floor["depth_m"] * layout.px_per_m)
    if page == "wall":
        return round(sum(width for _, width in layout.walls_px)), round(layout.reference_h_px)
    raise ValueError(f"unknown page {page!r}")
