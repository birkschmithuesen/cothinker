"""Pin docs/how-it-works.md: four questions, linked from the README (#366)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "how-it-works.md"
README = ROOT / "README.md"


def _text() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_page_exists_with_four_sections():
    assert PAGE.is_file()
    assert len(re.findall(r"^## ", _text(), re.M)) >= 4


def test_sections_cover_the_four_questions():
    headings = " ".join(re.findall(r"^## (.+)$", _text(), re.M)).lower()
    for word in ("grouped", "when", "several plugins", "graphic"):
        assert word in headings, f"no section heading mentions {word!r}"


def test_readme_links_the_page_once_and_target_exists():
    links = re.findall(r"\]\((docs/how-it-works\.md)\)", README.read_text(encoding="utf-8"))
    assert len(links) == 1
    assert (ROOT / links[0]).is_file()
