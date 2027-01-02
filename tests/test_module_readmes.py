# CoThinker — every module folder has a README with the template headings
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Every module folder carries a `README.md` with the fixed headings of
`docs/module-readme-template.md`. Module folders are every directory under
`plugins/`, `surfaces/`, `templates/`, `modules/`, plus the single
top-level folders in `SINGLE_MODULES`.

python3 -m pytest -q tests/test_module_readmes.py
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "docs" / "module-readme-template.md"

COMPONENT_ROOTS = ("plugins", "surfaces", "templates", "modules")
SINGLE_MODULES = ("stt", "gateway", "stage", "graph", "shared", "tools", "scripts")

REQUIRED_HEADINGS = (
    "What it does",
    "API / entry points",
    "Governing ADR",
    "Run its tests",
    "Start here",
)


def module_folders(repo: Path = REPO) -> list[Path]:
    found = [repo / name for name in SINGLE_MODULES]
    for root in COMPONENT_ROOTS:
        found += sorted(
            p
            for p in (repo / root).iterdir()
            if p.is_dir() and not p.name.startswith((".", "_"))
        )
    return found


def headings(text: str) -> set[str]:
    return {m.group(1).strip() for m in re.finditer(r"(?m)^#{2,3} (.+)$", text)}


def missing_headings(text: str) -> list[str]:
    present = headings(text)
    return [h for h in REQUIRED_HEADINGS if h not in present]


def test_template_exists_and_has_the_required_headings():
    assert TEMPLATE.is_file(), "docs/module-readme-template.md is missing"
    assert missing_headings(TEMPLATE.read_text()) == []


def test_every_module_folder_has_a_readme():
    missing = [
        str(p.relative_to(REPO)) for p in module_folders() if not (p / "README.md").is_file()
    ]
    assert not missing, f"module folders without README.md: {missing}"


def test_every_module_readme_has_the_template_headings():
    bad = {}
    for p in module_folders():
        readme = p / "README.md"
        if readme.is_file():
            gaps = missing_headings(readme.read_text())
            if gaps:
                bad[str(p.relative_to(REPO))] = gaps
    assert not bad, f"READMEs missing template headings: {bad}"


def test_check_detects_a_removed_heading():
    text = "\n".join(f"## {h}\nx" for h in REQUIRED_HEADINGS)
    assert missing_headings(text) == []
    assert missing_headings(text.replace("## Start here", "")) == ["Start here"]
