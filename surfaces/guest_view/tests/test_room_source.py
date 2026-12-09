"""room_intents: only phase:bar from the room board and each table's own release record."""
from __future__ import annotations

from types import SimpleNamespace

from shared.surface import ViewIntent
from surfaces.guest_view.room_source import room_intents


def board(*items):
    return SimpleNamespace(intents=SimpleNamespace(current=lambda: list(items)))


def i(id_, block="x"):
    return ViewIntent(id=id_, block=block, kind="status", audience="room", payload={})


def test_reads_phase_bar_and_own_release_only():
    room = SimpleNamespace(
        room_runtime=board(i("phase:bar", "phase"), i("queue:room")),
        tables={"01": SimpleNamespace(runtime=board(i("release:01", "release"), i("release:02", "release"),
                                                    i("poster:01")))})
    assert [x.id for x in room_intents(room)] == ["phase:bar", "release:01"]


def test_table_without_runtime_is_skipped():
    room = SimpleNamespace(room_runtime=board(), tables={"01": SimpleNamespace()})
    assert room_intents(room) == []
