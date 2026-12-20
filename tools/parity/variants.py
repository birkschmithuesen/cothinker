# tools/parity/variants.py
"""Declared variants of a surface manifest (ADR 0035 rule 2).

`[variants.<name>]` has `values` (slugs; the first is the default), optional `says`, optional
`listed_only` (values that only run in explicitly listed combinations) and, per value,
`[variants.<name>.on.<value>]` with `set` (placeholder values) and `steps` (scenario steps, each
with `at` = the cue or phase it follows). `validate` returns the ids of the failed rules."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


def load(path: Path) -> dict[str, dict]:
    """The manifest's variants, in declaration order."""
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("variants", {}))


def placeholders(value) -> set[str]:
    if isinstance(value, str):
        return set(PLACEHOLDER.findall(value))
    if isinstance(value, dict):
        return set().union(*(placeholders(v) for v in value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*(placeholders(v) for v in value)) if value else set()
    return set()


def validate(variants: dict[str, dict]) -> set[str]:
    failed: set[str] = set()
    settable = {k for spec in variants.values() for on in (spec.get("on") or {}).values()
                for k in (on.get("set") or {})}
    for name, spec in variants.items():
        values = spec.get("values") or []
        if (not SLUG.match(name) or not values or len(set(values)) != len(values)
                or not all(isinstance(v, str) and SLUG.match(v) for v in values)):
            failed.add("V-values")
        listed = spec.get("listed_only", [])
        if not isinstance(listed, list) or any(v not in values for v in listed) or (values and values[0] in listed):
            failed.add("V-listed-only")
        for value, on in (spec.get("on") or {}).items():
            if value not in values:
                failed.add("V-on-known")
            for st in on.get("steps") or []:
                if not isinstance(st.get("at"), str) or not isinstance(st.get("do"), str):
                    failed.add("V-step-at")
                if placeholders(st) - settable:
                    failed.add("V-placeholder")
    return failed
