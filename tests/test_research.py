# CoThinker — tests of plugins/research (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The research block: it proposes research questions from the piece's frame
and interview topics only (never transcript text, never names), runs one
bounded web search through a configured search service per question, and
keeps a claim only when its evidence is verified verbatim on the fetched
page. The one verbatim check lives in `shared/text_match.py`.

    python3 -m pytest -q tests/test_research.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.research import ResearchPlugin, broker, make_plugin
from shared.kernel import PluginContext
from shared.modules import StateStore

GOLDEN = Path(__file__).resolve().parent / "golden" / "research"

SEARCH_URL = "http://127.0.0.1:1/search"
FETCH_URL = "http://127.0.0.1:1/fetch"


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

    def __init__(self, tmp_path: Path, llm=None, config: dict | None = None) -> None:
        self.state = StateStore(tmp_path / "research")
        self.ctx = PluginContext(instance=None, session_dir=tmp_path, state=self.state, agent=None,
                                llm=llm, language="en", clock=lambda: 1000.0,
                                emit=lambda intent: None, artefact=lambda name, text: None)
        self.block: ResearchPlugin = make_plugin()
        self.block.start(self.ctx, {"search_url": SEARCH_URL, "fetch_url": FETCH_URL}
                         if config is None else config)
        self.tools = {t.name: t.fn for t in self.block.tools()}

    def call(self, tool: str, **args) -> dict:
        res = self.tools[tool](**args)
        assert set(res) == {"ok", "data", "warnings", "rev", "error"}
        return res


def _research_case(name: str) -> tuple[dict, dict]:
    return (json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8")),
            json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8")))


def test_propose_research_questions_uses_only_frame_and_topics(tmp_path):
    reply = json.dumps({"questions": [
        "When was the river park built?",
        "Who funded the park's renovation?",
        "What businesses operated at the market square?",
        "A fourth question that must be dropped"]})
    llm = FakeLlm(reply)
    rig = Rig(tmp_path, llm)
    frame = {"place": "a river town", "time": "the 1970s"}
    topics = ["work at the river", "the market square"]
    res = rig.call("propose_research_questions", frame=frame, topics=topics)
    assert res["ok"] and res["error"] is None
    assert len(res["data"]["questions"]) == 3   # MAX_ANFRAGEN
    assert res["data"]["questions"][0] == "When was the river park built?"
    system, user = llm.calls[0]
    sent = json.loads(user)
    assert set(sent) == {"language", "frame", "topics"}
    assert sent["frame"] == frame and sent["topics"] == topics


def test_run_research_without_configured_search_service_does_nothing(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(broker, "search", lambda *a, **k: called.append("search") or [])
    monkeypatch.setattr(broker, "fetch", lambda *a, **k: called.append("fetch") or "")
    rig = Rig(tmp_path, FakeLlm(), config={})
    res = rig.call("run_research", question="When was the park built?")
    assert not res["ok"]
    assert res["error"] == "not_configured: research"
    assert called == []
    assert rig.state.read("state.json") == {}
    # a search_url with no fetch_url is just as unconfigured
    rig2 = Rig(tmp_path / "2", FakeLlm(), config={"search_url": SEARCH_URL})
    res2 = rig2.call("run_research", question="x")
    assert res2["error"] == "not_configured: research"
    assert called == []


def test_run_research_matches_golden(tmp_path, monkeypatch):
    data, expected = _research_case("collect-basic")

    def fake_search(url, query, *, limit=broker.MAX_SEITEN, timeout_s=10.0, opener=None):
        assert url == SEARCH_URL and query == data["question"]
        return data["search_hits"]

    def fake_fetch(url, target, *, timeout_s=10.0, opener=None):
        assert url == FETCH_URL
        return data["pages"][target]

    monkeypatch.setattr(broker, "search", fake_search)
    monkeypatch.setattr(broker, "fetch", fake_fetch)
    rig = Rig(tmp_path, FakeLlm(data["llm_reply"]))
    res = rig.call("run_research", question=data["question"])
    assert res == expected
    saved = rig.state.read("state.json")
    assert saved["cards"][0]["question"] == data["question"]
    assert saved["cards"][0]["url"] == expected["data"]["cards"][0]["url"]


def test_run_research_drops_unverified_claims_and_leaves_no_card_when_none_survive(tmp_path, monkeypatch):
    hits = [{"url": "https://example.org/x", "title": "X", "snippet": "s"}]
    pages = {"https://example.org/x": "A short page about something entirely unrelated to the question asked."}
    reply = json.dumps({"claims": [
        {"page": 1, "claim": "a glued claim", "evidence": "a quote that was never on that page"}]})
    monkeypatch.setattr(broker, "search", lambda url, query, **k: hits)
    monkeypatch.setattr(broker, "fetch", lambda url, target, **k: pages[target])
    rig = Rig(tmp_path, FakeLlm(reply))
    res = rig.call("run_research", question="Was anything found?")
    assert res["ok"] and res["error"] is None
    assert res["data"]["cards"] == []
    assert res["data"]["dropped"]["not_verbatim"] == 1
    assert rig.state.read("state.json")["cards"] == []


def test_run_research_fetches_are_bounded_to_max_seiten_pages(tmp_path, monkeypatch):
    hits = [{"url": f"https://example.org/{n}", "title": f"Page {n}", "snippet": ""} for n in range(7)]
    fetched = []

    def fake_fetch(url, target, **k):
        fetched.append(target)
        return f"text of {target}, long enough to be a real sentence about something."

    monkeypatch.setattr(broker, "search", lambda url, query, **k: hits)
    monkeypatch.setattr(broker, "fetch", fake_fetch)
    rig = Rig(tmp_path, FakeLlm(json.dumps({"claims": []})))
    res = rig.call("run_research", question="q")
    assert res["ok"]
    assert len(fetched) == broker.MAX_SEITEN == 5
    assert res["data"]["searched_pages"] == broker.MAX_SEITEN
