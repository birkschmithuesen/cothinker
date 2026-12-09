"""Released records -> guest view entries; the landing switch's phase rule (issue #381)."""
from __future__ import annotations

from blocks.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view.entries import entries, phase_reached, served_name

P = {"narration": "n", "lines": [{"role": "A", "text": "t", "verbatim": []}], "ending": "…"}
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def rel(table, *, poster=True, at=1, intent_table=None):
    poster_rec = {"artefact": f"poster-{table}.png", "title": "T", "w": 768, "h": 1088, "version": 2} if poster else None
    r = build_release(version=2, quote=None, prologue=P, table=table, poster=poster_rec, at_ms=at)
    return ViewIntent(id=f"release:{intent_table or table}", block="release", kind="artefact",
                      audience="room", payload={"target": "guest-view", "released": r})


def bar(current):
    return ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                      payload={"current": current, "phases": [{"id": p, "titles": {}} for p in PHASES]})


def test_entries_are_ordered_by_table_not_release_time():
    assert [e["table"] for e in entries([rel("03", at=1), rel("01", at=9)])] == ["01", "03"]


def test_withdrawn_table_is_no_entry():
    w = rel("01")
    w = ViewIntent(id=w.id, block=w.block, kind=w.kind, audience=w.audience,
                   payload={"target": "guest-view", "released": build_withdrawal(w.payload["released"], 5)})
    assert entries([w]) == []


def test_record_under_another_tables_id_is_ignored():
    assert entries([rel("01", intent_table="02")]) == []


def test_entry_poster_is_the_titled_served_file():
    e = entries([rel("01")])[0]
    assert e["poster"]["served"] == served_name("01", 2) == "tisch-01-v2-titled.png"
    assert e["poster"]["titled"] is True


def test_no_poster_is_none():
    assert entries([rel("01", poster=False)])[0]["poster"] is None


def test_phase_rule_needs_a_phase_bar():
    assert phase_reached([], "8") is False


def test_phase_rule_uses_the_phase_order():
    assert phase_reached([bar("9")], "8") is True
    assert phase_reached([bar("8")], "8") is True
    assert phase_reached([bar("7")], "8") is False
    assert phase_reached([bar("0")], "8") is False


def test_poster_record_without_artefact_is_no_entry_poster():
    r = rel("01")
    r.payload["released"]["poster"] = {"title": "T", "w": 768, "h": 1088, "version": 2}
    assert entries([r])[0]["poster"] is None
