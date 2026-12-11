# CoThinker — surfaces/external_display: the theme layout of a group's cloud
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Theme anchors on an ellipse inside the group's cloud and each theme's members on a
golden-angle fan below its heading; a contrast pair is pulled apart as the widest pair.
Offsets are (du, dv) fractions of the panorama. Pure; ported from the previous wall."""
from __future__ import annotations

import math
from dataclasses import dataclass

ANCHOR_FRACTION = 0.55                # anchors on this fraction of the cloud's half-axes
MEMBER_R0_PX, MEMBER_DR_PX = 18.0, 14.0
MEMBER_TOP_GAP_PX = 28.0              # members start this far below the heading's anchor
MEMBER_FAN_X = 1.8                    # the fan is wider than tall (labels are wide)
CONTRAST_MIN_SPAN_PX = 180.0
CONTRAST_SPAN_FACTOR = 2.4
GOLDEN_ANGLE_DEG = 137.508


@dataclass(frozen=True)
class GroupLayout:
    anchors: dict          # theme id -> (du, dv)
    terms: dict            # term id -> (du, dv)


def _spiral_r(j: int) -> float:
    return MEMBER_R0_PX + MEMBER_DR_PX * math.sqrt(j)


def _spiral_px(j: int) -> tuple:
    """Member j's offset from its anchor in px: a half spiral below the anchor."""
    r = _spiral_r(j)
    a = (math.pi / 2 + math.radians(j * GOLDEN_ANGLE_DEG)) % math.pi
    return (MEMBER_FAN_X * r * math.cos(a), MEMBER_TOP_GAP_PX + r * math.sin(a))


def layout_scope(themes: list, contrasts: list, member_order: dict, *, half_u: float,
                 half_v: float, ref_w: float, ref_h: float, scale: float = 1.0) -> GroupLayout:
    n = len(themes)
    anchors: dict = {}
    for k, theme in enumerate(themes):
        th = math.radians(-90.0 + 360.0 * k / n)
        anchors[theme["id"]] = (ANCHOR_FRACTION * half_u * math.cos(th),
                                ANCHOR_FRACTION * half_v * math.sin(th))
    side_theme: dict = {}
    for c in contrasts:
        for w in (c["a"], c["b"]):
            for theme in themes:
                if w in member_order.get(theme["id"], theme.get("term_ids", [])):
                    side_theme.setdefault(w, theme["id"])
    terms: dict = {}
    r_max: dict = {}
    for theme in themes:
        tid = theme["id"]
        rest = [w for w in member_order.get(tid, theme.get("term_ids", [])) if w not in side_theme]
        ax, ay = anchors[tid]
        for j, w in enumerate(rest):
            dx, dy = _spiral_px(j)
            terms[w] = (ax + dx / ref_w * scale, ay + dy / ref_h * scale)
        r_max[tid] = max((_spiral_r(j) for j in range(len(rest))), default=MEMBER_R0_PX)
    px = lambda du, dv: (du * ref_w, dv * ref_h)  # noqa: E731
    low = (MEMBER_TOP_GAP_PX + MEMBER_R0_PX) * scale
    for c in contrasts:
        ta, tb = side_theme.get(c["a"]), side_theme.get(c["b"])
        if ta is None or tb is None:
            continue
        span = max(CONTRAST_SPAN_FACTOR * MEMBER_FAN_X * max(r_max[ta], r_max[tb]),
                   CONTRAST_MIN_SPAN_PX * MEMBER_FAN_X) * scale
        if ta == tb:
            ax, ay = px(*anchors[ta])
            ay += low
            pa, pb = (ax - span / 2, ay), (ax + span / 2, ay)
        else:
            a1, a2 = px(*anchors[ta]), px(*anchors[tb])
            d = math.dist(a1, a2)
            ux, uy = ((a1[0] - a2[0]) / d, (a1[1] - a2[1]) / d) if d else (-1.0, 0.0)
            pa = (a1[0] + ux * span / 2, a1[1] + uy * span / 2)
            pb = (a2[0] - ux * span / 2, a2[1] - uy * span / 2)
            pa = (pa[0], max(pa[1], a1[1] + low))
            pb = (pb[0], max(pb[1], a2[1] + low))
        terms[c["a"]] = (pa[0] / ref_w, pa[1] / ref_h)
        terms[c["b"]] = (pb[0] / ref_w, pb[1] / ref_h)
    return GroupLayout(anchors=anchors, terms=terms)
