"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_room_mode_cues.py"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _fade(mode) -> bool:
    script = (f'import {{ isGridFadeMode }} from "{(STATIC / "room-mode-cues.js").as_uri()}";'
              f"console.log(JSON.stringify(isGridFadeMode({json.dumps(mode)})));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script],
                                     capture_output=True, text=True, check=True).stdout)


def test_grid_fades_on_the_flag_whatever_the_label():
    assert _fade({"mode": "transition", "label_key": "room.crossing", "grid_fade": True}) is True
    assert _fade({"mode": "transition", "label_key": "room.crossing"}) is False
    assert _fade({"mode": "work", "grid_fade": True}) is False
    assert _fade(None) is False


def test_no_page_keys_the_grid_on_an_instance_label():
    # mutant killed: the label literal kept next to the flag
    for name in ("floor.js", "wall.js"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert "timeTravel" not in text and "backPresent" not in text, name
        assert "isGridFadeMode" in text, name
