# CoThinker — tests of plugins/live_transcript (the LiveTranscriptBlock)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The block's own tests: feeds `utterance`/`partial` CoreEvents, same
shapes `gateway/block_host_wiring.py::feed_utterance` and the new
`partial` host event carry, and checks the `transcript:recent` /
`transcript:partial` view intents it emits (issue #181).

    python3 -m pytest -q plugins/live_transcript/tests/test_block_live_transcript.py
"""
from __future__ import annotations

from pathlib import Path

from plugins.live_transcript import LiveTranscriptPlugin, _wall_clock_label
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore


def _ctx(tmp_path, emitted, clock=lambda: 0.0):
    return PluginContext(instance=None, session_dir=Path(tmp_path),
                        state=StateStore(Path(tmp_path) / "live-transcript"),
                        agent=None, llm=None, language="en", clock=clock,
                        emit=emitted.append, artefact=lambda name, text: None)


def _new_block(tmp_path, config=None, clock=lambda: 0.0):
    emitted = []
    block = LiveTranscriptPlugin()
    block.start(_ctx(tmp_path, emitted, clock), config or {})
    return block, emitted


def _utterance(speaker, text, turn_id, at):
    return CoreEvent("utterance", {"text": text, "speaker": speaker,
                                   "turn_id": turn_id, "at": at})


def _partial(turn_id, speaker, text, at):
    return CoreEvent("partial", {"turn_id": turn_id, "speaker": speaker,
                                 "text": text, "at": at})


def _recent_intents(emitted):
    return [i for i in emitted if i.id == "transcript:recent"]


def _partial_intents(emitted):
    return [i for i in emitted if i.id == "transcript:partial"]


def test_a_final_emits_transcript_recent_with_the_new_line(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_utterance("Mira", "hallo", "T1", at=10.0))
    recent = _recent_intents(emitted)
    assert len(recent) == 1
    assert recent[-1].kind == "transcript" and recent[-1].audience == "room"
    assert recent[-1].payload == [
        {"speaker": "Mira", "started_at": _wall_clock_label(10.0), "text": "hallo",
         "speaker_confidence": None, "speaker_source": None},
    ]


def test_recent_stays_capped_at_ten_oldest_first(tmp_path):
    block, emitted = _new_block(tmp_path)
    for i in range(12):
        block.on_event(_utterance("Mira" if i % 2 else "Jonas", f"line {i}", f"T{i}", at=float(i)))
    payload = _recent_intents(emitted)[-1].payload
    assert len(payload) == 10
    assert payload[0]["text"] == "line 2"
    assert payload[-1]["text"] == "line 11"


def test_a_final_with_empty_text_emits_nothing(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_utterance("Mira", "   ", "T1", at=10.0))
    assert emitted == []


def test_partials_build_up_the_in_progress_line(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_partial("T1", "Mira", "hal", at=5.0))
    intent = _partial_intents(emitted)[-1]
    assert intent.kind == "transcript_partial" and intent.audience == "room"
    assert intent.payload == {
        "turn_id": "T1", "speaker": "Mira", "text": "hal",
        "started_at": _wall_clock_label(5.0),
        "speaker_confidence": None, "speaker_source": None,
    }


def test_rapid_partials_for_one_turn_are_throttled(tmp_path):
    clock = {"t": 0.0}
    block, emitted = _new_block(tmp_path, clock=lambda: clock["t"])
    clock["t"] = 0.0
    block.on_event(_partial("T1", "Mira", "h", at=0.0))
    count_after_first = len(_partial_intents(emitted))
    clock["t"] = 0.05
    block.on_event(_partial("T1", "Mira", "ha", at=0.05))
    assert len(_partial_intents(emitted)) == count_after_first
    clock["t"] = 0.4
    block.on_event(_partial("T1", "Mira", "hal", at=0.4))
    assert len(_partial_intents(emitted)) == count_after_first + 1
    assert _partial_intents(emitted)[-1].payload["text"] == "hal"


def test_final_clears_the_matching_open_partial(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_partial("T1", "Mira", "hal", at=5.0))
    block.on_event(_utterance("Mira", "hallo", "T1", at=5.4))
    cleared = _partial_intents(emitted)[-1]
    assert cleared.payload == {
        "turn_id": "T1", "speaker": "Mira", "text": "",
        "started_at": _wall_clock_label(5.0),
        "speaker_confidence": None, "speaker_source": None,
    }


def test_final_for_a_different_turn_does_not_clear_the_open_partial(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_partial("T1", "Mira", "hal", at=5.0))
    block.on_event(_utterance("Jonas", "servus", "T2", at=5.4))
    assert len(_partial_intents(emitted)) == 1  # only the original partial


def test_block_is_registered_in_the_block_host_registry():
    """issue #181: same registration pattern as every other block
    (shared/block_registry.py)."""
    from shared.plugin_registry import load_plugin

    assert type(load_plugin("live-transcript")) is LiveTranscriptPlugin


# ---- speaker-attribution confidence (issue #313, ADR 0030) ----


def _measured(speaker, text, turn_id, at, cosine, source="embedding"):
    return CoreEvent("utterance", {
        "text": text, "speaker": speaker, "turn_id": turn_id, "at": at,
        "speaker_confidence": cosine, "speaker_source": source})


def test_a_line_attributed_with_a_known_cosine_carries_exactly_that_value(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_measured("Mira", "hallo", "T1", 10.0, 0.4137))
    line = _recent_intents(emitted)[-1].payload[0]
    assert line["speaker_confidence"] == 0.4137
    assert line["speaker_source"] == "embedding"


def test_a_below_threshold_line_keeps_its_measured_cosine(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_measured("unbekannt", "hallo", "T1", 10.0, 0.12))
    line = _recent_intents(emitted)[-1].payload[0]
    assert (line["speaker"], line["speaker_confidence"]) == ("unbekannt", 0.12)


def test_a_zero_cosine_is_a_measurement_not_a_missing_value(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_measured("unbekannt", "hallo", "T1", 10.0, 0.0))
    assert _recent_intents(emitted)[-1].payload[0]["speaker_confidence"] == 0.0


def test_a_line_without_measurement_carries_none(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_utterance("Mira", "hallo", "T1", at=10.0))
    line = _recent_intents(emitted)[-1].payload[0]
    assert line["speaker_confidence"] is None
    assert line["speaker_source"] is None


def test_a_label_line_names_its_source_and_has_no_number(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_measured("Mira", "hallo", "T1", 10.0, None, source="label"))
    line = _recent_intents(emitted)[-1].payload[0]
    assert (line["speaker_confidence"], line["speaker_source"]) == (None, "label")


def test_each_line_keeps_its_own_value_through_the_cap(tmp_path):
    block, emitted = _new_block(tmp_path)
    for i in range(12):
        block.on_event(_measured("Mira" if i % 2 else "Jonas", f"l{i}", f"T{i}", float(i), i / 100))
    payload = _recent_intents(emitted)[-1].payload
    assert [(p["text"], p["speaker_confidence"]) for p in payload] == [
        (f"l{i}", i / 100) for i in range(2, 12)]


def test_a_partial_carries_what_its_event_carries_and_none_otherwise(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(_partial("T1", "Mira", "hal", at=5.0))
    p = _partial_intents(emitted)[-1].payload
    assert p["speaker_confidence"] is None and p["speaker_source"] is None


def test_a_partial_event_with_attribution_passes_it_through(tmp_path):
    block, emitted = _new_block(tmp_path)
    block.on_event(CoreEvent("partial", {
        "turn_id": "T1", "speaker": "Mira", "text": "hal", "at": 5.0,
        "speaker_confidence": 0.61, "speaker_source": "embedding"}))
    p = _partial_intents(emitted)[-1].payload
    assert p["speaker_confidence"] == 0.61
    assert p["speaker_source"] == "embedding"
