# CoThinker — surfaces/guest_view/graph_svg.py: thought map layout and SVG (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Layout and inline SVG of one table's thought map, ported from the previous
results graph; colours are CSS classes only (tokens, CSP style-src 'self')."""
from __future__ import annotations

import html
import math
import re
from typing import Callable

W, H = 640.0, 900.0           # portrait viewBox: phone first
PAD = 40.0

# ------------------------------------------------------------------ layout --
# Theme hues cycled per theme; the CSS classes tg-c0..tg-c5 carry them (no inline style: CSP style-src 'self').
N_HUES = 6
# Seat n (1..5) is drawn by the CSS class tg-seat-n (role colour from the design tokens);
# its object icon comes from the caller (icon(seat)).
SYMBOL_VISIBLE_BBOX = {0: (6, 2, 18, 22), 1: (1, 1, 22, 22.59), 2: (1.25, 1, 22.75, 23),
                       3: (4, 4, 20, 20), 4: (1, 1, 23, 23)}
SYMBOL_BOX_RATIO, SYMBOL_RIM_RATIO = 0.525, 0.06
TERM_MIN, TERM_STEP, TERM_STEPS = 32.0, 3.0, 2      # term font 30..36 units: biggest never huge
THEME_FONT, PILL_H = 30.0, 52.0
PERSON_R = 30.0
CLUSTER_GAP = 44.0
CLUSTER_W = 640.0       # target cluster width (units): ~800 wide view -> >= 13 px terms on a phone


SEAT_RE = re.compile(r"^P[1-5]$")
_UNSAFE_ICON = re.compile(r"<script|<foreignobject|javascript:|\bon[a-z]+\s*=", re.I)


def _clean(data: dict) -> dict:
    """Copy of the map data with only well-formed seats (P1..P5): the surface does not trust
    that the record was sanitised upstream."""
    def seats(ps):
        return [p for p in (ps or []) if isinstance(p, str) and SEAT_RE.match(p)]
    return {**data, "persons": seats(data.get("persons")),
            "terms": [{**t, "persons": seats(t.get("persons"))} for t in data["terms"]]}


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _font(weight) -> float:
    return TERM_MIN + TERM_STEP * min(max(float(weight) - 1.0, 0.0), TERM_STEPS)


def _text_w(label: str, size: float) -> float:
    return 0.56 * size * len(label) + 8.0


def _pill_w(name: str) -> float:
    return 0.78 * THEME_FONT * len(name) + 40.0           # Unbounded 800 is wide


def _ring(members, boxes, cw, ch):
    """Members on concentric ellipses around a (cw x ch) centre box at (0, 0), ring k holding
    6 + 4k, angles evenly from the top -- deterministic. The ellipse stays narrow (CLUSTER_W,
    phone first): terms sit above/below a wide pill rather than beside it."""
    pos = {}
    if not members:
        return pos
    maxw = max(boxes[m][0] for m in members)
    maxh = max(boxes[m][1] for m in members)
    i, k = 0, 0
    while i < len(members):
        cap = 10 + 6 * k
        ring = members[i:i + cap]
        rx = max(min(cw / 2 + maxw / 2 + 18, (CLUSTER_W - maxw) / 2), maxw * 0.6) + k * maxw * 0.3
        ry = ch / 2 + maxh * 1.2 + k * maxh * 1.8
        # start half a step off the vertical so no term sits on the pill's own axis line,
        # odd rings a further quarter step so no two rings share an angle
        off = 0.5 + (0.25 if k % 2 else 0.0)
        for j, m in enumerate(ring):
            a = -math.pi / 2 + 2 * math.pi * (j + off) / len(ring)
            pos[m] = (rx * math.cos(a), ry * math.sin(a))
        i += cap
        k += 1
    return pos


def _deoverlap(pos, boxes, fixed=(), rounds=800, gx=10.0, gy=8.0):
    """Push overlapping boxes apart, deterministic (fixed order, fixed rounds)."""
    keys = sorted(pos)
    p = {k: list(pos[k]) for k in keys}
    for _ in range(rounds):
        moved = False
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                (ax, ay), (bx, by) = p[a], p[b]
                (aw, ah), (bw, bh) = boxes[a], boxes[b]
                ox = (aw + bw) / 2 + gx - abs(ax - bx)
                oy = (ah + bh) / 2 + gy - abs(ay - by)
                if ox <= 0 or oy <= 0:
                    continue
                moved = True
                fa, fb = (0.0 if a in fixed else 1.0), (0.0 if b in fixed else 1.0)
                if fa + fb == 0:
                    fa = fb = 1.0
                s = fa + fb
                if oy < ox:
                    d = oy * (1 if ay >= by else -1) or oy
                    p[a][1] += d * fa / s
                    p[b][1] -= d * fb / s
                else:
                    d = ox * (1 if ax >= bx else -1) or ox
                    p[a][0] += d * fa / s
                    p[b][0] -= d * fb / s
        if not moved:
            break
    return {k: (v[0], v[1]) for k, v in p.items()}


def _clusters(terms, themes):
    """[(anchor id or None, [term ids])]: one per theme (first theme wins for a term in two),
    plus one neutral cluster for terms of no theme."""
    placed, out = set(), []
    known = {t["id"] for t in terms}
    for th in themes:
        members = [w for w in th["term_ids"] if w in known and w not in placed]
        placed.update(members)
        out.append((th["id"], members))
    rest = [t["id"] for t in terms if t["id"] not in placed]
    if rest:
        out.append((None, rest))
    return out


def _perimeter(n, x0, y0, x1, y1):
    """n points evenly along a rectangle's perimeter, clockwise from the top centre."""
    w, h = x1 - x0, y1 - y0
    per = 2 * (w + h)
    pts = []
    for i in range(n):
        d = (w / 2 + per * i / n) % per
        if d < w:
            pts.append((x0 + d, y0))
        elif d < w + h:
            pts.append((x1, y0 + d - w))
        elif d < 2 * w + h:
            pts.append((x1 - (d - w - h), y1))
        else:
            pts.append((x0, y1 - (d - 2 * w - h)))
    return pts


def layout(data: dict) -> dict:
    data = _clean(data)
    terms, themes = data["terms"], data["themes"]
    persons = data.get("persons") or []
    boxes = {}
    for t in terms:
        s = _font(t["weight"])
        boxes[t["id"]] = (_text_w(t["label"], s), s * 1.3)
    for th in themes:
        boxes[th["id"]] = (_pill_w(th["name"]), PILL_H + 4)
    clusters = _clusters(terms, themes)
    # 1. each cluster on its own: terms on rings around their pill (or the neutral centre)
    local, cboxes, cids = {}, {}, []
    for k, (anchor, members) in enumerate(clusters):
        cw, ch = boxes[anchor] if anchor else (24.0, 24.0)
        lp = _ring(members, boxes, cw, ch)
        lp["@c"] = (0.0, 0.0)
        bx = dict(boxes, **{"@c": (cw, ch)})
        lp = _deoverlap(lp, bx, fixed={"@c"})
        xs = [lp[m][0] - bx[m][0] / 2 for m in lp] + [lp[m][0] + bx[m][0] / 2 for m in lp]
        ys = [lp[m][1] - bx[m][1] / 2 for m in lp] + [lp[m][1] + bx[m][1] / 2 for m in lp]
        cid = f"@{k}"
        # cluster box centred on its anchor so the anchor stays the cluster's middle
        hw = max(-min(xs), max(xs)) * 2
        hh = max(-min(ys), max(ys)) * 2
        local[cid] = (anchor, lp)
        cboxes[cid] = (hw, hh)
        cids.append(cid)
    # 2. clusters in a portrait grid (1 column up to 3 clusters, else 2), rows packed by their
    # own heights, then packed apart box-wise so no two clusters touch
    n = len(cids)
    cols = 1 if n <= 3 else 2
    colw = max([cboxes[c][0] for c in cids] or [1.0])
    cpos, y, row_h = {}, 0.0, 0.0
    for k, c in enumerate(cids):
        col = k % cols
        if col == 0 and k:
            y += row_h + CLUSTER_GAP
            row_h = 0.0
        row = cids[k - col:k - col + cols]
        row_h = max(cboxes[r][1] for r in row)
        cpos[c] = ((col - (cols - 1) / 2) * (colw + CLUSTER_GAP), y + row_h / 2)
    cpos = _deoverlap(cpos, cboxes, gx=CLUSTER_GAP, gy=CLUSTER_GAP)
    pos, centres = {}, {}
    for c in cids:
        anchor, lp = local[c]
        ox, oy = cpos[c]
        for m, (x, y) in lp.items():
            if m == "@c":
                centres[anchor or "hub"] = (ox, oy)
                if anchor:
                    pos[anchor] = (ox, oy)
            else:
                pos[m] = (ox + x, oy + y)
    # 3. person symbols on an outer ring (the content box's perimeter, margin outside)
    def extent():
        return (min(pos[k][0] - boxes[k][0] / 2 for k in pos), min(pos[k][1] - boxes[k][1] / 2 for k in pos),
                max(pos[k][0] + boxes[k][0] / 2 for k in pos), max(pos[k][1] + boxes[k][1] / 2 for k in pos))
    if pos and persons:
        x0, y0, x1, y1 = extent()
        m = PERSON_R + 12
        for p, xy in zip(persons, _perimeter(len(persons), x0 - m, y0 - m, x1 + m, y1 + m)):
            pid = "pe" + p[1:]
            pos[pid] = xy
            boxes[pid] = (2 * PERSON_R, 2 * PERSON_R)
    if pos:
        x0, y0, x1, y1 = extent()
        x0, y0, x1, y1 = x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD
    else:
        x0, y0, x1, y1 = 0.0, 0.0, W, H
    hub = centres.get("hub") if themes else None
    return {"pos": pos, "boxes": boxes, "view": (x0, y0, x1 - x0, y1 - y0), "stored": False,
            "hub": hub, "clusters": clusters}


# ------------------------------------------------------------------ render --

def _f(x: float) -> str:
    return f"{x:.1f}"


_ICON_INNER = re.compile(r"<svg\b([^>]*)>(.*)</svg>", re.S)


def _symbol(seat: int, x: float, y: float, icon: Callable[[int], str | None]) -> str:
    """The wall's logged-in person symbol: a disc the CSS colours by seat class, plus the
    object icon (drawn in currentColor) centred on its visible strokes."""
    out = (f'<circle class="tg-seat tg-seat-{seat}" cx="{_f(x)}" cy="{_f(y)}" r="{_f(PERSON_R)}"/>')
    src = icon(seat)
    if not src:
        return out
    if _UNSAFE_ICON.search(src):
        return out
    mt = _ICON_INNER.search(src)
    if mt:
        attrs = re.sub(r'\s(xmlns|width|height|viewBox)="[^"]*"', "", mt.group(1)).replace("#000", "currentColor")
        inner = mt.group(2)
    else:
        attrs, inner = "", src
    inner = inner.replace("#000", "currentColor")
    bb = SYMBOL_VISIBLE_BBOX.get(seat - 1, (0, 0, 24, 24))
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    box = 2 * PERSON_R * SYMBOL_BOX_RATIO
    return out + (f'<svg class="tg-seat-icon" x="{_f(x - box / 2)}" y="{_f(y - box / 2)}" width="{_f(box)}" height="{_f(box)}" '
                  f'viewBox="{cx - 12:g} {cy - 12:g} 24 24"{attrs}>{inner}</svg>')


def render_svg(data: dict, title: str, icon: Callable[[int], str | None]) -> str:
    """Inline SVG, no inline style (CSP style-src 'self'): classes only, styled by results.css.
    Paint order: person lines, theme lines, then pills/labels (labels carry a dark halo)."""
    data = _clean(data)
    lay = layout(data)
    pos, boxes = lay["pos"], lay["boxes"]
    x0, y0, vw, vh = lay["view"]
    theme_of, hue = {}, {}
    for k, th in enumerate(data["themes"]):
        hue[th["id"]] = k % N_HUES
        for w in th["term_ids"]:
            theme_of.setdefault(w, th["id"])
    pedges, edges, nodes = [], [], []
    hub = lay["hub"]
    for t in data["terms"]:
        x, y = pos[t["id"]]
        th = theme_of.get(t["id"])
        if th:
            tx, ty = pos[th]
            edges.append(f'<line class="tg-edge tg-c{hue[th]}" data-a="{_e(t["id"])}" data-b="{_e(th)}" '
                         f'x1="{_f(x)}" y1="{_f(y)}" x2="{_f(tx)}" y2="{_f(ty)}"/>')
        elif hub:
            edges.append(f'<line class="tg-edge tg-edge-hub" data-a="{_e(t["id"])}" data-b="hub" '
                         f'x1="{_f(x)}" y1="{_f(y)}" x2="{_f(hub[0])}" y2="{_f(hub[1])}"/>')
        for p in t.get("persons") or []:
            pid = "pe" + p[1:]
            if pid in pos:
                px, py = pos[pid]
                pedges.append(f'<line class="tg-edge tg-edge-person tg-seat-{_e(p[1:])}" data-a="{_e(pid)}" data-b="{_e(t["id"])}" '
                              f'x1="{_f(px)}" y1="{_f(py)}" x2="{_f(x)}" y2="{_f(y)}"/>')
    for th in data["themes"]:
        x, y = pos[th["id"]]
        w, h = boxes[th["id"]][0], PILL_H
        nodes.append(f'<g class="tg-node tg-theme tg-c{hue[th["id"]]}" data-id="{_e(th["id"])}" tabindex="0">'
                     f'<rect x="{_f(x - w / 2)}" y="{_f(y - h / 2)}" width="{_f(w)}" height="{_f(h)}" rx="{_f(h / 2)}"/>'
                     f'<text x="{_f(x)}" y="{_f(y)}" font-size="{_f(THEME_FONT)}">{html.escape(th["name"])}</text></g>')
    for t in data["terms"]:
        x, y = pos[t["id"]]
        s = _font(t["weight"])
        th = theme_of.get(t["id"])
        cls = f" tg-c{hue[th]}" if th else ""
        nodes.append(f'<g class="tg-node tg-term{cls}" data-id="{_e(t["id"])}" tabindex="0">'
                     f'<text x="{_f(x)}" y="{_f(y)}" font-size="{_f(s)}">{html.escape(t["label"])}</text></g>')
    for p in data.get("persons") or []:
        pid = "pe" + p[1:]
        if pid in pos:
            x, y = pos[pid]
            nodes.append(f'<g class="tg-node tg-person" data-id="{_e(pid)}" tabindex="0">{_symbol(int(p[1:]), x, y, icon)}</g>')
    hubdot = f'<circle class="tg-hub" cx="{_f(hub[0])}" cy="{_f(hub[1])}" r="8"/>' if hub else ""
    return (f'<svg class="tg-svg" id="tg-svg" xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-label="{html.escape(title)}" viewBox="{_f(x0)} {_f(y0)} {_f(vw)} {_f(vh)}" '
            f'data-view="{_f(x0)} {_f(y0)} {_f(vw)} {_f(vh)}" preserveAspectRatio="xMidYMid meet">'
            f'<g class="tg-edges">{"".join(pedges)}{"".join(edges)}</g>{hubdot}'
            f'<g class="tg-nodes">{"".join(nodes)}</g></svg>')
