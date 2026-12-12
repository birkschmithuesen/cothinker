"""The parity state matrix: load the head file plus the surface manifests, and validate.

`load` merges `docs/parity/state-matrix.toml` and the `[views.*]` of the surface manifests it
lists (`surfaces/<name>/surface.toml`, ADR 0035 rule 1) into one dict:
{schema, origins, surfaces, events, facts: {name: {..., surface}}, rows: [{..., surface}],
modules: set of original test module names}. `validate` returns the ids of the failed
rules; an empty set means valid (design section 4.5)."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SCHEMA = "cothinker-parity-matrix/1"
MANIFEST_SCHEMA = "cothinker-surface/1"
SURFACES = ("phone", "tdesk", "odesk", "wall", "floor", "room", "results", "feedback",
            "group", "monitor", "ticker", "station", "qwall", "curation")
FACT_TYPES = ("enum", "bool", "count", "text")
EVENT_DIRS = ("s2c", "c2s", "poll")
ROW_ID = re.compile(r"^M-(%s)-[a-z0-9]+(-[a-z0-9]+)*$" % "|".join(SURFACES))
# `original:` cites the older build; `port:` cites this repository (a template with no older build)
EVIDENCE = re.compile(r"^(original|port):[A-Za-z0-9_./-]+:\d+(-\d+)?$")
COUNT_PRED = re.compile(r"^(>=|==)\d+$")
# the original's four acceptance scenarios (M section 4); valid as pins next to module names
ACCEPTANCE_SCENARIOS = frozenset({"intro-06-late-joiner", "live-02-turn-timeout",
                                  "speakers-09-unknown-voice", "faults-19c-stt-reconnect"})
DOCS = Path(__file__).resolve().parents[2] / "docs" / "parity"
DEFAULT_HEAD = DOCS / "state-matrix.toml"
MODULES = DOCS / "original-test-modules.txt"


def read_modules(path: Path = MODULES) -> set[str]:
    """Workshop module names as they are; interview modules prefixed `interview:`
    (the lines after the `# interview` header)."""
    names, prefix = set(), ""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line == "# interview":
            prefix = "interview:"
        elif line and not line.startswith("#"):
            names.add(prefix + line)
    return names


def manifest_paths(head: Path = DEFAULT_HEAD) -> list[Path]:
    """The surface manifests the head lists, in order (ADR 0035 rule 1)."""
    head = Path(head)
    doc = tomllib.loads(head.read_text(encoding="utf-8"))
    return [(head.parent / rel).resolve() for rel in doc.get("manifests", [])]


def load(head: Path = DEFAULT_HEAD) -> dict:
    head = Path(head)
    doc = tomllib.loads(head.read_text(encoding="utf-8"))
    surfaces: dict[str, dict] = {}
    facts: dict[str, dict] = {}
    rows: list[dict] = []
    for path in manifest_paths(head):
        man = tomllib.loads(path.read_text(encoding="utf-8"))
        for view, spec in man.get("views", {}).items():
            surfaces[view] = {k: v for k, v in spec.items() if k not in ("facts", "states")}
            for name, fact in spec.get("facts", {}).items():
                facts[name] = {"surface": view, **fact}
            for row in spec.get("states", []):
                rows.append({"surface": view, **row})
    return {"schema": doc.get("schema"), "origins": doc.get("origins", {}),
            "surfaces": surfaces, "events": doc.get("events", {}),
            "facts": facts, "rows": rows, "modules": read_modules(head.parent / MODULES.name)}


def value_allowed(fact: dict, value) -> bool:
    kind = fact.get("type")
    if kind == "enum":
        return isinstance(value, str) and value in fact.get("values", [])
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "count":
        return isinstance(value, str) and bool(COUNT_PRED.match(value))
    if kind == "text":
        return value in ("present", "absent")
    return False


def _evidence_ok(item: dict) -> bool:
    ev = item.get("evidence") or []
    return bool(ev) and all(isinstance(e, str) and EVIDENCE.match(e) for e in ev)


def _pin_known(pin: str, modules: set[str]) -> bool:
    return pin in modules or pin in ACCEPTANCE_SCENARIOS


def validate(doc: dict) -> set[str]:
    failed: set[str] = set()
    if doc.get("schema") != SCHEMA:
        failed.add("R-schema")
    surfaces, origins = doc.get("surfaces", {}), doc.get("origins", {})
    facts, modules = doc.get("facts", {}), doc.get("modules", set())
    for key, s in surfaces.items():
        if key not in SURFACES:
            failed.add("R-surface-known")
        if s.get("origin") not in origins:
            failed.add("R-origin")

    def known(surface) -> bool:
        return surface in SURFACES and surface in surfaces

    for f in facts.values():
        if not known(f.get("surface")):
            failed.add("R-surface-known")
        if f.get("type") not in FACT_TYPES or (f.get("type") == "enum" and not f.get("values")):
            failed.add("R-fact-type")
        if not _evidence_ok(f):
            failed.add("R-evidence")
    for e in doc.get("events", {}).values():
        if not known(e.get("surface")):
            failed.add("R-surface-known")
        if e.get("dir") not in EVENT_DIRS:
            failed.add("R-event-dir")
        if "count_stable" in e and not isinstance(e["count_stable"], bool):
            failed.add("R-event-dir")
        if not _evidence_ok(e):
            failed.add("R-evidence")
    seen: set[str] = set()
    whens: set[tuple] = set()
    for row in doc.get("rows", []):
        rid, surface = row.get("id", ""), row.get("surface")
        if not known(surface):
            failed.add("R-surface-known")
        m = ROW_ID.match(rid)
        if not m or m.group(1) != surface:
            failed.add("R-id-grammar")
        if rid in seen:
            failed.add("R-id-unique")
        seen.add(rid)
        when = row.get("when") or {}
        if not when:
            failed.add("R-when-nonempty")
        for name, value in when.items():
            fact = facts.get(name)
            if fact is None or fact.get("surface") != surface:
                failed.add("R-fact-declared")
            elif not value_allowed(fact, value):
                failed.add("R-value-allowed")
        if not _evidence_ok(row):
            failed.add("R-evidence")
        if not str(row.get("trigger", "")).strip() or not str(row.get("state", "")).strip():
            failed.add("R-trigger")
        pins = row.get("pinned_by") or []
        if not pins and not str(row.get("unpinned", "")).strip():
            failed.add("R-pinned")
        if any(not _pin_known(p, modules) for p in pins):
            failed.add("R-pin-known")
        if not row.get("retired") and when:
            key = (surface, tuple(sorted((k, repr(v)) for k, v in when.items())))
            if key in whens:
                failed.add("R-when-distinct")
            whens.add(key)
    return failed
