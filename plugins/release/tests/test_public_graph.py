"""The public thought-map graph of a released table (issue #381): only term
labels, theme names and anonymous seats P1..P5 (port of the data part of the
previous implementation's results graph)."""
from __future__ import annotations

from plugins.release.public_graph import MAX_TERMS, public_graph


def _w(word, persons=(), mentions=1):
    return {"word": word, "persons": list(persons), "mentions": mentions}


def test_terms_carry_label_weight_and_seats():
    g = public_graph({"words": [_w("Lantern", ["P1", "P3"], 3)], "themes": None})
    assert [(t["label"], t["weight"], t["persons"]) for t in g["terms"]] == [("Lantern", 3, ["P1", "P3"])]


def test_seat_names_never_reach_the_graph():
    g = public_graph({"words": [_w("Lantern", ["Ada", "P2", "P9"])], "themes": None})
    assert g["terms"][0]["persons"] == ["P2"]
    assert g["persons"] == ["P2"]


def test_label_with_a_placeholder_is_dropped():
    g = public_graph({"words": [_w("ask P3 later"), _w("Bell")], "themes": None})
    assert [t["label"] for t in g["terms"]] == ["Bell"]


def test_labels_are_deduplicated_by_casefold_first_wins():
    g = public_graph({"words": [_w("Bell", mentions=2), _w("bell", mentions=5)], "themes": None})
    assert [(t["label"], t["weight"]) for t in g["terms"]] == [("Bell", 2)]


def test_labels_collapse_whitespace_and_cap_at_48():
    g = public_graph({"words": [_w("  a   b  "), _w("x" * 60)], "themes": None})
    assert [t["label"] for t in g["terms"]] == ["a b", "x" * 48]


def test_at_most_sixty_terms():
    g = public_graph({"words": [_w(f"term {i}") for i in range(MAX_TERMS + 5)], "themes": None})
    assert len(g["terms"]) == MAX_TERMS == 60


def test_theme_members_join_by_id_or_by_label():
    words = [_w("Lantern"), _w("Bell")]
    first = public_graph({"words": words, "themes": None})["terms"]
    themes = {"themes": [{"id": "a", "name": "Light", "term_ids": [first[0]["id"]]},
                         {"id": "b", "name": "Sound", "term_ids": ["BELL"]}]}
    g = public_graph({"words": words, "themes": themes})
    assert [(t["name"], t["term_ids"]) for t in g["themes"]] == [
        ("Light", [first[0]["id"]]), ("Sound", [first[1]["id"]])]


def test_theme_without_a_name_is_dropped():
    g = public_graph({"words": [_w("Bell")], "themes": {"themes": [{"id": "a", "name": " ", "term_ids": []}]}})
    assert g["themes"] == []


def test_no_input_is_an_empty_graph():
    assert public_graph(None) == {"terms": [], "themes": [], "persons": []}
