# CoThinker — tests for shared/retention.py: the delete_after job (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_retention.py"""
from __future__ import annotations

import asyncio
from datetime import date

from shared.retention import is_due, purge, retention_loop

DAY = date(2030, 6, 30)


def fill(data_dir):
    (data_dir / "results.sqlite3").write_text("x")
    (data_dir / "station" / ".blocks").mkdir(parents=True)
    (data_dir / "station" / ".blocks" / "state.json").write_text("{}")


def test_not_due_the_day_before():
    assert is_due(DAY, date(2030, 6, 29)) is False


def test_due_on_the_day():
    assert is_due(DAY, DAY) is True


def test_due_after_the_day():
    assert is_due(DAY, date(2030, 7, 1)) is True


def test_never_due_without_a_date():
    assert is_due(None, date(2099, 1, 1)) is False


def test_purge_empties_the_data_dir_but_keeps_it(tmp_path):
    fill(tmp_path)
    purge(tmp_path)
    assert tmp_path.is_dir() and list(tmp_path.iterdir()) == []


def test_purge_counts_the_top_level_entries(tmp_path):
    fill(tmp_path)
    assert purge(tmp_path) == 2


def run_loop(data_dir, days, delete_after=DAY):
    """Drives the loop with a fake clock: each sleep moves to the next day."""
    calls, state = [], {"days": list(days)}

    async def sleep(_s):
        calls.append(sorted(p.name for p in data_dir.iterdir()))
        state["days"].pop(0)

    purged = []
    asyncio.run(retention_loop(data_dir, delete_after, today=lambda: state["days"][0],
                               on_purged=lambda: purged.append(True), sleep=sleep))
    return calls, purged


def test_the_loop_keeps_data_before_the_date(tmp_path):
    fill(tmp_path)
    calls, _ = run_loop(tmp_path, [date(2030, 6, 28), date(2030, 6, 29), DAY])
    assert calls == [["results.sqlite3", "station"], ["results.sqlite3", "station"]]


def test_the_loop_purges_on_the_date(tmp_path):
    fill(tmp_path)
    run_loop(tmp_path, [date(2030, 6, 29), DAY])
    assert list(tmp_path.iterdir()) == []


def test_the_loop_reports_the_purge_once(tmp_path):
    fill(tmp_path)
    _, purged = run_loop(tmp_path, [DAY])
    assert purged == [True]


def test_the_loop_without_a_date_never_purges(tmp_path):
    fill(tmp_path)
    run_loop(tmp_path, [date(2099, 1, 1)], delete_after=None)
    assert (tmp_path / "results.sqlite3").exists()


def test_a_live_store_survives_a_purge_of_its_data_dir(tmp_path):
    from shared.results_store import ResultsStore
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish({"id": "quote-1", "kind": "quote", "active": True, "published_at": 1,
                   "changed_at": 1, "payload": {"quote": "Q"}})
    purge(tmp_path)
    assert store.items() == []
    assert store.get("quote-1") is None
