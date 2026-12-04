# CoThinker — pins a known limit: the production start path feeds condense nothing
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_production_limit.py"""
from __future__ import annotations

from pathlib import Path

from shared import instance as shared_instance
from surfaces.inscribe_production.session_host import SessionHost

REPO = Path(__file__).resolve().parents[1]


def test_known_limit_production_host_feeds_condense_no_segments_or_ticks(tmp_path):
    """Pins a KNOWN LIMIT, not a wanted behaviour (see card follow-up).

    `SessionHost.feed_final` dispatches only `utterance`; the condense modes
    consume `segment` and `tick`-driven sweeps (the gateway path feeds
    `segment`, gateway/consumer.py), and the host passes no `llm_for`. So in the
    production format both condense instances exist and are active in
    `interviews`, yet buffer nothing and put no `condense:*` intent on the
    board. When a later card feeds them, this test must be changed with it.
    """
    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=lambda m: None)
    group = host.start_group("group-a", "link-a")
    assert group.runtime.advance("interviews", "test")
    for i in range(3):
        host.feed_final(group, {"text": f"Ana: interview remark number {i}", "speaker": "Ana"})
    group.runtime.tick()

    interview = group.runtime.get("condense")
    summary = group.runtime.get("condense-phase-summary")
    assert interview is not None and summary is not None
    assert interview._interview_segments == []
    assert summary._phase_segments == []
    assert [i.id for i in group.runtime.intents.current() if i.id.startswith("condense:")] == []
