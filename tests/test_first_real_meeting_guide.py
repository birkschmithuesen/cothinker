"""Pin the parts of docs/first-real-meeting.md that issue #362 asked for."""

import re
from pathlib import Path

GUIDE = Path(__file__).resolve().parent.parent / "docs" / "first-real-meeting.md"


def _text() -> str:
    return GUIDE.read_text(encoding="utf-8")


def test_has_what_does_not_work_section_citing_issue_11():
    match = re.search(
        r"^## What does not work today\s*$(.*?)(?=^## |\Z)",
        _text(),
        re.M | re.S,
    )
    assert match, "heading 'What does not work today' is missing"
    assert "#11" in match.group(1)


def test_call_services_named_before_step_zero():
    head = re.split(r"^## 0\.", _text(), maxsplit=1, flags=re.M)
    assert len(head) == 2, "heading '## 0.' is missing"
    for word in ("Zoom", "Meet", "Teams"):
        assert word in head[0], f"{word} not named before '## 0.'"
