# CoThinker — plugins/characters/manner.py: speaking style (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A figure's speaking style: the group's own text, set once and never
auto-overwritten -- the invariant the previous long-format application's
speaking-style modules shared ("a style the group has chosen overrides no
model").

Setting it never rewrites a single character of scene text: this block
holds no scene text at all, only the ids of the scenes this block has been
told the figure already appears in (`note_scenes`, from piece-model's own
read tools, since a block never reads another block's state directly). A
real change marks exactly those scenes `stale_scenes` -- for piece-model,
or whatever later writes the scene text, to pick up; a figure this block
has never been told about anything for stays with an empty list, because
nothing here may be guessed."""
from __future__ import annotations


def set_style(entry: dict, text: str) -> bool:
    """True when `text` actually changed `entry`'s speaking style."""
    text = (text or "").strip()
    if text == entry.get("speaking_style", ""):
        return False
    entry["speaking_style"] = text
    entry["stale_scenes"] = sorted(set(entry.get("scenes", [])))
    return True


def note_scenes(entry: dict, scenes) -> None:
    """Records that `entry`'s figure appears in `scenes` (scene ids the
    caller already knows from the piece). Additive: a scene already
    known stays known even when a later call omits it."""
    known = set(entry.get("scenes", []))
    known.update(int(s) for s in (scenes or []))
    entry["scenes"] = sorted(known)
