# CoThinker — repo-split import boundary checks
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`gateway/` and `stt/` must not import `workshop/` -- that package is not
part of this repo. The private deployment's identity re-export checks
(`workshop.agent_api`, `workshop.agent_port`, `workshop.utterance`) are out
of scope here for the same reason.

A block imports only `shared/` and its own package; nothing under
`plugins/`, `templates/`, `surfaces/` imports `gateway`, `workshop`, `stage`,
or another block. Those three directories may not exist yet in this repo --
that is not a violation, there is simply nothing to check.

`shared/` and `scripts/` carry legacy `workshop` imports that predate this
boundary; those are pinned to an allow-list below instead of being forbidden
outright.

python3 -m pytest -q tests/test_import_boundaries.py
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

# Files under shared/ and scripts/ that import `workshop` as of the last
# measurement. This set may only shrink (a fixed file falls out of it); a
# newly introduced, unlisted import is a violation.
WORKSHOP_IMPORT_ALLOWLIST = frozenset({
    "shared/speechmatics.py",
    "scripts/measure-echo-rolling.py",
    "scripts/measure-own-question.py",
    "scripts/measure_hermes/api_client.py",
    "scripts/own-question-turn-dump.py",
})

# (file, imported block) pairs that are an intended, narrow exception to the
# "a block imports only its own package" rule, not a violation of it: issue
# #100's dramaturgy-checks prologue wrapper reuses write-text's pure, no-I/O
# `prologue_check` module (parse/check/render) rather than duplicating its
# logic, the same way this repo already reuses a pure module across package
# boundaries elsewhere.
CROSS_PLUGIN_IMPORT_ALLOWLIST = frozenset({
    ("plugins/dramaturgy_checks/prologue.py", "write_text"),
    # issue #87: the final-version tools use write-text's pure clean-up functions
    ("plugins/piece_model/tools_final.py", "write_text"),
})


def git_grep_import(module: str, path: str) -> str:
    """Empty string means no match (`git grep` exits 1 on no match, which
    is not an error here). A pathspec for a directory that does not exist
    in the tree also just yields no match. `--untracked` also covers new,
    not-yet-added files (still honouring .gitignore); `-I` skips binaries
    such as stray bytecode.

    Excludes every `tests/` directory (ADR 0022 level 1 put block/module
    tests there): these boundaries are about production code, and a
    block's own tests legitimately exercise the real gateway/stage host
    wiring that the block itself must not import."""
    r = subprocess.run(
        ["git", "grep", "--untracked", "-I", "-nE",
         rf"^\s*(from|import) {module}", "--", path, ":(exclude)**/tests/**"],
        cwd=REPO, capture_output=True, text=True)
    assert r.returncode in (0, 1), r.stderr
    return r.stdout


def git_grep_workshop(path: str) -> str:
    return git_grep_import("workshop", path)


@pytest.mark.parametrize("path", ["gateway", "stt"])
def test_no_workshop_import_under(path):
    out = git_grep_workshop(path)
    assert out == "", out


def test_workshop_imports_under_shared_and_scripts_are_pinned():
    found = set()
    for path in ("shared", "scripts"):
        for line in git_grep_workshop(path).splitlines():
            found.add(line.split(":", 1)[0])
    unlisted = found - WORKSHOP_IMPORT_ALLOWLIST
    assert not unlisted, unlisted


@pytest.mark.parametrize("path", ["plugins", "templates", "surfaces"])
@pytest.mark.parametrize("forbidden", ["gateway", "workshop", "stage"])
def test_no_forbidden_import_under_new_packages(path, forbidden):
    out = git_grep_import(forbidden, path)
    assert out == "", out


def _owning_block(file_path: str) -> str | None:
    parts = Path(file_path).parts
    if len(parts) > 1 and parts[0] == "plugins":
        return parts[1]
    return None


def test_no_cross_block_imports_under_blocks_templates_surfaces():
    """A block may import its own package (`plugins.<name>`); templates/
    and surfaces/ have no "own" block, so any `plugins.*` import there is a
    violation too."""
    violations = []
    for path in ("plugins", "templates", "surfaces"):
        for line in git_grep_import(r"plugins\.[A-Za-z0-9_]+", path).splitlines():
            file_path, _, content = line.split(":", 2)
            imported = re.search(r"plugins\.([A-Za-z0-9_]+)", content).group(1)
            if imported == _owning_block(file_path):
                continue
            if (file_path, imported) in CROSS_PLUGIN_IMPORT_ALLOWLIST:
                continue
            violations.append(line)
    assert not violations, "\n".join(violations)
