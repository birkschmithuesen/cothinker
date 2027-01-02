# CoThinker — every top-level folder appears in the README repo map
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The "Repo map" section of `README.md` lists one line per top-level
folder. This test fails when a folder exists but is missing from the map
(and when the map names a folder that does not exist).

python3 -m pytest -q tests/test_repo_map.py
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"


def _git_ignored(repo: Path, names: list[str]) -> set[str]:
    """Names that git ignores in `repo`; empty when git or the repo is absent."""
    if not names:
        return set()
    try:
        done = subprocess.run(
            ["git", "check-ignore", "--stdin", "-z"],
            cwd=repo,
            input="\0".join(f"{n}/" for n in names) + "\0",
            capture_output=True,
            text=True,
        )
    except OSError:
        return set()
    if done.returncode not in (0, 1):  # 128: not a repository
        return set()
    return {p.rstrip("/") for p in done.stdout.split("\0") if p}


def top_level_folders(repo: Path = REPO) -> set[str]:
    names = [
        p.name
        for p in repo.iterdir()
        if p.is_dir() and not p.name.startswith((".", "_"))
    ]
    return set(names) - _git_ignored(repo, names)


def repo_map_entries(text: str) -> set[str]:
    """Folder names from the code block under the `## Repo map` heading."""
    section = re.search(r"^## Repo map\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert section, "README.md has no '## Repo map' section"
    block = re.search(r"```[^\n]*\n(.*?)```", section.group(1), re.S)
    assert block, "the Repo map section has no code block"
    return {
        m.group(1)
        for line in block.group(1).splitlines()
        if (m := re.match(r"([A-Za-z0-9_.-]+)/\s", line))
    }


def test_every_top_level_folder_is_in_the_repo_map():
    missing = top_level_folders() - repo_map_entries(README.read_text())
    assert not missing, f"folders missing from the README repo map: {sorted(missing)}"


def test_repo_map_names_only_existing_folders():
    stale = repo_map_entries(README.read_text()) - top_level_folders()
    assert not stale, f"repo map lists folders that do not exist: {sorted(stale)}"


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_git_ignored_folders_are_skipped(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("out/\n")
    (tmp_path / "out").mkdir()
    (tmp_path / "kept").mkdir()
    assert top_level_folders(tmp_path) == {"kept"}


def test_check_detects_a_removed_folder():
    text = README.read_text()
    without_blocks = re.sub(r"(?m)^plugins/ .*\n", "", text)
    assert "plugins" in top_level_folders() - repo_map_entries(without_blocks)
