"""Issue #312: meet-dev passes the surface conformance check (ADR 0019 point 4)
against the "meeting" fixture scenario, and its chat logic is the meeting
chat's own file, not a fork of it."""
from __future__ import annotations

from pathlib import Path

from surfaces.contract.check import run_check

SURFACE_DIR = Path(__file__).resolve().parents[1]


def test_meet_dev_passes_the_conformance_check(tmp_path):
    report = run_check(str(SURFACE_DIR / "index.html"), scenario="meeting", out=tmp_path)
    failed = [check.to_dict() for check in report.checks if not check.passed]
    assert not failed, failed


def test_the_chat_logic_is_a_byte_copy_of_the_meeting_chats():
    """A surface is served from its own folder, so the shared file is copied
    in; edit `surfaces/meeting_chat/chat.js`, then copy it over."""
    shared = SURFACE_DIR.parent / "meeting_chat" / "chat.js"
    assert (SURFACE_DIR / "chat.js").read_bytes() == shared.read_bytes()
