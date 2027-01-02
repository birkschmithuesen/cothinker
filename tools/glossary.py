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

    python3 tools/glossary.py generate   # rewrite the plugin table and the Vale styles
    python3 tools/glossary.py check      # exit 1 on any error
    python3 tools/glossary.py lint       # vocabulary lint (fails on findings; Vale + UI strings)
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.manifest import Manifest, load_all, manifest_errors  # noqa: E402

LINT_MODE = "fail"

# ADR 0038 renames the German word "Bühne" only in English text. A German
# UI source keeps correct German, so these deprecated German words are not
# findings there; every other deprecated term still is.
GERMAN_SOURCES = frozenset({"gateway/stage_texts.py"})
GERMAN_WORDS = frozenset({"bühne", "buehne"})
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
        rows.append(f"| {m.title} | {m.description} | `plugins/{m.folder}/` "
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

STYLES_DIR = Path(".vale/styles/CoThinker")


def _yaml(text: str) -> str:
    return text if re.fullmatch(r"[\w][\w .-]*", text) else json.dumps(text)


def _base(term: str) -> str:
    return re.sub(r"\s*\(.*\)$", "", term).strip()


def _header(name: str) -> str:
    return (f"# .vale/styles/CoThinker/{name}  (generated by tools/glossary.py "
            "from docs/glossary.md; do not edit)\n")


def _swap_style(name: str, message: str, level: str, swap: dict[str, str]) -> str:
    lines = [_header(name) + "extends: substitution",
             f"message: {json.dumps(message)}", f"level: {level}",
             "ignorecase: true", "swap:"]
    lines += [f"  {_yaml(old)}: {_yaml(new)}" for old, new in swap.items()]
    return "\n".join(lines) + "\n"


def _deprecated(entries: list[Entry]) -> dict[str, str]:
    user_terms = {e.term.lower() for e in entries if e.section == "user"}
    swap: dict[str, str] = {}
    for e in entries:
        for old in e.deprecated:
            if old.lower() not in user_terms:  # "stage" stays a word of its own
                swap.setdefault(old, _base(e.term))
    return swap


def vale_styles(entries: list[Entry]) -> dict[str, str]:
    """File name -> YAML text of the generated Vale styles."""
    dev = [e for e in entries if e.section == "developer"]
    proposed: dict[str, str] = {}
    for e in dev:
        if "(" in e.term or len(e.extra) != 1 or "(" in e.extra[0]:
            continue
        if e.extra[0].lower() != e.term.lower():
            proposed.setdefault(e.term, e.extra[0])
    by_base: dict[str, set[str]] = {}
    for e in dev:
        by_base.setdefault(_base(e.term), set()).update(e.extra)
    tokens = [f"{base}s?" for base, props in by_base.items()
              if " " not in base and len(props) >= 2]
    styles = {"Deprecated.yml": _swap_style(
        "Deprecated.yml", "Use '%s' instead of '%s' (docs/glossary.md).",
        "warning", _deprecated(entries))}
    if proposed:
        styles["Proposed.yml"] = _swap_style(
            "Proposed.yml", "Use '%s' instead of '%s' (ADR 0038, proposed).",
            "suggestion", proposed)
    if tokens:
        styles["TwoMeanings.yml"] = (
            _header("TwoMeanings.yml") + "extends: existence\n"
            + "message: " + json.dumps("'%s' is being renamed (ADR 0038, proposed) "
                                      "and has two meanings; see docs/glossary.md.")
            + "\nlevel: suggestion\nignorecase: true\ntokens:\n"
            + "".join(f"  - {t}\n" for t in tokens))
    return styles


def ui_strings(root: Path) -> list[tuple[str, int, str]]:
    """(file, line, value) of the UI strings in texts.js files and stage_texts.py."""
    found: list[tuple[str, int, str]] = []
    literal = re.compile(r'"((?:[^"\\]|\\.)*)"(?!\s*:)')
    for file in sorted(root.glob("surfaces/*/texts.js")):
        rel = file.relative_to(root).as_posix()
        inside = False
        for no, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if "export const TEXT" in line:
                inside = True
            if not inside or line.lstrip().startswith("//"):
                continue
            for m in literal.finditer(line):
                try:
                    value = json.loads(m.group(0))
                except ValueError:
                    value = m.group(1)
                found.append((rel, no, value))
    stage = root / "gateway/stage_texts.py"
    if stage.is_file():
        tree = ast.parse(stage.read_text(encoding="utf-8"))
        for node in tree.body:
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                    and any(isinstance(t, ast.Name) and t.id in ("STATES", "WARNINGS")
                            for t in node.targets)):
                for value in node.value.values:
                    for sub in ast.walk(value):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                            found.append(("gateway/stage_texts.py", sub.lineno,
                                          sub.value))
    return found


def ui_hits(entries: list[Entry], strings) -> list[str]:
    """One line per deprecated word found in a UI string."""
    swap = _deprecated(entries)
    hits = []
    for file, line, value in strings:
        for old, new in swap.items():
            if file in GERMAN_SOURCES and old.lower() in GERMAN_WORDS:
                continue
            if re.search(rf"(?<!\w){re.escape(old)}(?!\w)", value, re.IGNORECASE):
                hits.append(f"{file}:{line}: '{old}' -> use '{new}'")
    return hits


def _prose_targets(root: Path) -> list[str]:
    readmes = sorted(f for f in _tracked(root)
                     if f.endswith("/README.md") and not f.startswith("docs/")
                     and "/vendor/" not in f)
    return ["docs", "README.md", "AGENTS.md", *readmes]


def lint(root: Path, mode: str = LINT_MODE, require_vale: bool = False) -> int:
    """Print the vocabulary findings. Warn mode always returns 0; fail mode
    returns 1 on findings, and 2 when `require_vale` is set and Vale is missing."""
    count = 0
    vale = shutil.which("vale")
    if vale:
        proc = subprocess.run(
            [vale, "--no-exit", "--output=line", "--config", ".vale.ini",
             *_prose_targets(root)], cwd=root, capture_output=True, text=True)
        if proc.returncode != 0:  # with --no-exit this is a real Vale error
            print(proc.stderr, file=sys.stderr)
            return 2
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        print("\n".join(lines))
        count += len(lines)
    else:
        print("vale not installed, prose lint skipped")
    path = root / GLOSSARY
    entries = parse(path.read_text(encoding="utf-8")) if path.is_file() else []
    hits = ui_hits(entries, ui_strings(root))
    for hit in hits:
        print(hit)
    count += len(hits)
    print(f"vocabulary lint ({mode}): {count} findings")
    if mode != "fail":
        return 0
    if require_vale and not vale:
        return 2
    return 1 if count else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("generate", "check", "lint"))
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--require-vale", action="store_true",
                    help="lint: exit 2 when Vale is not installed (CI)")
    args = ap.parse_args(argv)
    root = args.root
    if args.command == "generate":
        path = root / GLOSSARY
        path.write_text(regenerate(path.read_text(encoding="utf-8"),
                                   load_all(root)), encoding="utf-8")
        styles = root / STYLES_DIR
        styles.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8")
        generated = vale_styles(parse(text))
        for name, body in generated.items():
            (styles / name).write_text(body, encoding="utf-8")
        for stale in styles.glob("*.yml"):
            if stale.name not in generated:
                stale.unlink()
        return 0
    if args.command == "lint":
        return lint(root, require_vale=args.require_vale)
    errors = check(root)
    for err in errors:
        print(err)
    if errors:
        return 1
    print("glossary ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
