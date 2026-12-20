"""gap-analysis.md is a historical snapshot and target.md must not call it current."""

from pathlib import Path

ARCH = Path(__file__).resolve().parent.parent / "docs" / "architecture"


def test_gap_analysis_is_marked_historical():
    head = "\n".join((ARCH / "gap-analysis.md").read_text().splitlines()[:15]).lower()
    assert "historical" in head
    assert "fe3351d4" in head


def test_target_links_gap_analysis_as_historical():
    lines = (ARCH / "target.md").read_text().splitlines()
    idx = [i for i, ln in enumerate(lines) if "](gap-analysis.md)" in ln]
    assert idx, "target.md no longer links gap-analysis.md"
    # the link entry may wrap onto the next line
    entry = " ".join(lines[idx[0] : idx[0] + 2]).lower()
    assert "historical" in entry
    assert "today's code" not in entry
