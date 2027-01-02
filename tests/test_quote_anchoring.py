# CoThinker — tests of plugins/quote_anchoring (issue #73)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The quote-anchoring block: it indexes a group's recorded interviews, lets
the agent search them, anchors quotes to scenes only when they are verbatim,
and runs the passage selection (propose, adopt, reject). The one verbatim
check lives in `shared/text_match.py`.

    python3 -m pytest -q tests/test_quote_anchoring.py
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

from plugins.quote_anchoring import QuoteAnchoringPlugin, make_plugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.text_match import is_verbatim

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden" / "quote_anchoring"

BREAD = "baking bread with my grandmother every Sunday morning in her small kitchen"
PARK = "taking care of the public park near the river"
SEGMENTS = [
    {"speaker": "Ada", "text": "What is your favorite memory from childhood?"},
    {"speaker": "Ben", "text": f"I remember {BREAD}."},
    {"speaker": "Ada", "text": "What do you do for work now?"},
    {"speaker": "Ben", "text": f"I work as a gardener {PARK}."},
]


class FakeLlm:
    """Answers from a list of replies, records every call."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        return self.replies.pop(0)


class Rig:
    """One started block over a temp state folder, with its tools by name."""

    def __init__(self, tmp_path: Path, llm=None) -> None:
        self.state = StateStore(tmp_path / "quote-anchoring")
        self.ctx = PluginContext(instance=None, session_dir=tmp_path, state=self.state, agent=None,
                                llm=llm, language="en", clock=lambda: 1000.0,
                                emit=lambda intent: None, artefact=lambda name, text: None)
        self.block: QuoteAnchoringPlugin = make_plugin()
        self.block.start(self.ctx, {})
        self.tools = {t.name: t.fn for t in self.block.tools()}

    def interview_ended(self, segments=None, iv_id="iv-1", name="Interview 1") -> None:
        out = self.block.on_event(CoreEvent("block_output", {
            "from": "interview-round",
            "interview_ended": {"id": iv_id, "name": name, "segments": list(segments or SEGMENTS)}}))
        assert not out

    def call(self, tool: str, **args) -> dict:
        res = self.tools[tool](**args)
        assert set(res) == {"ok", "data", "warnings", "rev", "error"}
        return res


def test_search_reports_searched_segment_count(tmp_path):
    rig = Rig(tmp_path)
    rig.interview_ended()
    res = rig.call("search_material", query="grandmother bread")
    assert res["ok"] and res["error"] is None
    assert res["data"]["searched_segments"] == 4
    assert [h["segment_id"] for h in res["data"]["hits"]] == ["i1-2"]
    assert rig.call("search_material", query="zeppelin")["data"] == {
        "hits": [], "searched_segments": 4}
    only_one = rig.call("search_material", query="the", limit=1)
    assert len(only_one["data"]["hits"]) == 1 and only_one["data"]["searched_segments"] == 4


def test_assign_refuses_non_verbatim_quote(tmp_path):
    rig = Rig(tmp_path)
    rig.interview_ended()
    bad = rig.call("assign_material", scene=1, segment_id="i1-2",
                   quote="baking cakes with my grandfather every Sunday")
    assert not bad["ok"] and bad["error"].startswith("quote_not_verbatim: ")
    good = rig.call("assign_material", scene=1, segment_id="i1-2", quote=BREAD)
    assert good["ok"] and good["error"] is None
    assert rig.state.read("state.json")["scenes"]["1"]["assigned"][0]["segment_id"] == "i1-2"
    # a scene that dropped the verbatim rule accepts a paraphrase, with a warning
    assert rig.call("set_verbatim", scene=2, on=False)["ok"]
    loose = rig.call("assign_material", scene=2, segment_id="i1-2", quote="bread baking with grandma")
    assert loose["ok"] and loose["warnings"]
    assert rig.call("set_verbatim", scene=2, on=True)["ok"]
    assert not rig.call("assign_material", scene=2, segment_id="i1-2", quote="bread with grandma")["ok"]


def test_glued_quote_fails(tmp_path):
    first, second = "baking bread with my grandmother", "the public park near the river"
    text = f"I remember {first} every Sunday. Later, much later, I work near {second}."
    glued = f"{first} {second}"
    assert is_verbatim(first, text) and is_verbatim(second, text)
    assert not is_verbatim(glued, text)
    rig = Rig(tmp_path)
    rig.interview_ended([{"speaker": "Ben", "text": text}])
    res = rig.call("assign_material", scene=1, segment_id="i1-1", quote=glued)
    assert not res["ok"] and res["error"].startswith("quote_not_verbatim: ")


def _propose_case(name: str) -> tuple[dict, dict]:
    return (json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8")),
            json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8")))


def test_propose_passages_matches_golden(tmp_path):
    data, expected = _propose_case("propose-basic")
    llm = FakeLlm(*data["llm_replies"])
    rig = Rig(tmp_path, llm)
    for iv in data["interviews"]:
        rig.interview_ended(iv["segments"], iv["id"], iv["name"])
    res = rig.call("propose_passages", scene=data["scene"])
    assert len(llm.calls) == 1
    assert res == expected


def _proposed(rig: Rig, reply: list, scene: int = 1) -> list:
    rig.ctx.llm.replies.append(json.dumps({"quotes": reply}))
    res = rig.call("propose_passages", scene=scene)
    assert res["ok"], res
    return res["data"]["passages"]


def test_adopt_passage_links_scene(tmp_path):
    rig = Rig(tmp_path, FakeLlm())
    rig.interview_ended()
    (passage,) = _proposed(rig, [{"number": 2, "quote": BREAD, "why": "childhood"}])
    assert passage["status"] == "proposed"
    res = rig.call("adopt_passage", scene=1, passage_id=passage["id"])
    assert res["ok"] and res["data"]["passage"]["status"] == "adopted"
    scene = rig.state.read("state.json")["scenes"]["1"]
    assert [a["passage_id"] for a in scene["assigned"]] == [passage["id"]]
    assert scene["assigned"][0]["quote"] == BREAD
    # not offered to another scene, not adoptable twice, unknown ids fail cleanly
    assert not rig.call("adopt_passage", scene=2, passage_id=passage["id"])["ok"]
    assert not rig.call("adopt_passage", scene=1, passage_id=passage["id"])["ok"]
    assert rig.call("adopt_passage", scene=1, passage_id="nope")["error"].startswith("unknown_passage: ")


def test_adopt_refuses_passage_corrected_away_since_proposal(tmp_path):
    rig = Rig(tmp_path, FakeLlm())
    rig.interview_ended()
    (passage,) = _proposed(rig, [{"number": 2, "quote": BREAD, "why": "childhood"}])
    fixed = SEGMENTS[1]["text"].replace("bread", "cake")
    assert rig.call("correct_material", segment_id="i1-2", text=fixed)["ok"]
    res = rig.call("adopt_passage", scene=1, passage_id=passage["id"])
    assert not res["ok"] and res["error"].startswith("quote_not_verbatim")
    scene = rig.state.read("state.json")["scenes"]["1"]
    assert scene["assigned"] == []


def test_rejected_passages_are_never_reoffered(tmp_path):
    rig = Rig(tmp_path, FakeLlm())
    rig.interview_ended()
    first, second = _proposed(rig, [
        {"number": 2, "quote": BREAD, "why": "childhood"},
        {"number": 4, "quote": PARK, "why": "work"}])
    res = rig.call("reject_passages", scene=1, ids=[first["id"]])
    assert res["ok"] and res["data"]["rejected"] == [first["id"]]
    # the model offers the same passage again, in other letter case and as a longer cut
    again = _proposed(rig, [
        {"number": 2, "quote": BREAD.upper(), "why": "again"},
        {"number": 2, "quote": f"I remember {BREAD}", "why": "longer"},
        {"number": 4, "quote": PARK, "why": "work"}])
    assert again == []          # the open second passage is not offered twice either
    assert not rig.call("adopt_passage", scene=1, passage_id=first["id"])["ok"]
    # another scene is unaffected
    other = _proposed(rig, [{"number": 2, "quote": BREAD, "why": "childhood"}], scene=2)
    assert len(other) == 1
    assert second["status"] == "proposed"


def test_correct_material_keeps_original_in_history(tmp_path):
    rig = Rig(tmp_path)
    rig.interview_ended()
    original = SEGMENTS[3]["text"]
    fixed = original.replace("gardener", "gardner's helper")
    res = rig.call("correct_material", segment_id="i1-4", text=fixed)
    assert res["ok"]
    saved = rig.state.read("state.json")
    assert [s["text"] for s in saved["segments"] if s["id"] == "i1-4"] == [fixed]
    assert [(h["segment_id"], h["previous"], h["corrected"]) for h in saved["history"]] == [
        ("i1-4", original, fixed)]
    assert not rig.call("correct_material", segment_id="i9-9", text="x")["ok"]
    # the search sees the corrected text
    assert rig.call("search_material", query="helper")["data"]["hits"][0]["segment_id"] == "i1-4"


def test_condense_uses_shared_text_match():
    imports_shared, local_defs = False, []
    for path in sorted((ROOT / "plugins" / "condense").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "shared.text_match":
                imports_shared = True
            if isinstance(node, ast.Import) and any(a.name == "shared.text_match" for a in node.names):
                imports_shared = True
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and node.name in ("is_verbatim", "normalise"):
                local_defs.append(f"{path.name}:{node.name}")
    assert imports_shared
    assert local_defs == []
