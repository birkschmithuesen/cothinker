# CoThinker — tests for plugins/capture_bullets's one-day table format (issue #65)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The one-day table format's live/final notes, mishearing filter, pairing
and rolling echo, each against a golden fixture recorded from the frozen
archive source (invented input, never real interview material -- see
`tests/golden/capture_bullets/`).

    python3 -m pytest -q tests/test_capture_bullets_one_day.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from plugins.capture_bullets import CaptureBulletsPlugin  # noqa: E402
from plugins.capture_bullets.echo import RollingEcho, call_echo  # noqa: E402
from plugins.capture_bullets.live_notes import (  # noqa: E402
    call_notes, is_real_answer, notes_final_prompt, notes_prompt, postprocess_notes,
    strip_speaker_subject)
from plugins.capture_bullets.mishear import with_mishear_rule  # noqa: E402
from plugins.capture_bullets.pairing import MAX_TERMS_PER_ANSWER, pair_terms  # noqa: E402
from shared.modules import CoreEvent  # noqa: E402

GOLDEN = REPO / "tests" / "golden" / "capture_bullets"


def _golden(name: str) -> tuple[dict, dict]:
    inp = json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8"))
    exp = json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8"))
    return inp, exp


class FakeReply:
    def __init__(self, text: str) -> None:
        self.text = text


class FakeClient:
    """`client.chat()`'s one duck-typed method, scripted from `llm_replies`."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []

    def chat(self, model, system, user, schema, **kwargs):
        self.calls.append({"model": model, "system": system, "user": user})
        return FakeReply(self.replies.pop(0))


def _outputs(events) -> list[dict]:
    return [e.payload for e in events if e.kind == "block_output"]


def test_pairing_matches_golden():
    inp, expected = _golden("pairing")
    got = pair_terms(inp["terms"], inp["kept"])
    assert got == expected


def test_pair_terms_caps_at_max_per_answer():
    # Three distinct, otherwise-valid terms for three kept notes -- the
    # existing golden fixture never has more than two survive its other
    # filters, so the MAX_TERMS_PER_ANSWER cap itself was untested.
    terms = [{"label": "shorter rehearsals", "note": 0, "evidence": "e0"},
             {"label": "real set", "note": 1, "evidence": "e1"},
             {"label": "mycelium panels", "note": 2, "evidence": "e2"}]
    got = pair_terms(terms, kept=[0, 1, 2])
    assert len(got) == MAX_TERMS_PER_ANSWER == 2
    assert got == [{"label": "shorter rehearsals", "note": 0, "evidence": "e0"},
                    {"label": "real set", "note": 1, "evidence": "e1"}]


def test_is_real_answer_or_boundary():
    # The docstring claims EITHER limit is enough; the golden fixture's
    # only exercised case satisfies both at once. Pin each limit alone.
    many_words = "one two three four five"  # 5 content words, no stopwords
    assert is_real_answer(many_words, speech_s=0.1) is True   # words alone
    assert is_real_answer("yes no", speech_s=10.0) is True    # speech_s alone
    assert is_real_answer("yes no", speech_s=0.1) is False    # neither


def test_mishear_filter_matches_golden():
    inp, expected = _golden("mishear")
    with_rule = with_mishear_rule(inp["prompt"])
    assert with_rule == expected["with_rule"]
    assert (with_mishear_rule(with_rule) == with_rule) == expected["idempotent"]


def test_live_notes_match_golden():
    inp, expected = _golden("live_notes")
    client = FakeClient(inp["llm_replies"])
    user = json.dumps({"questions_shown": inp["questions_shown"],
                       "transcript_so_far": inp["transcript_so_far"]}, ensure_ascii=False)
    bullets, terms, outcome = call_notes(client, "fake-model", user, system=notes_prompt("en"))
    assert {"bullets": bullets, "terms": terms, "outcome": outcome} == expected["raw"]
    assert [strip_speaker_subject(b) for b in bullets] == expected["stripped"]


def test_final_notes_match_golden():
    inp, expected = _golden("final_notes")
    client = FakeClient(inp["llm_replies"])
    user = json.dumps({"questions_shown": inp["questions_shown"],
                       "transcript_so_far": inp["transcript_so_far"]}, ensure_ascii=False)
    bullets, terms, outcome = call_notes(client, "fake-model", user, system=notes_final_prompt("en"))
    assert {"bullets": bullets, "terms": terms, "outcome": outcome} == expected["raw"]
    shown, paired = postprocess_notes(bullets, terms, inp["questions_shown"])
    assert {"shown": shown, "paired": paired} == expected["post"]

    # The block's own table-mode wiring: the same transcript, split across
    # several utterance events, closed by one segment, must reach the same
    # shown notes in ONE "bullet" block_output event (not one per note --
    # the wire layer's "bullets_live" message to the phone needs the whole
    # answer's notes together, same as `paired`'s shape).
    block = CaptureBulletsPlugin(mode="table", client=FakeClient(inp["llm_replies"]), model_id="fake-model")
    block.start(None, {})
    answer_id = "answer-1"
    block.on_event(CoreEvent("utterance", {
        "text": inp["transcript_so_far"], "speaker": "P1", "answer_id": answer_id,
        "questions_shown": inp["questions_shown"], "t_start": 0.0, "t_end": 5.0}))
    out = _outputs(block.on_event(CoreEvent("segment", {"answer_id": answer_id})))
    assert len(out) == 1
    assert out[0]["bullets"] == shown
    assert out[0]["terms"] == paired
    assert out[0]["final"] is True and out[0]["answer_id"] == answer_id


def test_echo_rolling_matches_golden():
    inp, expected = _golden("echo_rolling")
    rolling = RollingEcho(step_s=inp["step_s"], window_s=inp["window_s"],
                          pause_s=inp["pause_s"], min_words=inp["min_words"])
    fired = []
    for event in inp["events"]:
        if event["kind"] == "add":
            rolling.add_final(event["at"], event["person"], event["text"])
        else:
            got = rolling.maybe_check(event["at"])
            if got is not None:
                fired.append({"at": event["at"], "trigger": got["trigger"], "text": got["text"]})
    assert fired == expected["fired"]

    client = FakeClient(inp["llm_replies"])
    bullet, pair, outcome = call_echo(client, "fake-model", "irrelevant-user-text", system="echo-system-prompt")
    assert {"bullet": bullet, "pair": pair, "outcome": outcome} == expected["call"]

    # The block's own table-mode wiring, gated on the sort phase -- the
    # template's real phase id "5", the id the session runtime dispatches:
    # the same event sequence through CoreEvents, firing the same checks.
    block = CaptureBulletsPlugin(mode="table", client=FakeClient([inp["llm_replies"][0]] * len(expected["fired"])),
                                model_id="fake-model")
    block.start(None, {})
    block.on_event(CoreEvent("phase", {"from": "4", "to": "5"}))
    echoes = []
    for event in inp["events"]:
        if event["kind"] == "add":
            block.on_event(CoreEvent("utterance", {"text": event["text"], "speaker": event["person"],
                                                    "at": event["at"]}))
        else:
            echoes += _outputs(block.on_event(CoreEvent("segment", {"at": event["at"]})))
    assert len(echoes) == len(expected["fired"])
    assert all(o["kind"] == "echo" for o in echoes)


PAIRS = [{"a": "Volunteer rota", "b": "Sensor watering", "question": "Who waters?"},
         {"a": "Shared calendar", "b": "No calendar", "question": "One more app?"}]
TALK = "We could pair the volunteer rota with a sensor that sends an alert."


def _echo_reply(pair) -> str:
    return json.dumps({"new": True, "bullet": f"Addition for pair {pair}.", "pair": pair})


def _check(block: CaptureBulletsPlugin, at: float) -> list[dict]:
    """One utterance of new talk, then a segment after a pause long enough
    for the rolling echo to fire one check."""
    block.on_event(CoreEvent("utterance", {"text": TALK, "speaker": "P1", "at": at}))
    return _outputs(block.on_event(CoreEvent("segment", {"at": at + 4.0})))


def test_echo_pair_is_clamped_to_the_contrast_pairs_it_was_shown():
    client = FakeClient([_echo_reply(0), _echo_reply(1), _echo_reply(2), _echo_reply(-1)])
    block = CaptureBulletsPlugin(mode="table", client=client, model_id="fake-model")
    block.start(None, {})
    block.on_event(CoreEvent("phase", {"from": "4", "to": "5"}))
    # before contrast-pairs answered: the prompt says "(none yet)", no pair is valid
    first = _check(block, 0.0)
    assert "(none yet)" in client.calls[0]["user"].split("CONTRAST PAIRS")[1]
    assert first[0]["pair"] is None
    block.on_event(CoreEvent("block_output", {"from": "contrast-pairs", "pairs": PAIRS}))
    got = [_check(block, at)[0]["pair"] for at in (20.0, 40.0, 60.0)]
    assert "0: Volunteer rota <-> Sensor watering (Who waters?)" in client.calls[1]["user"]
    assert got == [1, None, None]          # 1 is real; 2 == len(pairs) and -1 were invented


def test_pairs_from_another_block_are_ignored():
    client = FakeClient([_echo_reply(0)])
    block = CaptureBulletsPlugin(mode="table", client=client, model_id="fake-model")
    block.start(None, {})
    block.on_event(CoreEvent("phase", {"from": "4", "to": "5"}))
    block.on_event(CoreEvent("block_output", {"from": "some-other-block", "pairs": PAIRS}))
    first = _check(block, 0.0)
    assert "(none yet)" in client.calls[0]["user"].split("CONTRAST PAIRS")[1]
    assert first[0]["pair"] is None


def test_sort_phase_config_key_overrides_the_default():
    block = CaptureBulletsPlugin(mode="table", client=FakeClient([_echo_reply(None)]),
                                model_id="fake-model")
    block.start(None, {"sort_phase": "5b"})
    block.on_event(CoreEvent("phase", {"from": "4", "to": "5"}))
    assert _check(block, 0.0) == []        # "5" is not this block's sort phase now
    block.on_event(CoreEvent("phase", {"from": "5", "to": "5b"}))
    assert [o["kind"] for o in _check(block, 20.0)] == ["echo"]


def test_meeting_mode_unchanged():
    full = """Hier die Eintraege.
```json
{
  "verlauf": ["Die Runde startet mit dem Budget."],
  "entscheidungen": [{"text": "Das Budget bleibt bei 5000 Euro.", "topic_id": "t1"}],
  "aufgaben": ["Anna schickt die Zahlen bis Freitag."],
  "offene_fragen": ["Wer prueft den Vertrag?"],
  "buehne": [{"action": "headline", "text": "Budget"}]
}
```
"""
    block = CaptureBulletsPlugin()
    assert block.mode == "meeting"
    block.start(None, {})
    out = _outputs(block.on_event(CoreEvent("agent_reply", {"text": full, "turn": 3})))
    assert [o for o in out if o["kind"] == "bullet"] == [
        {"from": "capture-bullets", "kind": "bullet", "section": "verlauf",
         "text": "Die Runde startet mit dem Budget.", "topic_id": "", "turn": 3},
        {"from": "capture-bullets", "kind": "bullet", "section": "entscheidungen",
         "text": "Das Budget bleibt bei 5000 Euro.", "topic_id": "t1", "turn": 3},
        {"from": "capture-bullets", "kind": "bullet", "section": "aufgaben",
         "text": "Anna schickt die Zahlen bis Freitag.", "topic_id": "", "turn": 3},
        {"from": "capture-bullets", "kind": "bullet", "section": "offene_fragen",
         "text": "Wer prueft den Vertrag?", "topic_id": "", "turn": 3},
    ]
    assert [o for o in out if o["kind"] == "stage_proposal"] == [
        {"from": "capture-bullets", "kind": "stage_proposal", "turn": 3,
         "action": {"action": "headline", "text": "Budget"}},
    ]
    # Table-mode-only events never reach the meeting-mode parser.
    assert block.on_event(CoreEvent("utterance", {"text": "hallo"})) == []
    assert block.on_event(CoreEvent("segment", {"answer_id": "x"})) == []
