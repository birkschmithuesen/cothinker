# CoThinker — plugins/quote_anchoring/passages.py: scenes, passages, anchored quotes (issue #73)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Per-scene state under `state["scenes"][str(scene)]`:

    {"verbatim": bool,                 # default True
     "next": int,                      # passage counter, never decremented
     "assigned": [{"segment_id", "quote", "verbatim", "passage_id"?}],
     "passages": [{"id", "segment_id", "quote", "why", "status"}]}

`status` is `proposed`, `adopted` or `rejected`. A passage record is never
deleted: a rejected one stays, and its (segment, quote) pair is what keeps a
later `propose_passages` from offering it again.

Ported from the previous long-format application's selection step
(`schaerfung.uebernimm_stelle`: taking one offered passage over into its
scene, skipping one already taken; `schaerfung.verwirf_stellen`: "none of
these" removes the shown passages so the next round does not show them again).
The database, buttons and prose around them stay behind.
"""
from __future__ import annotations

from shared.text_match import is_verbatim, normalise

from .core_quotes import select_quotes
from .index import Index


def scene_of(state: dict, scene: int) -> dict:
    return state["scenes"].setdefault(str(scene), {
        "verbatim": True, "next": 0, "assigned": [], "passages": []})


def _same_anchor(a: dict, b: dict) -> bool:
    return a["segment_id"] == b["segment_id"] and normalise(a["quote"]) == normalise(b["quote"])


def _overlaps(candidate: dict, other: dict) -> bool:
    """Same segment and one quote contains the other, after normalising."""
    if candidate["segment_id"] != other["segment_id"]:
        return False
    a, b = normalise(candidate["quote"]).strip("\"'"), normalise(other["quote"]).strip("\"'")
    return a in b or b in a


def set_verbatim(index: Index, scene: int, on: bool) -> dict:
    def change(state: dict) -> None:
        scene_of(state, scene)["verbatim"] = bool(on)

    return index.update(change)


def assign(index: Index, scene: int, segment_id: str, quote: str) -> tuple[dict, list[str]]:
    """Anchors `quote` of segment `segment_id` to `scene`. Returns (result, warnings):
    result is `{"error": "<code>: <detail>"}` or `{"state": ..., "assigned": entry}`."""
    seg = index.segment(segment_id)
    if seg is None:
        return {"error": f"unknown_segment: {segment_id}"}, []
    if not isinstance(quote, str) or not quote.strip():
        return {"error": "empty_quote: nothing to assign"}, []
    out: dict = {}
    warnings: list[str] = []

    def change(state: dict) -> bool:
        sc = scene_of(state, scene)
        current = next(s for s in state["segments"] if s["id"] == segment_id)
        exact = is_verbatim(quote, current["text"])
        if sc["verbatim"] and not exact:
            out["error"] = f"quote_not_verbatim: not a contiguous part of segment {segment_id} (or shorter than 15 characters)"
            return False
        entry = {"segment_id": segment_id, "quote": quote.strip(), "verbatim": exact}
        if any(_same_anchor(entry, a) for a in sc["assigned"]):
            out["error"] = f"already_assigned: scene {scene} has this quote"
            return False
        if not exact:
            warnings.append(f"quote not verified against segment {segment_id}: scene {scene} has verbatim off")
        sc["assigned"].append(entry)
        out["assigned"] = entry
        return True

    out["state"] = index.update(change)
    return out, warnings


def propose(index: Index, llm, scene: int, language: str) -> dict:
    """One interview-selection step for `scene`: asks the model for passages
    among all indexed segments, verifies them, drops what was rejected, is
    already offered or is already assigned, and stores the rest as `proposed`."""
    state = index.read()
    segments = state["segments"]
    sc = state["scenes"].get(str(scene), {"assigned": [], "passages": []})
    known = [{"segment_id": a["segment_id"], "quote": a["quote"]} for a in sc["assigned"]] \
        + [{"segment_id": p["segment_id"], "quote": p["quote"]}
           for p in sc["passages"] if p["status"] != "rejected"]
    focus = f"Scene {scene} of the piece."
    if sc["assigned"]:
        focus += " Quotes already anchored to this scene: " + " | ".join(a["quote"] for a in sc["assigned"])
    picks, dropped = select_quotes(llm, segments, focus, language)
    dropped.update({"rejected": 0, "already_offered": 0})
    fresh: list[dict] = []
    for pick in picks:
        rejected = [p for p in sc["passages"] if p["status"] == "rejected"]
        if any(_overlaps(pick, p) for p in rejected):
            dropped["rejected"] += 1
        elif any(_overlaps(pick, k) for k in known + fresh):
            dropped["already_offered"] += 1
        else:
            fresh.append(pick)
    stored: list[dict] = []

    def change(current: dict) -> bool:
        target = scene_of(current, scene)
        for pick in fresh:
            target["next"] += 1
            record = {"id": f"s{scene}-p{target['next']}", "segment_id": pick["segment_id"],
                      "quote": pick["quote"], "why": pick["why"], "status": "proposed"}
            target["passages"].append(record)
            stored.append(dict(record))
        return bool(stored)

    new_state = index.update(change)
    return {"scene": scene, "passages": stored, "dropped": dropped,
            "searched_segments": len(segments), "rev": new_state["rev"]}


def adopt(index: Index, scene: int, passage_id: str) -> tuple[dict, list[str]]:
    """Accepts a proposed passage: it becomes an anchored quote of the scene."""
    out: dict = {}
    warnings: list[str] = []

    def change(state: dict) -> bool:
        sc = scene_of(state, scene)
        passage = next((p for p in sc["passages"] if p["id"] == passage_id), None)
        if passage is None:
            out["error"] = f"unknown_passage: {passage_id} in scene {scene}"
            return False
        if passage["status"] != "proposed":
            out["error"] = f"passage_{passage['status']}: {passage_id} cannot be adopted"
            return False
        seg = next((s for s in state["segments"] if s["id"] == passage["segment_id"]), None)
        exact = seg is not None and is_verbatim(passage["quote"], seg["text"])
        if sc["verbatim"] and not exact:
            out["error"] = (f"quote_not_verbatim: no longer a contiguous part of segment "
                            f"{passage['segment_id']} (corrected since it was proposed)")
            return False
        if not exact:
            warnings.append(f"passage {passage_id} no longer matches its segment: scene {scene} has verbatim off")
        passage["status"] = "adopted"
        sc["assigned"].append({"segment_id": passage["segment_id"], "quote": passage["quote"],
                               "verbatim": exact, "passage_id": passage_id})
        out["passage"] = dict(passage)
        return True

    out["state"] = index.update(change)
    return out, warnings


def reject(index: Index, scene: int, ids: list) -> tuple[dict, list[str]]:
    """Rejects proposed passages of `scene`. An id that is unknown or already
    adopted or rejected is skipped with a warning; the call fails only when no
    id was rejected at all."""
    out: dict = {"rejected": []}
    warnings: list[str] = []

    def change(state: dict) -> bool:
        sc = scene_of(state, scene)
        for pid in ids:
            passage = next((p for p in sc["passages"] if p["id"] == pid), None)
            if passage is None:
                warnings.append(f"unknown passage {pid!r} in scene {scene}")
            elif passage["status"] != "proposed":
                warnings.append(f"passage {pid} is {passage['status']}, not rejected now")
            else:
                passage["status"] = "rejected"
                out["rejected"].append(pid)
        return bool(out["rejected"])

    out["state"] = index.update(change)
    if not out["rejected"]:
        out["error"] = f"unknown_passage: none of {list(ids)} can be rejected in scene {scene}"
    return out, warnings
