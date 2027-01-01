# CoThinker — tests for plugins/release: publish a session's results to
# guests (issue #102)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/release/tests/test_release.py

Golden characterization of `build_release`/`build_withdrawal` against
`tests/golden/release/*.json` (ported from the archive's
`workshop/release.py`), plus the block-level guarantee the issue names:
nothing is released without an operator action.
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.release import ReleasePlugin, RELEASE_INTENT_ID
from plugins.release.logic import build_release, build_withdrawal
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

REPO = Path(__file__).resolve().parents[3]
GOLDEN = REPO / "tests" / "golden" / "release"


def _load(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def test_build_release_matches_golden():
    case = _load("release.input.json")
    expected = _load("release.expected.json")
    released = build_release(version=case["version"], quote=case["quote"],
                              prologue=case["prologue"], table=case["table"],
                              poster=case["poster"], at_ms=case["at_ms"],
                              language=case["language"], graph=case["graph"])
    assert released == expected


def test_build_withdrawal_matches_golden():
    case = _load("withdraw.input.json")
    expected = _load("withdraw.expected.json")
    withdrawn = build_withdrawal(case["released"], case["at_ms"])
    assert withdrawn == expected


def make_plugin(tmp_path, target):
    emitted = []
    config = {} if target is None else {"target": target}
    ctx = PluginContext(
        instance=None, session_dir=tmp_path,
        state=StateStore(tmp_path / ".blocks" / "release"),
        agent=None, llm=None, language="de", clock=lambda: 1700000000.0,
        emit=emitted.append, artefact=lambda name, text: None)
    block = ReleasePlugin()
    block.start(ctx, config)
    return block, emitted


def operator_release_action(table: str = "01"):
    case = _load("release.input.json")
    return CoreEvent("action", {
        "intent_id": RELEASE_INTENT_ID, "kind": "accept", "person": "operator",
        "payload": {"version": case["version"], "quote": case["quote"],
                     "prologue": case["prologue"], "table": table, "poster": case["poster"],
                     "language": case["language"], "graph": case["graph"]},
        "at": 1700000000.0})


def operator_reject_action(table: str = "01"):
    return CoreEvent("action", {
        "intent_id": RELEASE_INTENT_ID, "kind": "reject", "person": "operator",
        "payload": {"table": table}, "at": 1700000500.0})


def test_nothing_is_released_without_an_operator_action(tmp_path):
    block, emitted = make_plugin(tmp_path, target="lobby-screen")

    # Reaching the goodbye cue by itself releases nothing.
    out = block.on_event(CoreEvent("phase", {"from": "closing", "to": "goodbye", "cause": "agent"}))
    assert out == ()
    assert emitted == []

    # An unconfigured target makes the operator's action a no-op too.
    unconfigured, unconfigured_emitted = make_plugin(tmp_path, target=None)
    out = unconfigured.on_event(operator_release_action())
    assert out == ()
    assert unconfigured_emitted == []

    # The operator's own action, with a configured target, does release.
    out = block.on_event(operator_release_action())
    assert len(out) == 1
    assert out[0].kind == "block_output"
    expected = _load("release.expected.json")
    assert out[0].payload == {"from": "release", "released": expected}
    assert len(emitted) == 1
    assert emitted[0].kind == "artefact"
    assert emitted[0].id == "release:01"
    assert emitted[0].payload == {"target": "lobby-screen", "released": expected}


def test_withdrawing_one_table_leaves_other_tables_untouched(tmp_path):
    block, emitted = make_plugin(tmp_path, target="lobby-screen")

    block.on_event(operator_release_action(table="01"))
    second = CoreEvent("action", {
        "intent_id": RELEASE_INTENT_ID, "kind": "accept", "person": "operator",
        "payload": {"version": "v1", "quote": "Ben says the ring remembers every hand.",
                     "prologue": {"narration": "Two sisters argue.", "lines": [], "ending": ""},
                     "table": "02", "poster": {"artefact": "poster-02.png", "title": "Nine Rings of Copper"}},
        "at": 1700000100.0})
    block.on_event(second)
    emitted.clear()

    out = block.on_event(operator_reject_action(table="01"))

    assert len(out) == 1
    withdrawn = out[0].payload["released"]
    assert withdrawn["table"] == "01"
    assert withdrawn["withdrawn_at"] is not None
    assert len(emitted) == 1
    assert emitted[0].id == "release:01"
    assert emitted[0].payload["released"]["table"] == "01"

    # Rejecting a table that was never released is a no-op.
    emitted.clear()
    out = block.on_event(operator_reject_action(table="03"))
    assert out == ()
    assert emitted == []


def _accept(**over):
    case = _load("release.input.json")
    args = dict(version=case["version"], quote=case["quote"], prologue=case["prologue"],
                table=case["table"], poster=case["poster"], at_ms=1, language="en", graph=None)
    args.update(over)
    return build_release(**args)


def test_malformed_prologue_publishes_nothing():
    assert _accept(prologue="one string") is None
    assert _accept(prologue={"narration": "n", "lines": [{"role": "A"}], "ending": ""}) is None
    assert _accept(prologue={"narration": "n", "lines": "x", "ending": ""}) is None


def test_bad_table_publishes_nothing():
    assert _accept(table="1") is None


def test_line_keeps_role_text_and_verbatim():
    line = _accept()["prologue"]["lines"][0]
    assert line == {"role": "KEEPER", "text": "Someone will come.", "verbatim": [[0, 18]]}


def test_line_without_verbatim_gets_an_empty_list():
    p = {"narration": "n", "lines": [{"role": "A", "text": "t"}], "ending": ""}
    assert _accept(prologue=p)["prologue"]["lines"][0]["verbatim"] == []


def test_language_must_be_a_language_code():
    assert _accept(language="english")["language"] is None
    assert _accept(language="de")["language"] == "de"


def test_withdrawal_nulls_every_public_part():
    w = build_withdrawal(_accept(), 9)
    assert (w["prologue"], w["quote"], w["graph"], w["withdrawn_at"]) == (None, None, None, 9)


def test_invalid_accept_emits_nothing(tmp_path):
    block, emitted = make_plugin(tmp_path, target="guest-view")
    ev = operator_release_action()
    ev.payload["payload"]["prologue"] = "one string"
    assert block.on_event(ev) == ()
    assert emitted == []


def test_second_accept_replaces_the_record(tmp_path):
    block, emitted = make_plugin(tmp_path, target="guest-view")
    block.on_event(operator_release_action())
    ev = operator_release_action()
    ev.payload["payload"]["poster"] = None
    block.on_event(ev)
    assert emitted[-1].payload["released"]["poster"] is None


def test_contract_fixture_matches_the_golden_input():
    fx = json.loads((Path(__file__).parent / "fixtures" / "accept-payload.json").read_text(encoding="utf-8"))
    case = _load("release.input.json")
    assert fx["payload"] == {k: v for k, v in case.items() if k != "at_ms"}
    assert fx["board"]["write-text:scene_state"]["prologue"] == case["prologue"]
    assert fx["board"]["words-confirmed"]["confirmed"] == case["graph"]["words"]
    assert fx["board"]["graph:wall-themes"] == case["graph"]["themes"]


def test_poster_keeps_only_the_adr_0034_keys():
    poster = {"artefact": "poster-01.png", "title": "T", "w": 1, "h": 2, "version": 3, "path": "/x", "extra": 1}
    assert _accept(poster=poster)["poster"] == {"artefact": "poster-01.png", "title": "T", "w": 1, "h": 2, "version": 3}
