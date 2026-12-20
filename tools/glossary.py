#!/usr/bin/env python3
# CoThinker — tools/glossary.py: development glossary parser, generator, check
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Check `docs/glossary.md` and regenerate its plugin section.

The glossary is the project's vocabulary (one word per concept). It is not
the meeting glossary, which is a runtime feature.

    python3 tools/glossary.py generate   # rewrite the generated plugin table
    python3 tools/glossary.py check      # exit 1 on any error
    python3 tools/glossary.py lint       # reserved for the wording lint
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.manifest import Manifest, load_all, manifest_errors  # noqa: E402

LINT_MODE = "warn"  # the lint step sets "fail"
GLOSSARY = Path("docs/glossary.md")
BEGIN = "<!-- BEGIN GENERATED: plugins (tools/glossary.py generate; do not edit) -->"
END = "<!-- END GENERATED: plugins -->"

SECTIONS = (("Terms you will see", "user"), ("Terms for developers", "developer"))
EMPTY = "—"


@dataclass(frozen=True)
class Entry:
    section: str            # "user" | "developer"
    term: str
    definition: str
    deprecated: tuple[str, ...]
    code: tuple[str, ...]   # "path" or "path::Symbol"
    extra: tuple[str, ...]  # user: UI labels; developer: proposed canonical term(s)


def _items(cell: str) -> tuple[str, ...]:
    cell = cell.strip()
    if cell in ("", EMPTY, "-"):
        return ()
    return tuple(p.strip() for p in cell.split(",") if p.strip())


def parse(text: str) -> list[Entry]:
    entries: list[Entry] = []
    section = None
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            section = next((s for prefix, s in SECTIONS
                            if heading.startswith(prefix)), None)
            continue
        if section is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 5 or cells[0] == "Term" or set(cells[0]) <= set("-: "):
            continue
        term, definition, deprecated, code, extra = cells
        entries.append(Entry(
            section=section, term=term, definition=definition,
            deprecated=_items(deprecated),
            code=tuple(c.replace("`", "") for c in _items(code)),
            extra=_items(extra)))
    return entries


def structure_errors(text: str) -> list[str]:
    """Report what `parse` skips: malformed term rows and missing sections."""
    errors: list[str] = []
    seen: set[str] = set()
    section = None
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            section = next((s for prefix, s in SECTIONS
                            if heading.startswith(prefix)), None)
            if section:
                seen.add(section)
            continue
        if section is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] == "Term" or set(cells[0]) <= set("-: "):
            continue
        if len(cells) != 5:
            errors.append(f"{GLOSSARY}: row '{cells[0]}' has {len(cells)} "
                          "cells, expected 5")
    for prefix, name in SECTIONS:
        if name not in seen:
            errors.append(f"{GLOSSARY}: no '{prefix}' section")
    return errors


def render_plugins(manifests: list[Manifest]) -> str:
    rows = ["| Plugin | Description | Folder | Audience |", "|---|---|---|---|"]
    for m in sorted(manifests, key=lambda m: (m.title, m.folder)):
        rows.append(f"| {m.title} | {m.description} | `blocks/{m.folder}/` "
                    f"| {m.audience} |")
    return "\n".join(rows)


def regenerate(text: str, manifests: list[Manifest]) -> str:
    start = text.find(BEGIN)
    stop = text.find(END)
    if start < 0 or stop < start:
        raise ValueError("generated plugin markers missing or out of order")
    head = text[:start + len(BEGIN)]
    return f"{head}\n{render_plugins(manifests)}\n{text[stop:]}"


def _tracked(root: Path) -> set[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, check=True,
                         capture_output=True, text=True).stdout
    return set(out.splitlines())


def _py_symbols(source: str) -> set[str]:
    names: set[str] = set()

    def targets(node: ast.AST) -> None:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                names.update(n.id for n in ast.walk(t) if isinstance(n, ast.Name))
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            if isinstance(node.target, ast.Name):
                names.add(node.target.id)

    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        targets(node)
        if isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef,
                                    ast.ClassDef)):
                    names.add(sub.name)
                targets(sub)
    return names


def code_ref_errors(entries: list[Entry], root: Path) -> list[str]:
    tracked = _tracked(root)
    errors = []
    for e in entries:
        for ref in e.code:
            path, _, symbol = ref.partition("::")
            if path.rstrip("/") not in tracked and not any(
                    t.startswith(path.rstrip("/") + "/") for t in tracked):
                errors.append(f"{e.term}: {path} is not a tracked file")
                continue
            if not symbol:
                continue
            file = root / path
            if not file.is_file():
                errors.append(f"{e.term}: {path} has no symbol {symbol}")
                continue
            source = file.read_text(encoding="utf-8")
            if file.suffix == ".py":
                try:
                    found = symbol in _py_symbols(source)
                except SyntaxError:
                    found = False
            else:
                found = re.search(rf"\b{re.escape(symbol)}\b", source) is not None
            if not found:
                errors.append(f"{e.term}: {path} has no symbol {symbol}")
    return errors


def check(root: Path) -> list[str]:
    errors = manifest_errors(root)
    path = root / GLOSSARY
    if not path.is_file():
        return errors + [f"{GLOSSARY}: missing"]
    text = path.read_text(encoding="utf-8")
    errors += structure_errors(text)
    errors += code_ref_errors(parse(text), root)
    try:
        if regenerate(text, load_all(root)) != text:
            errors.append(f"{GLOSSARY}: generated plugin section is stale; "
                          "run python3 tools/glossary.py generate")
    except ValueError as exc:
        errors.append(f"{GLOSSARY}: {exc}")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("generate", "check", "lint"))
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    root = args.root
    if args.command == "generate":
        path = root / GLOSSARY
        path.write_text(regenerate(path.read_text(encoding="utf-8"),
                                   load_all(root)), encoding="utf-8")
        return 0
    errors = check(root)
    for err in errors:
        print(err)
    if errors:
        return 1 if args.command == "check" or LINT_MODE == "fail" else 0
    print("glossary ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
