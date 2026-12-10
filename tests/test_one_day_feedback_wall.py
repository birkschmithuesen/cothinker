from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState, keyword_slug


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def _feedback_tables(keywords: dict, posters=("01",)):
    out = []
    for nn, words in keywords.items():
        out.append(_vi(f"table:{nn}", "status", {"feedback": True, "prologue": True}))
        out.append(_vi(f"feedback:{nn}", "status", {"active": True, "round": 1, "seats": {},
                                                    "keywords": words}))
    for nn in posters:
        out.append(_vi(f"poster:{nn}", "artefact", {"artefact": f"poster-{nn}.png", "title": nn}))
    return out


def test_slug():
    assert keyword_slug("  Garden Path! ") == "garden-path"
    assert keyword_slug("Übung") == "übung"
    assert keyword_slug("Öl und Wasser") == "öl-und-wasser"
    assert keyword_slug("  Привет, мир! ") == "привет-мир"
    assert keyword_slug("日本語") == "日本語"
    assert keyword_slug("Übung") != keyword_slug("Bung")
    assert keyword_slug("***") == ""


def test_terms_links_across_tables_and_posters():
    wall = WallState(default_layout())
    state = wall.update(_feedback_tables({"01": ["Lantern", "bridge", "lantern"],
                                          "02": ["lantern", "harbour"],
                                          "03": ["Bridge"]}), now_ms=1)
    fw = state["feedback_wall"]
    assert fw["active"] is True and fw["version"] == 1 and fw["contrasts"] == []
    terms = {t["id"]: t for t in fw["terms"]}
    assert set(terms) == {"f_lantern", "f_bridge", "f_harbour"}
    assert terms["f_lantern"]["label"] == "Lantern" and terms["f_lantern"]["weight"] == 2
    assert terms["f_harbour"]["weight"] == 1 and terms["f_harbour"]["table"] == "02"
    assert terms["f_bridge"]["tables"] == ["01", "03"]
    assert all(set(t["pos"]) == {"u", "v"} for t in fw["terms"])
    assert fw["links"] == []     # similarity links stay a gate (G8)
    assert [p["table"] for p in fw["posters"]] == ["01"]
    assert fw["posters"][0]["src"] == "/wall/poster/01?v=1"
    assert all("persons" not in g and "poster" not in g for g in state["groups"])


def test_a_term_named_at_several_tables_carries_the_lowest_table():
    # The contract: "The lowest table that named it". The higher table is listed first on purpose.
    wall = WallState(default_layout())
    state = wall.update(_feedback_tables({"03": ["Bridge"], "01": ["bridge"]}), now_ms=1)
    terms = {t["id"]: t for t in state["feedback_wall"]["terms"]}
    assert terms["f_bridge"]["table"] == "01"
    assert terms["f_bridge"]["tables"] == ["01", "03"]


def test_one_keyword_at_many_tables_is_one_node_with_no_links():
    many = {f"{n:02d}": ["lantern"] for n in range(1, 6)}
    wall = WallState(default_layout())
    fw = wall.update(_feedback_tables(many, posters=()), now_ms=1)["feedback_wall"]
    assert [(t["id"], t["weight"]) for t in fw["terms"]] == [("f_lantern", 5)]
    assert fw["links"] == []


def test_group_themes_carry_over_by_matching_words():
    wall = WallState(default_layout())
    work = [_vi("terms:01", "artefact", {"terms": [{"term": "lantern", "persons": ["P1"]},
                                                   {"term": "river", "persons": ["P1"]},
                                                   {"term": "map", "persons": ["P1"]}]}),
            _vi("table:01", "status", {"sort": True}),
            _vi("themes:01", "graph", {"themes": [{"id": "01-t1", "name": "Light",
                                                   "term_ids": ["lantern", "river", "map"]}],
                                       "contrasts": []})]
    wall.update(work, now_ms=1)
    feedback = [i for i in work if i.id != "table:01"] + _feedback_tables(
        {"01": ["lantern", "river"], "02": ["Lantern", "map"]}, posters=())
    fw = wall.update(feedback, now_ms=2)["feedback_wall"]
    assert fw["themes"] == [{"id": "fb-01-t1", "name": "Light",
                             "term_ids": ["f_lantern", "f_river", "f_map"],
                             "pos": fw["themes"][0]["pos"]}]


def test_layout_is_cached_and_version_moves_only_on_change():
    wall = WallState(default_layout())
    intents = _feedback_tables({"01": ["lantern"], "02": ["lantern"]})
    first = wall.update(intents, now_ms=1)["feedback_wall"]
    again = wall.update(intents, now_ms=2)["feedback_wall"]
    assert again == first
    more = wall.update(_feedback_tables({"01": ["lantern", "map"], "02": ["lantern"]}),
                       now_ms=3)["feedback_wall"]
    assert more["version"] == 2


def test_no_feedback_mode_no_feedback_wall():
    wall = WallState(default_layout())
    assert "feedback_wall" not in wall.update([_vi("table:01", "status", {"sort": True})], now_ms=1)
