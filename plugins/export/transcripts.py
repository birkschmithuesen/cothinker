# CoThinker — plugins/export/transcripts.py: one transcript per recorded interview
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""An ended interview (`blocks.interview_round.recording.Recording.end_interview`'s
`{"id", "name", "segments": [{"speaker", "text"}, ...]}`) becomes a Markdown
transcript: a title line, then one line per segment, speaker and text.

Deterministic, no model call -- there is nothing here to call a model
about, the interview's own words are the whole transcript.
"""
from __future__ import annotations

from typing import Mapping


def render(interview: Mapping) -> str:
    name = interview.get("name") or interview.get("id") or "Interview"
    lines = [f"# Interview: {name}", ""]
    for segment in interview.get("segments", []):
        speaker = segment.get("speaker") or "?"
        lines.append(f"**{speaker}:** {segment.get('text', '')}")
    return "\n".join(lines).strip() + "\n"


def artefact_name(interview: Mapping) -> str:
    return f"transcript-{interview.get('id')}.md"
