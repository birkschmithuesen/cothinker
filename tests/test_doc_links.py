"""Every relative markdown link in README.md and docs/*.md must resolve."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]

# Limit: only inline links are checked; reference-style definitions
# (`[x]: target`) are not detected (none exist in the repo today).
# [text](target) and [text](target "title"); images share the syntax.
LINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
FENCE = re.compile(r"^(```|~~~)")


def _links(path: Path):
    in_fence = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = re.sub(r"`[^`]*`", "", line)  # inline code is not a link
        for match in LINK.finditer(line):
            yield number, match.group(1)


def _dangling(path: Path):
    for number, target in _links(path):
        if re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*:|#)", target):
            continue  # http(s), mailto, other schemes, pure anchors
        file_part = target.split("#", 1)[0]
        if not file_part:
            continue
        base = ROOT if file_part.startswith("/") else path.parent
        if not (base / file_part.lstrip("/")).exists():
            yield f"{path.relative_to(ROOT)}:{number}: {target}"


@pytest.mark.parametrize("path", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_relative_links_resolve(path):
    assert list(_dangling(path)) == []


def test_readme_links_first_real_meeting_guide():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/first-real-meeting.md" in readme
