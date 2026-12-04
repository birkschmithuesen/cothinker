# CoThinker — surfaces/external_display: the words on the wall
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Every word the wall and floor pages show, served as `strings.js`.

The pages import `STRINGS` from `./strings.js`. A generic English set is built in; an
instance replaces any of it with `content/external-display/strings.json`, an object of
sections (`wall`, `wallHint`, `room`, ...) whose keys override the defaults one by one.
The room-mode words are keyed by the layout's `label_key` (`room.<key>`, with
`<key>Sentence` and `<key>Icon` beside it), so they belong to the instance."""
from __future__ import annotations

import json
from typing import Callable, Mapping

from shared.instance import InstanceConfig, InstanceError

STRINGS_CONTENT = "external-display/strings.json"

DEFAULT_STRINGS: dict = {
    "lang": "en",
    "wall": {
        "group": "Table {n}",
        "phaseOverrun": "(time exceeded)",
        "interviewHint": "Interview each other.",
        "legendSpeaker": "someone who spoke",
    },
    "wallHint": {
        "roleFinding": "We introduce ourselves to each other.",
        "introduce": "Who are you? Tell the others.",
        "interview": "Interview each other, one person at a time.",
        "sort": "Discuss: Who? What? Where? When? Why? What for? How?",
        "prologue": "Once upon a future ... Read your story to each other.",
        "feedback": "Tell us how it was. Tap Speak to talk.",
        "login": "Scan the QR code and connect your microphone.",
        "goodbye": "Goodbye",
    },
    "room": {},
    "wallNewsletter": {"heading": "Newsletter"},
    "wallResults": {"heading": "Results"},
}


def merged_strings(instance: InstanceConfig | None,
                   log: Callable[[str], None] = print) -> dict:
    """The defaults with the instance's `strings.json` laid over them, section by
    section. An unreadable file is logged and ignored: the wall never goes blank
    over a wording problem."""
    out = json.loads(json.dumps(DEFAULT_STRINGS))
    if instance is None:
        return out
    try:
        path = instance.content(STRINGS_CONTENT)
    except InstanceError:
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log(f"external display: strings not used: {type(e).__name__}")
        return out
    if not isinstance(data, Mapping):
        log("external display: strings not used: not an object")
        return out
    for section, value in data.items():
        if isinstance(value, Mapping) and isinstance(out.get(section), dict):
            out[section].update(value)
        elif isinstance(value, Mapping):
            out[section] = dict(value)
        elif isinstance(value, str) and section == "lang":
            out[section] = value
    return out


def render_strings_bytes(instance: InstanceConfig | None,
                         log: Callable[[str], None] = print) -> bytes:
    body = json.dumps(merged_strings(instance, log), ensure_ascii=False, indent=2)
    return f"export const STRINGS = {body};\n".encode("utf-8")
