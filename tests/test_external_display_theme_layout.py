"""The previous theme layout, ported (measurements E-1). The golden numbers were computed by
running the previous implementation's `layout_scope` on the same input."""
from __future__ import annotations

import pytest

from shared.surface import ViewIntent
from surfaces.external_display import layout as lay
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState
from surfaces.external_display.theme_layout import layout_scope

THEMES = [{"id": "a", "name": "A", "term_ids": ["w1", "w2", "w3"]},
          {"id": "b", "name": "B", "term_ids": ["w4", "w5"]}]


def test_layout_scope_matches_the_previous_implementation():
    got = layout_scope(THEMES, [{"a": "w3", "b": "w5"}], {t["id"]: t["term_ids"] for t in THEMES},
                       half_u=0.02, half_v=0.2, ref_w=11049, ref_h=1050)
    assert got.anchors["a"] == pytest.approx((0.0, -0.11), abs=1e-6)
    assert got.anchors["b"] == pytest.approx((0.0, 0.11), abs=1e-6)
    want = {"w1": (0.0, -0.06619), "w2": (0.003521, -0.060861), "w3": (0.0, -0.06619),
            "w4": (0.0, 0.15381), "w5": (0.0, 0.264286)}
    for wid, pos in want.items():
        assert got.terms[wid] == pytest.approx(pos, abs=1e-6), wid


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def test_wall_state_places_anchors_and_members_by_the_theme_layout():
    layout = default_layout()
    wall = WallState(layout)
    words = ["lantern", "river", "bridge", "garden"]
    intents = [_vi("terms:01", "artefact", {"terms": [{"term": w, "persons": [], "mentions": 1} for w in words]}),
               _vi("themes:01", "graph", {"themes": [
                   {"id": "t1", "name": "Light", "term_ids": ["lantern", "river"]},
                   {"id": "t2", "name": "Ways", "term_ids": ["bridge", "garden"]}], "contrasts": []})]
    state = wall.update(intents, now_ms=1)
    group = state["groups"][0]
    gu = group["pos"]["u"]
    wid = {t["label"]: t["id"] for t in state["terms"]}          # ids by words, order-free
    order = {"t1": [wid["lantern"], wid["river"]], "t2": [wid["bridge"], wid["garden"]]}
    expected = layout_scope(
        [{"id": "t1", "term_ids": order["t1"]}, {"id": "t2", "term_ids": order["t2"]}], [], order,
        half_u=lay.cloud_half_u(), half_v=lay.CLOUD_HALF_V,
        ref_w=layout.reference_w_px, ref_h=layout.reference_h_px)
    t1 = group["themes"][0]
    du, dv = expected.anchors["t1"]
    # mutant killed: the anchor at the members' mean position
    assert (t1["pos"]["u"], t1["pos"]["v"]) == pytest.approx(((gu + du) % 1.0, lay.GROUP_V + dv), abs=1e-6)
    lantern = next(t for t in state["terms"] if t["label"] == "lantern")
    du, dv = expected.terms[wid["lantern"]]
    # mutant killed: themed terms left on their slot spiral
    assert (lantern["pos"]["u"], lantern["pos"]["v"]) == pytest.approx(
        ((gu + du) % 1.0, lay.GROUP_V + dv), abs=1e-6)
