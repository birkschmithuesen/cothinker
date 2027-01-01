# CoThinker — surfaces/inscribe_workshop: browser audio into the in-process STT API
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Connects one table's browser audio (`static/table.js`'s `sendPcm`/`onWorklet`)
to the STT API's in-process transport (`shared/stt.py`/`shared/stt_inprocess.py`,
ADR 0003/0004): one recognition session per table, speaker labels from the
pipeline's `MicHolderStage` (`stt/pipeline/speaker_labels/mic_holder.py`), and
every final through `Room.feed_final` (`room.py`).

`open_table_session` never falls back to another engine: it is a thin,
unconditional pass to `shared.stt.open_stt`, which already refuses any engine
but `"speechmatics-eu"` (ADR 0003/0004's only in-process engine).
"""
from __future__ import annotations

import threading
from dataclasses import replace
from typing import Callable, Iterable, Mapping

from shared.stt import SttAudioSession, SttConfig, TranscriptEvent, open_stt as _open_stt
from shared.surface import ViewIntent
from stt.pipeline.speaker_labels.mic_holder import MicHolderStage

FeedFinal = Callable[[str, Mapping], None]

# `Room.feed_final`'s own field names (`UTTERANCE_KEYS`, `room.py`) <- the
# matching `TranscriptEvent` field; `at` is the event's wall timestamp.
_FINAL_FIELDS = (("text", "text"), ("speaker", "speaker"), ("turn_id", "turn_id"),
                 ("t_start", "t_start"), ("t_end", "t_end"), ("at", "timestamp"))


def final_from_event(ev: TranscriptEvent) -> dict:
    """A `final` `TranscriptEvent` as the dict `Room.feed_final` expects."""
    return {dest: getattr(ev, src) for dest, src in _FINAL_FIELDS}


def open_table_session(nn: str, cfg: SttConfig, stage: MicHolderStage, *,
                       open_stt: Callable[[SttConfig], SttAudioSession] = _open_stt
                       ) -> SttAudioSession:
    """One in-process STT session for table `nn`, labelled by `stage`. `stage`
    is prepended to `cfg.stages` so the mic-holder label is applied before any
    stage the caller already configured."""
    return open_stt(replace(cfg, stages=(stage,) + tuple(cfg.stages)))


def feed_finals(events: Iterable[TranscriptEvent], nn: str, feed_final: FeedFinal) -> None:
    """Every `final` of `events` (`SttAudioSession.events()`, a blocking
    iterator) through `feed_final`. Run this on a worker thread -- never the
    asyncio loop a websocket handler runs on."""
    for ev in events:
        if ev.type == "final":
            feed_final(nn, final_from_event(ev))


def start_reader(session: SttAudioSession, nn: str, feed_final: FeedFinal) -> threading.Thread:
    """Starts `feed_finals` on its own daemon thread and returns it."""
    t = threading.Thread(target=feed_finals, args=(session.events(), nn, feed_final),
                         name=f"stt-audio-{nn}", daemon=True)
    t.start()
    return t


def flush_table(session: SttAudioSession, nn: str, feed_final: FeedFinal) -> None:
    """At a turn's Done: force every open utterance final and feed the result
    through `feed_final`, before the turn state changes."""
    for ev in session.flush():
        feed_final(nn, final_from_event(ev))


def seat_status_intent(seat: int, msg: Mapping) -> ViewIntent:
    """The browser's own `vad` message (`static/table.js`'s `onWorklet`:
    `{type: "vad", speaking, t, id}`) as a per-seat status intent -- the
    in-process transport emits no `mic_gate` event of its own to replace."""
    return ViewIntent(id="seat:status", block="audio", kind="status",
                      audience=f"person:P{seat}", payload={"seat": seat,
                      "speaking": msg.get("speaking") is True})


def wire_mic_holder(nn: str, stage: MicHolderStage, *, room_runtime, table_runtime) -> None:
    """`stage.set_holder()` from holder outputs (`{"holder": {"before",
    "after", "at"}}`, the shape `plugins/speaker_queue` emits and
    `plugins/speaking_share` already consumes): this table's own blocks use
    bare person ids (already table-local); the room's speaker-queue uses
    table-qualified ids (`"<nn>:<person>"`) for its single, room-wide floor,
    so only a change into or out of this table is applied."""
    prefix = f"{nn}:"

    def from_room(payload: Mapping) -> None:
        holder = payload.get("holder")
        if not isinstance(holder, Mapping):
            return
        after, before, at = holder.get("after"), holder.get("before"), holder.get("at")
        if isinstance(after, str) and after.startswith(prefix):
            stage.set_holder(after[len(prefix):], at)
        elif isinstance(before, str) and before.startswith(prefix):
            stage.set_holder(None, at)

    def from_table(payload: Mapping) -> None:
        holder = payload.get("holder")
        if isinstance(holder, Mapping):
            stage.set_holder(holder.get("after"), holder.get("at"))

    room_runtime.on_output(from_room)
    table_runtime.on_output(from_table)
