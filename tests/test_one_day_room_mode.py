# tests/test_one_day_room_mode.py
"""Transitions at cues 2, 4, 7 take their colour from the design tokens and their key from
the instance layout's cue table (issue #344)."""
from __future__ import annotations

from pathlib import Path

from shared.instance import load as load_instance
from shared.surface import ViewIntent
from surfaces.external_display import display as display_mod
from surfaces.external_display.layout import Layout, load_layout
from surfaces.external_display.render import room_mode

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def _bar(current: str) -> ViewIntent:
    return ViewIntent(id="phase:bar", block="x", kind="status", audience="room",
                      payload={"current": current, "phases": [{"id": p} for p in PHASES]})


def test_colour_token_resolves_through_the_colour_map():
    layout = Layout.from_dict({**_minimal(), "cues": {"2": {"room_mode": {
        "label_key": "room.crossing", "colour_token": "transition-1"}}}})
    got = room_mode([_bar("2")], layout, {"transition-1": "#010203"})
    # cue 2 is the example layout's grid_hidden milestone, so the transition also fades the grid
    assert got == {"mode": "transition", "label_key": "room.crossing", "colour": "#010203",
                   "grid_fade": True}


def test_grid_fade_is_only_set_at_the_grid_hidden_milestone():
    layout = Layout.from_dict({**_minimal(), "cues": {"4": {"room_mode": {
        "label_key": "room.crossing", "colour_token": "transition-1"}}}})
    got = room_mode([_bar("4")], layout, {"transition-1": "#010203"})
    assert got == {"mode": "transition", "label_key": "room.crossing", "colour": "#010203"}


def test_a_literal_colour_still_wins_and_no_map_means_no_colour():
    layout = Layout.from_dict({**_minimal(), "cues": {"2": {"room_mode": {
        "label_key": "room.crossing", "colour": "#0a0b0c", "colour_token": "transition-1"}}}})
    assert room_mode([_bar("2")], layout, {"transition-1": "#010203"})["colour"] == "#0a0b0c"
    bare = Layout.from_dict({**_minimal(), "cues": {"2": {"room_mode": {
        "label_key": "room.crossing", "colour_token": "transition-1"}}}})
    assert room_mode([_bar("2")], bare)["colour"] is None


def test_token_colours_carry_the_three_transition_tokens():
    colours = display_mod.token_colours(None)
    assert {"transition-1", "transition-2", "transition-3"} <= set(colours)
    assert all(v.startswith("#") for v in colours.values())


def test_example_instance_transitions_at_cues_2_4_7():
    instance = load_instance(EXAMPLE)
    layout = load_layout(instance)
    colours = display_mod.token_colours(instance)
    want = {"2": ("room.crossing", colours["transition-1"]),
            "4": ("room.envision", colours["transition-2"]),
            "7": ("room.return", colours["transition-3"])}
    for cue in PHASES:
        got = room_mode([_bar(cue)], layout, colours)
        if cue in want:
            assert (got["mode"], got["label_key"], got["colour"]) == ("transition", *want[cue]), cue
        else:
            assert got["mode"] == "work", cue


def _minimal() -> dict:
    """The example layout as a dict; each test replaces its `cues`."""
    import json
    return json.loads((EXAMPLE / "content" / "external-display" / "layout.json")
                      .read_text(encoding="utf-8"))


def test_token_colours_for_an_instance_without_root_are_the_defaults():
    class _NoRoot:
        pass

    assert "transition-1" in display_mod.token_colours(_NoRoot())
