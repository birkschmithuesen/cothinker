# CoThinker — tests for shared/results_store.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_results_store.py"""
from __future__ import annotations

import sqlite3

from shared.results_store import ResultsStore, iso_utc


def item(n: int, *, kind: str = "quote", at: int = 1000) -> dict:
    return {"id": f"quote-c-{n}", "kind": kind, "active": True, "published_at": at,
            "changed_at": at, "payload": {"quote": f"Quote {n}.", "crew": "Blue Herons"}}


def test_a_published_item_reads_back_unchanged(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    assert store.get("quote-c-1") == item(1)


def test_items_survive_a_restart(tmp_path):
    ResultsStore(tmp_path / "results.sqlite3").publish(item(1))
    assert ResultsStore(tmp_path / "results.sqlite3").get("quote-c-1") == item(1)


def test_items_come_newest_first(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1, at=1000))
    store.publish(item(2, at=3000))
    store.publish(item(3, at=2000))
    assert [i["id"] for i in store.items()] == ["quote-c-2", "quote-c-3", "quote-c-1"]


def test_active_only_leaves_out_inactive_items(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.publish(item(2))
    store.set_active("quote-c-1", False, 2000)
    assert [i["id"] for i in store.items(active_only=True)] == ["quote-c-2"]


def test_kind_filters_items(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.publish(item(2, kind="table"))
    assert [i["id"] for i in store.items(kind="quote")] == ["quote-c-1"]


def test_set_active_records_the_change_time(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    changed = store.set_active("quote-c-1", False, 5000)
    assert (changed["active"], changed["changed_at"], changed["published_at"]) == (False, 5000, 1000)


def test_set_active_can_reactivate(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.set_active("quote-c-1", False, 2000)
    assert store.set_active("quote-c-1", True, 3000)["active"] is True


def test_set_active_of_an_unknown_item_is_none(tmp_path):
    assert ResultsStore(tmp_path / "results.sqlite3").set_active("nope", False, 1) is None


def test_a_contribution_is_stored_with_its_transcript(tmp_path):
    path = tmp_path / "results.sqlite3"
    ResultsStore(path).add_contribution(contribution_id="c-1", question_id="q1", crew="Blue Herons",
                                        transcript="We met here.", late=True, at_ms=1000)
    with sqlite3.connect(path) as conn:
        row = conn.execute("SELECT question_id, crew, transcript, late, at_ms FROM contributions").fetchone()
    assert row == ("q1", "Blue Herons", "We met here.", 1, 1000)


def test_the_schema_version_is_recorded(tmp_path):
    path = tmp_path / "results.sqlite3"
    ResultsStore(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1


def test_iso_utc_formats_epoch_milliseconds():
    assert iso_utc(1765280190000) == "2025-12-09T11:36:30Z"


def test_republishing_keeps_a_deactivated_item_inactive(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1, at=1000))
    store.set_active("quote-c-1", False, 2000)
    again = store.publish(item(1, at=9000))
    assert (again["active"], again["published_at"]) == (False, 1000)


def test_republishing_replaces_the_payload(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1, at=1000))
    changed = item(1, at=9000)
    changed["payload"] = {"quote": "A new wording.", "crew": "Blue Herons"}
    again = store.publish(changed)
    assert (again["payload"], again["changed_at"]) == (changed["payload"], 9000)


def test_a_newer_schema_version_is_refused_with_a_clear_error(tmp_path):
    import pytest
    from shared.results_store import SCHEMA_VERSION
    path = tmp_path / "results.sqlite3"
    conn = sqlite3.connect(path)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    conn.close()
    with pytest.raises(RuntimeError, match="newer"):
        ResultsStore(path)


def test_an_unversioned_older_database_is_migrated_and_keeps_its_items(tmp_path):
    from shared.results_store import SCHEMA_VERSION
    path = tmp_path / "results.sqlite3"
    ResultsStore(path).publish({"id": "quote-1", "kind": "quote", "active": True, "published_at": 1,
                                "changed_at": 1, "payload": {"quote": "Q"}})
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 0")
    conn.close()
    store = ResultsStore(path)
    assert store.get("quote-1") is not None
    conn = sqlite3.connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    conn.close()
