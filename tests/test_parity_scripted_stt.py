# tests/test_parity_scripted_stt.py
import threading

import pytest

from shared.stt import SttConfig
from tools.parity.fakes import scripted_stt
from tools.parity.fakes.scripted_stt import ScriptedStt

CFG = SttConfig(transport="inprocess", url="", language="en")
SECOND = b"\x00\x00" * 16000          # 1 s of s16le mono 16 kHz


def _collect(sess, out):
    try:
        for ev in sess.events():
            out.append(ev)
    except ConnectionError:
        out.append("dropped")


def test_words_only_come_with_pcm():
    stt = ScriptedStt(["01"], word_s=0.5)
    sess = stt.open(CFG)
    got = []
    t = threading.Thread(target=_collect, args=(sess, got), daemon=True)
    t.start()
    stt.say("01", "one two three four")
    assert sess.pending_words() == 4                  # nothing released without PCM
    sess.send_pcm(SECOND)                             # 2 words worth
    assert sess.pending_words() == 2
    sess.send_pcm(SECOND)                             # rest -> final
    sess.close()
    t.join(2)
    finals = [e for e in got if e != "dropped" and e.type == "final"]
    assert [f.text for f in finals] == ["one two three four"]


def test_tables_bind_in_open_order():
    stt = ScriptedStt(["01", "02"])
    a, b = stt.open(CFG), stt.open(CFG)
    assert stt.by_table == {"01": a, "02": b}
    with pytest.raises(RuntimeError):
        stt.open(CFG)


def test_flush_forces_the_open_utterance():
    stt = ScriptedStt(["01"], word_s=10)
    sess = stt.open(CFG)
    stt.say("01", "never enough pcm")
    finals = sess.flush()
    assert [f.text for f in finals] == ["never enough pcm"] and sess.pending_words() == 0


def test_unknown_speaker_label_is_kept():
    stt = ScriptedStt(["01"], word_s=0.01)
    sess = stt.open(CFG)
    stt.say("01", "hello", speaker="unknown")
    assert sess.flush()[0].speaker == "unknown"


def test_drop_ends_events_with_connection_error():
    stt = ScriptedStt(["01"])
    sess = stt.open(CFG)
    got = []
    t = threading.Thread(target=_collect, args=(sess, got), daemon=True)
    t.start()
    sess.drop()
    t.join(2)
    assert got == ["dropped"] and sess.state == "degraded"


def test_banked_pcm_does_not_release_a_later_line_at_once():
    stt = scripted_stt.ScriptedStt(["01"], word_s=0.5)
    sess = stt.open(CFG)
    sess.send_pcm(SECOND * 10)                         # ten quiet seconds, nothing pending
    sess.say("one two three four", turn_id="t1")
    sess.send_pcm(SECOND)                               # 2 words worth, not the whole line
    assert sess.pending_words() == 2                    # flush() would force the rest, so look at the backlog


def test_the_scripted_drop_in_a_reader_thread_prints_no_traceback(monkeypatch):
    seen = []
    monkeypatch.setattr(threading, "excepthook", lambda args: seen.append(str(args.exc_value)))
    scripted_stt.ScriptedStt(["01"])
    sess = scripted_stt.ScriptedSession(CFG, "01")
    t = threading.Thread(target=lambda: list(sess.events()))
    t.start()
    sess.drop()
    t.join(5)
    assert seen == []


def test_another_exception_in_a_thread_is_still_reported(monkeypatch):
    seen = []
    monkeypatch.setattr(threading, "excepthook", lambda args: seen.append(str(args.exc_value)))
    scripted_stt.ScriptedStt(["01"])

    def boom():
        raise ConnectionError("something else")
    t = threading.Thread(target=boom)
    t.start()
    t.join(5)
    assert seen == ["something else"]
