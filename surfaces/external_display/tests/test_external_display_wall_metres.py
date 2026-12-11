"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_wall_metres.py

A wall's metres span its last segment, as the previous pages did (measurements §1-3): with the
reference room's numbers the front timer lands where the reference run's DOM probe saw it."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

PPM = 233.3
REFERENCE = {
    "px_per_m": PPM, "reference_h_px": 1050, "hint_t_m": 0.6,
    "walls": [{"name": "strip", "width": 284, "height": 1000},
              {"name": "front", "width": 1635, "height": 1000},
              {"name": "right", "width": 3710, "height": 1050},
              {"name": "back", "width": 1920, "height": 1000},
              {"name": "left", "width": 3500, "height": 1050}],
    "physical": {
        "front": {"segment": "front", "first_segment": "strip", "width_m": 8.23, "height_m": 4.29,
                  "shift_m": 284 / PPM},
        "right": {"segment": "right", "first_segment": "right", "width_m": 15.90, "height_m": 4.50, "shift_m": 0},
        "back": {"segment": "back", "first_segment": "back", "width_m": 8.23, "height_m": 4.29, "shift_m": 0,
                 "door": {"s0": 3.515, "s1": 4.715}},
        "left": {"segment": "left", "first_segment": "left", "width_m": 15.00, "height_m": 4.50, "shift_m": 0,
                 "stairs": {"s0": 0.0, "s1": 1.35}}},
    "timer": {"walls": ["front", "back"],
              "positions": {"front": {"s": 1.75, "t": 1.05}, "back": {"s": 1.7575, "t": 1.05}}},
}


def _boxes():
    script = (f'import {{ wallBoxes }} from "{(STATIC / "wall-metres.js").as_uri()}";'
              f"const b = wallBoxes({json.dumps(REFERENCE)});"
              "console.log(JSON.stringify({timer: b.timerBoxes, wifi: b.wifiBoxes,"
              " goodbye: b.goodbyeQrBoxes(1.4), obstacles: b.obstacleBoxes, front: b.allM.front}));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_front_timer_where_the_reference_probe_saw_it():
    # reference DOM probe at cue 5: x = 631.661, y = 244.755 (measurements §1-3)
    # mutant killed: segment_px / px_per_m with the strip subtracted (x = 408.3)
    front, back = _boxes()["timer"]
    assert front["name"] == "front"
    assert front["x"] == pytest.approx(631.66, abs=0.05)
    assert front["y"] == pytest.approx(244.76, abs=0.05)
    assert back["x"] == pytest.approx(6039.0, abs=0.05)


def test_front_wifi_plate_and_goodbye_plates():
    b = _boxes()
    # mutant killed: centre 960.0 / side 279.7 and plates 466.6 / 769.9 of the shifted mapping
    assert b["wifi"][0]["x"] == pytest.approx(1101.5, abs=0.1)
    assert b["wifi"][0]["sizePx"] == pytest.approx(238.4, abs=0.1)
    assert [g["x"] for g in b["goodbye"]] == pytest.approx([681.3, 939.6], abs=0.1)
    assert b["goodbye"][0]["sizePx"] == pytest.approx(238.4, abs=0.1)


def test_back_door_and_front_metres_table():
    b = _boxes()
    door = [o for o in b["obstacles"] if o["kind"] == "door"][0]
    assert door["x0"] == pytest.approx(5629 + 3.515 * 1920 / 8.23, abs=0.05)
    # the metres table the grid and the legend read: whole wall, no shift
    # mutant killed: width 1635 / 233.3 = 7.01 m with shiftM 1.217 (grid pitch 233.3 instead of 198.66)
    assert b["front"] == {"width": 8.23, "height": 4.29, "wall": "front"}


def test_no_page_subtracts_a_strip_shift_any_more():
    for name in ("wall-config.js", "room-grid.js", "page-layout.js"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert "shiftM" not in text and "zoneShifted" not in text, name


def test_example_front_timer_spans_the_front_segment():
    from shared import instance as instance_mod
    from surfaces.external_display.layout import load_layout
    repo = Path(__file__).resolve().parents[3]
    geometry = load_layout(instance_mod.load(repo / "instances" / "example-workshop")).page_geometry()
    script = (f'import {{ wallBoxes }} from "{(STATIC / "wall-metres.js").as_uri()}";'
              f"console.log(JSON.stringify(wallBoxes({json.dumps(geometry)}).timerBoxes[0]));")
    box = json.loads(subprocess.run(["node", "--input-type=module", "-e", script],
                                    capture_output=True, text=True, check=True).stdout)
    assert (box["x"], box["y"]) == pytest.approx((638.75, 262.5), abs=0.01)
