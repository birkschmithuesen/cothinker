# CoThinker — prologue: instance file paths per language
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Where the prologue finds its per-language instance files: the content prompts, the role
catalogue, the setting questions and the prologue skill's method files. Everything is read
through the instance; nothing is addressed by a path of this repository."""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from shared import instance as _instance

SUPPORTED: Tuple[str, ...] = ("de", "en", "bg")
MASTER = "de"  # the plain-named file every other language's code is added to
DEFAULT = "en"


def _prologue_dir(repo: Optional[Path]) -> Path:
    return _instance.for_repo(repo).profile("main") / "skills" / "prologue"


def _style_dir(repo: Optional[Path]) -> Path:
    return _instance.for_repo(repo).profile("main") / "skills" / "prolog-stil"


def theatre_prompt_path(name: str, code: str, repo: Optional[Path] = None) -> Path:
    """`<name>.md` for the master language, `<name>.<code>.md` otherwise, under the
    instance's own `content/prompts/`."""
    stem = f"{name}.md" if code == MASTER else f"{name}.{code}.md"
    return _instance.for_repo(repo).content(f"prompts/{stem}")


def setting_questions_path(code: str, repo: Optional[Path] = None) -> Path:
    return _instance.for_repo(repo).content(f"setting_questions.{code}.json")


def skill_path(code: str, repo: Optional[Path] = None) -> Path:
    name = "SKILL.md" if code == MASTER else f"SKILL.{code}.md"
    return _prologue_dir(repo) / name


def kriterien_path(code: str, repo: Optional[Path] = None) -> Path:
    name = "kriterien.md" if code == MASTER else f"kriterien.{code}.md"
    return _prologue_dir(repo) / name


def genres_path(code: str, repo: Optional[Path] = None) -> Path:
    name = "genres.md" if code == MASTER else f"genres.{code}.md"
    return _prologue_dir(repo) / name


def roles_path(code: str, repo: Optional[Path] = None) -> Path:
    return _instance.for_repo(repo).content(f"roles.{code}.json")


def style_path(code: str, repo: Optional[Path] = None) -> Path:
    name = "SKILL.md" if code == MASTER else f"SKILL.{code}.md"
    return _style_dir(repo) / name
