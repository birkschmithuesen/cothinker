# CoThinker — plugins/piece_model/follow.py: card follow-up on scene change (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A confirmed scene card is a promise the group made about that scene.
Once anything about the scene changes -- its core (title, what happens,
place, cast, form) or the card's own fields -- that promise no longer
holds: the card drops back to unconfirmed and the scene is marked
`stale`, exactly as a place change already does for a scene's text."""
from __future__ import annotations


def unconfirm_card_on_change(scene: dict) -> bool:
    """Returns whether `scene` actually changed."""
    if not scene.get("card_confirmed"):
        return False
    scene["card_confirmed"] = False
    scene["stale"] = True
    return True
