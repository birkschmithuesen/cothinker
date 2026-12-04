"""The README links the project site prominently, next to the TL;DR."""

from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"


def test_project_site_link_is_at_the_top():
    top = README.read_text(encoding="utf-8").splitlines()[:15]
    assert any("https://cothinker.eu" in line for line in top), (
        "link https://cothinker.eu within the first 15 lines of README.md"
    )
