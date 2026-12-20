"""Hold rule of `shared.utterance.UtteranceCollector`: an utterance that does
not end in sentence punctuation is held after `EndOfUtterance` (packet gaps
trigger EOU mid-sentence) and merged with a same-speaker continuation."""
from shared.utterance import DEFAULT_HOLD_S, UtteranceCollector


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _make(hold_s=DEFAULT_HOLD_S, **kw):
    out, clock = [], Clock()
    col = UtteranceCollector(
        on_flush=lambda text, label, start, end, vol: out.append((text, label, start, end)),
        hold_s=hold_s, clock=clock, **kw)
    return col, out, clock


def test_default_hold_covers_p90_gap_beyond_eou():
    # baseline.yaml gap_profiles.track-a p90 1.90 s; eou 1.0 s
    assert DEFAULT_HOLD_S >= 1.90 - 1.0


def test_same_speaker_continues_gives_one_utterance():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    assert out == []
    clock.t += 1.0
    col.on_final("meeting to friday.", "S1", 3.5, 5.0)
    col.on_eou()
    assert out == [("we should move the meeting to friday.", "S1", 0.0, 5.0)]


def test_sentence_end_flushes_immediately():
    for end in (".", "?", "!", "…", '."'):
        col, out, _ = _make()
        col.on_final(f"that is it{end}", "S1", 0.0, 1.0)
        col.on_eou()
        assert len(out) == 1, end


def test_speaker_change_flushes_held_utterance():
    col, out, _ = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    col.on_final("yes", "S2", 2.5, 3.0)
    assert out == [("we should move the", "S1", 0.0, 2.0)]
    col.on_eou()                     # "yes" has no sentence end: held in its turn
    assert len(out) == 1
    col.flush()
    assert [o[0] for o in out] == ["we should move the", "yes"]


def test_speaker_change_via_partial_flushes_held_utterance():
    col, out, _ = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    col.current_utt_id("S2")
    assert len(out) == 1


def test_timeout_flushes_via_poll():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    assert abs(col.hold_remaining() - DEFAULT_HOLD_S) < 1e-6
    clock.t += DEFAULT_HOLD_S - 0.1
    col.poll()
    assert out == []
    clock.t += 0.2
    col.poll()
    assert len(out) == 1
    assert col.hold_remaining() is None


def test_continuation_after_timeout_is_a_new_utterance():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    clock.t += DEFAULT_HOLD_S + 0.5
    col.on_final("meeting to friday.", "S1", 9.0, 10.0)
    assert [o[0] for o in out] == ["we should move the"]
    col.on_eou()
    assert [o[0] for o in out] == ["we should move the", "meeting to friday."]


def test_explicit_flush_never_loses_a_held_utterance():
    col, out, _ = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    col.flush()                      # close / stream end
    assert len(out) == 1
    assert col.hold_remaining() is None


def test_second_eou_does_not_extend_the_hold():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    clock.t += DEFAULT_HOLD_S - 0.1
    col.on_eou()
    assert col.hold_remaining() < 0.2
    clock.t += 0.2
    col.on_eou()
    assert len(out) == 1


def test_max_utt_still_bounds_a_held_utterance():
    col, out, _ = _make(max_utt_s=5.0)
    col.on_final("one two", "S1", 0.0, 2.0)
    col.on_eou()
    col.on_final("three four", "S1", 3.0, 6.0)
    assert len(out) == 1


def test_hold_zero_restores_flush_on_every_eou():
    col, out, _ = _make(hold_s=0.0)
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    assert len(out) == 1


def test_continuation_clears_the_stale_timer_of_the_first_eou():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    assert abs(col.hold_remaining() - DEFAULT_HOLD_S) < 1e-6
    clock.t += 1.5
    col.on_final("meeting to", "S1", 3.5, 4.5)      # same speaker, no EOU yet
    assert col.hold_remaining() is None
    clock.t += DEFAULT_HOLD_S - 1.5 + 0.05          # the first EOU's deadline passes
    col.poll()
    assert out == []                                # still speaking: nothing emitted
    col.on_eou()
    col.on_final("friday.", "S1", 5.0, 5.5)
    col.on_eou()
    assert out == [("we should move the meeting to friday.", "S1", 0.0, 5.5)]


def test_poll_flushes_at_exactly_the_hold_deadline():
    col, out, clock = _make()
    col.on_final("we should move the", "S1", 0.0, 2.0)
    col.on_eou()
    clock.t += DEFAULT_HOLD_S
    col.poll()
    assert [o[0] for o in out] == ["we should move the"]
