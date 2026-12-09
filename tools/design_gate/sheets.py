# CoThinker — design gate: old | new comparison sheets (issue #382, shared with #381, #383)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pair two render runs view by view and put each pair on one sheet: old left and new right
(a very wide view stacked, old above). Both runs use the layout of a reference run,
`<run>/<surface>/<checkpoint>__<view>.png`, and the old run's `manifest.json` lists its views.
Nothing here knows a surface; the caller says which views it compares."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

SHEET_HEADER_PX = 24
SHEET_GAP_PX = 8
STACK_ABOVE_PX = 4000


def view_path(run_dir: Path, surface: str, checkpoint: str, view: str) -> Path:
    return Path(run_dir) / surface / f"{checkpoint}__{view}.png"


def _states(run_dir: Path) -> list[dict]:
    manifest = json.loads((Path(run_dir) / "manifest.json").read_text(encoding="utf-8"))
    return [s for s in manifest.get("states", []) if isinstance(s, dict)]


def views_from_manifest(run_dir: Path, surfaces: Sequence[str]) -> list[tuple[str, str, str]]:
    out = []
    for s in _states(run_dir):
        key = (s.get("surface"), s.get("state"), s.get("variant"))
        if key[0] in surfaces and key not in out:
            out.append(key)
    return out


def manifest_checkpoints(run_dir: Path) -> list[str]:
    out: list[str] = []
    for s in _states(run_dir):
        if s.get("state") not in out:
            out.append(s.get("state"))
    return out


def side_by_side(old_png: Path, new_png: Path, out: Path, label: str) -> Path:
    from PIL import Image, ImageDraw

    old, new = Image.open(old_png).convert("RGB"), Image.open(new_png).convert("RGB")
    if max(old.width, new.width) > STACK_ABOVE_PX:
        w = min(old.width, new.width)
        old = old.resize((w, max(1, round(old.height * w / old.width))))
        new = new.resize((w, max(1, round(new.height * w / new.width))))
        sheet = Image.new("RGB", (w, SHEET_HEADER_PX + old.height + SHEET_GAP_PX + new.height), "#444")
        sheet.paste(old, (0, SHEET_HEADER_PX))
        sheet.paste(new, (0, SHEET_HEADER_PX + old.height + SHEET_GAP_PX))
        caption = f"{label}   old above | new below"
    else:
        h = old.height
        new = new.resize((max(1, round(new.width * h / new.height)), h))
        sheet = Image.new("RGB", (old.width + SHEET_GAP_PX + new.width, SHEET_HEADER_PX + h), "#444")
        sheet.paste(old, (0, SHEET_HEADER_PX))
        sheet.paste(new, (old.width + SHEET_GAP_PX, SHEET_HEADER_PX))
        caption = f"{label}   old left | new right"
    ImageDraw.Draw(sheet).text((8, 6), caption, fill="white")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _diff_ratio(old_png: Path, new_png: Path):
    from tools.design_gate.reference_diff import SizeMismatch, diff_images
    try:
        return diff_images(old_png, new_png, max_diff_pixel_ratio=1.0).ratio
    except SizeMismatch:
        return None


def pair_renders(old_dir: Path, new_dir: Path, out_dir: Path,
                 views: Sequence[tuple[str, str, str]]) -> dict:
    pairs, missing = [], []
    for surface, cp, view in views:
        old, new = view_path(old_dir, surface, cp, view), view_path(new_dir, surface, cp, view)
        gone = "old" if not old.is_file() else "new" if not new.is_file() else None
        if gone:
            missing.append({"surface": surface, "checkpoint": cp, "view": view, "side": gone})
            continue
        sheet = side_by_side(old, new, Path(out_dir) / f"{surface}-{cp}-{view}.png",
                             f"{surface}  {cp}  {view}")
        pairs.append({"surface": surface, "checkpoint": cp, "view": view, "sheet": sheet.name,
                      "diff_ratio": _diff_ratio(old, new)})
    result = {"pairs": pairs, "missing": missing}
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "pairs.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def sheet_exit_code(result: dict, required: Sequence[str]) -> int:
    return 1 if any(m["surface"] in required for m in result["missing"]) else 0
