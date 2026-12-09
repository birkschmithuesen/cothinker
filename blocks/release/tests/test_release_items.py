# CoThinker — tests for the release block's published items (issue #380, ADR 0034)
"""python3 -m pytest -q blocks/release/tests/test_release_items.py"""
from __future__ import annotations

from blocks.release.logic import build_item, build_release, state_of, with_active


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
    released = build_release(version="v1", quote="q", prologue="p", table="01", poster={}, at_ms=1)
    assert state_of(released) == "released"


def test_nothing_is_none():
    assert state_of(None) == "none"
