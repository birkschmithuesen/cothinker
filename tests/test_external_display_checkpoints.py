"""Every checkpoint of the reference run has a wall, floor and room state (#382)."""
from __future__ import annotations

import tomllib
from pathlib import Path

from shared.instance import load as load_instance
from surfaces.external_display import __main__ as launcher

REPO = Path(__file__).resolve().parents[1]
CHECKPOINTS = ["0", "0b-open", "0b-login", "0b", "1", "1b", "1b-speak-P1", "1b-speak-P2",
               "1b-speak-P3", "1b-speak-P4", "1b-speak-P5", "2", "3", "3-ask", "3-picked",
               "3-answer", "3-listen", "3-terms", "4", "5", "5-nach-12", "6", "6-fertig", "7",
               "8", "8-queue", "8-graph", "9"]


def test_states_cover_every_checkpoint_on_every_page():
    states = tomllib.loads((REPO / "surfaces/external_display/states.toml").read_text("utf-8"))
    # mutant killed: one state per cue (the sub-states never rendered)
    assert list(launcher.CHECKPOINTS) == CHECKPOINTS
    for cp in CHECKPOINTS:
        for page in ("wall", "floor", "room"):
            assert states["setup"][f"{page}-{cp}"] == {"page": page, "checkpoint": cp}
    assert set(states["states"]) == set(states["setup"]) == launcher.servable_states()


def _built(state, tmp_path):
    example = load_instance(REPO / "instances" / "example-workshop")
    runtime, shown = launcher.build(state, example, tmp_path / state)
    try:
        return shown.wall_state(), shown.floor_seats(), shown.seat_qr_gate()
    finally:
        runtime.stop()


def test_sub_states_differ_where_the_reference_differs(tmp_path):
    open_, _, gate = _built("wall-0b-open", tmp_path)
    assert gate["state"] == "open" and not any(g.get("persons") for g in open_["groups"])
    p3, _, _ = _built("wall-1b-speak-P3", tmp_path)
    assert [g["speaking_person"] for g in p3["groups"]] == ["P3", None, None]
    ask, _, _ = _built("wall-3-ask", tmp_path)
    terms, _, _ = _built("wall-3-terms", tmp_path)
    assert 0 < len(ask["terms"]) < len(terms["terms"])
    six, _, _ = _built("wall-6", tmp_path)
    done, _, _ = _built("wall-6-fertig", tmp_path)
    assert not any(g.get("poster") for g in six["groups"]) and any(g.get("poster") for g in done["groups"])
    eight, _, _ = _built("wall-8", tmp_path)
    queue, _, _ = _built("wall-8-queue", tmp_path)
    graph, _, _ = _built("wall-8-graph", tmp_path)
    assert "speak_queue" not in eight and "speak_queue" in queue
    assert not eight["feedback_wall"]["terms"] and graph["feedback_wall"]["terms"]
