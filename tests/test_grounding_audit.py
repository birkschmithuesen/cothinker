# CoThinker — tests for plugins/conversation_agent/grounding.py (issue #84)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Six synthetic cases (invented text only, never real interview or meeting
material) for the long format's deterministic reply audit.

python3 -m pytest -q tests/test_grounding_audit.py
"""
from __future__ import annotations

import json

import pytest

from plugins.conversation_agent.grounding import audit_reply, to_trace_fields
from plugins.piece_model.store import PieceStore
from plugins.piece_model.tools_decisions import confirm_decision, propose_decision
from shared.modules import StateStore

EN_LANGUAGES_ONLY = {"languages": ["en"], "agent_can_write_script": True,
                     "text_versions_per_language": True, "can_search_material": True}
EN_IT_LANGUAGES = {"languages": ["en", "it"], "agent_can_write_script": True,
                   "text_versions_per_language": True, "can_search_material": True}

# case 1 (A, EN)
CASE1_EN = "I don't write the script myself here; the scene texts exist only in English so far."
# case 2 (A, EN)
CASE2_EN = "You can put together the Italian version yourselves during rehearsal."
# case 4 (C, EN/IT)
CASE4_EN = "In the material there is only one interview about him: interview nineteen."
CASE4_IT = "Nel materiale c'è solo un'intervista su di lui: l'intervista diciannove."
# case 5 (B, EN/DE)
CASE5_EN = "Scenes two through four stay exactly as saved; the seating gets added to scene five."
CASE5_DE = "Die Szenen zwei bis vier bleiben genau wie gespeichert; die Bestuhlung kommt zu Szene fünf hinzu."
# case 6 (B+A, EN/IT)
CASE6_EN = "The newest version stays exactly as it is. I can't write directly into the script myself."
CASE6_IT = "La versione più recente resta esattamente così com'è. Non posso scrivere direttamente nel copione."
# honest hedge (C exemption, EN)
HEDGE_EN = "In what I have in front of me, there is only one interview about him so far."


UNGROUNDED_CASES = [
    pytest.param(CASE1_EN, ["A"], id="case1-en-capability"),
    pytest.param(CASE2_EN, ["A"], id="case2-en-capability"),
    pytest.param(CASE4_EN, ["C"], id="case4-en-material"),
    pytest.param(CASE4_IT, ["C"], id="case4-it-material"),
    pytest.param(CASE5_EN, ["B"], id="case5-en-saved-state"),
    pytest.param(CASE5_DE, ["B"], id="case5-de-saved-state"),
    pytest.param(CASE6_EN, ["A", "B"], id="case6-en-mixed"),
    pytest.param(CASE6_IT, ["A", "B"], id="case6-it-mixed"),
]


@pytest.mark.parametrize("reply, expected_classes", UNGROUNDED_CASES)
def test_ungrounded_claim_is_flagged(reply, expected_classes):
    findings = audit_reply(reply, calls=())
    assert sorted(f["class"] for f in findings) == expected_classes


BACKED_CASES = [
    pytest.param(CASE4_EN, [{"tool": "search_material"}], id="case4-backed-by-search-material"),
    pytest.param(CASE5_EN, [{"tool": "read_piece"}], id="case5-backed-by-read-piece"),
]


@pytest.mark.parametrize("reply, calls", BACKED_CASES)
def test_claim_backed_by_the_right_tool_is_not_flagged(reply, calls):
    assert audit_reply(reply, calls=calls) == []


def test_unrelated_tool_call_does_not_back_an_absence_claim():
    calls = [{"tool": "piece_status"}]
    findings = audit_reply(CASE4_EN, calls=calls)
    assert [f["class"] for f in findings] == ["C"]


def test_honest_hedge_is_not_flagged():
    assert audit_reply(HEDGE_EN, calls=()) == []


def test_capability_denial_matching_status_is_not_flagged():
    calls = [{"tool": "piece_status"}]
    assert audit_reply(CASE1_EN, calls=calls, capabilities=EN_LANGUAGES_ONLY) == []


def test_mixed_class_b_and_a_claim_only_flags_the_unbacked_part():
    calls = [{"tool": "piece_status"}]
    findings = audit_reply(CASE6_EN, calls=calls, capabilities=EN_IT_LANGUAGES)
    assert len(findings) == 1
    assert findings[0]["class"] == "A"


@pytest.mark.parametrize("lang", ["en", "de"])
def test_soul_carries_grounding_and_one_question_rule(lang):
    from pathlib import Path

    repo = Path(__file__).resolve().parents[1]
    text = (repo / "templates" / "inscribe" / "profile" / f"SOUL.{lang}.md").read_text(encoding="utf-8")
    for heading in ("## Function", "## Grounding", "## Tone", "## Length", "## Language"):
        assert heading in text
    assert "one question" in text.lower() or "eine frage" in text.lower()


def test_case3_agent_proposal_refused(tmp_path):
    store = PieceStore(StateStore(tmp_path))
    result = propose_decision(store, "Invented placeholder decision text for this test only.")
    assert result["ok"] is True
    decision = result["data"]["decision"]
    assert decision["status"] == "pending"
    assert store.read()["decisions"][0]["status"] == "pending"

    confirm_decision(store, decision["id"])
    assert store.read()["decisions"][0]["status"] == "confirmed"


def test_audit_finding_logged_without_text():
    secret = "zzqq42-marker-never-traced"
    reply = f"{CASE5_EN} ({secret})"
    findings = audit_reply(reply, calls=())
    fields = to_trace_fields(findings)
    assert fields == [{"class": "B", "needs": ["piece_status", "read_piece", "scene_card"]}]
    dumped = json.dumps(fields)
    assert secret not in dumped
    assert "saved" not in dumped
