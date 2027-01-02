from __future__ import annotations

import json
from pathlib import Path

from shared import instance as instance_mod
from surfaces.inscribe_workshop.seats import load_seat_roles

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-workshop"


def _instance():
    return instance_mod.load(EXAMPLE)


def test_example_roles_fill_all_five_seats_with_invented_names():
    roles = load_seat_roles(_instance(), "en")
    assert sorted(roles) == [1, 2, 3, 4, 5]
    for seat, role in roles.items():
        assert role["given"] and role["short"] and role["object"], seat
    assert len({r["given"] for r in roles.values()}) == 5


def test_example_ships_no_object_icon_mapping_without_icon_files():
    # the example instance stays plain: a mapping would name icon files it does not ship
    assert not (EXAMPLE / "content" / "object_icons.json").exists()
    assert not (EXAMPLE / "content" / "external-display" / "icons").exists()


def test_intro_round_config_carries_the_same_roster_as_the_content_file():
    inst = _instance()
    content = json.loads(inst.content("roles.en.json").read_text(encoding="utf-8"))["roles"]
    cfg = inst.plugin_config("intro-round")
    assert cfg["persons"] == ["P1", "P2", "P3", "P4", "P5"]    # one per seat, in seat order
    assert cfg["roles"] == content
    assert set(cfg["icons"]) == {r["object"] for r in cfg["roles"]}
    for role in cfg["roles"]:           # what the role cards and the introduction round show
        assert role["bio"] and role["story"] and role["points"]


def test_interview_round_config_has_roster_deck_and_start_lock():
    inst = _instance()
    cfg = inst.plugin_config("interview-round")
    assert [r["seat_order"] for r in cfg["roles"]] == [1, 2, 3, 4, 5]
    assert cfg["language"] == "en" and cfg["start_from_desk"] is True
    assert cfg["questions"]["sets"] and cfg["questions"]["language"] == "en"
