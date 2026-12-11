"""Old | new sheets per surface, checkpoint and view: generic, for every design-gate chain (#382)."""
from __future__ import annotations

import json

from PIL import Image

from tools.design_gate import sheets


def _png(path, size, colour):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, colour).save(path)
    return path


def test_side_by_side_puts_old_left_new_right_at_one_height(tmp_path):
    old = _png(tmp_path / "o.png", (200, 100), "red")
    new = _png(tmp_path / "n.png", (400, 400), "blue")
    im = Image.open(sheets.side_by_side(old, new, tmp_path / "s.png", "wall 5 front")).convert("RGB")
    # mutant killed: new image not scaled to the old one's height (or the sides swapped)
    assert im.height == sheets.SHEET_HEADER_PX + 100
    assert im.getpixel((10, sheets.SHEET_HEADER_PX + 50)) == (255, 0, 0)
    assert im.getpixel((im.width - 10, sheets.SHEET_HEADER_PX + 50)) == (0, 0, 255)


def test_side_by_side_stacks_a_panorama(tmp_path):
    old = _png(tmp_path / "o.png", (11049, 300), "red")
    new = _png(tmp_path / "n.png", (10800, 300), "blue")
    im = Image.open(sheets.side_by_side(old, new, tmp_path / "s.png", "panorama")).convert("RGB")
    # mutant killed: a 21 000 px wide sheet nobody can read
    assert im.width == 10800
    assert im.getpixel((10, sheets.SHEET_HEADER_PX + 10)) == (255, 0, 0)
    assert im.getpixel((10, im.height - 10)) == (0, 0, 255)


def _run(tmp_path, name, views, colour):
    root = tmp_path / name
    rows = []
    for surface, cp, view in views:
        _png(sheets.view_path(root, surface, cp, view), (40, 20), colour)
        rows.append({"surface": surface, "state": cp, "variant": view,
                     "png": f"{surface}/{cp}__{view}.png"})
    (root / "manifest.json").write_text(json.dumps({"states": rows}), encoding="utf-8")
    return root


def test_pairing_lists_every_missing_side_and_a_diff_ratio(tmp_path):
    views = [("wall", "5", "front"), ("floor", "5-nach-12", "full"), ("room", "9", "full"),
             ("phone", "5", "seat1")]
    old = _run(tmp_path, "old", views, "red")
    new = _run(tmp_path, "new", views[:2], "red")
    wanted = sheets.views_from_manifest(old, ("wall", "floor", "room"))
    assert wanted == views[:3]                    # manifest order, other surfaces left out
    assert sheets.manifest_checkpoints(old) == ["5", "5-nach-12", "9"]
    result = sheets.pair_renders(old, new, tmp_path / "out", wanted)
    assert [(p["surface"], p["checkpoint"], p["view"]) for p in result["pairs"]] == views[:2]
    assert result["pairs"][0]["diff_ratio"] == 0.0           # same size, same pixels
    # mutant killed: a view without its partner silently dropped
    assert result["missing"] == [{"surface": "room", "checkpoint": "9", "view": "full", "side": "new"}]
    assert (tmp_path / "out" / "wall-5-front.png").is_file()
    assert json.loads((tmp_path / "out" / "pairs.json").read_text(encoding="utf-8")) == result
    assert sheets.sheet_exit_code(result, ("wall", "floor", "room")) == 1
    assert sheets.sheet_exit_code(result, ("wall", "floor")) == 0


def test_different_sizes_have_no_diff_ratio(tmp_path):
    old = _run(tmp_path, "old", [("wall", "0", "full")], "red")
    new = tmp_path / "new"
    _png(sheets.view_path(new, "wall", "0", "full"), (80, 40), "red")
    result = sheets.pair_renders(old, new, tmp_path / "out", [("wall", "0", "full")])
    assert result["pairs"][0]["diff_ratio"] is None
