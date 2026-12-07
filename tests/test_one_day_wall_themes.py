from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def _terms(*labels):
    return _vi("terms:01", "artefact", {"terms": [
        {"term": t, "persons": ["P1"], "mentions": 1} for t in labels]})


def _table(**kw):
    return _vi("table:01", "status", {"sort": True, **kw})


THEMES = {"themes": [{"id": "01-t1", "name": "Light", "term_ids": ["lantern", "river"]},
                     {"id": "01-t2", "name": "Ways", "term_ids": ["bridge", "ghost"]}],
          "contrasts": [{"a": "lantern", "b": "bridge", "evidence_a": "e", "evidence_b": "f"},
                        {"a": "lantern", "b": "ghost", "evidence_a": "e", "evidence_b": "g"}],
          "at_ms": 1}


def _group(state):
    return next(g for g in state["groups"] if g["table"] == "01")


def test_themes_map_to_wall_term_ids_with_a_position():
    wall = WallState(default_layout())
    state = wall.update([_terms("lantern", "river", "bridge"), _table(),
                         _vi("themes:01", "graph", THEMES)], now_ms=1)
    g = _group(state)
    by_label = {t["label"]: t["id"] for t in state["terms"]}
    assert [th["id"] for th in g["themes"]] == ["01-t1", "01-t2"]
    assert g["themes"][0]["term_ids"] == [by_label["lantern"], by_label["river"]]
    assert g["themes"][1]["term_ids"] == [by_label["bridge"]]            # "ghost" is not on the wall
    assert all(set(th["pos"]) == {"u", "v"} for th in g["themes"])
    assert g["theme_contrasts"] == [{"a": by_label["lantern"], "b": by_label["bridge"]}]
    assert g["themes_version"] == 1


def test_version_is_stable_until_the_theme_set_changes():
    wall = WallState(default_layout())
    base = [_terms("lantern", "river", "bridge"), _table()]
    wall.update(base + [_vi("themes:01", "graph", THEMES)], now_ms=1)
    again = wall.update(base + [_vi("themes:01", "graph", THEMES)], now_ms=2)
    assert _group(again)["themes_version"] == 1
    renamed = {**THEMES, "themes": [{**THEMES["themes"][0], "name": "Lights"}, THEMES["themes"][1]]}
    assert _group(wall.update(base + [_vi("themes:01", "graph", renamed)], now_ms=3))["themes_version"] == 2


def test_no_themes_intent_no_keys_and_a_theme_without_wall_terms_is_dropped():
    wall = WallState(default_layout())
    g = _group(wall.update([_terms("lantern"), _table()], now_ms=1))
    assert "themes" not in g and "theme_contrasts" not in g and "themes_version" not in g
    only_ghost = {"themes": [{"id": "x", "name": "Nothing", "term_ids": ["ghost"]}], "contrasts": []}
    g = _group(wall.update([_terms("lantern"), _table(), _vi("themes:01", "graph", only_ghost)],
                           now_ms=2))
    assert g["themes"] == [] and g["themes_version"] == 0


def test_malformed_payload_reads_as_no_themes():
    wall = WallState(default_layout())
    g = _group(wall.update([_terms("lantern"), _table(), _vi("themes:01", "graph", "junk")], now_ms=1))
    assert g["themes"] == [] and g["theme_contrasts"] == []


def test_a_theme_member_over_the_term_cap_is_not_in_a_theme_and_a_theme_of_such_members_is_dropped():
    from surfaces.external_display.layout import GROUP_TERM_CAP
    labels = [f"word{i:02d}" for i in range(GROUP_TERM_CAP + 1)]
    wall = WallState(default_layout())
    plain = wall.update([_terms(*labels), _table()], now_ms=1)
    (queued,) = [t["label"] for t in plain["terms"] if t["slot"] is None]   # the one over the cap
    assert _group(plain)["over_cap"] == 1
    kept = labels[0] if labels[0] != queued else labels[1]
    themes = {"themes": [{"id": "01-a", "name": "Mixed", "term_ids": [kept, queued]},
                         {"id": "01-b", "name": "Queued only", "term_ids": [queued]}],
              "contrasts": [{"a": kept, "b": queued}]}
    state = wall.update([_terms(*labels), _table(), _vi("themes:01", "graph", themes)], now_ms=2)
    g = _group(state)
    by_label = {t["label"]: t["id"] for t in state["terms"]}
    assert [th["id"] for th in g["themes"]] == ["01-a"]                # "01-b" has no shown member
    assert g["themes"][0]["term_ids"] == [by_label[kept]]
    assert g["theme_contrasts"] == []


def test_circular_mean_wraps_around_the_strip_edge():
    from surfaces.external_display.render import _circular_mean_u
    assert min(_circular_mean_u([0.98, 0.02]), 1.0 - _circular_mean_u([0.98, 0.02])) < 1e-6
    assert abs(_circular_mean_u([0.1, 0.3]) - 0.2) < 1e-9
    assert _circular_mean_u([]) == 0.0
    assert _circular_mean_u([0.25, 0.75]) == 0.25            # opposite: falls back to the first


def test_a_theme_sits_at_the_mean_of_its_members():
    wall = WallState(default_layout())
    state = wall.update([_terms("lantern", "river", "bridge"), _table(),
                         _vi("themes:01", "graph", THEMES)], now_ms=1)
    by_label = {t["label"]: t for t in state["terms"]}
    members = [by_label["lantern"]["pos"], by_label["river"]["pos"]]
    pos = _group(state)["themes"][0]["pos"]
    assert pos["v"] == round(sum(m["v"] for m in members) / 2, 6)
    assert pos["v"] != 0.0
    from surfaces.external_display.render import _circular_mean_u
    assert pos["u"] == round(_circular_mean_u([m["u"] for m in members]), 6)
    single = _group(state)["themes"][1]["pos"]               # one member: its own position
    assert single == {"u": round(by_label["bridge"]["pos"]["u"], 6),
                      "v": round(by_label["bridge"]["pos"]["v"], 6)}
