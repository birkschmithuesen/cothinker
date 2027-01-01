# tools/state_coverage.py
"""Level-1 state coverage (ADR 0035 rule 3).

A surface opts in with `state_coverage = true` in `surfaces/<name>/surface.toml`; every state
in its `[views.*] states` must then be reached by at least one level-1 test, and no test may
refer to a state that no opted-in surface declares. A test says which state it reaches with
`@pytest.mark.reaches("<state id>", ...)`; the markers are read from the source (AST), so the
check needs no test run.

    python3 -m tools.state_coverage [surface ...]
"""
from __future__ import annotations

import ast
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEST_ROOTS = ("tests", "plugins", "modules", "templates", "surfaces")


def _manifest(path: Path) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def declared(path: Path) -> list[str]:
    """The state ids of one surface manifest, in declaration order (duplicates kept)."""
    return [row["id"] for view in _manifest(path).get("views", {}).values() for row in view.get("states", [])]


def opted_in(repo: Path) -> dict[str, Path]:
    found = {}
    for path in sorted((Path(repo) / "surfaces").glob("*/surface.toml")):
        if _manifest(path).get("state_coverage") is True:
            found[path.parent.name] = path
    return found


def _is_reaches(node: ast.expr) -> bool:
    call = node.func if isinstance(node, ast.Call) else None
    return (isinstance(call, ast.Attribute) and call.attr == "reaches"
            and isinstance(call.value, ast.Attribute) and call.value.attr == "mark")


def references(repo: Path) -> dict[str, list[str]]:
    """state id -> the tests (`path::name`) marked as reaching it."""
    repo, out = Path(repo), {}
    for root in TEST_ROOTS:
        for path in sorted((repo / root).rglob("*.py")) if (repo / root).is_dir() else []:
            if not (path.name.startswith("test_") or path.name.endswith("_test.py")):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for deco in node.decorator_list:
                    if _is_reaches(deco):
                        for arg in deco.args:
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                out.setdefault(arg.value, []).append(f"{path.relative_to(repo)}::{node.name}")
    return out


def check(repo: Path = REPO, surfaces: list[str] | None = None) -> list[str]:
    repo = Path(repo)
    manifests = opted_in(repo)
    ids: dict[str, str] = {}
    problems: list[str] = []
    for name, path in manifests.items():
        for sid in declared(path):
            if sid in ids:
                problems.append(f"DUPLICATE {sid}")
            ids[sid] = name
    refs = references(repo)
    for sid, tests in sorted(refs.items()):
        if sid not in ids:
            problems += [f"UNDECLARED {sid} ({t})" for t in tests]
    wanted = set(manifests) if surfaces is None else set(surfaces)
    for name in sorted(wanted - set(manifests)):
        problems.append(f"NOT-OPTED-IN {name}")
    problems += [f"UNREACHED {sid}" for sid, owner in ids.items() if owner in wanted and sid not in refs]
    return problems


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    problems = check(REPO, argv or None)
    for p in problems:
        print(p)
    if problems:
        return 1
    opted = opted_in(REPO)
    wanted = argv or list(opted)
    total = sum(len(declared(opted[n])) for n in wanted)
    print(f"state coverage ok: {total} declared states of {', '.join(wanted) or 'no surface'} are reached")
    return 0


if __name__ == "__main__":
    sys.exit(main())
