"""The seat page's own CSS: a heading in a narrow seat panel (the table desk shows five seat
pages side by side, each about 250px wide) wraps between words and never inside one."""
from __future__ import annotations

import re
from pathlib import Path

HTML = Path(__file__).resolve().parents[1] / "surfaces" / "inscribe_workshop" / "static" / "table.html"


def _rule(selector: str) -> str:
    m = re.search(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", HTML.read_text(encoding="utf-8"))
    assert m, f"no CSS rule for {selector!r}"
    return m.group(1)


def test_the_now_heading_never_breaks_inside_a_word():
    body = _rule("#now-name, #combined-now-name")
    assert "overflow-wrap: normal" in body and "word-break: keep-all" in body


def test_the_now_heading_shrinks_with_a_narrow_panel():
    body = _rule("#now-name, #combined-now-name")
    assert re.search(r"font-size:\s*clamp\(", body)      # a fixed 32px overflows a 250px panel
