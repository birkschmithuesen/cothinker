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


WALL_WINDOW = (1920, 1080)   # the reference's "full" wall shot and its room page


def wall_variants(layout: Layout) -> list[str]:
    """The wall shots the reference run made: the window, every segment, the panorama."""
    return ["full", *[w["name"] for w in layout.page_geometry()["walls"]], "panorama"]


def variant_viewport(surface: str, variant: str, layout: Layout) -> tuple[int, int, bool, str]:
    """(width, height, full_page, extra query) of one reference shot."""
    if surface == "room":
        return (*WALL_WINDOW, False, "")
    if surface == "floor":
        return (*page_viewport("floor", layout), False, "")
    if surface != "wall":
        raise ValueError(f"unknown surface {surface!r}")
    walls = layout.page_geometry()["walls"]
    if variant == "full":
        return (*WALL_WINDOW, False, "")
    if variant == "panorama":
        return (round(sum(w["width"] for w in walls)), round(max(w["height"] for w in walls)), True, "")
    for w in walls:
        if w["name"] == variant:
            return (round(w["width"]), round(w["height"]), False, f"&wall={variant}")
    raise ValueError(f"unknown wall variant {variant!r}")
