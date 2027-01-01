# CoThinker — tests for the write-text block's long format
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The long format (stage script, revision, shortening, acceptance, notes, stage card) against
the golden files under `tests/golden/write_text/long/`, which were recorded from the previous
implementation's final state on invented input. The model is a fake that returns the replies
recorded in the input files.

The recorded prompts are the previous implementation's German user prompts. The port keeps the
German section headers under `prompt_language = "de"`, so the prompt comparisons are exact. The
unrecorded exception is the "moment" format hint: its recorded text named a production-specific
voice scheme and emoji, so the port words it generically.

The scene rows the harness feeds are the piece's own shape (`id`, `order`, `card_type`, `card_about`,
`points`, `card_quotes`, `card_confirmed`, `text`), as piece-model stores them.

Deliberate deviations from the recordings. Acceptance requires exactly 8 tests, so they are not
separate tests: each is an inline assertion with a `# deviation:` comment saying what differs and
why. They are: the mirror pass for a single-language reply (test 2); the stage-script revision keeps
the previous version in the block's record (test 3); the prose revision prompt carries the previous
text, and `model` is recorded only when the port was given one (test 3); an unknown scene is an
error, not a chat line (tests 4 and 5); acceptance is per language, writes no chat lines and does
not start the next scene, and the journal line is English (test 5); a problem is a warning, not an
incident entry (test 1). The "moment" format hint is reworded and no recording covers a moment
card, so it is unverified.

Golden fields that are not asserted, and why: `scene_helpers` token budget, constants and overview
(the streaming and token-budget paths are not ported) and `work_lines` (the module is not wired to
any event yet); `text_it` of the chat-text case (single language there).

python3 -m pytest -q tests/test_write_text_long.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from plugins.write_text import make_plugin
from plugins.write_text.long import revise, script, stage_card
from plugins.write_text.long import scene as scene_mod
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.surface import ViewIntent

GOLDEN = Path(__file__).resolve().parent / "golden" / "write_text" / "long"


def _load(case: str) -> tuple[dict, dict]:
    read = lambda kind: json.loads((GOLDEN / f"{case}.{kind}.json").read_text(encoding="utf-8"))  # noqa: E731
    return read("input"), read("expected")


class FakeLlm:
    """Pops one recorded reply per call; a reply `{"raise": ...}` fails the call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls: list[tuple[str, str]] = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        reply = self.replies.pop(0)
        if isinstance(reply, dict) and "raise" in reply:
            raise RuntimeError(reply["raise"])
        return reply if isinstance(reply, str) else json.dumps(reply)


class TakingModelLlm(FakeLlm):
    """A model port that does take a `model` argument."""

    def __init__(self, replies):
        super().__init__(replies)
        self.models: list = []

    def complete(self, system, user, *, timeout_s=60, model=None):
        self.models.append(model)
        return super().complete(system, user, timeout_s=timeout_s)


class Harness:
    def __init__(self, tmp_path, llm, scenes, **config):
        self.intents: list = []
        self.llm = llm
        ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks"),
                           agent=None, llm=llm, language="en", clock=lambda: 0.0, emit=self.intents.append,
                           artefact=lambda name, text: None)
        self.block = make_plugin()
        self.block.start(ctx, {"mode": "long", "prompt_language": "de", **config})
        self.tools = {t.name: t.fn for t in self.block.tools()}
        self.block.on_event(CoreEvent("block_output", {"from": "piece-model", "scene_cards": [
            _scene_row(s) for s in scenes]}))

    def call(self, name, **args):
        result = self.tools[name](**args)
        events = list(self.block.on_event(CoreEvent("block_output", {
            "from": "write-text", "tool_call": {"tool": name, "rev": None}})))
        return result, events

    def last_prompt(self) -> str:
        return self.llm.calls[-1][1]


def _scene_row(s: dict) -> dict:
    """A recorded scene as the piece holds it: flat card fields, `text` per language."""
    card = s["card"]
    texts = {k: s[v] for k, v in (("en", "text"), ("it", "text_it")) if s.get(v)}
    return {"id": s["number"], "order": s["number"], "title": s["title"], "card_type": card["typ"],
            "card_about": card["worum"], "points": card["punkte"], "card_quotes": card["zitate"],
            "card_confirmed": True, **({"text": texts} if texts else {})}


def _texts(events) -> list[dict]:
    return [e.payload["text"] for e in events if e.kind == "block_output" and "text" in e.payload]


def _stage_reply(text: str, head: str = "") -> dict:
    return {"text": text, "kopf": head}


# --- 1 ---------------------------------------------------------------------------------------

def test_stage_script_from_cards_matches_golden(tmp_path):
    inp, expected = _load("stage_script_from_cards")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"]), inp["scenes"])
    assert h.block.long.book.first_open("en") == expected["first_open_scene_before"]
    for run in expected["runs"]:
        result, events = h.call("write_scene_text", scene=run["scene"])
        assert result["ok"] is True and result["error"] is None
        # deviation: the recording lists `incidents`; the port reports a problem as a warning instead
        assert result["warnings"] == [] and expected["incidents"] == []
        assert h.last_prompt() == run["user_prompt"]
        assert result["data"]["text"] == run["stored"]["text"]
        assert result["data"]["final"] == {"en": False}
        assert result["data"]["stage_head"] == run["stage_head"]
        # the block never writes the piece: the text leaves as a block_output for piece-model
        assert _texts(events) == [{"scene": run["scene"], "language": "en", "text": run["stored"]["text"],
                                   "source": "write-text"}]
        assert all(e.payload["from"] == "write-text" for e in events)
    assert len(h.llm.calls) == len(expected["runs"])
    assert h.block.long.book.first_open("en") == expected["first_open_scene_after"]    # nothing accepted
    got = {k: script.final_text(v) for k, v in {
        "none": None, "empty": "",
        "open_line_dropped_and_inline_open_removed": "[OPEN: x]\nADA: Hi [OPEN: y] there.\n(OPEN)\n",
        "quote_box_becomes_plain_text": "> *Interview quote (3):* \"Hello there.\" (Interview 3)",
        "italian_quote_label": "> *Citazione dall'intervista (2):* \"Ciao.\" (Intervista 2)",
        "blank_lines_collapsed": "A\n\n\n\n\nB\n\n\n"}.items()}
    assert got == expected["final_text_cases"]
    assert script.needs_head(h.block.long.book.ordered()) is expected["needs_head"]


# --- 2 ---------------------------------------------------------------------------------------

def test_bilingual_script_splits_languages(tmp_path):
    inp, expected = _load("bilingual_script")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"]), inp["scenes"], bilingual=True,
                second_language="it")
    first, second = expected["runs"]
    result, events = h.call("write_scene_text", scene=1)
    assert h.last_prompt() == first["user_prompt"]
    assert (result["data"]["texts"]["en"], result["data"]["texts"]["it"]) == (
        first["stored"]["text"], first["stored"]["text_it"])
    assert [t["language"] for t in _texts(events)] == ["en", "it"]
    assert len(h.llm.calls) == 1                      # split, no mirror call

    result, _ = h.call("write_scene_text", scene=2)
    assert h.last_prompt() == second["user_prompt"]
    assert result["data"]["texts"]["en"] == second["stored"]["text"]
    # deliberate deviation: the recorded run mirrors the missing language in a second model call
    # (`skript_spiegel`); the port leaves that to the translation block and says so
    assert "it" not in result["data"]["texts"] and len(h.llm.calls) == 2
    assert any(w.startswith("second_language_missing") for w in result["warnings"])

    for case in expected["split_cases"]:
        assert list(script.split_languages(case["input"])) == case["result"]


# --- 3 ---------------------------------------------------------------------------------------

def test_revision_keeps_previous_version(tmp_path):
    inp, expected = _load("revision")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"]), inp["scenes"])
    accepted, _ = h.call("accept_version", scene=1, language="en")
    assert accepted["data"]["final"] == {"en": True}
    before = inp["scenes"][0]["text"]
    revision = expected["script_revision"]
    result, events = h.call("revise_text", scene=1, instruction=inp["note"])
    assert h.last_prompt() == revision["after_run"]["user_prompt"]
    assert result["data"]["text"] == revision["after_run"]["stored"]["text"]
    assert result["data"]["final"] == {"en": False}                      # a new text is open again
    assert [v["text"] for v in result["data"]["versions"]] == [before, result["data"]["text"]]
    assert result["data"]["previous"] == before
    assert _texts(events)[0]["source"] == "write-text"
    assert revision["previous_version_in_prompt"] is True and before in h.last_prompt()
    assert revision["note_in_prompt"] is True and inp["note"] in h.last_prompt()
    # deviation: the recording keeps no earlier version in the scene row (`previous_version_kept_in_scene_row`
    # is false: the source only put it into the prompt); the port keeps it as a version of the block's record,
    # because a revision must be undoable and piece-model stores every version it is handed
    assert revision["previous_version_kept_in_scene_row"] is False
    assert len(result["data"]["versions"]) == 2

    prose = expected["prose_revision"]
    expected_helpers = _load("scene_helpers")[1]
    blank = [{k: v for k, v in s.items() if k != "text"} for s in inp["scenes"]]
    p = Harness(tmp_path / "prose", FakeLlm(inp["llm_replies"]["prosa"]), blank, text_kind="prose")
    p.call("write_scene_text", scene=1)
    result, _ = p.call("revise_text", scene=1, instruction=inp["prose_note"])
    assert inp["prose_note"] in p.last_prompt() and prose["second_prompt_has_note"] is True
    # deviation: the recording's second prompt has no marker for the previous text
    # (`second_prompt_has_previous_marker` is false: the source's writer kept the scene in its own
    # conversation); the port's model call is stateless, so the prompt carries the text to revise
    assert prose["second_prompt_has_previous_marker"] is False
    assert "Bisheriger Text dieser Szene" in p.last_prompt()
    got = [{k: v[k] for k in ("number", "text", "summary", "done_differently")} for v in result["data"]["versions"]]
    assert got == [{k: v[k] for k in ("number", "text", "summary", "done_differently")}
                   for v in prose["versions"]]
    assert result["data"]["text"] == prose["current_prose"]
    # deviation: the recorded versions name the model; the shared model port takes no model argument,
    # so the port records `model` only when one was really passed, and says so once per run
    assert result["data"]["versions"][0]["model"] is None
    assert all(not w.startswith("writer_model_ignored") for w in result["warnings"])   # no writer_model set
    ignored = Harness(tmp_path / "ignored", FakeLlm(inp["llm_replies"]["prosa"]), blank, text_kind="prose",
                      writer_model="writer-model")
    shown, _ = ignored.call("write_scene_text", scene=1)
    assert shown["data"]["versions"][0]["model"] is None
    assert any(w.startswith("writer_model_ignored") for w in shown["warnings"])
    taking = TakingModelLlm(inp["llm_replies"]["prosa"])
    used = Harness(tmp_path / "used", taking, blank, text_kind="prose", writer_model="writer-model")
    shown, _ = used.call("write_scene_text", scene=1)
    assert shown["data"]["versions"][0]["model"] == "writer-model" == taking.models[0]
    assert all(not w.startswith("writer_model_ignored") for w in shown["warnings"])
    for case in expected_helpers["parse_reply"]:
        assert list(scene_mod.parse_reply(case["reply"])) == case["result"]
    sep = expected["set_aside_versions"]
    assert revise.set_aside_versions(["ADA: version one.", "ADA: version two."]) == sep["earlier_versions_field"]
    assert sep["earlier_versions_field"].count(revise.VERSION_SEPARATOR) == sep["separator_is_used"] - 1


# --- 4 ---------------------------------------------------------------------------------------

def test_shorten_scene_matches_golden(tmp_path):
    inp, expected = _load("shorten_scene")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"]), inp["scenes"])
    assert revise.shorten_note(0.75, "de") == expected["scene_note"]
    assert (expected["percent"], expected["factor"]) == (25, 0.75)
    result, events = h.call("shorten_scene", scene=inp["shorten_scene"])
    run = expected["run"]
    assert h.last_prompt() == run["user_prompt"]
    assert result["data"]["text"] == run["stored"]["text"]
    assert (result["data"]["words_before"], result["data"]["words_after"]) == (
        expected["words_before"], expected["words_after"])
    assert result["data"]["factor"] == 0.75 and _texts(events)[0]["text"] == run["stored"]["text"]

    calls = len(h.llm.calls)
    empty, events = h.call("shorten_scene", scene=inp["shorten_empty_scene"])
    assert empty["ok"] is True and empty["data"]["shortened"] is False and events == []
    assert any(w.startswith("nothing_to_shorten") for w in empty["warnings"])
    # deviation: the recording answers a missing scene with the chat line; the tool reports an error
    missing, _ = h.call("shorten_scene", scene=inp["shorten_missing_scene"])
    assert missing["ok"] is False and missing["error"].startswith("unknown_scene")
    bad, _ = h.call("shorten_scene", scene=1, factor=1.5)
    assert bad["ok"] is False and bad["error"].startswith("bad_args")
    # deviation: the recording never probes the lower boundary; the tool rejects factor=0 too
    bad_zero, _ = h.call("shorten_scene", scene=1, factor=0)
    assert bad_zero["ok"] is False and bad_zero["error"].startswith("bad_args")
    assert len(h.llm.calls) == calls
    for case in expected["scene_number_from_value"]:
        assert script.scene_number_from_value(case["value"]) == case["number"]


# --- 5 ---------------------------------------------------------------------------------------

def test_accept_version_marks_final_per_language(tmp_path):
    inp, expected = _load("accept_version")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"]), inp["scenes"], bilingual=True,
                second_language="it")
    steps = expected["steps"]
    step_scenes = steps[0]["scenes"]

    result, events = h.call("accept_version", scene=2, language="en")
    assert result["data"]["final"] == {"en": True, "it": False}          # the Italian text is still open
    assert result["data"]["first_open_scene"] == steps[0]["first_open_scene"] == 1
    assert any("scene 1 is still open" in w for w in result["warnings"])  # a warning, not a refusal
    assert _texts(events) == [{"scene": 2, "language": "en", "text": step_scenes[1]["text"],
                               "source": "write-text", "final": True}]
    # deviation: the recording answers with chat lines ("Szene 2 ist gespeichert ...") and writes the
    # journal in German; the port returns warnings and keeps an English journal line, because the chat
    # transport belongs to the surface
    assert steps[0]["model_calls"] == [] and h.llm.calls == []
    assert [s["accepted"] for s in step_scenes] == [False, True, False]
    assert h.block.long.book.journal == ["scene 2 accepted (en): The answer"]

    again, events = h.call("accept_version", scene=2, language="en")
    assert again["ok"] is True and "already_final" in " ".join(again["warnings"]) and events == []

    nothing, _ = h.call("accept_version", scene=3, language="en")        # no text yet: nothing to accept
    assert nothing["ok"] is False and nothing["error"].startswith("no_text")
    # deviation: the recording answers an unknown scene with a chat line; the tool reports an error
    unknown, _ = h.call("accept_version", scene=9, language="en")
    assert unknown["ok"] is False and unknown["error"].startswith("unknown_scene")

    result, _ = h.call("accept_version", scene=2, language="it")
    assert result["data"]["final"] == {"en": True, "it": True}
    h.call("accept_version", scene=1, language="en")
    last = steps[3]
    assert [s["accepted"] for s in last["scenes"][:2]] == [True, True]
    # deviation: in the recording, accepting scene 1 also writes scene 3 (`model_calls` holds the writer
    # and the mirror call); the port's accept never calls the model, the next scene is a separate
    # write_scene_text call (and the mirror pass belongs to the translation block, see test 2)
    assert last["model_calls"] == ["stagescript", "skript_spiegel"] and h.llm.calls == []
    written, _ = h.call("write_scene_text", scene=3)
    assert written["data"]["text"] == last["scenes"][2]["text"]
    assert written["data"]["first_open_scene"] == last["first_open_scene"] == 3
    assert written["data"]["final"] == {"en": False}


# --- 6 ---------------------------------------------------------------------------------------

def test_script_note_from_agent_needs_group_confirmation(tmp_path):
    inp, expected = _load("script_note")
    h = Harness(tmp_path, FakeLlm(inp["llm_replies"]["stagescript"] + [_stage_reply("BEN: Start.")]), inp["scenes"])
    for note in inp["saved_notes"]:
        added, _ = h.call("add_script_note", scene=1, text=note, source="group")
        assert added["ok"] is True and added["data"]["added"] is True and added["warnings"] == []
    assert added["data"]["pending"] == expected["pending_before"]

    h.call("revise_text", scene=1, instruction=inp["passed_note"])       # same note as saved: not doubled
    assert h.last_prompt() == expected["run_1"]["user_prompt"]
    notes = h.block.long.book.scene(1)["notes"]
    assert (notes["pending"], notes["used"]) == (expected["pending_after_run_1"], expected["used_after_run_1"])
    h.call("revise_text", scene=1, instruction=inp["second_passed_note"])
    assert h.last_prompt() == expected["run_2"]["user_prompt"]
    assert notes["used"] == expected["used_after_run_2"]

    held, _ = h.call("add_script_note", scene=1, text="Make it rhyme.", source="agent_proposal")
    assert held["ok"] is True and held["data"]["added"] is False
    assert held["data"]["proposals"] == ["Make it rhyme."]
    assert any(w.startswith("needs_group_confirmation") for w in held["warnings"])
    assert held["data"]["pending"] == []                                  # not part of the script notes
    confirmed, _ = h.call("add_script_note", scene=1, text="Add a pause.", source="agent_proposal",
                          confirmed_by="Cleo")
    assert confirmed["data"]["added"] is True and confirmed["data"]["pending"] == ["Add a pause."]
    assert confirmed["data"]["proposals"] == ["Make it rhyme."]
    bad, _ = h.call("add_script_note", scene=1, text="x", source="robot")
    assert bad["ok"] is False and bad["error"].startswith("bad_args")
    unknown, _ = h.call("add_script_note", scene=7, text="x", source="group")
    assert unknown["ok"] is False and unknown["error"].startswith("unknown_scene")
    h.call("revise_text", scene=1, instruction="Cut the last line.")
    assert "Add a pause." in h.last_prompt() and "Make it rhyme" not in h.last_prompt()

    for case in expected["classify"]:
        assert script.is_grammar_request(case["text"]) is case["grammar_request"]
        assert script.is_question_or_unclear(case["text"]) is case["question_or_unclear"]
        assert script.is_cancel(case["text"]) is case["cancel"]
    calls = len(h.llm.calls)
    for case in expected["change_request"]:
        result, events = h.call("revise_text", scene=1, instruction=case["note"])
        assert result["ok"] is True and result["data"]["revised"] is False and events == []
    assert len(h.llm.calls) == calls


# --- 7 ---------------------------------------------------------------------------------------

def test_stage_card_from_discussion_matches_golden_or_nothing(tmp_path):
    inp, expected = _load("stage_card_from_discussion")
    assert (stage_card.DEFAULT_TRANSCRIPT_CHARS, stage_card.NOTHING) == (
        expected["budget_default"], expected["nothing_sentinel"])
    for case, want in zip(inp["cases"], expected["cases"]):
        transcript = case.get("transcript")
        if "transcript_repeat" in case:
            r = case["transcript_repeat"]
            transcript = r["prefix"] + r["unit"] * r["count"]
        config = {"transcript_chars": int(case["env_budget"])} if case.get("env_budget") else {}
        llm = FakeLlm([case["reply"]])
        h = Harness(tmp_path / case["name"], llm, [], **config)
        h.block.on_event(CoreEvent("block_output", {"from": "piece-model", "discussion": {
            "ref": "d1", "terms": inp["setup"]["terms"], "questions": inp["setup"]["questions"],
            "setting": inp["setup"]["setting"], "story": inp["setup"]["story"], "transcript": transcript}}))
        result, events = h.call("write_stage_card", discussion_ref="d1")
        assert len(llm.calls) == 1, case["name"]                         # exactly one model call
        assert result["data"].get("card") == want["card"], case["name"]
        prompt = llm.calls[0][1]
        if isinstance(want["prompt"], str):
            assert prompt == want["prompt"], case["name"]
        else:
            p = want["prompt"]
            assert (len(prompt), hashlib.sha256(prompt.encode()).hexdigest()) == (p["chars"], p["sha256"])
            assert prompt.startswith(p["head"]) and prompt.endswith(p["tail"])
            assert p["start_marker_in_prompt"] is False
        if want["card"] is None:
            # a model that returns nothing is not an error; a failed call is
            assert result["ok"] is (want["incidents"] == []), case["name"]
            assert events == []
        else:
            assert result["ok"] is True
            assert events[0].payload == {"from": "write-text", "stage_card": {"ref": "d1", "card": want["card"]}}
        assert any(w.startswith("transcript_truncated") for w in result["warnings"]) == (
            "brainstorm_transkript_gekuerzt" in want["incidents"]), case["name"]
    unknown, _ = h.call("write_stage_card", discussion_ref="nope")
    assert unknown["ok"] is False and unknown["error"].startswith("unknown_discussion")


# --- 8 ---------------------------------------------------------------------------------------

def test_chat_text_becomes_script_when_configured(tmp_path):
    inp, expected = _load("chat_text_script")
    for config, want in zip(inp["configs"], expected["configs"]):
        h = Harness(tmp_path / config["name"], FakeLlm([]), inp["scenes"],
                    chat_text_is_script=config["chat_text_is_script"], change_in_chat=config["change_in_chat"])
        for got_reply in want["results"]:
            h.intents.clear()
            events = h.block.on_event(CoreEvent("agent_reply", {"text": got_reply["reply"]}))
            taken = _texts(events)
            assert bool(taken) is got_reply["taken_over"], (config["name"], got_reply["reply"])
            if taken:
                assert taken == [{"scene": 1, "language": "en", "text": got_reply["scene_1_after"]["text"],
                                  "source": "chat"}]
                notes = [i for i in h.intents if isinstance(i, ViewIntent)]
                assert [n.payload["message"] for n in notes] == got_reply["chat_lines"]
            else:
                assert [i for i in h.intents if isinstance(i, ViewIntent)] == []
        assert h.block.long.book.scene(1)["texts"]["en"] == want["results"][-1]["scene_1_after"]["text"]
    book = Harness(tmp_path / "detect", FakeLlm([]), inp["scenes"]).block.long.book.ordered()
    detected = [script.chat_version(book, r["reply"], "en") for r in expected["configs"][0]["results"]]
    assert detected == [r["detected"] and tuple(r["detected"]) for r in expected["configs"][0]["results"]]
    for case, want in zip(inp["diff_cases"], expected["diff_messages"]):
        assert script.diff_message(1, 3, case["old"], case["new"], case["note"], "de") == want["message"]
    for case in expected["verbatim_cases"]:
        assert script.verbatim_instead_of_model(case["chat"], case["model"]) == case["result"]
