# CoThinker — plugins/piece_model/structure.py: piece structure rules (issue #70)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure functions that apply a structural change to a piece dict: frame
fields, cast, scenes, their order and soft removal.

None of these ever rewrites prose: a change that invalidates a scene's or
the piece's own text only ever sets a `stale` flag next to it. Each
function mutates the given `piece` in place and returns a dict with
`changed` (whether anything was actually written), `data`, `warnings` and
`error`, which `tools_structure.py` turns into the tool result envelope."""
from __future__ import annotations

from difflib import SequenceMatcher

from .follow import unconfirm_card_on_change
from .store import live, next_id

FRAME_FIELDS = {
    "title", "setting", "format", "form_slug", "story", "core_theme",
    "main_conflict", "scene_count", "performers_as_themselves", "figures_fixed",
    "model_consent",
}
STALE_ON_FRAME_CHANGE = {"title", "setting", "story", "core_theme", "main_conflict"}
NEAR_DUPLICATE_RATIO = 0.85


def _norm(value) -> str:
    return " ".join(str(value or "").split()).strip().lower()


def _title_ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _ok(data: dict, changed: bool, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "error": None, "changed": changed}


def _refused(error: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "error": error, "changed": False}


def find_figure(piece: dict, name: str) -> dict | None:
    norm = _norm(name)
    for figure in piece.get("cast", []):
        if _norm(figure.get("name", "")) == norm:
            return figure
    return None


def scene_by_id(piece: dict, scene_id: int) -> dict | None:
    for scene in piece.get("scenes", []):
        if scene.get("id") == scene_id:
            return scene
    return None


def _resolve_cast_ids(piece: dict, names: list[str]) -> tuple[list[int] | None, str | None]:
    ids = []
    for name in names:
        figure = find_figure(piece, name)
        if figure is None:
            return None, f"unknown_figure: {name}"
        ids.append(figure["id"])
    return ids, None


def _next_figure_id(piece: dict) -> int:
    ids = [c["id"] for c in piece.get("cast", [])]
    return (max(ids) + 1) if ids else 1


def set_frame(piece: dict, field: str, value) -> dict:
    if field not in FRAME_FIELDS:
        return _refused(f"unknown_field: {field}")

    frame = piece.setdefault("frame", {})
    old_value = frame.get(field)
    if old_value == value:
        return _ok({"field": field, "value": value}, changed=False,
                   warnings=[f"{field} unchanged"])

    frame[field] = value
    if field in STALE_ON_FRAME_CHANGE:
        piece["header_stale"] = True
    return _ok({"field": field, "value": value}, changed=True)


def add_figure(piece: dict, name: str, role: str | None = None,
               description: str | None = None, scene: int | None = None) -> dict:
    if scene is not None and scene_by_id(piece, scene) is None:
        return _refused(f"unknown_scene: {scene}")

    warnings: list[str] = []
    figure = find_figure(piece, name)
    if figure is None:
        figure = {"id": _next_figure_id(piece), "name": name.strip(),
                   "role": role or "", "description": description or ""}
        piece.setdefault("cast", []).append(figure)
    else:
        if role is not None:
            figure["role"] = role
        if description is not None:
            if figure.get("description"):
                warnings.append("description kept: already set")
            else:
                figure["description"] = description

    if scene is not None:
        target = scene_by_id(piece, scene)
        cast_ids = target.setdefault("cast_ids", [])
        if figure["id"] not in cast_ids:
            cast_ids.append(figure["id"])

    return _ok({"figure": figure}, changed=True, warnings=warnings)


def _find_near_duplicate(piece: dict, title: str) -> dict | None:
    best = None
    best_ratio = 0.0
    for scene in live(piece):
        ratio = _title_ratio(title, scene.get("title", ""))
        if ratio >= NEAR_DUPLICATE_RATIO and ratio > best_ratio:
            best, best_ratio = scene, ratio
    return best


def _set_scene_place(piece: dict, scene: dict, new_place: str) -> bool:
    old_place = scene.get("place", "")
    if _norm(new_place) == _norm(old_place):
        return False

    scene["place"] = new_place
    scene["stale"] = True
    if old_place:
        for other in live(piece):
            if other is scene:
                continue
            texts = other.get("text", {}).values()
            if any(_norm(old_place) in _norm(text) for text in texts):
                other["stale"] = True
    return True


def _merge_scene_fields(piece: dict, scene: dict, what_happens: str | None,
                         place: str | None, cast_ids: list[int] | None,
                         form: str | None) -> bool:
    changed = False
    if what_happens is not None and what_happens != scene.get("what_happens", ""):
        scene["what_happens"] = what_happens
        changed = True
    if place is not None and _set_scene_place(piece, scene, place):
        changed = True
    if cast_ids is not None and cast_ids != scene.get("cast_ids", []):
        scene["cast_ids"] = cast_ids
        changed = True
    if form is not None and form != scene.get("form", ""):
        scene["form"] = form
        changed = True
    return changed


def _next_order(piece: dict, after: int | None) -> int:
    scenes = piece.get("scenes", [])
    if after is not None:
        anchor = scene_by_id(piece, after)
        if anchor is not None:
            return anchor.get("order", 0) + 1
    return (max((s.get("order", 0) for s in scenes), default=0) + 1)


def _insert_scene(piece: dict, scene: dict) -> None:
    insert_order = scene["order"]
    for other in piece.get("scenes", []):
        if other.get("order", 0) >= insert_order:
            other["order"] += 1
    piece.setdefault("scenes", []).append(scene)


def add_scene(piece: dict, title: str, what_happens: str | None = None,
              place: str | None = None, cast: list[str] | None = None,
              form: str | None = None, after: int | None = None) -> dict:
    cast_ids = None
    if cast is not None:
        cast_ids, error = _resolve_cast_ids(piece, cast)
        if error:
            return _refused(error)

    match = _find_near_duplicate(piece, title)
    if match is not None:
        changed = _merge_scene_fields(piece, match, what_happens, place, cast_ids, form)
        if changed:
            unconfirm_card_on_change(match)
        return _ok({"scene": match}, changed=changed,
                   warnings=[f"near_duplicate: using existing scene {match['id']}"])

    scene = {
        "id": next_id(piece),
        "order": _next_order(piece, after),
        "phase": "",
        "title": title.strip(),
        "what_happens": what_happens or "",
        "place": place or "",
        "cast_ids": cast_ids or [],
        "form": form or "",
        "text": {},
        "removed": False,
    }
    _insert_scene(piece, scene)
    return _ok({"scene": scene}, changed=True)


def revise_scene(piece: dict, scene: int, place: str | None = None,
                  cast: list[str] | None = None, cast_extra: list[str] | None = None,
                  title: str | None = None, what_happens: str | None = None,
                  form: str | None = None, style: str | None = None,
                  card_type: str | None = None, card_about: str | None = None,
                  points_add: list[str] | None = None, points_remove: list[str] | None = None,
                  reopen: bool = False, cues: dict | None = None) -> dict:
    target = scene_by_id(piece, scene)
    if target is None:
        return _refused(f"unknown_scene: {scene}")

    cast_ids = None
    if cast is not None:
        cast_ids, error = _resolve_cast_ids(piece, cast)
        if error:
            return _refused(error)
    extra_ids = None
    if cast_extra is not None:
        extra_ids, error = _resolve_cast_ids(piece, cast_extra)
        if error:
            return _refused(error)

    if cues is not None:
        error = _cue_error(cues)
        if error:
            return _refused(error)

    warnings: list[str] = []
    changed = False

    if place is not None:
        if _set_scene_place(piece, target, place):
            changed = True
        else:
            warnings.append("place unchanged")

    if cast_ids is not None and cast_ids != target.get("cast_ids", []):
        target["cast_ids"] = cast_ids
        changed = True
    if extra_ids is not None:
        existing_ids = target.setdefault("cast_ids", [])
        for figure_id in extra_ids:
            if figure_id not in existing_ids:
                existing_ids.append(figure_id)
                changed = True
    if title is not None and title != target.get("title", ""):
        target["title"] = title
        changed = True
    if what_happens is not None and what_happens != target.get("what_happens", ""):
        target["what_happens"] = what_happens
        changed = True
    if form is not None and form != target.get("form", ""):
        target["form"] = form
        changed = True
    if style is not None and style != target.get("style"):
        target["style"] = style
        changed = True
    if card_type is not None and card_type != target.get("card_type"):
        target["card_type"] = card_type
        changed = True
    if card_about is not None and card_about != target.get("card_about"):
        target["card_about"] = card_about
        changed = True
    if points_add:
        points = target.setdefault("points", [])
        for point in points_add:
            if point not in points:
                points.append(point)
                changed = True
    if points_remove:
        points = target.setdefault("points", [])
        for point in points_remove:
            if point in points:
                points.remove(point)
                changed = True
    if reopen and target.get("removed", False):
        target["removed"] = False
        changed = True

    if changed:
        unconfirm_card_on_change(target)
    if cues is not None:
        # a cue is production data, not card content: it never unconfirms the card
        merged = {**target.get("cues", {}), **{k: v.strip() for k, v in cues.items()}}
        merged = {k: v for k, v in merged.items() if v}
        if merged != target.get("cues", {}):
            target["cues"] = merged
            changed = True
    return _ok({"scene": target}, changed=changed, warnings=warnings)


CUE_KINDS = ("video", "sound", "light")


def _cue_error(cues) -> str | None:
    if not isinstance(cues, dict) or any(
            k not in CUE_KINDS or not isinstance(v, str) for k, v in cues.items()):
        return f"bad_cues: keys must be among {', '.join(CUE_KINDS)}, values strings"
    return None


def _is_permutation(order, current_ids: list[int]) -> bool:
    if not isinstance(order, list):
        return False
    if any(isinstance(item, bool) or not isinstance(item, int) for item in order):
        return False
    if len(order) != len(current_ids):
        return False
    if len(set(order)) != len(order):
        return False
    return set(order) == set(current_ids)


def reorder_scenes(piece: dict, order: list[int]) -> dict:
    current_ids = [s["id"] for s in sorted(live(piece), key=lambda s: s.get("order", 0))]
    if not _is_permutation(order, current_ids):
        return _refused("invalid_order")

    if order == current_ids:
        return _ok({"order": current_ids}, changed=False, warnings=["order unchanged"])

    moved = False
    for position, scene_id in enumerate(order, start=1):
        target = scene_by_id(piece, scene_id)
        if target.get("order") != position:
            target["order"] = position
            target["stale"] = True
            moved = True

    if moved:
        piece["header_stale"] = True
    return _ok({"order": order}, changed=moved)


def remove_item(piece: dict, kind: str, id: int) -> dict:
    if kind == "scene":
        row = scene_by_id(piece, id)
    elif kind == "figure":
        row = next((c for c in piece.get("cast", []) if c.get("id") == id), None)
    else:
        return _refused(f"unknown_kind: {kind}")

    if row is None:
        return _refused(f"unknown_{kind}: {id}")
    if row.get("removed", False):
        return _ok({"kind": kind, "id": id}, changed=False, warnings=["already removed"])

    row["removed"] = True
    return _ok({"kind": kind, "id": id}, changed=True)
