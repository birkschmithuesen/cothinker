# CoThinker — plugins/piece_model/pending.py: pending discussion outcomes (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Outcomes of a spoken discussion are first staged as pending items under
`piece["pending"][list_id]` -- not as decisions or questions -- and offered
to the group as a choice list (see `plugins/choice_list`, not reimplemented
here). The choice list reports ids only (`accepted` holds accepted and
edited ids, `edited` maps edited ids to their new text), so the staged
texts are kept here to resolve them. Landing turns only the accepted ids
into decisions (stated, in the group's words: the group's accept IS the
confirmation) or open questions, using the edited text where there is one;
rejected items never reach the piece, and the staged list is cleared."""
from __future__ import annotations

from typing import Mapping, Sequence

from . import decisions, questions

_LANDERS = {
    "decision": (decisions.state_decision, "decision"),
    "question": (questions.ask_question, "question"),
}


def _ok(data: dict, changed: bool, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "error": None, "changed": changed}


def _refused(error: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "error": error, "changed": False}


def _title(kind: str) -> str:
    return "Keep these decisions?" if kind == "decision" else "Keep these open questions?"


def stage_outcomes(piece: dict, list_id: str, kind: str, texts: Sequence[str]) -> dict:
    if kind not in _LANDERS:
        return _refused(f"unknown_kind: {kind}")
    cleaned = [t.strip() for t in texts if t and t.strip()]
    if not cleaned:
        return _refused("no_outcomes")

    items = {f"{list_id}-{n}": text for n, text in enumerate(cleaned, start=1)}
    piece.setdefault("pending", {})[list_id] = {"kind": kind, "items": items}
    title = _title(kind)
    offer = {"list_id": list_id, "title": title, "groups": [{
        "heading": title,
        "items": [{"id": item_id, "text": text} for item_id, text in items.items()]}]}
    return _ok({"offer_choices": offer}, changed=True)


def land_outcomes(piece: dict, list_id: str, accepted: Sequence[str],
                  edited: Mapping[str, str] | None = None) -> dict:
    staged = piece.get("pending", {}).get(list_id)
    if staged is None:
        return _refused(f"unknown_pending_list: {list_id}")

    land, key = _LANDERS[staged["kind"]]
    edited = edited or {}
    warnings = []
    landed = []
    for item_id in accepted:
        if item_id not in staged["items"]:
            warnings.append(f"unknown item ignored: {item_id}")
            continue
        text = edited.get(item_id) or staged["items"][item_id]
        landed.append(land(piece, text)["data"][key])

    del piece["pending"][list_id]
    if not landed:
        warnings.append("nothing accepted")
    return _ok({"landed": landed}, changed=True, warnings=warnings)
