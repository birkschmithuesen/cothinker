"""`python3 -m tools.parity <command>`: the parity harness CLI (issue #384)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

from tools.parity import matrix, matrix_md


def _matrix_check(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-check")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    a = ap.parse_args(argv)
    doc = matrix.load(a.head)
    failed = matrix.validate(doc)
    if failed:
        for rule in sorted(failed):
            print(f"FAIL {rule}")
        return 1
    print(f"matrix ok: {len(doc['rows'])} rows, {len(doc['facts'])} facts, "
          f"{len(doc['events'])} events, {len(doc['surfaces'])} surfaces")
    return 0


def _matrix_md(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-md")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = matrix_md.render(matrix.load(a.head))
    target = Path(a.head).parent / "state-matrix.md"
    if a.check:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print("matrix-md: up to date" if same else "matrix-md: drift, run without --check")
        return 0 if same else 1
    target.write_text(text, encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS: dict[str, Callable[[list[str]], int]] = {
    "matrix-check": _matrix_check,
    "matrix-md": _matrix_md,
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in SUBCOMMANDS:
        print("usage: python3 -m tools.parity {" + ",".join(SUBCOMMANDS) + "} ...", file=sys.stderr)
        return 2
    return SUBCOMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
