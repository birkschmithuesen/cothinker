# CoThinker — tests of plugins/screens (the ScreensBlock)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Level 1 (ADR 0022): `action` and `block_output` CoreEvents in, the
`screen:<name>` view intents and the files under `screens/<name>/` checked.

    python3 -m pytest -q plugins/screens/tests/test_screens.py
"""
from __future__ import annotations

from plugins.screens import CONNECTED_TTL_S, MAX_HTML_BYTES, MAX_SCREENS, ScreensPlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

NOW = [1_000.0]


def _ctx(tmp_path, emitted):
    return PluginContext(instance=None, session_dir=tmp_path,
                        state=StateStore(tmp_path / ".blocks" / "screens"), agent=None,
                        llm=None, language="en", clock=lambda: NOW[0],
                        emit=emitted.append, artefact=lambda name, text: None)


def _block(tmp_path):
    NOW[0] = 1_000.0
    emitted: list = []
    block = ScreensPlugin()
    block.start(_ctx(tmp_path, emitted), {})
    return block, emitted


def _register(name, width=1920, height=1080, orientation="landscape", person="p1"):
    return CoreEvent("action", {
        "intent_id": "screens:register", "kind": "tap", "person": person,
        "payload": {"op": "register", "name": name, "width": width,
                    "height": height, "orientation": orientation},
        "at": NOW[0], "op": "register"})


def _order(*blocks):
    return CoreEvent("block_output", {"from": "host", "screen_order": {
        "blocks": [list(b) for b in blocks]}})


def _path(tmp_path, name):
    return tmp_path / "screens" / name / "index.html"


def test_screens_register_themselves(tmp_path):
    block, _ = _block(tmp_path)
    block.on_event(_register("1"))
    block.on_event(_register("2", 800, 1280, "portrait"))
    assert [(s["name"], s["width"], s["height"], s["orientation"])
            for s in block.connected()] == [
        ("1", 1920, 1080, "landscape"), ("2", 800, 1280, "portrait")]


def test_exactly_one_screen_registers_and_receives_an_order(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("1"))
    assert [s["name"] for s in block.connected()] == ["1"]
    emitted.clear()
    block.on_event(_order(("1", "<title>Solo</title>")))
    assert _path(tmp_path, "1").read_text() == "<title>Solo</title>"
    assert [i.id for i in emitted] == ["screen:1"]


def test_a_fifth_distinct_screen_is_refused(tmp_path):
    assert MAX_SCREENS == 4
    block, _ = _block(tmp_path)
    for name in ("1", "2", "3", "4", "5"):
        block.on_event(_register(name))
    assert [s["name"] for s in block.connected()] == ["1", "2", "3", "4"]


def test_a_known_screen_registering_again_is_not_refused(tmp_path):
    block, _ = _block(tmp_path)
    for name in ("1", "2", "3", "4"):
        block.on_event(_register(name))
    block.on_event(_register("3", 800, 1280, "portrait"))
    three = [s for s in block.connected() if s["name"] == "3"][0]
    assert (three["width"], three["orientation"]) == (800, "portrait")


def test_bad_registrations_are_ignored(tmp_path):
    block, _ = _block(tmp_path)
    for ev in (_register("../x"), _register("all"), _register("Wall"),
               _register("a", 0, 10), _register("a", 10, 99999),
               _register("a", 10, 10, "diagonal")):
        block.on_event(ev)
    assert block.connected() == []


def test_a_screen_not_heard_from_is_no_longer_connected(tmp_path):
    block, _ = _block(tmp_path)
    block.on_event(_register("1"))
    NOW[0] += 1000
    assert block.connected() == []


def test_an_order_makes_exactly_one_new_revision_and_one_intent(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("1"))
    block.on_event(_register("2"))
    emitted.clear()

    block.on_event(_order(("1", "<title>Big</title><h1>Hi</h1>")))

    assert _path(tmp_path, "1").read_text() == "<title>Big</title><h1>Hi</h1>"
    assert not _path(tmp_path, "2").exists()
    assert len(emitted) == 1
    intent = emitted[0]
    assert (intent.id, intent.kind, intent.block) == ("screen:1", "screen", "screens")
    assert intent.payload["revision"] == 1
    assert intent.payload["label"] == "Big"
    assert intent.payload["start_at"] > NOW[0]


def test_numbered_screens_are_routed_by_name_not_by_index(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))  # registered first: index 0 is screen 2
    block.on_event(_register("1"))
    emitted.clear()

    block.on_event(_order(("2", "<p>two</p>")))

    assert [i.id for i in emitted] == ["screen:2"]
    assert emitted[0].payload["revision"] == 1
    assert _path(tmp_path, "2").read_text() == "<p>two</p>"
    assert not _path(tmp_path, "1").exists()


def test_a_second_order_is_revision_two(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))
    block.on_event(_order(("2", "<p>a</p>")))
    block.on_event(_order(("2", "<p>b</p>")))
    assert emitted[-1].payload["revision"] == 2
    assert _path(tmp_path, "2").read_text() == "<p>b</p>"


def test_all_updates_every_connected_screen_with_one_start_time(tmp_path):
    block, emitted = _block(tmp_path)
    for n in ("1", "3", "2"):
        block.on_event(_register(n))
    emitted.clear()

    block.on_event(_order(("all", "<p>same</p>")))

    assert sorted(i.id for i in emitted) == [
        "screen:1", "screen:2", "screen:3"]
    assert {i.payload["revision"] for i in emitted} == {1}
    assert len({i.payload["start_at"] for i in emitted}) == 1
    for n in ("1", "3", "2"):
        assert _path(tmp_path, n).read_text() == "<p>same</p>"


def test_an_unknown_screen_is_not_created_by_an_order(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))
    emitted.clear()
    block.on_event(_order(("nowhere", "<p>x</p>")))
    assert emitted == [] and not (tmp_path / "screens" / "nowhere").exists()


def test_without_an_order_nothing_changes(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))
    emitted.clear()
    # Everything that is not the host's screen_order: other blocks' output,
    # an utterance, a chat answer, a host output of another kind.
    for ev in (CoreEvent("block_output", {"from": "mirroring-coach",
                                          "screen_order": {"blocks": [["2", "<p>x</p>"]]}}),
               CoreEvent("utterance", {"text": "show screen two something"}),
               CoreEvent("block_output", {"from": "host", "chat_answer": {"ids": []}}),
               CoreEvent("tick", {})):
        block.on_event(ev)
    assert emitted == [] and not _path(tmp_path, "2").exists()


def test_html_over_the_cap_is_refused(tmp_path):
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))
    emitted.clear()
    block.on_event(_order(("2", "x" * (MAX_HTML_BYTES + 1))))
    assert emitted == [] and not _path(tmp_path, "2").exists()


def test_html_of_exactly_the_cap_is_accepted(tmp_path):
    """The cap is inclusive: MAX_HTML_BYTES plays, one byte more is refused."""
    block, emitted = _block(tmp_path)
    block.on_event(_register("2"))
    emitted.clear()
    block.on_event(_order(("2", "x" * MAX_HTML_BYTES)))
    assert len(emitted) == 1 and _path(tmp_path, "2").exists()
    # counted in bytes, not characters: two-byte letters up to the cap, one more byte refused
    emitted.clear()
    block.on_event(_order(("2", "é" * (MAX_HTML_BYTES // 2))))
    assert len(emitted) == 1
    emitted.clear()
    block.on_event(_order(("2", "é" * (MAX_HTML_BYTES // 2) + "x")))
    assert emitted == []


def test_a_screen_is_connected_for_exactly_the_ttl(tmp_path):
    """The window is inclusive: connected at exactly CONNECTED_TTL_S since the
    last report, gone a moment later."""
    block, _ = _block(tmp_path)
    block.on_event(_register("2"))
    NOW[0] += CONNECTED_TTL_S
    assert [s["name"] for s in block.connected()] == ["2"]
    NOW[0] += 0.001
    assert block.connected() == []


def test_revisions_survive_a_restart(tmp_path):
    block, _ = _block(tmp_path)
    block.on_event(_register("2"))
    block.on_event(_order(("2", "<p>a</p>")))
    block2, emitted2 = _block(tmp_path)
    block2.on_event(_register("2"))
    block2.on_event(_order(("2", "<p>b</p>")))
    assert emitted2[-1].payload["revision"] == 2


def test_screen_lines_say_name_size_and_what_is_showing(tmp_path):
    block, _ = _block(tmp_path)
    block.on_event(_register("1"))
    block.on_event(_register("2", 800, 1280, "portrait"))
    block.on_event(_order(("1", "<title>Roadmap</title>")))
    lines = block.screen_lines()
    assert lines == [
        "screen 1: 1920x1080 landscape, showing \"Roadmap\" (revision 1)",
        "screen 2: 800x1280 portrait, showing nothing"]


def test_connected_screens_are_published_for_the_kit_status(tmp_path):
    """`demo.sh status` lists the connected screens from this file (ADR 0037)."""
    import json
    block, _ = _block(tmp_path)
    block.on_event(_register("1"))
    block.on_event(_register("2", 800, 1280, "portrait"))
    data = json.loads((tmp_path / "screens" / "connected.json").read_text())
    assert data["ttl_s"] == CONNECTED_TTL_S
    assert {s["name"]: (s["width"], s["height"], s["last_seen"])
            for s in data["screens"]} == {"1": (1920, 1080, NOW[0]), "2": (800, 1280, NOW[0])}
