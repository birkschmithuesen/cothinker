# CoThinker — surfaces/inscribe_workshop: table-state.js under node
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`table-state.js` is pure and DOM-free by its own docstring ("No DOM
here, so node can test it"), yet nothing in this repo had ever run it --
the wire-shape defect this file guards against (issue #65) reached as
far as a socket-line assertion in
`tests/test_inscribe_workshop_surface.py` and no further: the phone's own
`applyEvent` never actually saw the message.

This test imports the real, unmodified `table-state.js` as an ES module
under node (its exports are plain named functions, so no DOM stand-in is
needed, unlike `tests/test_stage_js.py`'s served-page scripts) and feeds
it the exact message `surfaces/inscribe_workshop/wire.py`'s
`block_output_message()` produces for a capture-bullets table-mode
`block_output` payload -- proving the two sides of the wire actually
agree, not just that a JSON line was sent.

    python3 -m pytest -q tests/test_table_state_js.py

Skipped without node.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plugins.capture_bullets import CaptureBulletsPlugin  # noqa: E402
from plugins.contrast_pairs import ContrastPairsPlugin  # noqa: E402
from shared.kernel import PluginContext, Kernel  # noqa: E402
from shared.modules import CoreEvent, StateStore  # noqa: E402
from shared.surface import ViewIntent  # noqa: E402
from shared.templates import load_template  # noqa: E402
from surfaces.inscribe_workshop import wire  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("node") is None,
                                reason="node not installed")

TABLE_STATE_JS = ROOT / "surfaces" / "inscribe_workshop" / "static" / "table-state.js"
TEMPLATE = ROOT / "templates" / "inscribe" / "template.toml"
PAIRS_INPUT = ROOT / "tests" / "fixtures" / "contrast_pairs" / "golden" / "pairs_result.input.json"

DRIVER = """
import {{ initialState, applyEvent }} from {module_path};
const ev = JSON.parse(process.argv[2]);
const s = initialState();
const dirty = applyEvent(s, ev);
console.log(JSON.stringify({{ dirty, person: ev.person ? s.people[ev.person] : null }}));
"""

# Same as DRIVER, but reports the sort step's client state and its view.
SORT_DRIVER = """
import {{ initialState, applyEvent, pairsView }} from {module_path};
const ev = JSON.parse(process.argv[2]);
const s = initialState();
const dirty = applyEvent(s, ev);
console.log(JSON.stringify({{ dirty, sort: s.sort, view: pairsView(s.sort, {{}}) }}));
"""


def _run_apply_event(ev: dict, tmp_path: Path, driver_src: str = DRIVER) -> dict:
    driver = tmp_path / "run.mjs"
    driver.write_text(driver_src.format(module_path=json.dumps(str(TABLE_STATE_JS))),
                       encoding="utf-8")
    run = subprocess.run([shutil.which("node") or "node", str(driver), json.dumps(ev)],
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_bullets_live_message_from_the_wire_actually_renders(tmp_path):
    """The exact message `wire.block_output_message` produces for a
    capture-bullets table-mode `block_output` payload must be a message
    `applyEvent` renders onto the answering person's own state -- not one
    that falls through to `default: return []`."""
    payload = {"from": "capture-bullets", "kind": "bullet", "answer_id": "answer-1",
               "person": "P1", "bullets": ["I want three-week rehearsals"],
               "terms": [{"label": "shorter rehearsals", "note": 0, "evidence": "e"}],
               "final": True}
    got = wire.block_output_message(payload)
    assert got is not None
    typ, out = got
    ev = {"type": typ, **out}

    out_js = _run_apply_event(ev, tmp_path)
    assert out_js["dirty"] == ["person:P1"]
    person = out_js["person"]
    assert person["bullets"] == ["I want three-week rehearsals"]
    assert person["bulletTerms"] == ["shorter rehearsals"]


def test_an_unrendered_message_type_is_the_red_this_test_would_have_caught(tmp_path):
    """A message `applyEvent` genuinely does not know falls through to
    `default: return []` and touches no person -- this is what the
    previous "bullet"/"echo" top-level types did to the phone."""
    ev = {"type": "bullet", "answer_id": "answer-1", "person": "P1",
          "text": "I want three-week rehearsals", "term": "shorter rehearsals", "final": True}
    out_js = _run_apply_event(ev, tmp_path)
    assert out_js["dirty"] == []
    assert out_js["person"]["bullets"] == []


class _Reply:
    def __init__(self, text: str) -> None:
        self.text = text


class _EchoClient:
    """capture-bullets' duck-typed model client, scripted echo replies."""

    def __init__(self, replies: list[dict]) -> None:
        self.replies = [json.dumps(r) for r in replies]

    def chat(self, model, system, user, schema, **kwargs):
        return _Reply(self.replies.pop(0))


def _bar(current: str, phases: list[str]) -> ViewIntent:
    return ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                      payload={"current": current, "phases": phases})


def test_an_echo_addition_reaches_s_sort_echo_and_its_pair(tmp_path):
    """The real chain: capture-bullets' echo block_output, delivered by the
    block host to contrast-pairs, re-sent in its `sort:pairs` intent,
    mapped by the table's wire in the sort step, enveloped as the phone
    receives it, read by the unmodified `applyEvent` and `pairsView`."""
    data = json.loads(PAIRS_INPUT.read_text(encoding="utf-8"))
    on_pair, general = "Ada wants sensor alerts for the volunteer rota.", "Ben asks who pays for it."
    capture = CaptureBulletsPlugin(mode="table", model_id="fake-model", client=_EchoClient([
        {"new": True, "bullet": on_pair, "pair": 1},
        {"new": True, "bullet": general, "pair": None}]))
    pairs_block = ContrastPairsPlugin(pairs_call=lambda system, user: json.dumps(data["llm_reply"]))
    phases = [p.id for p in load_template(TEMPLATE, "workshop").phases]
    table = wire.TableWire("01", phases, start_from_desk=False)
    sent: list[tuple[str, dict]] = []

    def ctx_for(block_id: str) -> PluginContext:
        return PluginContext(instance=None, session_dir=tmp_path,
                            state=StateStore(tmp_path / ".blocks" / block_id), agent=None,
                            llm=None, language="en", clock=lambda: 1700000000.0,
                            emit=lambda intent: sent.extend(table.on_intent(intent)),
                            artefact=lambda name, text: None)

    host = Kernel([capture, pairs_block], ctx_for=ctx_for, log=lambda line: None)
    host.start({})
    host.dispatch(CoreEvent("block_output", {
        "from": "merge-terms", "out": {"persons": data["persons"], "shared": data["shared"]}}))
    table.on_intent(_bar("4", phases))                  # silent restore
    sent.extend(table.on_intent(_bar("5", phases)))     # the runtime sends the bar first ...
    host.dispatch(CoreEvent("phase", {"from": "4", "to": "5", "cause": "operator"}))  # ... then the phase
    talk = "We could pair the volunteer rota with a sensor that sends an alert."
    for at in (100.0, 120.0):
        host.dispatch(CoreEvent("utterance", {"text": talk, "speaker": "P1", "at": at}))
        host.dispatch(CoreEvent("segment", {"at": at + 4.0}))

    sorts = [payload for typ, payload in sent if typ == "sort"]
    assert [len(p["echo"]) for p in sorts] == [0, 1, 2]
    ev = json.loads(wire.envelope("sort", sorts[-1], seq=9, t_emit_ms=0.0))
    out_js = _run_apply_event(ev, tmp_path, SORT_DRIVER)
    assert out_js["dirty"] == ["sort"]
    echo = out_js["sort"]["echo"]
    assert [e["text"] for e in echo] == [on_pair, general]
    assert echo[0] == {"text": on_pair, "persons": ["P1"], "at": 1700000000000, "pair": 1}
    view = out_js["view"]
    assert [p["additions"] for p in view["pairs"]] == [[], [echo[0]]]
    assert view["echo"] == [echo[1]]


SEAT_DRIVER = """
import {{ initialState, applyEvent, talkShareForSeat }} from {module_path};
const ev = JSON.parse(process.argv[2]);
const s = initialState();
const dirty = applyEvent(s, talkShareForSeat(ev, 2));
console.log(JSON.stringify({{ dirty, share: s.feedbackTalkShare }}));
"""


def test_feedback_talk_share_picks_the_own_seat(tmp_path):
    ev = {"type": "feedback_talk_share", "seats": {"1": 42.0, "2": 18.0},
          "average_seconds": 30.0, "participants": 3}
    out = _run_apply_event(ev, tmp_path, SEAT_DRIVER)
    assert out["dirty"] == ["feedbackTalkShare"]
    assert out["share"] == {"own_seconds": 18.0, "average_seconds": 30.0}
    missing = _run_apply_event({**ev, "seats": {"1": 5.0}}, tmp_path, SEAT_DRIVER)
    assert missing["share"]["own_seconds"] == 0


def test_poster_and_discussion_messages_render(tmp_path):
    driver = """
import {{ initialState, applyEvent, posterReleaseKey }} from {module_path};
const evs = JSON.parse(process.argv[2]);
const s = initialState();
const dirty = evs.map((ev) => applyEvent(s, ev));
console.log(JSON.stringify({{ dirty, key: posterReleaseKey(s.release), title: s.posterTitle,
                              rows: s.discussionEval && s.discussionEval.rows.length }}));
"""
    evs = [{"type": "release", "state": "released", "mode": "auto", "version": 1, "quote": None,
            "released_at": 1},
           {"type": "mic_off", "title": "The Lake", "title_status": "ok"},
           {"type": "discussion_eval", "busy": False, "rows": [
               {"w": "who", "status": "standing", "bold": ["a"], "struck": [], "open": [],
                "replaced": []}]}]
    out = _run_apply_event(evs, tmp_path, driver)
    assert out["dirty"] == [["release"], ["micOff"], ["discussionEval"]]
    assert out["key"] == "1:1" and out["title"] == "The Lake" and out["rows"] == 1


GRID_RIDE_DRIVER = """
import {{ initialState, applyEvent, isGridRideMode }} from {module_path};
const s = initialState();
applyEvent(s, JSON.parse(process.argv[2]));
console.log(JSON.stringify({{ gridFade: s.roomMode.gridFade, ride: isGridRideMode(s.roomMode) }}));
"""


def _ride(ev: dict, tmp_path: Path) -> dict:
    return _run_apply_event({"type": "room_mode", **ev}, tmp_path, GRID_RIDE_DRIVER)


def test_the_phone_grid_ride_follows_the_grid_fade_flag_not_the_label(tmp_path):
    other = {"mode": "transition", "label_key": "room.crossing", "colour": "#111111"}
    assert _ride({**other, "grid_fade": True}, tmp_path)["ride"] is True
    # the old trigger: the time-travel label without the flag starts nothing
    tt = {"mode": "transition", "label_key": "room.timeTravel", "colour": "#4A3ABF"}
    assert _ride(tt, tmp_path)["ride"] is False
    assert _ride({"mode": "work", "grid_fade": True}, tmp_path)["ride"] is False
    assert _ride({**other, "grid_fade": "yes"}, tmp_path)["ride"] is False


def test_the_phone_grid_ride_is_not_keyed_on_a_label():
    # mutant killed: the label compare put back next to the flag
    text = (ROOT / "surfaces" / "inscribe_workshop" / "static" / "table.js").read_text(encoding="utf-8")
    assert "timeTravel" not in text.split("function maybeStartRoomModeGridRide")[1].split("function onRoomMode")[0]
    assert "isGridRideMode(" in text
