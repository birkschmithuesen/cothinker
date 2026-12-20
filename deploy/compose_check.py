"""The rules `compose.yaml` keeps, as functions over parsed files, so the
same checks run in pytest (`tests/test_compose_file.py`) and in CI
(`deploy/ci/digests.py`).

"The variables the stack reads" is defined mechanically:
  - every `${NAME...}` interpolated in compose.yaml (what compose reads
    from .env), and
  - every environment read in `deploy/*.py` -- the entry points every
    service starts through (`environ.get("NAME")`, `environ["NAME"]`,
    `os.getenv("NAME")`, or a helper called as `f(environ, "NAME", ...)`).
Test fakes (`tests/`) and CI-only files (`deploy/ci/`) are not the stack
and are never scanned. Containers see only what compose.yaml passes them.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml

INTERPOLATION = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?-)([^}]*))?\}")
PINNED = re.compile(r"^(?P<repo>[a-z0-9][a-z0-9._/-]*):(?P<tag>[A-Za-z0-9._-]+)"
                    r"@sha256:(?P<digest>[0-9a-f]{64})$")
FROM_LINE = re.compile(r"^FROM\s+(\S+)", re.MULTILINE)
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]+$")


def load(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def interpolations(text: str) -> dict[str, list[tuple[str, str | None]]]:
    """name -> [(operator, default)] for every `${...}` in `text`."""
    out: dict[str, list] = {}
    for m in INTERPOLATION.finditer(text):
        out.setdefault(m.group(1), []).append((m.group(2) or "", m.group(3)))
    return out


def duplicate_builds(compose: dict) -> dict[str, list[str]]:
    """Image tags that more than one service builds: `{tag: [services]}`.
    One build per tag; the other services reuse the image with
    `pull_policy: never`."""
    by_tag: dict[str, list[str]] = {}
    for name, svc in (compose.get("services") or {}).items():
        if "build" in svc and "image" in svc:
            by_tag.setdefault(str(svc["image"]), []).append(name)
    return {tag: names for tag, names in by_tag.items() if len(names) > 1}


def unpinned_images(compose: dict, dockerfiles: list[str]) -> list[str]:
    """Every pulled image that is not `<repo>:<tag>@sha256:<64 hex>`: a
    service's `image:` when it has no `build:` and is not `pull_policy:
    never` (a built service's image is a local tag, and so is one that
    reuses another service's build), and every Dockerfile `FROM`."""
    bad = []
    for name, svc in (compose.get("services") or {}).items():
        if "build" in svc or svc.get("pull_policy") == "never":
            continue
        ref = str(svc.get("image", ""))
        if not PINNED.match(ref):
            bad.append(f"service {name}: {ref}")
    for text in dockerfiles:
        for ref in FROM_LINE.findall(text):
            if not PINNED.match(ref):
                bad.append(f"FROM {ref}")
    return bad


def pinned_refs(compose: dict, dockerfiles: list[str]) -> list[str]:
    refs = [str(s["image"]) for s in (compose.get("services") or {}).values()
            if "build" not in s and s.get("pull_policy") != "never" and "image" in s]
    for text in dockerfiles:
        refs.extend(FROM_LINE.findall(text))
    return sorted(set(refs))


def published(compose: dict) -> dict[str, list[str]]:
    return {name: [str(p) for p in svc.get("ports") or []]
            for name, svc in (compose.get("services") or {}).items() if svc.get("ports")}


def environment_keys(compose: dict) -> set[str]:
    keys: set[str] = set()
    for svc in (compose.get("services") or {}).values():
        env = svc.get("environment") or {}
        if isinstance(env, list):
            keys.update(str(e).split("=", 1)[0] for e in env)
        else:
            keys.update(env)
    return keys


def _is_environ(node: ast.AST) -> bool:
    return ((isinstance(node, ast.Name) and node.id == "environ")
            or (isinstance(node, ast.Attribute) and node.attr == "environ"))


def _literal(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and ENV_NAME.match(node.value):
        return node.value
    return None


def env_reads(paths: list[Path]) -> set[str]:
    names: set[str] = set()
    for path in paths:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            found = None
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Attribute) and f.attr == "get" and _is_environ(f.value):
                    found = _literal(node.args[0] if node.args else None)
                elif isinstance(f, ast.Attribute) and f.attr == "getenv":
                    found = _literal(node.args[0] if node.args else None)
                elif len(node.args) >= 2 and _is_environ(node.args[0]):
                    found = _literal(node.args[1])
            elif isinstance(node, ast.Subscript) and _is_environ(node.value):
                found = _literal(node.slice)
            if found:
                names.add(found)
    return names


def stack_code(repo: Path) -> list[Path]:
    """The scanned code: `deploy/*.py`, never `deploy/ci/` or `tests/`."""
    return sorted((repo / "deploy").glob("*.py"))


def env_example_names(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            out[name.strip()] = value
    return out
