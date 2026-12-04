# CoThinker — InScribe production surface: discussion and interview audio
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Connects a group's browser audio to the in-process STT transport
(`shared/stt.py`, `shared/stt_inprocess.py`) and feeds its recognised
finals into `SessionHost.feed_final`.

One `AudioHub` serves every group of a running surface. Its `GroupAudio`
per group holds the lazily-started STT session, the calibration the group
last reported, and the buffer-watchdog reports `app.py`'s routes forward
here. The session starts on the first audio chunk of a group and is
closed through `Group.on_stop` (set the first time a group's audio state
is touched) when `SessionHost.stop_group` ends the group.

The in-process transport emits no `mic_gate` event (that only existed on
the old SSE wire): the listen state and the mic level shown to the group
are computed here, on the PCM bytes already in hand before `send_pcm`,
and published as a `status` view intent (`shared.surface.ViewIntent`,
audience "room") directly on the group's intent board -- the same board a
block's `ctx.emit` writes to, reached here without a `BlockContext`
because this is page-level surface code, not a block.

The RMS-to-percentage mapping and the calibration fallback are a direct
port of the previous application's client-side level bar: `PEGEL_MAX_RMS`
scales the bar, `KAL_SCHWELLE_FALLBACK` is the speech threshold used
before a group has calibrated. The previous client never sent its level
reading to the server (it drew its own bar locally from the microphone),
so there is nothing to forward; the level shown here is computed fresh
from the audio each group's session actually receives.
"""
from __future__ import annotations

import struct
import threading
import time
from typing import Callable, Mapping

from shared.stt import SttConfig, TranscriptEvent, open_stt
from shared.surface import ViewIntent

from .session_host import Group, SessionHost

#: The bar is full at this RMS (previous application's `chat.js`, `pegelAn()`).
PEGEL_MAX_RMS = 0.3
#: The speech threshold before a group has calibrated (previous
#: application's `chat.js`, `KAL_SCHWELLE_FALLBACK`).
CALIBRATION_FALLBACK_THRESHOLD = 0.006
#: Clamp of a reported calibration threshold (previous application's
#: `chat.js`, `KAL_SCHWELLE_ABS_MIN`/`KAL_SCHWELLE_ABS_MAX`).
CALIBRATION_THRESHOLD_MIN = 0.004
CALIBRATION_THRESHOLD_MAX = 0.08

#: `kalibrierung` with an empty body: the group asks to pass the mic around
#: instead of one person calibrating alone (previous application's
#: `chat.js`, `kalibrierungModus`).
CALIBRATION_MODE_PASS_THE_MIC = "pass-the-mic"

ENGINE = "speechmatics-eu"
INTENT_ID = "audio:listen"
BLOCK_ID = "audio"


def _rms(pcm16: bytes) -> float:
    """The root-mean-square level of s16le mono PCM, 0.0 for no samples."""
    n = len(pcm16) // 2
    if n == 0:
        return 0.0
    samples = struct.unpack(f"<{n}h", pcm16[: n * 2])
    mean_sq = sum(s * s for s in samples) / n
    return (mean_sq ** 0.5) / 32768.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class GroupAudio:
    """One group's audio state: the lock guards every field below."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.stt = None  # SttAudioSession | None
        self.reader: threading.Thread | None = None
        self.calibration: dict | None = None          # {"boden","rede","schwelle"}
        self.calibration_mode: str | None = None
        self.buffer_reports: list[dict] = []
        self._last_status: tuple | None = None

    @property
    def threshold(self) -> float:
        if self.calibration is not None:
            return self.calibration["schwelle"]
        return CALIBRATION_FALLBACK_THRESHOLD


class AudioHub:
    """Owns one `GroupAudio` per group and the STT sessions behind them.

    `engine_factory` is for tests only (`shared.stt.open_stt`'s own
    escape from a real Speechmatics connection); production leaves it
    `None` and supplies `api_key` instead.
    """

    def __init__(self, host: SessionHost, *, api_key: str | None = None,
                 engine_factory: Callable | None = None,
                 clock: Callable[[], float] = time.time,
                 log: Callable[[str], None] = print) -> None:
        self._host = host
        self._api_key = api_key
        self._engine_factory = engine_factory
        self._clock = clock
        self._log = log
        self._lock = threading.Lock()
        self._states: dict[str, GroupAudio] = {}

    # -- per-group state -----------------------------------------------------
    def _state_for(self, group: Group) -> GroupAudio:
        with self._lock:
            state = self._states.get(group.group_id)
            if state is None:
                state = self._states[group.group_id] = GroupAudio()
                group.on_stop = lambda gid=group.group_id: self._stop(gid)
            return state

    def _stop(self, group_id: str) -> None:
        with self._lock:
            state = self._states.pop(group_id, None)
        if state is None:
            return
        with state.lock:
            session, state.stt = state.stt, None
        if session is not None:
            session.close()

    def _ensure_session(self, group: Group, state: GroupAudio):
        with state.lock:
            if state.stt is None:
                cfg = SttConfig(transport="inprocess", url="", engine=ENGINE,
                                language=group.language, api_key=self._api_key,
                                recognizer_id=group.group_id)
                state.stt = open_stt(cfg, engine_factory=self._engine_factory)
                reader = threading.Thread(
                    target=self._read_loop, args=(group, state.stt),
                    name=f"stt-reader-{group.group_id}", daemon=True)
                state.reader = reader
                reader.start()
            return state.stt

    def _read_loop(self, group: Group, session) -> None:
        try:
            for ev in session.events():
                self._feed(group, ev)
        except Exception as e:  # noqa: BLE001 -- a dead reader must not crash the process
            self._log(f"audio: stt reader for {group.group_id!r} failed: {type(e).__name__}")

    def _feed(self, group: Group, ev: TranscriptEvent) -> None:
        if ev.type != "final":
            return
        text = (ev.text or "").strip()
        if not text:
            return
        self._host.feed_final(group, {
            "text": text, "speaker": ev.speaker, "turn_id": ev.turn_id,
            "t_start": ev.t_start, "t_end": ev.t_end, "at": ev.timestamp,
        })

    # -- audio -----------------------------------------------------------------
    def handle_audio(self, group: Group, pcm: bytes) -> dict:
        """Forwards one chunk to the group's STT session and refreshes the
        listen-state/level status intent. `pcm` is s16le mono 16 kHz, same
        as `SttAudioSession.send_pcm` expects."""
        state = self._state_for(group)
        session = self._ensure_session(group, state)
        session.send_pcm(pcm)
        return self._update_status(group, state, session, pcm)

    def _update_status(self, group: Group, state: GroupAudio, session, pcm: bytes) -> dict:
        rms = _rms(pcm)
        level = min(100, round(rms / PEGEL_MAX_RMS * 100))
        with state.lock:
            threshold = state.threshold
        over = rms > threshold
        listen_state = ("transcribing" if over else "listening") if session.state == "ok" else session.state
        current = (listen_state, level, over)
        with state.lock:
            changed = current != state._last_status
            if changed:
                state._last_status = current
        if changed:
            group.runtime.intents.put(ViewIntent(
                id=INTENT_ID, block=BLOCK_ID, kind="status", audience="room",
                payload={"state": listen_state, "detail": {"level": level, "over_threshold": over}}))
        return {"ok": True, "state": listen_state, "level": level, "over_threshold": over}

    # -- calibration -------------------------------------------------------------
    def handle_calibration(self, group: Group, data: Mapping[str, object]) -> dict:
        """Empty body: the group switches to pass-the-mic calibration.
        Otherwise `boden`/`rede`/`schwelle` (all three, all numbers) become
        the group's fixed speech threshold; calibration mode ends."""
        state = self._state_for(group)
        if not data:
            with state.lock:
                state.calibration_mode = CALIBRATION_MODE_PASS_THE_MIC
            return {"ok": True}
        values = {}
        for name in ("boden", "rede", "schwelle"):
            value = data.get(name)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"calibration needs a numeric {name!r}")
            values[name] = float(value)
        values["schwelle"] = _clamp(values["schwelle"], CALIBRATION_THRESHOLD_MIN,
                                    CALIBRATION_THRESHOLD_MAX)
        with state.lock:
            state.calibration = values
            state.calibration_mode = None
        return {"ok": True}

    # -- upload-buffer watchdog ---------------------------------------------------
    def handle_buffer_report(self, group: Group, data: Mapping[str, object]) -> dict:
        """The client's own upload-buffer watchdog report: how many
        segments it still holds, and whether it looks stuck. Diagnostic
        only; kept per group, in arrival order."""
        state = self._state_for(group)
        count = data.get("anzahl", data.get("count"))
        count = count if isinstance(count, int) and not isinstance(count, bool) else 0
        hanging = bool(data.get("haengt", data.get("hanging")))
        report = {"count": count, "hanging": hanging, "at": self._clock()}
        with state.lock:
            state.buffer_reports.append(report)
        return {"ok": True}

    def buffer_reports(self, group_id: str) -> list[dict]:
        state = self._states.get(group_id)
        return list(state.buffer_reports) if state is not None else []

    def session_state(self, group_id: str) -> str | None:
        """The group's STT session state ("connecting"/"ok"/"degraded"/
        "closed"), or None before the first audio chunk."""
        state = self._states.get(group_id)
        return state.stt.state if state is not None and state.stt is not None else None
