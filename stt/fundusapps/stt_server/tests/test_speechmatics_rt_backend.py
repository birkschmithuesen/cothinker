"""speechmatics-rt backend: utterance collection, speaker label, timestamps.

Offline only -- a fake stream object stands in for SpeechmaticsStream.
Every text is an invented placeholder.
"""
import asyncio
import time
from types import SimpleNamespace

import numpy as np

from fundusapps.stt_server.backends import get_backend_class
from fundusapps.stt_server.backends.speechmatics_rt_backend import (
    SpeechmaticsRtBackend, _UtteranceCollector,
)
from fundusapps.stt_server.events import EventBus


def _drain(sub, deadline_s=0.3):
    out = []
    deadline = time.time() + deadline_s
    while time.time() < deadline:
        try:
            out.append(sub.get(timeout=0.05))
        except Exception:
            continue
    return out


def test_registered():
    assert get_backend_class("speechmatics-rt") is SpeechmaticsRtBackend


def test_fragments_become_one_final_per_utterance():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus)
    col.session_base_samples = 16000  # session started 1 s into the clock
    col.on_partial("eins", "S1", 0.2, 0.5)
    col.on_final("eins zwei", "S1", 0.2, 0.9)
    col.on_final("drei.", "S1", 1.0, 1.4)
    col.on_eou()
    finals = [e for e in _drain(sub) if e.type == "final"]
    assert len(finals) == 1
    f = finals[0]
    assert f.text == "eins zwei drei."
    assert f.recognizer_id == "S1"
    assert (f.t_start, f.t_end) == (1.2, 2.4)
    d = f.to_dict()
    assert d["speaker"] == "S1" and d["channel"] == "0"
    assert d["backend"] == "speechmatics-rt"


def test_speaker_resolver_overrides_the_diarization_label(monkeypatch):
    # Issue #128: a caller that knows which participant's track actually
    # carried the energy (fundusapps.bbb_tap.speaker_attribution) can
    # override the raw Speechmatics label with a real display name --
    # recognizer_id (the diarization label itself) is untouched.
    bus = EventBus()
    sub = bus.subscribe()
    seen = []

    def resolver(t_start, t_end):
        seen.append((t_start, t_end))
        return "Anna"

    col = _UtteranceCollector("0", bus, speaker_resolver=resolver)
    col.on_final("eins zwei.", "S1", 0.2, 0.9)
    col.on_eou()
    finals = [e for e in _drain(sub) if e.type == "final"]
    assert len(finals) == 1
    f = finals[0]
    assert f.recognizer_id == "S1"
    d = f.to_dict()
    assert d["speaker"] == "Anna"
    assert seen == [(0.2, 0.9)]


def test_speaker_resolver_returning_none_keeps_the_diarization_label():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus, speaker_resolver=lambda t_start, t_end: None)
    col.on_final("eins.", "S1", 0.0, 0.4)
    col.on_eou()
    finals = [e for e in _drain(sub) if e.type == "final"]
    assert finals[0].to_dict()["speaker"] == "S1"


def test_speaker_change_splits_without_eou():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus)
    col.on_final("eins", "S1", 0.0, 0.4)
    col.on_final("zwei", "S2", 0.6, 1.0)
    col.on_eou()                      # "zwei" has no sentence end: held
    col.flush()
    finals = [e for e in _drain(sub) if e.type == "final"]
    assert [(f.text, f.recognizer_id) for f in finals] == [("eins", "S1"), ("zwei", "S2")]


def test_missing_label_falls_back_to_channel():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus)
    col.on_final("eins", None, None, None)
    col.flush()
    (f,) = [e for e in _drain(sub) if e.type == "final"]
    assert f.recognizer_id == "0" and f.t_start is None and f.t_end is None


def test_max_utt_forces_a_final():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus, max_utt_s=5.0)
    col.on_final("a", "S1", 0.0, 3.0)
    col.on_final("b", "S1", 3.0, 5.5)
    assert [e.text for e in _drain(sub) if e.type == "final"] == ["a b"]


class _FakeStream:
    """The SpeechmaticsStream surface: start, send_pcm, events, close."""

    def __init__(self, script):
        self._script = script
        self.sent = 0
        self._q = asyncio.Queue()

    async def start(self):
        pass

    async def send_pcm(self, chunk):
        # Like the real service: results only follow audio.
        if not self.sent:
            for ev in self._script:
                self._q.put_nowait(ev)
        self.sent += len(chunk)

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self):
        self._q.put_nowait(None)


def _ev(kind, text="", label=None, a=None, b=None):
    return SimpleNamespace(kind=kind, text=text, speaker_label=label, start_s=a, end_s=b)


def test_enricher_finds_the_clock_via_channel():
    from fundusapps.stt_server.audio_clock import AudioClock, SpanRegistry, TimestampEnricher
    enr = TimestampEnricher()
    clock = AudioClock()
    clock.advance(16000)
    enr.register("0", clock, SpanRegistry())
    bus = EventBus()
    col = _UtteranceCollector("0", bus)
    ev = col._event("final", "eins", "S1", 0.0, 0.5)
    enr(ev)
    assert ev.audio_epoch == clock.epoch and ev.audio_epoch is not None


def test_backend_end_to_end_with_fake_stream():
    script = [_ev("partial", "hallo", "S1", 0.0, 0.3),
              _ev("final", "hallo welt.", "S1", 0.0, 0.6),
              _ev("eou"),
              _ev("final", "und du.", "S2", 1.0, 1.4),
              _ev("eou")]
    streams = []

    def factory():
        s = _FakeStream(script)
        streams.append(s)
        return s

    bus = EventBus()
    sub = bus.subscribe()
    be = SpeechmaticsRtBackend(bus, api_key="fake", stream_factory=factory)
    try:
        be.process_chunk(np.zeros(1600, dtype=np.int16), "0", audio_offset=32000)
        evs = _drain(sub, 0.8)
    finally:
        be.close()
    finals = [e for e in evs if e.type == "final"]
    assert [(f.text, f.recognizer_id, f.t_start) for f in finals] == [
        ("hallo welt.", "S1", 2.0), ("und du.", "S2", 3.0)]
    assert any(e.type == "partial" for e in evs)
    assert streams and streams[0].sent == 3200


def test_backend_flushes_a_held_utterance_on_hold_timeout_without_close():
    from shared.utterance import DEFAULT_HOLD_S
    script = [_ev("final", "wir verschieben", "S1", 0.0, 1.0),
              _ev("eou"),
              _ev("final", "das treffen", "S1", 2.5, 3.5),
              _ev("eou")]
    bus = EventBus()
    sub = bus.subscribe()
    be = SpeechmaticsRtBackend(bus, api_key="fake", stream_factory=lambda: _FakeStream(script))
    try:
        be.process_chunk(np.zeros(1600, dtype=np.int16), "0", audio_offset=0)
        evs = _drain(sub, DEFAULT_HOLD_S + 0.8)   # the loop timer flushes, no close needed
        finals = [e.text for e in evs if e.type == "final"]
    finally:
        be.close()
    assert finals == ["wir verschieben das treffen"]


def test_from_args_reads_key_from_env_only(monkeypatch):
    monkeypatch.setenv("SM_TEST_KEY", "k")
    args = SimpleNamespace(api_key_env="SM_TEST_KEY", language="de", max_delay=0.7,
                           eou_silence=0.5, max_utt=20.0, url="",
                           max_speakers=7, prefer_current_speaker=True)
    be = SpeechmaticsRtBackend.from_args(EventBus(), args)
    try:
        assert be._max_delay_s == 0.7 and be._url.startswith("wss://eu.rt.speechmatics.com")
        assert be._max_speakers == 7 and be._prefer_current_speaker is True
    finally:
        be.close()
    monkeypatch.delenv("SM_TEST_KEY")
    try:
        SpeechmaticsRtBackend.from_args(EventBus(), args)
        raise AssertionError("expected RuntimeError")
    except RuntimeError as e:
        assert "SM_TEST_KEY" in str(e)


def _stub_import_stream(monkeypatch):
    # shared.speechmatics (the real stream) pulls in a workshop/ package
    # that is not part of this sandbox; from_args's own argument handling
    # is what these two tests are after, not the real Speechmatics client.
    import fundusapps.stt_server.backends.speechmatics_rt_backend as mod
    monkeypatch.setattr(mod, "_import_stream",
                        lambda: ("wss://fake.invalid", lambda *a, **kw: None))


def test_from_args_leaves_speaker_resolver_none_without_per_track(monkeypatch):
    # Every input path except the Jitsi/BBB --per-track tap (mic, feed_wav,
    # other backends) never sets args.per_track_sidecar -- this must stay
    # the untouched S1/S2 diarization-label behaviour for all of them.
    _stub_import_stream(monkeypatch)
    monkeypatch.setenv("SM_TEST_KEY", "k")
    args = SimpleNamespace(api_key_env="SM_TEST_KEY", language="de", max_delay=0.7,
                           eou_silence=0.5, max_utt=20.0, url="",
                           max_speakers=7, prefer_current_speaker=True)
    be = SpeechmaticsRtBackend.from_args(EventBus(), args)
    try:
        assert be.speaker_resolver is None
    finally:
        be.close()


def test_from_args_builds_speaker_resolver_for_the_per_track_tap(monkeypatch, tmp_path):
    from fundusapps.stt_server.track_speaker_resolver import TrackSpeakerResolver

    _stub_import_stream(monkeypatch)
    monkeypatch.setenv("SM_TEST_KEY", "k")
    sidecar = tmp_path / "bbb-1-tracks.json"
    sidecar.write_text('{"mixed": "bbb-1.wav", "sample_rate": 16000, "tracks": {}}')
    args = SimpleNamespace(api_key_env="SM_TEST_KEY", language="de", max_delay=0.7,
                           eou_silence=0.5, max_utt=20.0, url="",
                           max_speakers=7, prefer_current_speaker=True,
                           per_track_sidecar=str(sidecar))
    be = SpeechmaticsRtBackend.from_args(EventBus(), args)
    try:
        assert isinstance(be.speaker_resolver, TrackSpeakerResolver)
    finally:
        be.close()


def test_meeting_defaults_are_the_measured_ones():
    """26.10. meeting audio (docs/stt.md, "Speechmatics defaults"): max_delay
    2.0, max_speakers 10, prefer_current_speaker off."""
    from fundusapps.stt_server.backends import speechmatics_rt_backend as m
    assert m.DEFAULT_MAX_DELAY_S == 2.0 and m.DEFAULT_MAX_SPEAKERS == 10
    be = SpeechmaticsRtBackend(EventBus(), api_key="fake")
    try:
        assert be._max_delay_s == 2.0 and be._max_speakers == 10
        assert be._prefer_current_speaker is False
        stream = be._stream_factory()
        cfg = stream._max_speakers, stream._prefer_current_speaker, stream._max_delay_s
        assert cfg == (10, False, 2.0)
    finally:
        be.close()


def test_the_real_stream_sends_the_diarization_config():
    """The factory's kwargs end up in StartRecognition, not just on the object."""
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.insert(0, str(_Path(__file__).resolve().parents[4]))
    from shared.speechmatics import sm_config
    be = SpeechmaticsRtBackend(EventBus(), api_key="fake", max_speakers=12,
                               prefer_current_speaker=True)
    try:
        st = be._stream_factory()
        dcfg = sm_config(st._speakers, False, st._language, st._max_delay_s, st._eou_silence_s,
                         max_speakers=st._max_speakers,
                         prefer_current_speaker=st._prefer_current_speaker
                         )["transcription_config"]["speaker_diarization_config"]
        assert dcfg == {"max_speakers": 12, "prefer_current_speaker": True}
    finally:
        be.close()


def test_cli_parser_defaults_for_speechmatics_rt():
    """`--max-speakers` / `--prefer-current-speaker` exist and default to the
    measured values; `--max-delay` defaults to 2.0."""
    import sys as _sys
    orig = _sys.argv.copy()
    _sys.argv = ["pytest", "vosk"]
    try:
        from fundusapps.stt_server import args as a
    finally:
        _sys.argv = orig
    ns = a.parser.parse_args(["speechmatics-rt"])
    assert (ns.max_delay, ns.max_speakers, ns.prefer_current_speaker) == (2.0, 10, False)
    ns = a.parser.parse_args(["speechmatics-rt", "--max-speakers", "4", "--prefer-current-speaker"])
    assert (ns.max_speakers, ns.prefer_current_speaker) == (4, True)


def test_parse_vocab_builds_the_custom_dictionary():
    from fundusapps.stt_server.backends.speechmatics_rt_backend import parse_vocab
    assert parse_vocab(["Robo:Robbo, Roboh", "Wiki", "", ":x"]) == [
        {"content": "Robo", "sounds_like": ["Robbo", "Roboh"]},
        {"content": "Wiki"},
    ]


def test_the_wake_name_is_in_the_dictionary_by_default():
    """Without --vocab the stream still sends Robo as additional_vocab: the
    wake phrase was misheard ("Hugo") without it."""
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.insert(0, str(_Path(__file__).resolve().parents[4]))
    from shared.speechmatics import sm_config
    be = SpeechmaticsRtBackend(EventBus(), api_key="fake")
    try:
        st = be._stream_factory()
        tcfg = sm_config(st._speakers, False, st._language, st._max_delay_s, st._eou_silence_s,
                         additional_vocab=st._additional_vocab)["transcription_config"]
        assert {"content": "Robo", "sounds_like": ["Robbo", "Roboh"]} in tcfg["additional_vocab"]
    finally:
        be.close()


def test_vocab_flag_replaces_the_default_list(monkeypatch):
    _stub_import_stream(monkeypatch)
    monkeypatch.setenv("SM_TEST_KEY", "k")
    import sys as _sys
    orig = _sys.argv.copy()
    _sys.argv = ["pytest", "vosk"]
    try:
        from fundusapps.stt_server import args as a
    finally:
        _sys.argv = orig
    ns = a.parser.parse_args(["speechmatics-rt", "--vocab", "Robo:Robbo", "--vocab", "Wiki"])
    ns.api_key_env = "SM_TEST_KEY"
    be = SpeechmaticsRtBackend.from_args(EventBus(), ns)
    try:
        assert be._additional_vocab == [{"content": "Robo", "sounds_like": ["Robbo"]},
                                        {"content": "Wiki"}]
    finally:
        be.close()


def test_eou_default_is_one_second_everywhere():
    from fundusapps.stt_server.backends import speechmatics_rt_backend as m
    assert m.DEFAULT_EOU_SILENCE_S == 1.0
    assert m.DEFAULT_EOU_SILENCE_S < m.DEFAULT_MAX_DELAY_S
    be = SpeechmaticsRtBackend(EventBus(), api_key="fake")
    try:
        assert be._eou_silence_s == 1.0
    finally:
        be.close()


def test_backend_refuses_eou_at_or_above_max_delay():
    import pytest
    with pytest.raises(ValueError, match="end-of-utterance"):
        SpeechmaticsRtBackend(EventBus(), api_key="fake", max_delay_s=2.0, eou_silence_s=2.0)  # pragma: allowlist secret


def _sm_args_module():
    import sys as _sys
    orig = _sys.argv.copy()
    _sys.argv = ["pytest", "vosk"]
    try:
        from fundusapps.stt_server import args as a
    finally:
        _sys.argv = orig
    return a


def test_cli_eou_default_is_one_second_and_valid():
    a = _sm_args_module()
    ns = a.parser.parse_args(["speechmatics-rt"])
    assert ns.eou_silence == 1.0 and ns.max_delay == 2.0
    a.validate_args(a.parser, ns)  # defaults must not trip the refusal


def test_cli_refuses_eou_equal_to_max_delay():
    import pytest
    a = _sm_args_module()
    ns = a.parser.parse_args(["speechmatics-rt", "--max-delay", "2.0", "--eou-silence", "2.0"])
    with pytest.raises(SystemExit):
        a.validate_args(a.parser, ns)


def test_cli_import_time_startup_refuses_eou_equal_to_max_delay(monkeypatch, capsys):
    """The real startup path: importing args.py parses argv and validates it.

    Independent of what other tests did to sys.modules: drop any registered copy
    (monkeypatch restores it afterwards) and import a fresh one.
    """
    import importlib
    import sys as _sys
    import pytest
    monkeypatch.delitem(_sys.modules, "fundusapps.stt_server.args", raising=False)
    monkeypatch.setattr(_sys, "argv", ["pytest", "speechmatics-rt", "--max-delay", "2.0",
                                       "--eou-silence", "2.0"])
    with pytest.raises(SystemExit) as exc:
        importlib.import_module("fundusapps.stt_server.args")
    assert exc.value.code == 2
    assert "--eou-silence" in capsys.readouterr().err
    assert "fundusapps.stt_server.args" not in _sys.modules  # no half-imported module left behind


def test_eou_mid_sentence_merges_the_continuation_and_flushes_a_held_tail():
    bus = EventBus()
    sub = bus.subscribe()
    col = _UtteranceCollector("0", bus)
    col.on_final("wir verschieben", "S1", 0.0, 1.0)
    col.on_eou()
    col.on_final("das treffen", "S1", 2.5, 3.5)
    col.on_eou()
    assert [e for e in _drain(sub) if e.type == "final"] == []
    col.flush()                       # stream end / close: never lost
    finals = [e for e in _drain(sub) if e.type == "final"]
    assert [f.text for f in finals] == ["wir verschieben das treffen"]
