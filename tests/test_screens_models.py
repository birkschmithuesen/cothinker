# CoThinker — contract models and allowlist of the screens (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `screen` view intent, the `screens` snapshot field and the
`screens:register` action's live-mode rules.

    python3 -m pytest -q tests/test_screens_models.py
"""
from pydantic import TypeAdapter

from plugins.screens import NAME_RE as BLOCK_NAME_RE
from shared.surface import INTENT_KINDS
from surfaces.contract.app import _is_allowed_live_action
from surfaces.contract.models import (ScreenIntent, ScreensSnapshot, TapAction,
                                      ViewIntent)
from surfaces.screens.sandbox import NAME_RE as SURFACE_NAME_RE


def test_screen_is_a_view_intent_kind_of_both_sides():
    assert "screen" in INTENT_KINDS
    intent = TypeAdapter(ViewIntent).validate_python({
        "kind": "screen", "id": "screen:floor", "name": "floor", "revision": 2,
        "label": "Roadmap", "start_at": 1732352402.0})
    assert isinstance(intent, ScreenIntent)


def test_the_snapshot_entry_and_the_intent_share_their_fields():
    snap = ScreensSnapshot.model_validate({"screens": [
        {"name": "floor", "revision": 1, "label": "", "start_at": 1.0,
         "session": "2026-12-05-a"}]})
    assert snap.screens[0].model_dump() == {
        "name": "floor", "revision": 1, "label": "", "start_at": 1.0,
        "session": "2026-12-05-a"}


def test_block_and_surface_agree_on_what_a_screen_name_is():
    assert BLOCK_NAME_RE.pattern == SURFACE_NAME_RE.pattern


def _register(**over):
    payload = {"op": "register", "name": "wall-left", "width": 1920,
               "height": 1080, "orientation": "landscape", **over}
    return TapAction(intent_id="screens:register", target="wall-left", payload=payload)


def test_a_screen_report_is_allowed_in_live_mode():
    assert _is_allowed_live_action(_register())


def test_a_bad_screen_report_is_not():
    for over in ({"name": "../x"}, {"name": "all"}, {"name": "Wall"}, {"width": 0},
                 {"height": "tall"}, {"orientation": "square"}, {"op": "unregister"},
                 {"width": True}):
        assert not _is_allowed_live_action(_register(**over)), over
