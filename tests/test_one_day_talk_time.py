from __future__ import annotations

from pathlib import Path

from plugins.speaking_share import SpeakingSharePlugin
from shared.modules import CoreEvent


class _Ctx:
    def __init__(self, tmp: Path):
        self.emitted = []
        self.session_dir = tmp
        self.clock = lambda: 0.0

    def emit(self, intent):
        self.emitted.append(intent)


def _talk(ctx):
    return [i for i in ctx.emitted if i.id == "talk:feedback"]


def test_talk_time_only_in_the_feedback_phase(tmp_path):
    block = SpeakingSharePlugin()
    ctx = _Ctx(tmp_path)
    block.start(ctx, {})
    block.on_event(CoreEvent("block_output", {"holder": {"before": None, "after": "01:P1", "at": 0.0}}))
    block.on_event(CoreEvent("block_output", {"holder": {"before": "01:P1", "after": "02:P2", "at": 30.0}}))
    block.on_event(CoreEvent("tick", {"now": 40.0}))
    assert _talk(ctx) == []                                   # not in the feedback phase
    block.on_event(CoreEvent("phase", {"to": "8"}))
    block.on_event(CoreEvent("tick", {"now": 40.0}))
    (intent,) = _talk(ctx)
    assert intent.kind == "status" and intent.audience == "room"
    assert intent.payload == {"seconds": {"01:P1": 30.0, "02:P2": 10.0},
                              "average_seconds": 20.0, "participants": 2}
    block.on_event(CoreEvent("tick", {"now": 40.0}))
    assert len(_talk(ctx)) == 1                               # unchanged: not sent again
    block.on_event(CoreEvent("phase", {"to": "9"}))
    block.on_event(CoreEvent("tick", {"now": 50.0}))
    assert len(_talk(ctx)) == 1


def test_talk_time_reads_the_runtime_tick_key_at(tmp_path):
    # SessionRuntime.tick() dispatches {"at": clock()}, not {"now": ...}.
    block = SpeakingSharePlugin()
    ctx = _Ctx(tmp_path)
    block.start(ctx, {})
    block.on_event(CoreEvent("block_output", {"holder": {"before": None, "after": "01:P1", "at": 0.0}}))
    block.on_event(CoreEvent("phase", {"to": "8"}))
    block.on_event(CoreEvent("tick", {"at": 25.0}))
    (intent,) = _talk(ctx)
    assert intent.payload["seconds"] == {"01:P1": 25.0}
