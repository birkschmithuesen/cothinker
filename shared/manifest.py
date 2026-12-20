# CoThinker — shared/manifest.py: block manifest loader (stdlib only)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Load and check the `block.toml` manifest of a block folder (ADR 0035).

The manifest names a block and says in one sentence what it does. Later
sections of the same file (`[states]`, `[variants]`, contract sections) stay
available unparsed in `Manifest.raw`.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

MANIFEST_FILES = ("block.toml",)
AUDIENCES = frozenset({"user", "developer"})
# The description must be strictly shorter than this many characters.
DESCRIPTION_LIMIT = 200


class ManifestError(ValueError):
    """A block manifest is missing or breaks a rule."""


@dataclass(frozen=True)
class Manifest:
    folder: str
    name: str
    title: str
    description: str
    audience: str
    raw: Mapping[str, object]


def _check_description(text: str) -> None:
    if not text.endswith("."):
        raise ManifestError("description must end with a full stop")
    if ". " in text[:-1]:
        raise ManifestError("description must be one sentence")
    if len(text) >= DESCRIPTION_LIMIT:
        raise ManifestError(
            f"description must be shorter than {DESCRIPTION_LIMIT} characters")


def _manifest_path(folder: Path) -> Path | None:
    for filename in MANIFEST_FILES:
        path = folder / filename
        if path.is_file():
            return path
    return None


def load_manifest(folder: Path) -> Manifest:
    path = _manifest_path(folder)
    if path is None:
        raise ManifestError(f"no {MANIFEST_FILES[0]}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ManifestError(f"{path.name} is not valid TOML: {exc}") from exc
    section = raw.get("block")
    if not isinstance(section, dict):
        raise ManifestError("missing [block] section")
    fields = {}
    for key in ("name", "title", "description", "audience"):
        value = section.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ManifestError(f"{key} is missing or empty")
        fields[key] = value.strip()
    if fields["name"] != folder.name.replace("_", "-"):
        raise ManifestError(
            f"name {fields['name']!r} does not match folder {folder.name!r}")
    if fields["audience"] not in AUDIENCES:
        raise ManifestError(
            f"audience must be one of {sorted(AUDIENCES)}, "
            f"got {fields['audience']!r}")
    _check_description(fields["description"])
    return Manifest(folder=folder.name, raw=raw, **fields)


def _block_folders(root: Path, parent: str) -> list[Path]:
    base = root / parent
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir()
                  if p.is_dir() and not p.name.startswith("_"))


def load_all(root: Path, parent: str = "blocks") -> list[Manifest]:
    return [load_manifest(f) for f in _block_folders(root, parent)]


def manifest_errors(root: Path, parent: str = "blocks") -> list[str]:
    errors = []
    for folder in _block_folders(root, parent):
        label = f"{parent}/{folder.name}"
        try:
            load_manifest(folder)
        except ManifestError as exc:
            errors.append(f"{label}: {exc}")
    return errors
