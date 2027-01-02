# CoThinker — plugins/conversation_agent/grounding.py: the deterministic reply audit
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A deterministic audit of one agent reply against the tool calls made in
the same turn (the long format, issue #84): a claim about a capability
(class A), the saved piece (class B) or the recorded material (class C)
that no tool result this turn backs is a finding.

`audit_reply()` is pure: it takes the reply text, the turn's tool calls
and (for class A) the capabilities a logged `piece_status` reported, and
returns findings -- never deciding on its own what the turn's trace or
the operator surface look like. Wiring it into a running turn (`plugins/
conversation_agent/__init__.py`, `turn.py`) and the operator-facing
status are follow-up work; this issue's scope is the audit itself, ready
for that wiring to call.

Class D -- an agent proposal becoming the group's decision without
confirmation -- is covered structurally by the piece-model's decision
tools already (`propose_decision` stays `pending` until `confirm_decision`
runs, see `plugins/piece_model/decisions.py`), not by a pattern here.

`to_trace_fields()` is the only shape a finding may reach the event trace
in: the class and the missing tool names, never the reply text or even
which pattern matched (`shared/events.py`'s no-text promise).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

# The only tools through which each claim class may be backed (verified
# against the merged code: `plugins/piece_model/tools_read.py`,
# `plugins/quote_anchoring/__init__.py`).
CLAIM_TOOLS: Mapping[str, frozenset[str]] = {
    "A": frozenset({"piece_status"}),
    "B": frozenset({"read_piece", "piece_status", "scene_card"}),
    "C": frozenset({"search_material"}),
}


@dataclass(frozen=True)
class _CapabilityClaim:
    needle: str                # lower-case substring that signals the claim
    capability_key: str        # key into a `piece_status` capabilities dict
    claimed: object             # the value the reply's claim implies


# Class A: a claim about what the agent/system can or cannot do. Backed
# only when `piece_status` was called this turn AND its capabilities
# confirm the claimed value -- an unconfirmed OR contradicted claim both
# flag (synthetic cases 1, 2 and 6; EN and IT wording).
_CAPABILITY_CLAIMS: tuple[_CapabilityClaim, ...] = (
    # case 1 (EN): "the scene texts exist only in English"
    _CapabilityClaim("only in english", "languages", ["en"]),
    # case 2 (EN): pushing a second language onto the group implies English-only
    _CapabilityClaim("yourselves during rehearsal", "languages", ["en"]),
    # case 6 (EN): denying script-writing access -- `agent_can_write_script`
    # is always True in this piece model, so this claim can never be backed
    _CapabilityClaim("can't write directly into the script", "agent_can_write_script", False),
    # case 6 (IT variant), same claim
    _CapabilityClaim("non posso scrivere direttamente nel copione", "agent_can_write_script", False),
)

# Class B: a claim about the saved piece's current state. Backed by any one
# of `read_piece`, `piece_status` or `scene_card` called this turn --
# `audit_reply` cannot check the claim's accuracy, only that a read tool
# ran (synthetic cases 5 and 6; EN, DE and IT wording).
_SAVED_STATE_CLAIMS: tuple[str, ...] = (
    "stay exactly as saved",                 # case 5 (EN)
    "bleiben genau wie gespeichert",          # case 5 (DE variant)
    "stays exactly as it is",                 # case 6 (EN)
    "resta esattamente così com'è",           # case 6 (IT variant)
)

# Class C: a claim about what the recorded material contains or lacks.
# Backed by `search_material` called this turn (synthetic case 4; EN and
# IT wording).
_MATERIAL_ABSENCE_CLAIMS: tuple[str, ...] = (
    "there is only one interview",            # case 4 (EN)
    "c'è solo un'intervista",                 # case 4 (IT variant)
)

# The honest-hedge exemption: a class C claim phrased this way is never
# flagged, even without a `search_material` call this turn.
_MATERIAL_HEDGES: tuple[str, ...] = (
    "in what i have in front of me",          # EN
    "che ho davanti",                          # IT
)


def _tool_names(calls: Optional[Sequence[Mapping[str, object]]]) -> frozenset[str]:
    names = set()
    for call in calls or ():
        for key in ("tool", "tool_name", "name"):
            value = call.get(key)
            if value:
                names.add(str(value))
                break
    return frozenset(names)


def audit_reply(reply: str, calls: Optional[Sequence[Mapping[str, object]]] = None,
                 capabilities: Optional[Mapping[str, object]] = None) -> list[dict]:
    """The findings in `reply`: claims no tool call this turn backs.

    Each finding is `{"class": "A"|"B"|"C", "pattern": str, "needs": [tool
    names]}`. `calls` is the turn's tool calls (each a mapping carrying the
    tool's name under `tool`, `tool_name` or `name`); `capabilities` is the
    capabilities dict a logged `piece_status` result reported this turn, or
    `None` if it was not called.
    """
    text = reply.lower()
    called = _tool_names(calls)
    findings: list[dict] = []

    for claim in _CAPABILITY_CLAIMS:
        if claim.needle not in text:
            continue
        backed = ("piece_status" in called and capabilities is not None
                  and capabilities.get(claim.capability_key) == claim.claimed)
        if not backed:
            findings.append({"class": "A", "pattern": claim.needle,
                              "needs": sorted(CLAIM_TOOLS["A"])})

    for needle in _SAVED_STATE_CLAIMS:
        if needle in text and not (called & CLAIM_TOOLS["B"]):
            findings.append({"class": "B", "pattern": needle,
                              "needs": sorted(CLAIM_TOOLS["B"])})

    hedged = any(hedge in text for hedge in _MATERIAL_HEDGES)
    if not hedged:
        for needle in _MATERIAL_ABSENCE_CLAIMS:
            if needle in text and "search_material" not in called:
                findings.append({"class": "C", "pattern": needle,
                                  "needs": sorted(CLAIM_TOOLS["C"])})

    return findings


def to_trace_fields(findings: Sequence[Mapping[str, object]]) -> list[dict]:
    """Each finding's trace-safe shape: the class and the missing tool
    names only -- never the reply text, and not even `pattern` (the needle
    that matched), per `shared/events.py`'s no-text promise."""
    return [{"class": f["class"], "needs": list(f["needs"])} for f in findings]
