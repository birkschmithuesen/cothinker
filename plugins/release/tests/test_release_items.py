# CoThinker — tests for the release block's published items (issue #380, ADR 0034)
"""python3 -m pytest -q plugins/release/tests/test_release_items.py"""
from __future__ import annotations

from plugins.release.logic import build_item, build_release, state_of, with_active


def quote_item(at=1000):
    return build_item(item_id="quote-c-1", kind="quote", payload={"quote": "Q."}, at_ms=at)


def test_a_new_item_is_active_and_stamped():
    assert quote_item() == {"id": "quote-c-1", "kind": "quote", "active": True,
                            "published_at": 1000, "changed_at": 1000, "payload": {"quote": "Q."}}


def test_deactivating_keeps_the_publish_time_and_the_payload():
    off = with_active(quote_item(), False, 2000)
    assert (off["active"], off["published_at"], off["changed_at"], off["payload"]) == (False, 1000, 2000, {"quote": "Q."})


def test_an_active_item_is_released():
    assert state_of(quote_item()) == "released"


def test_an_inactive_item_is_withdrawn():
    assert state_of(with_active(quote_item(), False, 2)) == "withdrawn"


def test_a_table_record_keeps_its_old_state_rule():
    prologue = {"narration": "n", "lines": [], "ending": "e"}
    released = build_release(version="v1", quote="q", prologue=prologue, table="01", poster={}, at_ms=1)
    assert state_of(released) == "released"


def test_nothing_is_none():
    assert state_of(None) == "none"


# -- items mode (issue #380, ADR 0034) ---------------------------------------
import pytest

from plugins.release import ITEM_INTENT_ID, ReleasePlugin
from shared.kernel import PluginContext, PluginError
from shared.modules import CoreEvent, StateStore
from shared.results_store import ResultsStore


def items_block(tmp_path, **extra):
    emitted = []
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks" / "release"),
                       agent=None, llm=None, language="en", clock=lambda: 1765280190.0,
                       emit=emitted.append, artefact=lambda n, t: None)
    block = ReleasePlugin()
    block.start(ctx, {"mode": "items", "store": str(tmp_path / "results.sqlite3"), **extra})
    return block, emitted, ResultsStore(tmp_path / "results.sqlite3")


def picked(cid="c-1", sender="quote-pick"):
    return CoreEvent("block_output", {"from": sender, "quote_picked": {
        "contribution_id": cid, "question_id": "q1", "question": "Q?", "crew": "Blue Herons",
        "quote": "The lake should stay open for everyone.", "span": {"start": 38, "end": 77},
        "sentences": [1, 1], "words": 7, "source": "model"}})


def curation(kind, item="quote-c-1"):
    return CoreEvent("action", {"intent_id": ITEM_INTENT_ID, "kind": kind, "person": "curation",
                                "payload": {"item": item}, "at": 1765280200.0})


def test_a_picked_quote_is_published_at_once(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    assert store.get("quote-c-1")["active"] is True


def test_the_published_item_carries_quote_crew_and_question(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    p = store.get("quote-c-1")["payload"]
    assert (p["quote"], p["crew"], p["question_id"], p["language"]) == (
        "The lake should stay open for everyone.", "Blue Herons", "q1", "en")


def test_publishing_emits_the_item_intent(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    block.on_event(picked())
    assert (emitted[-1].id, emitted[-1].kind, emitted[-1].payload["item"]["active"]) == (
        "release:item:quote-c-1", "artefact", True)


def test_a_quote_from_another_block_is_not_published(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked(sender="someone-else"))
    assert store.items() == []


def test_a_reject_action_deactivates_the_item(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    assert store.get("quote-c-1")["active"] is False


def test_deactivation_is_pushed_as_an_intent(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    assert (emitted[-1].id, emitted[-1].payload["item"]["active"]) == ("release:item:quote-c-1", False)


def test_an_accept_action_reactivates_the_item(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    block.on_event(curation("accept"))
    assert store.get("quote-c-1")["active"] is True


def test_an_action_on_an_unknown_item_does_nothing(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    assert block.on_event(curation("reject", item="nope")) == () and emitted == []


def test_items_mode_needs_a_store(tmp_path):
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"), agent=None,
                       llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None, artefact=lambda n, t: None)
    with pytest.raises(PluginError):
        ReleasePlugin().start(ctx, {"mode": "items"})


def test_an_unknown_mode_is_refused(tmp_path):
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"), agent=None,
                       llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None, artefact=lambda n, t: None)
    with pytest.raises(PluginError):
        ReleasePlugin().start(ctx, {"mode": "queue"})
