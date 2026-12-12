# Parity harness parts B and C, aligned with ADR 0035 (issue #384): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build parts B and C of the parity harness on today's main. Each surface declares its states and variants in its own manifest. Level-3 scenarios are generated pairwise per template. Runs are recorded as structured facts and messages and diffed against a baseline. The test-port list gives a verdict for every original test module.

**Architecture:** This plan is a delta on top of `docs/superpowers/plans/2026-12-09-parity-harness.md` (cited **P Task Xn**). Its design delta is `docs/superpowers/specs/2026-12-11-parity-harness-adr0035-delta.md` (cited **Δ §n**). Tasks marked "execute P Task Xn" run that task exactly as written there, with the corrections listed here. All other tasks are complete here. Part A is on main. P Task A0 is dropped: ADR 0035 stands, and this plan writes no ADR.

**Tech Stack:** Python 3.11 (stdlib `tomllib`, `dataclasses`, `json`), pytest, Playwright (Chromium, sync API), `allpairspy==2.5.1` (new, dev requirement), uvicorn + the port's FastAPI apps.

## Global Constraints

- Every constraint of the P "Global Constraints" section holds unchanged (English only, `git commit -s` under the operator's bot identity, the `Reason:` line, structure-only public files, public tests green and skipping without the private repository or Chromium, single-rule tests for every rule, no surface colour/font/size literals, agents never push).
- Commit body line, verbatim: `Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)`.
- Public branch: `384-parity-harness-parts-b-and-c-level-3-sce`, one PR for B and C-public. Its body says `Refs #384`, never `Closes #384`, because the issue closes only when C-private is done too.
- Private chain: the private instance repository, branch `parity-original-target`, based on its rig v2 head `f37cab2`. Never name the private repository's paths, its instance, city, venue or person names in a public file.
- No committed file, branch name or commit message contains a task id (`t_` + 8 hex), a volume or home path, or the two words the hygiene grep spells `fac[t]ory` and `arch[i]ve`.
- Validators return the set of failed rule ids; tests assert the exact set; each rule has a test that fails alone.
- Every code block that becomes a file starts with `# <repo path>`.
- Public test command: `python3 -m pytest -q` (targeted paths while iterating). Private: `python3.11 -m pytest -q reference-rig/tests` with the rig variables (Part C-private below).
- `allpairspy==2.5.1` must be installed before Task G1: `python3 -m pip install allpairspy==2.5.1` (CI installs it from `requirements-dev.txt`). Tests that need it skip without it, and a guard test fails in CI (`CI` set) when it is missing.
- Never plan against or merge the unmerged branches `382-…` and `383-…`. The harness runs green on main and is later pointed at those branches.

## Task order (public chain)

Start: `git fetch origin`, then `git switch -c 384-parity-harness-parts-b-and-c-level-3-sce origin/main`.

| # | task | kind |
|---|---|---|
| 1 | M1 surface manifests: move the matrix rows into the surfaces | full, below |
| 2 | V1 declared variants, validator, surface contract | full, below |
| 3 | G1 pairwise generator, level-3 profile, `scenarios` CLI | full, below |
| 4 | execute P Task B1 unchanged | one line |
| 5 | execute P Task B2 unchanged | one line |
| 6 | execute P Task B3 unchanged | one line |
| 7 | execute P Task B4 unchanged | one line |
| 8 | execute P Task B5 unchanged | one line |
| 9 | execute P Task B6 unchanged | one line |
| 10 | G2 generated scenarios join the scenario set | full, below |
| 11 | R1 run time and per-format runs | full, below |
| 12 | execute P Task B7 unchanged | one line |
| 13 | execute P Task B8, plus correction B8-fix | correction |
| 14 | execute P Task B9, plus corrections B9-a, B9-b | correction |
| 15 | execute P Task B10, plus corrections B10-a..B10-e | correction |
| 16 | execute P Task B11, plus corrections B11-a..B11-d | correction |
| 17 | execute P Task B12, plus corrections B12-a..B12-c | correction |
| 18 | execute P Task B13 unchanged | one line |
| 19 | execute P Task B14 unchanged | one line |
| 20 | S1 hand-written scenarios and the coverage rule (replaces P Task B15) | full, below |
| 21 | execute P Task B16 unchanged | one line |
| 22 | D1 baselines: `against`, `check`, `baseline-promote` | full, below |
| 23 | L1 first public baselines and the CI step | full, below |
| 24 | T1 `docs/testing.md` | full, below |
| 25 | execute P Task C1 unchanged | one line |
| 26 | C2 test-port list format (replaces P Task C2) | full, below |
| 27 | execute P Task C3, plus correction C3-a | correction |
| 28 | H1 hygiene and the PR (replaces P Tasks B17 and C4) | full, below |

P Task B17 and P Task C4 are replaced by H1, because B and C-public go as one PR. P Task A0 is dropped.

## File map (delta to the P file map)

- New: `surfaces/{inscribe_workshop,external_display,guest_view,feedback_recorder,inscribe_production}/surface.toml`, `tools/parity/variants.py`, `tools/parity/generate.py`, `tools/parity/baseline.py`, `templates/inscribe/level3.toml`, `docs/parity/baselines/inscribe-workshop/snapshot.jsonl`, `docs/parity/baselines/inscribe-production/snapshot.jsonl`, `docs/testing.md`.
- New tests: `tests/test_parity_manifests.py`, `tests/test_parity_variants.py`, `tests/test_parity_generate.py`, `tests/test_parity_generated_scenarios.py`, `tests/test_parity_baseline.py`, `tests/test_parity_baselines_committed.py`.
- Removed: `docs/parity/matrix/*.toml` (11 files).
- Modified: `docs/parity/state-matrix.toml`, `docs/parity/state-matrix.md` (regenerated), `docs/parity/README.md`, `tools/parity/matrix.py`, `tools/parity/matrix_md.py`, `tools/parity/__main__.py`, `docs/surface-contract.md`, `requirements-dev.txt`, `.github/workflows/tests.yml`, `.gitignore`.
- Of the 21 P Task B15 scenario files, only 12 are written (S1). The other 9 are listed combinations in `templates/inscribe/level3.toml`.

---

### Task M1: surface manifests (ADR 0035 rule 1; no behaviour change)

**Files:**
- Create: `surfaces/inscribe_workshop/surface.toml`, `surfaces/external_display/surface.toml`, `surfaces/guest_view/surface.toml`, `surfaces/feedback_recorder/surface.toml`, `surfaces/inscribe_production/surface.toml` (generated by the one-off script)
- Delete: `docs/parity/matrix/` (11 files)
- Modify: `docs/parity/state-matrix.toml` (`include` → `manifests`, `[surfaces.*]` moved out), `tools/parity/matrix.py` (`load`, new `manifest_paths`, `MANIFEST_SCHEMA`), `tools/parity/matrix_md.py` (header sentence), `docs/parity/state-matrix.md` (regenerated), `docs/parity/README.md:13-14`
- Temporary, never committed: `tools/parity/_move_matrix.py`, `matrix-before.json`
- Test: `tests/test_parity_manifests.py`

**Interfaces:**
- Consumes: `matrix.load`, `matrix.SURFACES`, `matrix.DOCS` (Part A, on main).
- Produces: `matrix.MANIFEST_SCHEMA = "cothinker-surface/1"`; `matrix.manifest_paths(head=DEFAULT_HEAD) -> list[Path]` (resolved paths, head order); `matrix.load(head)` returns the same dict as before, built from `[views.<view>]` of the manifests. Manifest shape: top-level `schema`, `name`; `[views.<view>]` with `title`, `origin`, `port`, `states = [...]` (the former `rows`), and `[views.<view>.facts."<fact>"]`. Later tasks add `[variants.*]` to the same files.

- [ ] **Step 1: Record the loaded matrix before the move**

Run: `python3 -c "import json; from tools.parity import matrix; d = matrix.load(); d['modules'] = sorted(d['modules']); open('matrix-before.json', 'w').write(json.dumps(d))"`
Expected: no output; the file `matrix-before.json` exists in the repository root. It is untracked.

- [ ] **Step 2: Write the failing test**

```python
# tests/test_parity_manifests.py
"""ADR 0035 rules 1-2: the matrix rows are the declared states of the surface manifests."""
import tomllib

from tools.parity import matrix

# matrix view -> port surface directory (the `port` key of the matrix head before the move)
PORT = {"phone": "inscribe_workshop", "tdesk": "inscribe_workshop", "odesk": "inscribe_workshop",
        "wall": "external_display", "floor": "external_display", "room": "external_display",
        "results": "guest_view", "feedback": "feedback_recorder",
        "group": "inscribe_production", "monitor": "inscribe_production", "ticker": "inscribe_production"}


def test_head_lists_one_manifest_per_port_surface():
    names = [p.parent.name for p in matrix.manifest_paths()]
    assert names == ["inscribe_workshop", "external_display", "guest_view", "feedback_recorder",
                     "inscribe_production"]


def test_every_view_lives_in_its_port_surface_manifest():
    seen = []
    for path in matrix.manifest_paths():
        man = tomllib.loads(path.read_text(encoding="utf-8"))
        assert man["schema"] == matrix.MANIFEST_SCHEMA and man["name"] == path.parent.name
        for view in man["views"]:
            assert PORT[view] == path.parent.name
            seen.append(view)
    assert seen == list(matrix.SURFACES)


def test_no_separate_matrix_files_remain():
    assert not (matrix.DOCS / "matrix").exists()


def test_loaded_matrix_is_unchanged_in_size():
    doc = matrix.load()
    assert (len(doc["rows"]), len(doc["facts"]), len(doc["events"]), len(doc["surfaces"])) == (202, 106, 33, 11)
```

- [ ] **Step 3: Change the loader**

In `tools/parity/matrix.py`, replace the module docstring's first three lines

```python
"""The parity state matrix: load the head file plus its per-surface files, and validate.

`load` merges `docs/parity/state-matrix.toml` and the files it includes into one dict:
```

with

```python
"""The parity state matrix: load the head file plus the surface manifests, and validate.

`load` merges `docs/parity/state-matrix.toml` and the `[views.*]` of the surface manifests it
lists (`surfaces/<name>/surface.toml`, ADR 0035 rule 1) into one dict:
```

Below `SCHEMA = "cothinker-parity-matrix/1"` add `MANIFEST_SCHEMA = "cothinker-surface/1"`. Replace the whole `def load(...)` function with:

```python
# tools/parity/matrix.py (replaces def load)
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
```

In `tools/parity/matrix_md.py`, replace

```python
           "Generated by `python3 -m tools.parity matrix-md` from `state-matrix.toml` and",
           "`matrix/*.toml`. Do not edit by hand. Schema: `" + str(doc.get("schema")) + "`.", ""]
```

with

```python
           "Generated by `python3 -m tools.parity matrix-md` from `state-matrix.toml` and the",
           "surface manifests (`surfaces/*/surface.toml`). Do not edit by hand. Schema: `"
           + str(doc.get("schema")) + "`.", ""]
```

- [ ] **Step 4: Run the test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_manifests.py`
Expected: `4 failed`. The head has no `manifests` yet, so the loader finds no rows: `assert (0, 0, 33, 0) == (202, 106, 33, 11)`, and `docs/parity/matrix` still exists.

- [ ] **Step 5: Write and run the one-off move script**

```python
# tools/parity/_move_matrix.py
"""One-off: move docs/parity/matrix/<view>.toml into surfaces/<port>/surface.toml (not committed)."""
import json
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs" / "parity"
MANIFESTS = {"inscribe_workshop": ["phone", "tdesk", "odesk"],
             "external_display": ["wall", "floor", "room"],
             "guest_view": ["results"],
             "feedback_recorder": ["feedback"],
             "inscribe_production": ["group", "monitor", "ticker"]}
HEADER = """# {path}
# The surface manifest (ADR 0035 rules 1-2). `[views.<view>]` is one view of this surface in the
# parity vocabulary: `states` are its declared visible states (the parity matrix rows), each with
# the condition that triggers it; `[views.<view>.facts.*]` are the facts the states are written in.
# The design gate's render list stays in states.toml. Rows hold ids, identifiers from the original's
# code, counts and conditions only -- never text of the original content.
schema = "cothinker-surface/1"
name = "{name}"
"""


def view_block(view: str, head_surface: dict) -> list[str]:
    text = (DOCS / "matrix" / f"{view}.toml").read_text(encoding="utf-8")
    out = []
    for line in text.splitlines():
        if line.startswith("# docs/parity/matrix/"):
            continue
        if line.startswith("surface = "):
            out.append(f"[views.{view}]")
            out += [f"{k} = {json.dumps(head_surface[k], ensure_ascii=False)}" for k in ("title", "origin", "port")]
        elif line == "rows = [":
            out.append("states = [")
        elif line.startswith("[facts."):
            out.append(f"[views.{view}.facts." + line[len("[facts."):])
        else:
            out.append(line)
    return out


def main() -> None:
    head_path = DOCS / "state-matrix.toml"
    head_text = head_path.read_text(encoding="utf-8")
    surfaces = tomllib.loads(head_text)["surfaces"]
    for name, views in MANIFESTS.items():
        rel = f"surfaces/{name}/surface.toml"
        lines = HEADER.format(path=rel, name=name).splitlines()
        for view in views:
            lines += [""] + view_block(view, surfaces[view])
        (REPO / rel).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    manifests = ", ".join(json.dumps(f"../../surfaces/{n}/surface.toml") for n in MANIFESTS)
    out, skip = [], False
    for line in head_text.splitlines():
        if line.startswith("include = "):
            out.append(f"manifests = [{manifests}]")
            continue
        if line.startswith("["):
            skip = line.startswith("[surfaces.")
        if not skip:
            out.append(line)
    text = "\n".join(out).replace("One file per surface under matrix/.",
                                  "States and facts live in the surface manifests.")
    head_path.write_text(text.rstrip() + "\n", encoding="utf-8")
    for view in sum(MANIFESTS.values(), []):
        (DOCS / "matrix" / f"{view}.toml").unlink()
    (DOCS / "matrix").rmdir()


if __name__ == "__main__":
    main()
```

Run: `python3 tools/parity/_move_matrix.py`
Expected: no output. `docs/parity/matrix/` is gone, the five `surface.toml` files exist, and the head's second code line is `manifests = ["../../surfaces/inscribe_workshop/surface.toml", …]`.

Run: `rm tools/parity/_move_matrix.py`
Expected: no output.

- [ ] **Step 6: Regenerate the twin and fix the README**

Run: `python3 -m tools.parity matrix-md`
Expected: `wrote state-matrix.md`. `git diff --stat docs/parity/state-matrix.md` shows `4 +-`, which is only the header sentence.

In `docs/parity/README.md`, replace ``Files: `state-matrix.toml` (head), `matrix/<surface>.toml` (facts and rows per surface),`` with ``Files: `state-matrix.toml` (head: schema, origins, events), the surface manifests `surfaces/<surface>/surface.toml` (`[views.<view>]`: facts and states per view),``.

- [ ] **Step 7: Verify no behaviour change**

Run: `python3 -c "import json; from tools.parity import matrix; d = matrix.load(); d['modules'] = sorted(d['modules']); print(json.dumps(d) == open('matrix-before.json').read())"`
Expected: `True`

Run: `rm matrix-before.json`
Expected: no output.

Run: `python3 -m tools.parity matrix-check`
Expected: `matrix ok: 202 rows, 106 facts, 33 events, 11 surfaces`

Run: `python3 -m tools.parity matrix-md --check`
Expected: `matrix-md: up to date`

Run: `python3 -m pytest -q tests/test_parity_manifests.py tests/test_parity_matrix.py tests/test_parity_matrix_rows.py tests/test_parity_matrix_evidence.py tests/test_public_text_hygiene.py`
Expected: `58 passed, 2 skipped` (the two skips are the evidence-path tests without the private trees).

- [ ] **Step 8: Commit**

```bash
git add -A docs/parity tools/parity/matrix.py tools/parity/matrix_md.py tests/test_parity_manifests.py surfaces/inscribe_workshop/surface.toml surfaces/external_display/surface.toml surfaces/guest_view/surface.toml surfaces/feedback_recorder/surface.toml surfaces/inscribe_production/surface.toml
git commit -s -m "refactor(parity): the matrix rows become the declared states of the surface manifests" -m "No behaviour change: the loaded matrix is identical; only the generated twin's header names the manifests.

Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task V1: declared variants, their validator and the surface contract (ADR 0035 rule 2)

**Files:**
- Create: `tools/parity/variants.py`
- Modify: the five `surfaces/*/surface.toml` (append `[variants.*]`), `surfaces/feedback_recorder/surface.toml` (`port` string), `docs/parity/state-matrix.md` (regenerated), `docs/surface-contract.md` (new section at the end)
- Test: `tests/test_parity_variants.py`

**Interfaces:**
- Consumes: `matrix.manifest_paths()` (M1).
- Produces: `variants.load(path) -> dict[str, dict]` (declaration order), `variants.placeholders(value) -> set[str]`, `variants.validate(variants) -> set[str]` with rule ids `V-values`, `V-listed-only`, `V-on-known`, `V-step-at`, `V-placeholder`; `variants.SLUG`, `variants.PLACEHOLDER`. Variant shape: `[variants.<name>]` with `values` (slugs, first = default), optional `says`, optional `listed_only = [values]`; `[variants.<name>.on.<value>]` with optional `set = {placeholder = "value"}` and `steps = [{at = "<cue or phase>", do = "...", ...}]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_variants.py
"""ADR 0035 rule 2: declared variants; each rule fails alone."""
import copy
import importlib.util
import os

import pytest

from tools.parity import matrix, variants


def minimal() -> dict:
    return {
        "joining": {"values": ["on-time", "late"],
                    "on": {"on-time": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 1,
                                                  "mic": "{join_mic}"}]}}},
        "mic": {"values": ["allowed", "blocked", "busy"], "listed_only": ["busy"],
                "on": {"allowed": {"set": {"join_mic": "allowed"}},
                       "blocked": {"set": {"join_mic": "blocked"}}}},
    }


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


CASES = [
    ("V-values", broken(lambda d: d["mic"].update(values=["allowed", "blocked", "busy", "busy"]))),
    ("V-listed-only", broken(lambda d: d["mic"].update(listed_only=["allowed"]))),
    ("V-on-known", broken(lambda d: d["mic"]["on"].update(maybe={"set": {"join_mic": "x"}}))),
    ("V-step-at", broken(lambda d: d["joining"]["on"]["on-time"]["steps"][0].pop("at"))),
    ("V-placeholder", broken(lambda d: d["joining"]["on"]["on-time"]["steps"][0].update(mic="{nope}"))),
]


def test_minimal_is_valid():
    assert variants.validate(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert variants.validate(make()) == {rule}


def test_every_manifest_declares_valid_variants():
    for path in matrix.manifest_paths():
        assert variants.validate(variants.load(path)) == set(), path.parent.name


def test_the_adr_examples_are_declared():
    got = {}
    for path in matrix.manifest_paths():
        got.update({n: spec["values"] for n, spec in variants.load(path).items()})
    assert got["people"] == ["5", "1", "2", "3", "4"]
    assert {"allowed", "blocked", "suspended"} <= set(got["mic"])
    assert got["joining"] == ["on-time", "late"]
    assert got["connection"] == ["stable", "reconnect"]
    assert got["turn"] == ["taken", "skipped", "passed", "timed-out"]


def test_ci_installs_the_pairwise_library():
    """The generator tests skip without allpairspy; CI must never skip them."""
    if os.environ.get("CI"):
        assert importlib.util.find_spec("allpairspy") is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_variants.py`
Expected: collection error `ImportError: cannot import name 'variants'`.

- [ ] **Step 3: Write the validator**

```python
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
```

Run: `python3 -m pytest -q tests/test_parity_variants.py`
Expected: `1 failed, 8 passed`. The only failure is `test_the_adr_examples_are_declared` (`KeyError: 'people'`); `test_every_manifest_declares_valid_variants` passes vacuously until Step 4.

- [ ] **Step 4: Declare the variants**

Append each block below to the end of the named manifest, unchanged. The subject of every step is seat 1 at table 01. Step vocabulary is P §5.2 (P Task B1 `ACTIONS`).

```toml
# surfaces/inscribe_workshop/surface.toml (appended)

# --- variants (ADR 0035 rule 2) --------------------------------------------------------------
# The dimensions along which a workshop session differs for this surface. The first value is the
# default. Steps follow the cue named in `at`; the subject is seat 1 at table 01. `{join_mic}` is
# set by the `mic` variant. tools/parity/generate.py combines these pairwise
# (templates/inscribe/level3.toml); `listed_only` values run only in listed combinations.

[variants.joining]
says = "when the subject seat joins"
values = ["on-time", "late"]

[variants.joining.on.on-time]
steps = [{ at = "0b", do = "join", table = "01", seat = 1, mic = "{join_mic}" }]

[variants.joining.on.late]
steps = [{ at = "1b", do = "join", table = "01", seat = 1, mic = "{join_mic}" }]

[variants.people]
says = "people at table 01, the subject included"
values = ["5", "1", "2", "3", "4"]

[variants.people.on."2"]
steps = [{ at = "0b", do = "join", table = "01", seat = 2, mic = "allowed" }]

[variants.people.on."3"]
steps = [{ at = "0b", do = "join", table = "01", seat = 2, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 3, mic = "allowed" }]

[variants.people.on."4"]
steps = [{ at = "0b", do = "join", table = "01", seat = 2, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 3, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 4, mic = "allowed" }]

[variants.people.on."5"]
steps = [{ at = "0b", do = "join", table = "01", seat = 2, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 3, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 4, mic = "allowed" },
         { at = "0b", do = "join", table = "01", seat = 5, mic = "allowed" }]

[variants.mic]
says = "the subject seat's microphone"
values = ["allowed", "blocked", "suspended", "busy", "hang"]
listed_only = ["busy", "hang"]

[variants.mic.on.allowed]
set = { join_mic = "allowed" }

[variants.mic.on.blocked]
set = { join_mic = "blocked" }

[variants.mic.on.suspended]
set = { join_mic = "allowed" }
steps = [{ at = "3", do = "mic", table = "01", seat = 1, state = "suspended" }]

[variants.mic.on.busy]
set = { join_mic = "busy" }

[variants.mic.on.hang]
set = { join_mic = "hang" }

[variants.intro]
says = "the intro round"
values = ["done", "skipped"]

[variants.intro.on.done]
steps = [{ at = "1b", do = "say", table = "01", seat = 1, line = "intro-short-1" }]

[variants.intro.on.skipped]
steps = [{ at = "1b", do = "desk", action = "skip_roles" }]

[variants.turn]
says = "the subject's interview turn"
values = ["taken", "skipped", "passed", "timed-out"]

[variants.turn.on.taken]
steps = [{ at = "3", do = "tap", table = "01", seat = 1, control = "start" },
         { at = "3", do = "say", table = "01", seat = 1, line = "answer-short-1" }]

[variants.turn.on.skipped]
steps = [{ at = "3", do = "leave", table = "01", seat = 1 },
         { at = "3", do = "wait", until = "dead-seat-skip" }]

[variants.turn.on.passed]
steps = [{ at = "3", do = "tap", table = "01", seat = 1, control = "start" },
         { at = "3", do = "desk", action = "pass_turn" }]

[variants.turn.on.timed-out]
steps = [{ at = "3", do = "tap", table = "01", seat = 1, control = "start" },
         { at = "3", do = "wait", until = "turn-timeout" }]

[variants.connection]
says = "the subject phone's connection"
values = ["stable", "reconnect"]

[variants.connection.on.reconnect]
steps = [{ at = "3", do = "reconnect", table = "01", seat = 1, after_s = 2 }]

[variants.speaker]
says = "whose voice the recognizer hears"
values = ["known", "unknown"]

[variants.speaker.on.unknown]
steps = [{ at = "3", do = "say", table = "01", seat = 1, line = "unknown-voice-1", speaker = "unknown" }]

[variants.stt]
says = "the table's speech-to-text stream"
values = ["stable", "drop-restore"]

[variants.stt.on.drop-restore]
steps = [{ at = "3", do = "stt", table = "01", event = "drop" },
         { at = "3", do = "say", table = "01", seat = 1, line = "answer-short-2" },
         { at = "3", do = "stt", table = "01", event = "restore" }]
```

```toml
# surfaces/external_display/surface.toml (appended)

# --- variants (ADR 0035 rule 2) --------------------------------------------------------------
# Operator toggles of the floor and room views. Listed only: each one is a macro the targets
# implement one by one (an unsupported macro is a recorded `unsupported` step, never a skip).

[variants.floor-toggle]
says = "an operator toggle on the floor or room view"
values = ["none", "blackout", "testgrid", "feedback-circle", "projection"]
listed_only = ["blackout", "testgrid", "feedback-circle", "projection"]

[variants.floor-toggle.on.blackout]
steps = [{ at = "0b", do = "macro", name = "floor-blackout" }]

[variants.floor-toggle.on.testgrid]
steps = [{ at = "0b", do = "macro", name = "floor-testgrid" }]

[variants.floor-toggle.on.feedback-circle]
steps = [{ at = "0b", do = "macro", name = "floor-feedback-circle" }]

[variants.floor-toggle.on.projection]
steps = [{ at = "0b", do = "macro", name = "room-projection" }]
```

```toml
# surfaces/guest_view/surface.toml (appended)

# --- variants (ADR 0035 rule 2) --------------------------------------------------------------
# Whether table 01's results are released. Listed only, because a release runs the session to
# cue 9 (the release block acts in phase 9).

[variants.release]
says = "table 01's results"
values = ["unreleased", "released", "withdrawn"]
listed_only = ["released", "withdrawn"]

[variants.release.on.released]
steps = [{ at = "9", do = "macro", name = "release-accept" }]

[variants.release.on.withdrawn]
steps = [{ at = "9", do = "macro", name = "release-accept" },
         { at = "9", do = "macro", name = "release-withdraw" }]
```

```toml
# surfaces/feedback_recorder/surface.toml (appended)

# --- variants (ADR 0035 rule 2) --------------------------------------------------------------
# The subject seat's spoken feedback in cue 8. Listed only, because it runs the session to cue 8.

[variants.recording]
says = "the subject seat's feedback recording"
values = ["none", "saved", "failed", "denied"]
listed_only = ["saved", "failed", "denied"]

[variants.recording.on.saved]
steps = [{ at = "8", do = "macro", name = "feedback-record" }]

[variants.recording.on.failed]
steps = [{ at = "8", do = "macro", name = "feedback-upload-fail" }]

[variants.recording.on.denied]
steps = [{ at = "8", do = "mic", table = "01", seat = 1, state = "blocked" },
         { at = "8", do = "macro", name = "feedback-record" }]
```

```toml
# surfaces/inscribe_production/surface.toml (appended)

# --- variants (ADR 0035 rule 2) --------------------------------------------------------------
# Whether a group switches its interview mode on in the interview phase.

[variants.interview]
says = "the group's interview mode in the interview phase"
values = ["off", "on"]

[variants.interview.on.on]
steps = [{ at = "interviews", do = "macro", name = "interview-on" }]
```

In `surfaces/feedback_recorder/surface.toml`, replace `port = "none on main yet (issue #381)"` with `port = "surfaces/feedback_recorder (/feedback/)"`.

Run: `python3 -m tools.parity matrix-md`
Expected: `wrote state-matrix.md` (one changed line: the feedback port).

- [ ] **Step 5: Document the manifest in the surface contract**

Append this section to the end of `docs/surface-contract.md`:

```markdown
## Declared states and variants (ADR 0035)

Every surface has a manifest `surfaces/<surface>/surface.toml` (`schema = "cothinker-surface/1"`,
`name = "<surface>"`). It declares what the surface can look like and along which dimensions a
session can differ for it. The design gate's render list stays in the surface's `states.toml`.

- `[views.<view>]` is one view of the surface (`phone`, `wall`, `group`, ...), with `title`,
  `origin` (the build it was ported from), `port` (where it is served) and `states = [...]`. One
  state per visible state: `id` (`M-<view>-<name>`), `state` (in words), `when` (the facts that
  identify it), `trigger` (the condition in words), `evidence` and `pinned_by` (the tests that
  pin it).
- `[views.<view>.facts."<view>.<fact>"]` declares the facts the states are written in: `type`
  (`enum`, `bool`, `count`, `text`), `values` for enums, `says`, `evidence`.
- `[variants.<name>]` declares one dimension: `values` (slugs, the first is the default), `says`,
  and optionally `listed_only` (values that run only when a level-3 profile lists them).
  `[variants.<name>.on.<value>]` gives what that value does in a scenario: `set` (placeholder
  values other variants' steps use as `{name}`) and `steps` (scenario steps, each with `at`, the
  cue or phase it follows).

`python3 -m tools.parity matrix-check` validates the states, `tests/test_parity_variants.py` the
variants. `docs/testing.md` describes how level 3 turns them into scenarios.
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_variants.py tests/test_parity_manifests.py tests/test_parity_matrix.py tests/test_parity_matrix_rows.py tests/test_parity_matrix_evidence.py`
Expected: `63 passed, 2 skipped`

Mutants (by hand, revert each): delete one `failed.add(...)` line of `validate` and only that rule's `test_each_rule_fails_alone[...]` case fails.

- [ ] **Step 7: Commit**

```bash
git add tools/parity/variants.py tests/test_parity_variants.py surfaces/inscribe_workshop/surface.toml surfaces/external_display/surface.toml surfaces/guest_view/surface.toml surfaces/feedback_recorder/surface.toml surfaces/inscribe_production/surface.toml docs/parity/state-matrix.md docs/surface-contract.md
git commit -s -m "feat(parity): surfaces declare their variants" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task G1: pairwise generator, the inscribe level-3 profile and the `scenarios` CLI (ADR 0035 rule 4)

**Files:**
- Create: `tools/parity/generate.py`, `templates/inscribe/level3.toml`
- Modify: `requirements-dev.txt` (add `allpairspy==2.5.1`), `tools/parity/__main__.py` (subcommand `scenarios`)
- Test: `tests/test_parity_generate.py`

**Interfaces:**
- Consumes: `variants.load`, `variants.placeholders` (V1).
- Produces: `generate.PROFILE_SCHEMA = "cothinker-level3/1"`, `generate.SCENARIO_SCHEMA = "cothinker-parity-scenario/1"`, `GenerationError(failed: set[str])` with `.failed`; `load_profile(template, fmt, repo=REPO) -> dict` (the `[formats.<fmt>]` table plus `name = "<template>-<fmt>"`); `declared(profile, repo=REPO) -> list[tuple[str, dict]]`; `scenario_id(profile, decl, assignment) -> str`; `pairwise(decl) -> list[dict]`; `build(profile, decl, assignment, failed, *, name=None, expect=None) -> dict`; `generate(profile, decl, *, listed_only=False) -> list[dict]`. Rule ids: `G-variant-unique`, `G-at-unknown`, `G-set-conflict`, `G-unresolved`, `G-listed-unknown`, `G-expect-step`. A generated scenario document has the P Task B1 keys plus `variants` (the assignment). Step ids: `<advance>-<cue>` for skeleton steps, `<variant>-<value>-<n>` for variant steps. Scenario ids: `g.<template>-<format>[.<variant>-<value>...]`, `g.<template>-<format>.defaults`, or the listed `name`.
- CLI: `python3 -m tools.parity scenarios <template> <format> [--listed-only]` prints one id per line and `scenarios <name>: <n> (<k> named listed), <s> steps`; exit 1 with `FAIL <rule>` lines, 2 when the profile is missing.

- [ ] **Step 1: Install the library and pin it**

Run: `python3 -m pip install allpairspy==2.5.1`
Expected: `Successfully installed allpairspy-2.5.1` (or `Requirement already satisfied`).

Append the line `allpairspy==2.5.1` to `requirements-dev.txt` (after `Pillow`), with the comment line `# tools/parity/generate.py: pairwise level-3 scenarios (ADR 0035 rule 4).` above it.

- [ ] **Step 2: Write the failing test**

```python
# tests/test_parity_generate.py
"""ADR 0035 rule 4: pairwise plus listed scenarios, deterministic; each generator rule fails alone."""
import copy
import itertools
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import generate  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PROFILE = {"name": "demo-workshop", "domain": "workshop", "surfaces": [], "views": ["phone"],
           "advance": "cue", "cues": ["0", "0b", "1b", "3"], "tables": ["01"]}
DECL = [
    ("joining", {"values": ["on-time", "late"], "on": {
        "on-time": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 1, "mic": "{join_mic}"}]},
        "late": {"steps": [{"at": "1b", "do": "join", "table": "01", "seat": 1, "mic": "{join_mic}"}]}}}),
    ("people", {"values": ["3", "1", "2"], "on": {
        "2": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 2, "mic": "allowed"}]},
        "3": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 2, "mic": "allowed"},
                        {"at": "0b", "do": "join", "table": "01", "seat": 3, "mic": "allowed"}]}}}),
    ("mic", {"values": ["allowed", "blocked", "busy"], "listed_only": ["busy"], "on": {
        "allowed": {"set": {"join_mic": "allowed"}}, "blocked": {"set": {"join_mic": "blocked"}},
        "busy": {"set": {"join_mic": "busy"}}}}),
    ("turn", {"values": ["taken", "passed"], "on": {
        "taken": {"steps": [{"at": "3", "do": "tap", "table": "01", "seat": 1, "control": "start"}]},
        "passed": {"steps": [{"at": "3", "do": "desk", "action": "pass_turn"}]}}}),
]


def run(profile=PROFILE, decl=DECL, **kw):
    return generate.generate(profile, decl, **kw)


def test_every_pair_of_values_is_covered():
    got = run()
    free = {"joining": ["on-time", "late"], "people": ["3", "1", "2"], "mic": ["allowed", "blocked"],
            "turn": ["taken", "passed"]}
    for (a, av), (b, bv) in itertools.combinations(free.items(), 2):
        for x, y in itertools.product(av, bv):
            assert any(s["variants"][a] == x and s["variants"][b] == y for s in got), (a, x, b, y)
    assert all(s["variants"]["mic"] != "busy" for s in got)
    assert len(got) < 2 * 3 * 2 * 2


def test_steps_follow_the_skeleton_and_stop_after_the_last_anchor():
    late = next(s for s in run() if s["variants"]["joining"] == "late" and s["variants"]["turn"] == "taken")
    ids = [st["id"] for st in late["steps"]]
    assert ids[0] == "cue-0" and ids[-1] == "turn-taken-1"
    assert ids.index("cue-1b") < ids.index("joining-late-1") < ids.index("cue-3")
    join = next(st for st in late["steps"] if st["id"] == "joining-late-1")
    assert join == {"id": "joining-late-1", "do": "join", "table": "01", "seat": 1,
                    "mic": late["variants"]["mic"]}
    assert late["browser_seats"]["01"][0] == 1


def test_ids_name_the_non_default_values():
    profile = dict(PROFILE, listed=[{"values": {"mic": "busy"}}])
    busy = run(profile, listed_only=True)
    assert [s["id"] for s in busy] == ["g.demo-workshop.mic-busy"]
    assert next(st for st in busy[0]["steps"] if st["id"] == "joining-on-time-1")["mic"] == "busy"


def test_listed_combination_keeps_its_name_and_expectations():
    profile = dict(PROFILE, listed=[{"name": "small-table-1", "values": {"people": "1"},
                                     "expect": {"cue-3": {"phone": ["M-phone-turn-ready"]}}}])
    got = run(profile)
    one = [s for s in got if s["id"] == "small-table-1"]
    assert len(one) == 1
    assert next(st for st in one[0]["steps"] if st["id"] == "cue-3")["expect"] == {"phone": ["M-phone-turn-ready"]}
    assert len({s["id"] for s in got}) == len(got)


def _broken(fn):
    def make():
        profile, decl = copy.deepcopy(PROFILE), copy.deepcopy(DECL)
        fn(profile, decl)
        return profile, decl
    return make


CASES = [
    ("G-variant-unique", _broken(lambda p, d: d.append(copy.deepcopy(d[3])))),
    ("G-at-unknown", _broken(lambda p, d: d[3][1]["on"]["passed"]["steps"][0].update(at="7"))),
    ("G-set-conflict", _broken(lambda p, d: d[3][1]["on"]["taken"].update(set={"join_mic": "hang"}))),
    ("G-unresolved", _broken(lambda p, d: d[2][1]["on"]["blocked"].pop("set"))),
    ("G-listed-unknown", _broken(lambda p, d: p.update(listed=[{"values": {"mic": "maybe"}}]))),
    ("G-expect-step", _broken(lambda p, d: p.update(listed=[{"values": {"people": "1"},
                                                             "expect": {"nope": {"phone": ["M-x"]}}}]))),
]


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    profile, decl = make()
    with pytest.raises(generate.GenerationError) as e:
        generate.generate(profile, decl)
    assert e.value.failed == {rule}


_DUMP = ("import json; from tools.parity import generate as g; "
         "p = g.load_profile('inscribe', 'workshop'); "
         "print(json.dumps(g.generate(p, g.declared(p)), sort_keys=True))")


def test_generation_is_deterministic_across_processes():
    outs = {subprocess.run([sys.executable, "-c", _DUMP], cwd=REPO, capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONHASHSEED": seed}).stdout for seed in ("1", "2", "3")}
    assert len(outs) == 1


def test_cli_scenarios():
    r = subprocess.run([sys.executable, "-m", "tools.parity", "scenarios", "inscribe", "workshop"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.splitlines()[-1].startswith("scenarios inscribe-workshop: ")
    r = subprocess.run([sys.executable, "-m", "tools.parity", "scenarios", "inscribe", "nope"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 2


def test_the_inscribe_profile_generates():
    doc = tomllib.loads((REPO / "templates" / "inscribe" / "level3.toml").read_text(encoding="utf-8"))
    assert doc["schema"] == generate.PROFILE_SCHEMA
    phases = {p["id"] for p in tomllib.loads((REPO / "templates" / "inscribe" / "template.toml")
                                             .read_text(encoding="utf-8"))["phases"]}
    for fmt in ("workshop", "production"):
        p = generate.load_profile("inscribe", fmt)
        assert set(p["cues"]) <= phases
        got = generate.generate(p, generate.declared(p))
        assert got and len({s["id"] for s in got}) == len(got)
    ws = generate.load_profile("inscribe", "workshop")
    names = {s["id"] for s in generate.generate(ws, generate.declared(ws), listed_only=True)}
    assert {"small-table-1", "small-table-2", "small-table-3", "small-table-4", "late-join-small-table",
            "skip-roles", "turn-timeout", "unknown-voice", "stt-reconnect"} <= names
```

- [ ] **Step 3: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_generate.py`
Expected: collection error `ImportError: cannot import name 'generate'`.

- [ ] **Step 4: Write the generator, the profile and the CLI**

```python
# tools/parity/generate.py
"""Level-3 scenarios generated from declared variants (ADR 0035 rule 4).

A template's level-3 profile (`templates/<template>/level3.toml`, one `[formats.<format>]` each)
names the surfaces whose manifests declare the variants, the skeleton of cues (or phases) the
variant steps hang on, and the explicitly listed combinations. `generate` returns scenario
documents in the `cothinker-parity-scenario/1` format: every pair of values of two variants at
least once (allpairspy), plus every listed combination. Same declarations -> same ids and steps."""
from __future__ import annotations

import tomllib
from pathlib import Path

from tools.parity import variants as variants_mod

REPO = Path(__file__).resolve().parents[2]
PROFILE_SCHEMA = "cothinker-level3/1"
SCENARIO_SCHEMA = "cothinker-parity-scenario/1"


class GenerationError(Exception):
    def __init__(self, failed: set[str]):
        super().__init__(", ".join(sorted(failed)))
        self.failed = set(failed)


def load_profile(template: str, fmt: str, repo: Path = REPO) -> dict:
    doc = tomllib.loads((Path(repo) / "templates" / template / "level3.toml").read_text(encoding="utf-8"))
    return {"name": f"{template}-{fmt}", **doc["formats"][fmt]}


def declared(profile: dict, repo: Path = REPO) -> list[tuple[str, dict]]:
    """(variant name, spec) of every surface the profile uses, in profile then declaration order."""
    return [(name, spec) for surface in profile["surfaces"]
            for name, spec in variants_mod.load(Path(repo) / "surfaces" / surface / "surface.toml").items()]


def scenario_id(profile: dict, decl: list[tuple[str, dict]], assignment: dict) -> str:
    parts = [f"{n}-{assignment[n]}" for n, spec in decl if assignment[n] != spec["values"][0]]
    return ".".join([f"g.{profile['name']}", *parts]) if parts else f"g.{profile['name']}.defaults"


def pairwise(decl: list[tuple[str, dict]]) -> list[dict]:
    """Assignments covering every pair of non-listed-only values of two variants at least once."""
    base = {n: spec["values"][0] for n, spec in decl}
    free = [(n, [v for v in spec["values"] if v not in spec.get("listed_only", [])]) for n, spec in decl]
    free = [(n, vals) for n, vals in free if len(vals) > 1]
    if not free:
        return [base]
    if len(free) == 1:
        return [{**base, free[0][0]: v} for v in free[0][1]]
    from allpairspy import AllPairs
    names = [n for n, _ in free]
    return [{**base, **dict(zip(names, row))} for row in AllPairs([vals for _, vals in free])]


def _resolve(value, params: dict, failed: set[str]):
    if isinstance(value, str):
        for name in variants_mod.placeholders(value):
            if name not in params:
                failed.add("G-unresolved")
                continue
            value = value.replace("{" + name + "}", str(params[name]))
        return value
    if isinstance(value, dict):
        return {k: _resolve(v, params, failed) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, params, failed) for v in value]
    return value


def build(profile: dict, decl: list[tuple[str, dict]], assignment: dict, failed: set[str], *,
          name: str | None = None, expect: dict | None = None) -> dict:
    cues, advance = list(profile["cues"]), profile.get("advance", "cue")
    params: dict = {}
    for n, spec in decl:
        for key, value in ((spec.get("on") or {}).get(assignment[n], {}).get("set") or {}).items():
            if key in params and params[key] != value:
                failed.add("G-set-conflict")
            params[key] = value
    frags: list[tuple[int, dict]] = []
    for n, spec in decl:
        value = assignment[n]
        for k, raw in enumerate((spec.get("on") or {}).get(value, {}).get("steps") or [], 1):
            st = _resolve(dict(raw), params, failed)
            at = st.pop("at")
            if at not in cues:
                failed.add("G-at-unknown")
                continue
            frags.append((cues.index(at), {"id": f"{n}-{value}-{k}", **st}))
    last = max((i for i, _ in frags), default=0)
    steps: list[dict] = []
    for i, cue in enumerate(cues[:last + 1]):
        steps.append({"id": f"{advance}-{cue}", "do": advance, advance: cue})
        steps += [st for j, st in frags if j == i]
    by_id = {st["id"]: st for st in steps}
    for sid, exp in (expect or {}).items():
        if sid not in by_id:
            failed.add("G-expect-step")
            continue
        by_id[sid]["expect"] = {view: list(ids) for view, ids in exp.items()}
    seats: dict[str, set] = {}
    for st in steps:
        if st["do"] == "join":
            seats.setdefault(str(st["table"]), set()).add(st["seat"])
    sid = name or scenario_id(profile, decl, assignment)
    return {"schema": SCENARIO_SCHEMA, "id": sid,
            "title": ", ".join(f"{n}={assignment[n]}" for n, _ in decl),
            "domain": profile["domain"], "tables": list(profile.get("tables", [])),
            "browser_seats": {t: sorted(s) for t, s in sorted(seats.items())},
            "surfaces": list(profile["views"]), "variants": dict(assignment), "steps": steps}


def generate(profile: dict, decl: list[tuple[str, dict]], *, listed_only: bool = False) -> list[dict]:
    failed: set[str] = set()
    names = [n for n, _ in decl]
    if len(set(names)) != len(names):
        failed.add("G-variant-unique")
    specs = dict(decl)
    base = {n: spec["values"][0] for n, spec in decl}
    out: dict[tuple, dict] = {}
    for a in ([] if listed_only else pairwise(decl)):
        out.setdefault(tuple(sorted(a.items())), build(profile, decl, a, failed))
    for entry in profile.get("listed", []):
        values = entry.get("values", {})
        if any(n not in specs or v not in specs[n]["values"] for n, v in values.items()):
            failed.add("G-listed-unknown")
            continue
        a = {**base, **values}
        out[tuple(sorted(a.items()))] = build(profile, decl, a, failed, name=entry.get("name"),
                                              expect=entry.get("expect"))
    if failed:
        raise GenerationError(failed)
    return list(out.values())
```

```toml
# templates/inscribe/level3.toml
# Level 3 of the inscribe template (ADR 0035 rule 4), read by tools/parity/generate.py.
# Per format: the surfaces whose manifests declare the variants (surfaces/<name>/surface.toml),
# the views each scenario captures, the skeleton (`advance` steps through `cues`, which are
# phase ids of template.toml; a scenario stops after the last cue one of its variant steps uses),
# and the listed combinations. A listed combination names only the values that differ from the
# defaults; `expect` maps a generated step id (`cue-<cue>`, `<variant>-<value>-<n>`) to the
# declared states that step must reach. `name` keeps a stable scenario id.
schema = "cothinker-level3/1"

[formats.workshop]
domain = "workshop"
surfaces = ["inscribe_workshop", "external_display", "guest_view", "feedback_recorder"]
views = ["phone", "tdesk", "odesk", "wall", "floor"]
advance = "cue"
cues = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
tables = ["01"]

[[formats.workshop.listed]]
name = "small-table-1"
values = { people = "1" }
expect = { "joining-on-time-1" = { phone = ["M-phone-login-mic-hidden", "M-phone-panel-board"] }, "cue-1b" = { phone = ["M-phone-panel-vorstellen"] }, "cue-3" = { phone = ["M-phone-turn-ready"], odesk = ["M-odesk-alert-seats-missing-amber"] } }

[[formats.workshop.listed]]
name = "small-table-2"
values = { people = "2" }
expect = { "joining-on-time-1" = { phone = ["M-phone-panel-board"], floor = ["M-floor-seat-marker", "M-floor-mic-badge"] }, "cue-1b" = { phone = ["M-phone-panel-vorstellen"] }, "cue-3" = { phone = ["M-phone-turn-ready"], odesk = ["M-odesk-alert-seats-missing-amber"] } }

[[formats.workshop.listed]]
name = "small-table-3"
values = { people = "3" }
expect = { "joining-on-time-1" = { phone = ["M-phone-panel-board"] }, "cue-1b" = { phone = ["M-phone-panel-vorstellen"] }, "cue-3" = { phone = ["M-phone-turn-ready"], odesk = ["M-odesk-alert-seats-missing-amber"] } }

[[formats.workshop.listed]]
name = "small-table-4"
values = { people = "4" }
expect = { "joining-on-time-1" = { phone = ["M-phone-panel-board"] }, "cue-1b" = { phone = ["M-phone-panel-vorstellen"] }, "cue-3" = { phone = ["M-phone-turn-ready"], odesk = ["M-odesk-alert-seats-missing-amber"] } }

[[formats.workshop.listed]]
name = "late-join-small-table"
values = { people = "3", joining = "late" }
expect = { "cue-0b" = { odesk = ["M-odesk-mic-gate-dash"], floor = ["M-floor-seat-qr", "M-floor-qr-gate-closed"], tdesk = ["M-tdesk-phase-bar-hidden"] }, "cue-1b" = { odesk = ["M-odesk-status-vorstellen", "M-odesk-vorstellen-skip"], wall = ["M-wall-hint-introduce"] }, "joining-late-1" = { phone = ["M-phone-panel-vorstellen"], tdesk = ["M-tdesk-phase-bar"] }, "intro-done-1" = { wall = ["M-wall-hint-none-speaking"] } }

[[formats.workshop.listed]]
name = "skip-roles"
values = { people = "3", intro = "skipped" }
expect = { "intro-skipped-1" = { phone = ["M-phone-panel-role-finding"] } }

[[formats.workshop.listed]]
name = "turn-timeout"
values = { people = "3", turn = "timed-out" }
expect = { "turn-timed-out-2" = { phone = ["M-phone-turn-pass-on"], odesk = ["M-odesk-alert-turn-no-ack"] } }

[[formats.workshop.listed]]
name = "unknown-voice"
values = { people = "2", speaker = "unknown" }
expect = { "speaker-unknown-1" = { phone = ["M-phone-turn-not-recognised"], odesk = ["M-odesk-alert-not-recognised"] } }

[[formats.workshop.listed]]
name = "stt-reconnect"
values = { people = "2", stt = "drop-restore" }
expect = { "stt-drop-restore-1" = { tdesk = ["M-tdesk-stt-fallback"], odesk = ["M-odesk-not-live"] }, "stt-drop-restore-2" = { tdesk = ["M-tdesk-stt-disabled"], odesk = ["M-odesk-offline"] } }

[[formats.workshop.listed]]
values = { mic = "busy" }

[[formats.workshop.listed]]
values = { mic = "hang" }

[formats.production]
domain = "production"
surfaces = ["inscribe_production"]
views = ["group", "monitor", "ticker"]
advance = "phase"
cues = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
tables = []
```

Add to `tools/parity/__main__.py`, between the `SUBCOMMANDS` dict and `def main` (the same place P Task B6 names for every later `(added)` block):

```python
# tools/parity/__main__.py (added)
def _scenarios(argv: list[str]) -> int:
    from tools.parity import generate
    ap = argparse.ArgumentParser(prog="tools.parity scenarios")
    ap.add_argument("template")
    ap.add_argument("format")
    ap.add_argument("--listed-only", action="store_true")
    a = ap.parse_args(argv)
    try:
        profile = generate.load_profile(a.template, a.format)
        got = generate.generate(profile, generate.declared(profile), listed_only=a.listed_only)
    except (FileNotFoundError, KeyError) as e:
        print(f"scenarios: no level-3 profile {a.template}/{a.format} ({e})")
        return 2
    except generate.GenerationError as e:
        for rule in sorted(e.failed):
            print(f"FAIL {rule}")
        return 1
    for s in got:
        print(s["id"])
    listed = {e.get("name") or "" for e in profile.get("listed", [])}
    print(f"scenarios {profile['name']}: {len(got)} ({sum(s['id'] in listed for s in got)} named listed), "
          f"{sum(len(s['steps']) for s in got)} steps")
    return 0


SUBCOMMANDS["scenarios"] = _scenarios
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_generate.py tests/test_parity_variants.py`
Expected: `22 passed`

Run: `python3 -m tools.parity scenarios inscribe workshop`
Expected: 31 id lines, first `g.inscribe-workshop.defaults`, then 19 more `g.inscribe-workshop.…`, then the 9 listed names (`small-table-1` … `stt-reconnect`), `g.inscribe-workshop.mic-busy` and `g.inscribe-workshop.mic-hang`. The last line is `scenarios inscribe-workshop: 31 (9 named listed), 448 steps`.

Run: `python3 -m tools.parity scenarios inscribe production`
Expected: `g.inscribe-production.defaults`, `g.inscribe-production.interview-on`, `scenarios inscribe-production: 2 (0 named listed), 5 steps`.

Run: `python3 -m tools.parity scenarios inscribe workshop --listed-only`
Expected: last line `scenarios inscribe-workshop: 11 (9 named listed), 136 steps`.

Mutants (by hand, revert each): delete one `failed.add("G-…")` line, and only that rule's case fails.

- [ ] **Step 6: Commit**

```bash
git add tools/parity/generate.py templates/inscribe/level3.toml requirements-dev.txt tools/parity/__main__.py tests/test_parity_generate.py
git commit -s -m "feat(parity): pairwise level-3 scenarios from declared variants" -m "allpairspy is pure Python, has no dependencies and no random generator, so the same declarations always give the same scenario ids and steps.

Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Tasks B1 to B6

- [ ] **B1:** execute P Task B1 unchanged.
- [ ] **B2:** execute P Task B2 unchanged.
- [ ] **B3:** execute P Task B3 unchanged.
- [ ] **B4:** execute P Task B4 unchanged.
- [ ] **B5:** execute P Task B5 unchanged.
- [ ] **B6:** execute P Task B6 unchanged.

### Task G2: generated scenarios join the scenario set

**Files:**
- Modify: `tools/parity/scenario.py` (replace `load_all`, add `PROFILES`, `generated`, `for_format`)
- Test: `tests/test_parity_generated_scenarios.py`

**Interfaces:**
- Consumes: `generate.load_profile`, `generate.declared`, `generate.generate`, `generate.build` (G1); `scenario.parse`, `scenario.load`, `scenario.validate`, `scenario.speech_lines`, `scenario.SCENARIO_DIR` (P Task B1).
- Produces: `scenario.PROFILES = (("inscribe", "workshop"), ("inscribe", "production"))`; `scenario.generated(template, fmt, *, listed_only=False) -> list[Scenario]` (`path is None`); `scenario.for_format(template, fmt, *, listed_only=False) -> list[Scenario]` (generated, then the hand-written files of the profile's domain); `scenario.load_all(directory=SCENARIO_DIR)` now returns every generated scenario of `PROFILES` followed by the hand-written files, and only the hand-written files for any other directory (a plugin's `scenario_dir`).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_generated_scenarios.py
"""ADR 0035 rule 4: generated scenarios are ordinary, valid scenarios of the harness."""
import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import generate, matrix, scenario  # noqa: E402

DOC = matrix.load()
ROWS = {r["id"]: r["surface"] for r in DOC["rows"] if not r.get("retired")}
LINES = set(scenario.speech_lines())


def test_every_generated_scenario_is_valid():
    for template, fmt in scenario.PROFILES:
        profile = generate.load_profile(template, fmt)
        for doc in generate.generate(profile, generate.declared(profile)):
            assert scenario.validate(doc, stem=None, rows=ROWS, lines=LINES) == set(), doc["id"]


def test_every_declared_value_builds_a_valid_scenario():
    """Listed-only values no profile lists yet must not rot."""
    for template, fmt in scenario.PROFILES:
        profile = generate.load_profile(template, fmt)
        decl = generate.declared(profile)
        base = {n: spec["values"][0] for n, spec in decl}
        for name, spec in decl:
            for value in spec["values"]:
                failed: set = set()
                doc = generate.build(profile, decl, {**base, name: value}, failed)
                assert failed == set(), (name, value, failed)
                assert scenario.validate(doc, stem=None, rows=ROWS, lines=LINES) == set(), (name, value)


def test_load_all_has_generated_and_hand_written_with_unique_ids():
    ids = [s.id for s in scenario.load_all()]
    assert len(ids) == len(set(ids))
    assert {"small-table-1", "g.inscribe-workshop.defaults", "g.inscribe-production.interview-on"} <= set(ids)
    assert all(s.path is None for s in scenario.load_all() if s.id.startswith("g."))


def test_for_format_keeps_to_its_domain():
    full = scenario.for_format("inscribe", "workshop")
    listed = scenario.for_format("inscribe", "workshop", listed_only=True)
    assert {s.domain for s in full} == {"workshop"}
    assert len(listed) < len(full)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_generated_scenarios.py`
Expected: `4 failed`: `AttributeError: module 'tools.parity.scenario' has no attribute 'PROFILES'` (two tests), `… 'for_format'`, and `small-table-1` missing from `load_all()`.

- [ ] **Step 3: Write the implementation**

Replace `def load_all(...)` in `tools/parity/scenario.py` with:

```python
# tools/parity/scenario.py (replaces def load_all)
# the template formats whose level-3 scenarios are generated (templates/<template>/level3.toml)
PROFILES = (("inscribe", "workshop"), ("inscribe", "production"))


def generated(template: str, fmt: str, *, listed_only: bool = False) -> list[Scenario]:
    """ADR 0035 rule 4: the scenarios generated from the declared variants of one format."""
    from tools.parity import generate
    profile = generate.load_profile(template, fmt)
    return [parse(d) for d in generate.generate(profile, generate.declared(profile), listed_only=listed_only)]


def for_format(template: str, fmt: str, *, listed_only: bool = False) -> list[Scenario]:
    """Generated scenarios of one format plus the hand-written files of its domain."""
    from tools.parity import generate
    domain = generate.load_profile(template, fmt)["domain"]
    hand = [load(p) for p in sorted(SCENARIO_DIR.glob("*.toml"))]
    return generated(template, fmt, listed_only=listed_only) + [s for s in hand if s.domain == domain]


def load_all(directory: Path = SCENARIO_DIR) -> list[Scenario]:
    """Hand-written files; for the public directory also every generated scenario."""
    hand = [load(p) for p in sorted(Path(directory).glob("*.toml"))]
    if Path(directory) != SCENARIO_DIR:
        return hand
    return [s for t, f in PROFILES for s in generated(t, f)] + hand
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_generated_scenarios.py tests/test_parity_scenario.py tests/test_parity_runner.py`
Expected: all pass (`4 passed` for the new file, the P Task B1 and B6 counts for the others).

- [ ] **Step 5: Commit**

```bash
git add tools/parity/scenario.py tests/test_parity_generated_scenarios.py
git commit -s -m "feat(parity): generated scenarios join the scenario set" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task R1: run time and per-format runs (ADR 0035 Consequences)

**Files:**
- Modify: `tools/parity/runner.py` (`run`, new `summary`), `tools/parity/__main__.py` (replace `_run`)
- Test: `tests/test_parity_runner.py` (append)

**Interfaces:**
- Consumes: `runner.run`, `runner.prepare_out`, `SNAPSHOT_SCHEMA` (P Task B6); `scenario.for_format` (G2).
- Produces: one extra snapshot row per scenario, `{"schema", "kind": "scenario", "target", "scenario", "steps": int, "seconds": float}` (diff, conform and coverage ignore it: they filter on `kind`). `runner.summary(out_t: Path, target_name: str, rc: int) -> str` returns `run <target>: <n> scenario(s), <s> steps, <t> s, exit <rc>`. CLI: `python3 -m tools.parity run --target NAME (--scenario ID ... | --template T --format F [--listed-only]) --out DIR [--plugin PATH]`; exit 2 when neither selection is given.

- [ ] **Step 1: Write the failing test** (append to `tests/test_parity_runner.py`)

```python
# tests/test_parity_runner.py (appended)
def test_scenario_rows_carry_run_time(tmp_path):
    runner.run(FakeTarget(), [SCEN], DOC, tmp_path / "out")
    scen = [r for r in _rows(tmp_path / "out") if r["kind"] == "scenario"]
    assert len(scen) == 1 and scen[0]["steps"] == 3 and scen[0]["seconds"] >= 0
    assert runner.summary(tmp_path / "out" / "fake", "fake", 1).startswith("run fake: 1 scenario(s), 3 steps, ")


def test_cli_run_needs_a_selection(tmp_path):
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "tools.parity", "run", "--target", "port", "--out", str(tmp_path / "o")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "give --scenario" in r.stdout
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_runner.py -k "run_time or selection"`
Expected: `2 failed` (no `scenario` row; argparse exits 2, but its message is on stderr: `the following arguments are required: --scenario`).

- [ ] **Step 3: Write the implementation**

In `tools/parity/runner.py`, replace `def run(...)` and add `summary`:

```python
# tools/parity/runner.py (replaces def run; adds summary)
def run(target, scenarios, doc: dict, out: Path, *, grace_s: float = 3.0) -> int:
    out_t = Path(out) / target.name
    out_t.mkdir(parents=True, exist_ok=True)
    all_ok = True
    with open(out_t / "snapshot.jsonl", "w", encoding="utf-8") as fh:
        def write(row: dict) -> None:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
        for scen in scenarios:
            before = {t.ident for t in threading.enumerate()}
            t0 = time.monotonic()
            all_ok &= run_scenario(target, scen, doc, out_t, write)
            write({"schema": SNAPSHOT_SCHEMA, "kind": "scenario", "target": target.name, "scenario": scen.id,
                   "steps": len(scen.steps), "seconds": round(time.monotonic() - t0, 1)})
            deadline = time.monotonic() + grace_s
            while True:
                leaked = [t.name for t in threading.enumerate() if t.ident not in before and t.is_alive()]
                if not leaked or time.monotonic() > deadline:
                    break
                time.sleep(0.05)
            if leaked:
                raise ThreadLeak(f"{target.name} left threads running after {scen.id}: {leaked}")
    return 0 if all_ok else 1


def summary(out_t: Path, target_name: str, rc: int) -> str:
    rows = [json.loads(line) for line in (Path(out_t) / "snapshot.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    scen = [r for r in rows if r["kind"] == "scenario"]
    return (f"run {target_name}: {len(scen)} scenario(s), {sum(r['steps'] for r in scen)} steps, "
            f"{sum(r['seconds'] for r in scen):.1f} s, exit {rc}")
```

In `tools/parity/__main__.py`, replace the whole `def _run(...)` from P Task B6 with:

```python
# tools/parity/__main__.py (replaces _run)
def _run(argv: list[str]) -> int:
    from tools.parity import plugins, runner, scenario
    ap = argparse.ArgumentParser(prog="tools.parity run")
    ap.add_argument("--target", required=True)
    ap.add_argument("--scenario", action="append", default=[])
    ap.add_argument("--template")
    ap.add_argument("--format")
    ap.add_argument("--listed-only", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--plugin")
    a = ap.parse_args(argv)
    if not a.scenario and not (a.template and a.format):
        print("run: give --scenario ID ... or --template T --format F")
        return 2
    cls, why = plugins.resolve(a.target, a.plugin)
    if cls is None:
        print(f"target unavailable: {a.target} ({why})")
        return 2
    target = cls()
    reason = target.available()
    if reason:
        print(f"target unavailable: {a.target} ({reason})")
        return 2
    if a.scenario:
        by_id = {s.id: s for s in scenario.load_all()}
        extra = getattr(target, "scenario_dir", None)
        if extra:
            by_id.update({s.id: s for s in scenario.load_all(Path(extra))})
        missing = [s for s in a.scenario if s not in by_id]
        if missing:
            print(f"unknown scenario: {', '.join(missing)}")
            return 2
        chosen = [by_id[s] for s in a.scenario]
    else:
        chosen = scenario.for_format(a.template, a.format, listed_only=a.listed_only)
    runner.prepare_out(a.out)
    rc = runner.run(target, chosen, matrix.load(), a.out)
    print(runner.summary(Path(a.out) / target.name, a.target, rc))
    return rc
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_runner.py`
Expected: `7 passed`

Run: `python3 -m tools.parity run --target original --template inscribe --format workshop --out parity-out/x`
Expected: `target unavailable: original (plugin not found)`, exit 2. Nothing is written.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/runner.py tools/parity/__main__.py tests/test_parity_runner.py
git commit -s -m "feat(parity): the runner reports its run time and runs a template format" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B7

- [ ] **B7:** execute P Task B7 unchanged.

### Task B8 with correction B8-fix

- [ ] **B8:** execute P Task B8, with this correction folded in before its Step 4.

**B8-fix (the PCM credit must not pile up while no line is pending).** `Table.on_pcm` (`surfaces/inscribe_workshop/room.py:261-265`) forwards every phone's PCM to the one session. Without the fix, a `say` after a quiet minute comes out all at once. In `ScriptedSession.send_pcm` (P plan line 4061), add after the `while self._utter and …` loop, still inside `with self._lock:`:

```python
# tools/parity/fakes/scripted_stt.py (inside send_pcm, after the while loop)
            if not self._utter:
                self._pcm = 0
```

Append this test to `tests/test_parity_scripted_stt.py` (it uses the file's own `SECOND` and session helpers, as in `test_words_only_come_with_pcm`):

```python
# tests/test_parity_scripted_stt.py (appended)
def test_banked_pcm_does_not_release_a_later_line_at_once():
    stt = scripted_stt.ScriptedStt(["01"], word_s=0.5)
    sess = stt.open(CFG)
    sess.send_pcm(SECOND * 10)                         # ten quiet seconds, nothing pending
    sess.say("one two three four", turn_id="t1")
    sess.send_pcm(SECOND)                               # 2 words worth, not the whole line
    assert sess.flush(0.2) == []
```

If the file names its fixtures differently from `CFG` and `SECOND`, use its names. The assertion stays the same.

Run: `python3 -m pytest -q tests/test_parity_scripted_stt.py`
Expected: the P Task B8 count plus 1, all passed. Without the two added lines, only the new test fails.

### Task B9 with corrections B9-a and B9-b

- [ ] **B9:** execute P Task B9, with these corrections.

**B9-a (`desk_control_result` echoes no id).** The port answers with `desk_result_payload(action, target, result)` (`surfaces/inscribe_workshop/desk.py:222-223`, `wire.py:570-572`), which carries no `id`. In `PortDesk.control` (P plan lines 4415-4427), replace the body with:

```python
# tools/parity/fakes/port_seat.py (PortDesk.control, replaced)
    def control(self, action: str, **kw) -> dict | None:
        with self._lock:
            start = len(self._frames)
        self.send({"type": "desk_control", "action": action, **kw})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with self._lock:
                for f in self._frames[start:]:
                    j = f["json"] or {}
                    if j.get("type") == "desk_control_result" and j.get("action") == action:
                        return j
            time.sleep(0.05)
        return None
```

Drop `self._n` from `PortDesk.__init__`. Anchors in the P text: `render_inscribe_workshop.py:77-139` (not `:77-137`), `TOKEN` at `:32`, `CHROMIUM_ARGS` at `:37`, and `Table.on_text` at `room.py:226-259`.

**B9-b (mount the results pages and the feedback recorder on the port stack).** In `PortStack.start` (P plan line 4276), replace `create_app(self.room)` with `self._app()`, and add this method to `PortStack`:

```python
# tools/parity/targets/port_stack.py (PortStack, added)
    def _app(self):
        """The workshop app plus the guest view and the feedback recorder on the same server
        (all three are separate routers on main; no route collides)."""
        from surfaces.feedback_recorder.app import create_router as feedback_router
        from surfaces.guest_view.app import create_router as results_router
        from surfaces.guest_view.room_source import room_intents
        from surfaces.inscribe_workshop.app import create_app
        app = create_app(self.room)
        app.include_router(results_router(lambda: room_intents(self.room), instance_root=INSTANCE,
                                          poster_source=self.room._poster_for, icon_dir=None))
        app.include_router(feedback_router(self.run_dir / "feedback", token=TOKEN))
        return app

    def results_url(self) -> str:
        return f"{self.base}/"

    def feedback_url(self, nn: str, seat: int) -> str:
        return f"{self.base}/feedback/?t={TOKEN}&table={nn}&seat={seat}"
```

Append to `tests/test_parity_port_seat.py`:

```python
# tests/test_parity_port_seat.py (appended)
def test_stack_serves_results_and_feedback(tmp_path):
    import urllib.request
    from tools.parity.targets.port_stack import PortStack
    stack = PortStack(["01"], tmp_path)
    stack.start()
    try:
        with urllib.request.urlopen(stack.feedback_url("01", 1), timeout=5) as r:
            assert r.status == 200
        with urllib.request.urlopen(stack.results_url(), timeout=5) as r:
            assert r.status == 200
    finally:
        stack.stop()
```

Run: `python3 -m pytest -q tests/test_parity_port_seat.py`
Expected: `4 passed`

### Task B10 with corrections B10-a to B10-e

- [ ] **B10:** execute P Task B10, with these replacements in `tools/parity/probes.py` and `tools/parity/extract_common.py` / `extract_port.py`.

**B10-a (phone probe).** In `PHONE_JS`, replace `ts.micButton(last)` (both occurrences) with `ts.micButton(last, {seatMode: true})` (`table-state.js:199`). Replace the `seatTakenReason:` line with `seatTakenReason: '',` (B11-c fills it from the frames). Replace the `controlLocked:` line with `controlLocked: null,` (`data-locked` is a 400 ms flash on `#next`, `table.js:1622-1625`). In `extract_common.phone_facts`, replace the `phone.control` line with:

```python
    f["phone.control"] = {True: "locked", False: "unlocked"}.get(dom.get("controlLocked"), UNEXPRESSIBLE)
```

**B10-b (operator desk probe).** Replace `ODESK_JS` with:

```python
ODESK_JS = """() => { const g = window.__gpDesk || null;
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  return { hook: !!g,
  tiles: [...document.querySelectorAll('[data-gm="tile"]')].map(t => t.dataset.status || ''),
  micGate: '',
  forceStart: [...document.querySelectorAll('.op-btn.force-start')].some(vis),
  micOk: document.querySelectorAll('.op-mic-ok').length, micMissing: document.querySelectorAll('.op-mic-missing').length,
  offline: [...document.querySelectorAll('.op-offline-bar')].some(vis),
  goDue: !!document.querySelector('.op-cue-go.due'), alerts: [] }; }"""
```

The mic gate line is text only (`gp-desk.js:1563`) and there is no alert attribute, so `odesk.mic_gate_line` and the alert facts stay unexpressible. That is a recorded `fact-unexpressible`, which #383 turns into hooks.

**B10-c (wall probe).** Replace `WALL_JS` with:

```python
WALL_JS = """() => { const b = document.body.dataset;
  return { roomMode: !!document.querySelector('#room-mode-overlay:not([hidden])'),
    empty: null, step: b.wallStep || '', emptyGroups: null, groups: null,
    posters: document.querySelectorAll('.wall-poster').length, goodbye: null }; }"""
```

In `PortExtractor.facts`, in the `wall` branch, replace the `empty`, `empty_groups`, `groups` and `goodbye` lines with `UNEXPRESSIBLE`-preserving forms:

```python
            if dom.get("empty") is not None:
                f["wall.empty"] = bool(dom.get("empty"))
            if dom.get("emptyGroups") is not None:
                f["wall.empty_groups"] = int(dom.get("emptyGroups"))
            if dom.get("groups") is not None:
                f["wall.groups"] = int(dom.get("groups"))
            if dom.get("goodbye") is not None:
                f["wall.goodbye"] = bool(dom.get("goodbye"))
```

The groups live in cytoscape (`wall.js:956,1750`), not in the DOM. #382 adds a `wallDebug` hook for them (Δ §9).

**B10-d (floor probe).** Replace `FLOOR_JS` with:

```python
FLOOR_JS = """() => { const f = window.floorDebug || null;
  const modes = f ? [1, 2, 3, 4, 5].map(n => f.seatMode('01', n) || '') : [];
  return { hook: !!f, qr: modes.filter(m => m === 'qr').length, marker: modes.filter(m => m === 'marker').length,
    gateOpen: f ? !!f.seatQrGateOpen() : null, blackout: f ? !!f.blackoutOn() : null,
    testgrid: f ? !!f.testgridOn() : null, feedbackCircle: f ? !!f.feedbackCircleOn() : null }; }"""
```

(`floor.js:727-751`). Map the four new keys in the `floor` branch when they are not `None`: `floor.qr_gate_open`, `floor.blackout`, `floor.testgrid` and `floor.feedback_circle`. Use the names `matrix.load()["facts"]` declares for `floor`. If a key has no declared fact, leave it out.

**B10-e (results and feedback probes).** Append to `probes.py`:

```python
RESULTS_JS = """() => ({ path: location.pathname,
  entries: new Set([...document.querySelectorAll('a[href*="/results/tisch/"]')]
    .map(a => (a.getAttribute('href').match(/tisch\\/(\\d\\d)/) || [])[1]).filter(Boolean)).size,
  poster: !!document.querySelector('img[src*="/results/plakat/"]') })"""

FEEDBACK_JS = """() => { const W = document.body.dataset, $ = (id) => document.getElementById(id);
  const s = ($('status') || {}).textContent || '', vis = (e) => !!e && !e.hidden;
  let state = 'idle';
  if ($('speak') && $('speak').disabled) state = 'unsupported';
  else if (vis($('done'))) state = 'recording';
  else if (s && s === W.uploading) state = 'uploading';
  else if (s && s === W.savedOk) state = 'saved';
  else if (s && s === W.uploadFailed) state = 'failed';
  else if (s && s === W.micDenied) state = 'denied';
  return { state }; }"""
```

The feedback page compares its status text with the strings it carries in `body.dataset` (`feedback.js:3`, `:48-99`), so no text leaves the page. Add the two branches to `PortExtractor.facts`:

```python
        elif s == "results" and dom:
            path, http = dom.get("path", ""), dom.get("http", "")
            page = ("landing" if path == "/" else "index" if path == "/results/" else
                    "graph" if path.endswith("/graph/") else "table" if "/results/tisch/" in path else UNEXPRESSIBLE)
            f["results.page"] = "not-found" if http == "404" else page
            f["results.http"] = http if http in ("200", "302", "404", "410") else UNEXPRESSIBLE
            f["results.entries"] = int(dom.get("entries", 0))
            f["results.poster"] = bool(dom.get("poster"))
        elif s == "feedback" and dom:
            st = dom.get("state", "")
            f["feedback.state"] = st if st in doc["facts"]["feedback.state"]["values"] else UNEXPRESSIBLE
            http = dom.get("http", "")
            f["feedback.http"] = http if http in ("200", "400", "404") else UNEXPRESSIBLE
```

Add to `PORT_EVENTS` the phone-bound types main sends that the P table lacks, each with its declared event where one fits: `"release": "ev.release"` is already there. Add `"seat_status": "ev.seat.assigned"`. Everything else (`start_lock`, `scene_state`, `setting_hint`, `setting_check`, `sort`, `condense`, `discussion_eval`, `feedback_keywords`, `feedback_talk_share`) stays unmapped on purpose. It shows up as `ev.unmapped` with its raw type, which is a visible diff row (P §4.4).

Append to `tests/test_parity_extract_port.py`:

```python
# tests/test_parity_extract_port.py (appended)
def test_results_and_feedback_facts_pass_the_contract():
    ex = PortExtractor(KINDS)
    res = ex.facts(RawCapture(SurfaceView("results", "page", "dom"),
                              {"path": "/results/", "http": "200", "entries": 2, "poster": True}, (), None, True), DOC)
    assert res["results.page"] == "index" and res["results.entries"] == 2
    assert extract.check_extracted("results", res, [], DOC) == set()
    fb = ex.facts(RawCapture(SurfaceView("feedback", "seat1", "dom"), {"state": "saved", "http": "200"}, (), None, True), DOC)
    assert fb["feedback.state"] == "saved"
    assert extract.check_extracted("feedback", fb, [], DOC) == set()


def test_control_lock_is_unexpressible_without_a_hook():
    assert PortExtractor(KINDS).facts(phone_cap(controlLocked=None), DOC)["phone.control"] == UNEXPRESSIBLE
```

Run: `python3 -m pytest -q tests/test_parity_extract_port.py`
Expected: `8 passed`

### Task B11 with corrections B11-a to B11-d

- [ ] **B11:** execute P Task B11, with these corrections in `tools/parity/targets/port.py`.

**B11-a (taps the port's Room has no handler for).** `Table.on_text` (`room.py:226-259`) handles none of the phone's turn messages (`turn_start`, `pick`, `turn_done`, …) on main `62af6e05`. A tap therefore reports `unsupported` instead of a silent `ok`. Below `PORT_CONTROLS` add:

```python
# controls whose phone messages the port's Room does not handle on main 62af6e05
# (Table.on_text, surfaces/inscribe_workshop/room.py:226-259); #383 removes an entry when it adds the handler
PORT_UNHANDLED_TAPS = frozenset({"start", "done", "queue", "pick", "enroll"})
```

and make the first line of `_do_tap`:

```python
        if a["control"] in PORT_UNHANDLED_TAPS:
            raise UnsupportedAction("tap_" + a["control"])
```

**B11-b (results and feedback views).** In `start`, add two branches to the `for surface in scen.surfaces:` loop:

```python
            elif surface == "results":
                self._open(("results", "page"), self.stack.results_url(), DESK_VIEWPORT)
            elif surface == "feedback":
                self._open(("feedback", "seat1"), self.stack.feedback_url(tables[0], 1), PHONE_VIEWPORT, phone=True)
```

In `_open`, replace `page.goto(url)` with:

```python
        resp = page.goto(url)
        self._http[key] = str(resp.status) if resp is not None else ""
```

and add `self._http: dict[tuple[str, str], str] = {}` and `self._seat_reason: dict[tuple[str, str], str] = {}` to `__init__`. In `capture`, extend `js` with `"results": probes.RESULTS_JS, "feedback": probes.FEEDBACK_JS`. Before the `try:` that evaluates the probe, add:

```python
            if surface == "results":
                resp = page.reload()
                self._http[key] = str(resp.status) if resp is not None else ""
```

and after the probe call:

```python
            if dom is not None and surface in ("results", "feedback"):
                dom["http"] = self._http.get(key, "")
            if dom is not None and surface == "phone":
                dom["seatTakenReason"] = self._seat_reason.get(key, "") if dom.get("panel") == "seat-taken" else ""
```

**B11-c (seat-taken reason from the frames).** In `_open`'s `got(...)`, after the `turn` line, add:

```python
                    if d == "s2c" and j.get("type") == "view_state" and j.get("view") == "seat_taken":
                        self._seat_reason[key] = str(j.get("reason") or "")
```

(`room.py:300-302` sends `{"type": "view_state", "view": "seat_taken", "reason": "busy"}`.)

**B11-d (macros).** P Task B11 has no `_do_macro`, so every macro is `unsupported("macro")`. Add:

```python
    def _do_macro(self, a) -> None:
        name = a["name"]
        if name == "release-accept":
            import json as _json
            from shared.actions import UserAction
            payload = _json.loads((REPO / "blocks" / "release" / "tests" / "fixtures" / "accept-payload.json")
                                  .read_text(encoding="utf-8"))["payload"]
            nn = self.scen.tables[0] if self.scen.tables else "01"
            self.stack.room.act_table(nn, UserAction("release:control", "accept", payload=dict(payload, table=nn)))
        elif name == "feedback-record":
            page = self._pages.get(("feedback", "seat1"))
            if page is None:
                raise UnsupportedAction("macro_feedback-record_no_view")
            page.click("#speak")
            time.sleep(2.0)
            if page.locator("#done").is_visible():
                page.click("#done")
            time.sleep(1.0)
        else:
            raise UnsupportedAction("macro_" + name)
```

Before writing it, read `blocks/release/__init__.py:46-87` and `surfaces/inscribe_workshop/room.py:558` (`act_table(nn, action, cause=None)`). Use the module that defines `UserAction` (grep `class UserAction`) and the constructor fields `release:control` reads. If the payload key names differ from `table`, use the block's names. The test below pins the behaviour, not the spelling. `REPO` is `Path(__file__).resolve().parents[3]`, which is the repository root (`tools/parity/targets/port.py`).

Append to `tests/test_parity_port_target.py` (it uses the file's own Chromium skip fixture):

```python
# tests/test_parity_port_target.py (appended)
def test_release_macro_opens_the_results(tmp_path, chromium):
    from tools.parity import runner, scenario
    from tools.parity.targets.port import PortTarget
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "rel", "domain": "workshop", "tables": ["01"],
                           "surfaces": ["results"], "steps": [
                               {"id": "c9", "do": "cue", "cue": "9"},
                               {"id": "rel", "do": "macro", "name": "release-accept"}]})
    runner.prepare_out(tmp_path / "o")
    runner.run(PortTarget(), [scen], runner_doc(), tmp_path / "o")
    rows = [r for r in read_rows(tmp_path / "o" / "port") if r["kind"] == "view" and r["step"] == "rel"]
    assert rows and rows[0]["facts"]["results.entries"] >= 1
```

Use the file's own helpers for `runner_doc()` (`matrix.load()`) and `read_rows` (`diff.read_snapshot(<dir>/snapshot.jsonl)`). If they are missing, add them as two-line helpers at the top of the test file.

Run: `python3 -m pytest -q tests/test_parity_port_target.py tests/test_parity_extract_port.py`
Expected: `11 passed` with Chromium (P count 8, plus 2 from B10-e, plus 1 here), or `9 passed, 2 skipped` without.

### Task B12 with corrections B12-a to B12-c

- [ ] **B12:** execute P Task B12, with these corrections.

**B12-a (anchors).** `Gate` is at `surfaces/inscribe_production/design_gate.py:98-141`, `_post` at `:161`, `_at` at `:172` and `TOKEN` at `:21`. The routes are at `surfaces/inscribe_production/app.py:77-92`, and the chat send handler reads `text` (`:319`).

**B12-b (probes).** Replace the three probes appended in P Task B12 with:

```python
# tools/parity/probes.py (appended; replaces the P Task B12 block)
GROUP_JS = """() => { const b = document.body.dataset, q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const cur = q('li.stepper-segment.aktiv[data-phase]');
  const fuss = q('#fuss');
  return { phase: cur ? cur.dataset.phase : '', tab: b.tab || '',
    cothinker: vis(q('[data-tab="buehne"]')), chat: !!q('[data-tab="chat"]'),
    interview: !!fuss && fuss.dataset.interview === '1',
    stepper: document.querySelectorAll('li.stepper-segment').length }; }"""

MONITOR_JS = """() => ({ cards: document.querySelectorAll('li.monitor-card[data-group]').length,
  interviewBadges: document.querySelectorAll('li.monitor-card .monitor-badge').length,
  attention: document.querySelectorAll('li.monitor-card .monitor-attention').length })"""

TICKER_JS = """() => { const items = [...document.querySelectorAll('article.ticker-new, details.ticker-old')];
  return { entries: items.length, newest: !!document.querySelector('article.ticker-new'),
    aged: document.querySelectorAll('.ticker-stale').length }; }"""
```

(`page.py:309-311`, `:75`, `:363-366`, `:488`; `dashboard.py:145`, `:225`, `:231`, `:359-372`.)

**B12-c (extractor).** In the `group` branch, the stepper's `data-phase` is already the number (`"1"`..`"7"`). Replace the `group.phase` and `group.tab` lines with:

```python
            ph = dom.get("phase", "")
            f["group.phase"] = ph if ph in doc["facts"]["group.phase"]["values"] else UNEXPRESSIBLE
            tab = dom.get("tab", "")
            f["group.tab"] = tab if tab in ("chat", "stand", "textbuch", "buehne") else UNEXPRESSIBLE
```

Run: `python3 -m pytest -q tests/test_parity_port_production.py`
Expected: the P Task B12 count, all passed with Chromium (skips without).

### Tasks B13 and B14

- [ ] **B13:** execute P Task B13 unchanged.
- [ ] **B14:** execute P Task B14 unchanged.

### Task S1: hand-written scenarios and the coverage rule (replaces P Task B15)

**Files:**
- Create: `tools/parity/scenarios/*.toml` (the 12 files below), `tools/parity/coverage.py`
- Modify: `tools/parity/__main__.py` (subcommand `coverage`), `tools/parity/targets/port.py` and `tools/parity/scenario.py` (the `tdesk:views` variant, as P Task B15 describes)
- Test: `tests/test_parity_coverage.py`

**Interfaces:**
- Consumes: `scenario.load_all()` (G2: generated plus hand-written), `scenario.validate`, `matrix.load`.
- Produces: `coverage.uncovered`, `coverage.unknown`, `coverage.check` with `C-uncovered` and `C-unknown-row`, exactly as P Task B15 Step 3. CLI `python3 -m tools.parity coverage` prints `coverage ok: <rows> rows, <scenarios> scenarios, <steps> steps`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_coverage.py
"""Every declared state is expected by some scenario step, generated or hand-written."""
import tomllib

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import coverage, matrix, scenario  # noqa: E402

DOC = matrix.load()
ROWS = {r["id"]: r["surface"] for r in DOC["rows"] if not r.get("retired")}
SCENARIOS = scenario.load_all()
LINES = set(scenario.speech_lines())
REQUIRED = {"full-day-five", "small-table-1", "small-table-2", "small-table-3", "small-table-4",
            "late-join-small-table", "reconnect-mid-answer", "seat-taken", "skip-roles", "pass-turn",
            "turn-timeout", "mic-gate", "mic-suspended", "mic-off", "unknown-voice", "stt-reconnect",
            "wall-empty-groups", "results-release", "feedback-recorder", "production-phases",
            "production-interview"}
HAND_WRITTEN = {"full-day-five", "reconnect-mid-answer", "seat-taken", "pass-turn", "mic-gate", "mic-suspended",
                "mic-off", "wall-empty-groups", "results-release", "feedback-recorder", "production-phases",
                "production-interview"}


def test_the_issue_variants_exist():
    assert REQUIRED - {s.id for s in SCENARIOS} == set()


def test_exactly_the_hand_written_files_remain():
    assert {p.stem for p in scenario.SCENARIO_DIR.glob("*.toml")} == HAND_WRITTEN


@pytest.mark.parametrize("path", sorted(scenario.SCENARIO_DIR.glob("*.toml")), ids=lambda p: p.stem)
def test_scenario_is_valid(path):
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    assert scenario.validate(doc, stem=path.stem, rows=ROWS, lines=LINES) == set()


def test_every_row_is_expected_somewhere():
    assert coverage.uncovered(DOC, SCENARIOS) == []


def test_rules_fail_alone():
    one = scenario.parse({"schema": scenario.SCHEMA, "id": "x", "domain": "workshop", "tables": ["01"],
                          "surfaces": ["phone"], "steps": [{"id": "a", "do": "checkpoint",
                                                            "expect": {"phone": ["M-phone-panel-board"]}}]})
    small = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"},
                      {"id": "M-phone-goodbye", "surface": "phone"}]}
    assert coverage.check(small, [one]) == {"C-uncovered"}
    small2 = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"}]}
    bad = scenario.parse({**{"schema": scenario.SCHEMA, "id": "y", "domain": "workshop", "tables": ["01"],
                             "surfaces": ["phone"]}, "steps": [{"id": "a", "do": "checkpoint",
                                                                 "expect": {"phone": ["M-phone-panel-board", "M-phone-old"]}}]})
    assert coverage.check(small2, [bad]) == {"C-unknown-row"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_coverage.py`
Expected: collection error (`cannot import name 'coverage'`).

- [ ] **Step 3: Write `coverage.py`, the CLI and the 12 files**

`tools/parity/coverage.py` and the `_coverage` CLI block are the code of P Task B15 Step 3, verbatim. `scenario.load_all()` now includes the generated scenarios, so the same code counts them.

Write the 12 files with the format of the P §5.1 example (`late-join-small-table.toml` in P Task B15 shows a complete file). The P Task B15 table gives each file's tables, steps and rows. Use it, with these changes:

| file | change against the P Task B15 table |
|---|---|
| `full-day-five.toml` | unchanged, including the `tdesk:views` second view, the `pick`/`combined` steps and the `scenario.validate` `<surface>:<variant>` extension with its test |
| `reconnect-mid-answer.toml`, `seat-taken.toml`, `pass-turn.toml`, `mic-suspended.toml`, `mic-off.toml` | unchanged |
| `mic-gate.toml` | also expects the rows the late-join example expected for a blocked second seat: `M-odesk-ring-mic-missing` at the blocked join, and `M-odesk-alert-mic-missing-amber` and `M-odesk-tile-amber` after a new last step `{ id = "wait-amber", do = "wait", until = "mic-amber" }` |
| `wall-empty-groups.toml` | unchanged, with the four `macro` toggle steps (`floor-blackout`, `floor-testgrid`, `floor-feedback-circle`, `room-projection`) |
| `results-release.toml` | add `{ do = "macro", name = "release-accept" }` right after cue `9`. The port releases only through the release block's `UserAction` (Δ §8). Keep every `M-results-*` expectation, including `M-results-gone` and `M-results-list-empty`, which have no port counterpart: their `not-reached` in conform is #381's work list |
| `feedback-recorder.toml` | add `"feedback"` to `surfaces` and use `macro feedback-record` for the recording; `feedback-upload-fail` stays a macro (unsupported on the port until #381 adds it) |
| `production-phases.toml`, `production-interview.toml` | unchanged |

Do not write `small-table-1..4`, `late-join-small-table`, `skip-roles`, `turn-timeout`, `unknown-voice` or `stt-reconnect`. They are listed combinations in `templates/inscribe/level3.toml` (G1). Re-run `python3 -m tools.parity coverage` after each file until it prints `coverage ok`. If it lists `UNCOVERED` rows that one of the replaced files expected, add them to the `expect` of the listed combination in `templates/inscribe/level3.toml`, keyed by the generated step id. `python3 -m tools.parity scenarios inscribe workshop` shows the ids, and `G-expect-step` refuses a wrong one.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m tools.parity coverage`
Expected: `coverage ok: 202 rows, 45 scenarios, <n> steps` (31 + 2 generated, 12 hand-written).

Run: `python3 -m pytest -q tests/test_parity_coverage.py tests/test_parity_scenario.py tests/test_parity_generated_scenarios.py`
Expected: all pass (12 `test_scenario_is_valid` cases among them).

Mutant: remove one `expect` entry that is the only expectation of its row (in a file or in `level3.toml`). Then `test_every_row_is_expected_somewhere` fails and names exactly that row.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/scenarios tools/parity/coverage.py tools/parity/__main__.py tools/parity/targets/port.py tools/parity/scenario.py templates/inscribe/level3.toml tests/test_parity_coverage.py tests/test_parity_scenario.py
git commit -s -m "feat(parity): hand-written scenarios and the coverage rule over generated and listed ones" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task B16

- [ ] **B16:** execute P Task B16 unchanged. D1 changes its one `apply_accepted` call.

### Task D1: baselines: `against`, `check`, `baseline-promote` (ADR 0035 rules 5 to 8)

**Files:**
- Create: `tools/parity/baseline.py`
- Modify: `tools/parity/diff.py` (`AGAINST`, `apply_accepted`), `docs/parity/accepted.toml` (header), `tools/parity/accept.py` (one call), `tools/parity/__main__.py` (replace `_diff`; add `check`, `baseline-promote`), `tests/test_parity_diff.py`
- Test: `tests/test_parity_baseline.py`

**Interfaces:**
- Consumes: `diff.diff`, `diff.read_snapshot`, `diff.load_accepted`, `diff._matches`, `diff.INFO`, `report.write` (P Tasks B13, B14); `runner.*` (R1); `scenario.for_format` (G2); `generate.load_profile` (G1); `plugins.resolve` (P Task B3).
- Produces: `diff.AGAINST = ("baseline", "original")`; `diff.apply_accepted(rows, accepted, *, full, against="baseline")` adds rule `A-against` and filters entries by `against`. `baseline.BASELINES = docs/parity/baselines`, `baseline.SNAPSHOT = "snapshot.jsonl"`, `baseline.TARGET_FOR_DOMAIN = {"workshop": "port", "production": "port-production"}`; `baseline.compare(base, run, out, *, against="baseline", full=False, surfaces=None, private=None, accepted=None) -> tuple[int, str]`; `baseline.promote(run, to, *, against="baseline", accepted=None) -> tuple[int, list[str]]` (rc 0 promoted / 1 refused, plus the accepted keys that become stale). CLI below. The tools never write `accepted.toml`.

| command | exit |
|---|---|
| `python3 -m tools.parity diff BASELINE_DIR RUN_DIR --out DIR [--against baseline\|original] [--surfaces a,b] [--full] [--private DIR]` | 0 no unaccepted difference and no `A-*` failure; 1 otherwise; 2 a `snapshot.jsonl` is missing |
| `python3 -m tools.parity check TEMPLATE FORMAT --out DIR [--baseline DIR] [--listed-only]` | same as `diff`; 2 also for a missing profile or baseline or an unavailable target |
| `python3 -m tools.parity baseline-promote RUN_DIR --to DIR [--against baseline\|original]` | 0 promoted; 1 refused (unaccepted differences); 2 no snapshot in `RUN_DIR` |

- [ ] **Step 1: Write the failing tests**

In `tests/test_parity_diff.py`, add `"against": "baseline"` to each accepted-entry dict literal: `acc = [{…}]` in `test_accepted_rows_and_rules`, the second dict of `stale = acc + [{…}]`, and the two dicts in `test_variant_glob_only`. Then append:

```python
# tests/test_parity_diff.py (appended)
def test_against_filters_and_is_checked():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs")
    orig = [{"key": key, "reason": "r", "issue": "#383", "against": "original"}]
    out, failed = diff.apply_accepted(rows, orig, full=True, against="baseline")
    assert failed == set() and not any(r["accepted"] for r in out)
    out, failed = diff.apply_accepted(rows, orig, full=True, against="original")
    assert failed == set() and any(r["accepted"] == "#383" for r in out)
    assert diff.apply_accepted(rows, [dict(orig[0], against="nightly")], full=False)[1] == {"A-against"}
```

```python
# tests/test_parity_baseline.py
"""ADR 0035 rules 5 and 8: a run against a baseline; only a hand-written acceptance lets a difference pass."""
import json
import subprocess
import sys
from pathlib import Path

from tools.parity import baseline

REPO = Path(__file__).resolve().parents[1]


def snap(path: Path, panel: str) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    rows = [{"kind": "step", "target": "port", "scenario": "s", "step": "a", "step_index": 0, "do": "cue",
             "status": "ok", "reason": ""},
            {"kind": "view", "target": "port", "scenario": "s", "step": "a", "step_index": 0, "surface": "phone",
             "variant": "seat1", "source": "dom", "facts": {"phone.panel": panel},
             "events": [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}], "rows": [], "png": "png/x.png",
             "png_size": [1, 1], "settle_ok": True},
            {"kind": "scenario", "target": "port", "scenario": "s", "steps": 1, "seconds": 0.4}]
    (path / baseline.SNAPSHOT).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_identical_runs_pass(tmp_path):
    rc, summary = baseline.compare(snap(tmp_path / "b", "board"), snap(tmp_path / "r", "board"), tmp_path / "o",
                                   accepted=[])
    assert rc == 0 and summary == "diff: 0 rows, 0 accepted, 0 unaccepted, 0 info"


def test_a_difference_fails_unless_accepted(tmp_path):
    b, r = snap(tmp_path / "b", "board"), snap(tmp_path / "r", "now")
    assert baseline.compare(b, r, tmp_path / "o", accepted=[])[0] == 1
    acc = [{"key": "s/a/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1", "against": "baseline"}]
    assert baseline.compare(b, r, tmp_path / "o2", accepted=acc)[0] == 0
    assert baseline.compare(b, r, tmp_path / "o3", accepted=[dict(acc[0], against="original")])[0] == 1


def test_first_promotion_writes_the_baseline_without_png(tmp_path):
    rc, stale = baseline.promote(snap(tmp_path / "r", "board"), tmp_path / "base", accepted=[])
    rows = [json.loads(l) for l in (tmp_path / "base" / baseline.SNAPSHOT).read_text().splitlines()]
    assert (rc, stale) == (0, [])
    assert [r["kind"] for r in rows] == ["step", "view"] and rows[1]["png"] is None


def test_promotion_is_refused_for_an_unaccepted_difference(tmp_path):
    base = tmp_path / "base"
    baseline.promote(snap(tmp_path / "r1", "board"), base, accepted=[])
    before = (base / baseline.SNAPSHOT).read_text()
    rc, _ = baseline.promote(snap(tmp_path / "r2", "now"), base, accepted=[])
    assert rc == 1 and (base / baseline.SNAPSHOT).read_text() == before


def test_promotion_of_an_accepted_run_names_the_stale_entries(tmp_path):
    base = tmp_path / "base"
    baseline.promote(snap(tmp_path / "r1", "board"), base, accepted=[])
    acc = [{"key": "s/a/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1", "against": "baseline"}]
    rc, stale = baseline.promote(snap(tmp_path / "r2", "now"), base, accepted=acc)
    assert (rc, stale) == (0, ["s/a/phone/seat1/fact-differs/phone.panel"])
    assert baseline.compare(base, tmp_path / "r2", tmp_path / "o", accepted=[])[0] == 0


def test_cli_diff_without_snapshot_exits_2(tmp_path):
    r = subprocess.run([sys.executable, "-m", "tools.parity", "diff", str(tmp_path / "a"), str(tmp_path / "b"),
                        "--out", str(tmp_path / "o")], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 2 and r.stdout.startswith("diff: no snapshot.jsonl in ")
```

Both snapshots carry `"rows": []`, so the only diff row of `test_a_difference_fails_unless_accepted` is the `fact-differs` row its entry names. If the key P Task B13 builds differs in shape, take it from the `diff` output of the first `compare` and keep the assertions.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest -q tests/test_parity_baseline.py tests/test_parity_diff.py`
Expected: collection error for `test_parity_baseline.py` (`cannot import name 'baseline'`); in `test_parity_diff.py`, `test_against_filters_and_is_checked` fails (`unexpected keyword argument 'against'`).

- [ ] **Step 3: Write the implementation**

In `tools/parity/diff.py`, add `AGAINST = ("baseline", "original")` below `INFO`, and replace `apply_accepted` with:

```python
# tools/parity/diff.py (replaces apply_accepted)
def apply_accepted(rows: list[dict], accepted: list[dict], *, full: bool,
                   against: str = "baseline") -> tuple[list[dict], set[str]]:
    failed: set[str] = set()
    if any(a.get("against") not in AGAINST for a in accepted):
        failed.add("A-against")
    accepted = [a for a in accepted if a.get("against") == against]
    if any(not str(a.get("issue", "")).strip() for a in accepted):
        failed.add("A-reviewed")
    used = set()
    out = []
    for r in rows:
        hit = next((i for i, a in enumerate(accepted) if _matches(a["key"], r["key"])), None)
        if hit is not None:
            used.add(hit)
        out.append({**r, "accepted": accepted[hit].get("issue") if hit is not None else None})
    if full and any(i not in used for i in range(len(accepted))):
        failed.add("A-stale")
    return out, failed
```

Replace the header comment of `docs/parity/accepted.toml` with:

```toml
# docs/parity/accepted.toml
# Differences the maintainer accepted (issue #384; ADR 0035 rule 8, ADR 0025 rule 7: the tools
# never write this file). One [[accepted]] per difference: key (glob allowed only in the variant
# part), reason (no original text), issue (where the maintainer accepted it), against
# ("baseline": the committed per-template baseline; "original": the original build's recording).
accepted = []
```

In `tools/parity/accept.py`, change `diff.apply_accepted(d, diff.load_accepted(), full=False)` to `diff.apply_accepted(d, diff.load_accepted(), full=False, against="original")`.

```python
# tools/parity/baseline.py
"""Baselines (ADR 0035 rules 5 to 8): compare a run with a baseline; promote an accepted run.

A baseline is a directory holding `snapshot.jsonl`. The public repository commits one per
template format (`docs/parity/baselines/<template>-<format>/`, runs of the port with example
content); the original build's recording stays in the private instance repository. Nothing here
writes `docs/parity/accepted.toml`."""
from __future__ import annotations

import json
from pathlib import Path

from tools.parity import diff, matrix, report

REPO = Path(__file__).resolve().parents[2]
BASELINES = REPO / "docs" / "parity" / "baselines"
SNAPSHOT = "snapshot.jsonl"
TARGET_FOR_DOMAIN = {"workshop": "port", "production": "port-production"}


def compare(base: Path, run: Path, out: Path, *, against: str = "baseline", full: bool = False,
            surfaces: set[str] | None = None, private: Path | None = None,
            accepted: list[dict] | None = None) -> tuple[int, str]:
    doc = matrix.load()
    base, run = Path(base), Path(run)
    rows = diff.diff(diff.read_snapshot(base / SNAPSHOT), diff.read_snapshot(run / SNAPSHOT), doc,
                     surfaces=surfaces, base_dirs=(base, run))
    rows, failed = diff.apply_accepted(rows, diff.load_accepted() if accepted is None else accepted,
                                       full=full, against=against)
    summary = report.write(out, rows, failed, doc, private=private, base_dirs=(base, run))
    unaccepted = [r for r in rows if r["class"] not in diff.INFO and not r["accepted"]]
    return (0 if not failed and not unaccepted else 1), summary


def promote(run: Path, to: Path, *, against: str = "baseline",
            accepted: list[dict] | None = None) -> tuple[int, list[str]]:
    run_rows = diff.read_snapshot(Path(run) / SNAPSHOT)
    acc = diff.load_accepted() if accepted is None else accepted
    stale: list[str] = []
    if (Path(to) / SNAPSHOT).is_file():
        rows = diff.diff(diff.read_snapshot(Path(to) / SNAPSHOT), run_rows, matrix.load())
        rows, failed = diff.apply_accepted(rows, acc, full=False, against=against)
        if failed or any(r["class"] not in diff.INFO and not r["accepted"] for r in rows):
            return 1, []
        stale = [a["key"] for a in acc if a.get("against") == against
                 and any(diff._matches(a["key"], r["key"]) for r in rows)]
    Path(to).mkdir(parents=True, exist_ok=True)
    keep = [{**r, "png": None} if r["kind"] == "view" else r for r in run_rows if r["kind"] in ("step", "view")]
    (Path(to) / SNAPSHOT).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in keep), encoding="utf-8")
    return 0, stale
```

In `tools/parity/__main__.py`, replace `_diff` (P Task B14) and add the two commands:

```python
# tools/parity/__main__.py (replaces _diff; adds check and baseline-promote)
def _diff(argv: list[str]) -> int:
    from tools.parity import baseline, diff
    ap = argparse.ArgumentParser(prog="tools.parity diff")
    ap.add_argument("baseline", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--against", choices=diff.AGAINST, default="baseline")
    ap.add_argument("--surfaces", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--private", type=Path)
    a = ap.parse_args(argv)
    for d in (a.baseline, a.run):
        if not (d / baseline.SNAPSHOT).is_file():
            print(f"diff: no snapshot.jsonl in {d}")
            return 2
    rc, summary = baseline.compare(a.baseline, a.run, a.out, against=a.against, full=a.full,
                                   surfaces=set(filter(None, a.surfaces.split(","))) or None, private=a.private)
    print(summary)
    return rc


def _check(argv: list[str]) -> int:
    from tools.parity import baseline, generate, plugins, runner, scenario
    ap = argparse.ArgumentParser(prog="tools.parity check")
    ap.add_argument("template")
    ap.add_argument("format")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--listed-only", action="store_true")
    a = ap.parse_args(argv)
    try:
        profile = generate.load_profile(a.template, a.format)
    except (FileNotFoundError, KeyError) as e:
        print(f"check: no level-3 profile {a.template}/{a.format} ({e})")
        return 2
    base = a.baseline or baseline.BASELINES / f"{a.template}-{a.format}"
    if not (base / baseline.SNAPSHOT).is_file():
        print(f"check: no baseline at {base}")
        return 2
    name = baseline.TARGET_FOR_DOMAIN[profile["domain"]]
    cls, why = plugins.resolve(name, None)
    reason = why if cls is None else cls().available()
    if reason:
        print(f"check: target unavailable: {name} ({reason})")
        return 2
    target = cls()
    runner.prepare_out(a.out)
    rc_run = runner.run(target, scenario.for_format(a.template, a.format, listed_only=a.listed_only),
                        matrix.load(), a.out)
    print(runner.summary(a.out / target.name, name, rc_run))
    rc, summary = baseline.compare(base, a.out / target.name, a.out / "report", full=not a.listed_only)
    print(summary)
    return rc


def _baseline_promote(argv: list[str]) -> int:
    from tools.parity import baseline, diff
    ap = argparse.ArgumentParser(prog="tools.parity baseline-promote")
    ap.add_argument("run", type=Path)
    ap.add_argument("--to", type=Path, required=True)
    ap.add_argument("--against", choices=diff.AGAINST, default="baseline")
    a = ap.parse_args(argv)
    if not (a.run / baseline.SNAPSHOT).is_file():
        print(f"baseline-promote: no snapshot.jsonl in {a.run}")
        return 2
    rc, stale = baseline.promote(a.run, a.to, against=a.against)
    if rc:
        print(f"baseline-promote: refused, {a.run} has unaccepted differences from {a.to} (run diff for the list)")
        return 1
    for key in stale:
        print(f"stale accepted: {key}")
    print(f"promoted: {a.to / baseline.SNAPSHOT}")
    return 0


SUBCOMMANDS["diff"] = _diff
SUBCOMMANDS["check"] = _check
SUBCOMMANDS["baseline-promote"] = _baseline_promote
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_parity_baseline.py tests/test_parity_diff.py tests/test_parity_report.py tests/test_parity_accept.py`
Expected: all pass (`6 passed` for `test_parity_baseline.py`, `8 passed` for `test_parity_diff.py`).

Run: `python3 -m tools.parity check inscribe workshop --out parity-out/check`
Expected: `check: no baseline at …/docs/parity/baselines/inscribe-workshop`, exit 2 (L1 adds it).

Mutants (by hand, revert each): drop `failed.add("A-against")` and only `test_against_filters_and_is_checked` fails (last assertion); drop the refusal `return 1, []` in `promote` and only `test_promotion_is_refused_for_an_unaccepted_difference` fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/baseline.py tools/parity/diff.py tools/parity/accept.py tools/parity/__main__.py docs/parity/accepted.toml tests/test_parity_baseline.py tests/test_parity_diff.py
git commit -s -m "feat(parity): runs are compared with a baseline; only a hand-written acceptance passes a difference" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task L1: first public baselines and the CI step (ADR 0035 rule 6)

**Files:**
- Create: `docs/parity/baselines/inscribe-workshop/snapshot.jsonl`, `docs/parity/baselines/inscribe-production/snapshot.jsonl` (written by `baseline-promote`)
- Modify: `.gitignore` (`/parity-out/`), `.github/workflows/tests.yml` (step `parity level 3`)
- Test: `tests/test_parity_baselines_committed.py`

**Interfaces:**
- Consumes: `run`, `diff`, `baseline-promote`, `check` (R1, D1); `scenario.for_format` (G2); `report._safe`, `report._vocab_values` (P Task B14).
- Produces: the two committed baselines, and the CI step that runs `check` for both formats on every PR.

This task needs Chromium. Every command uses a Bash timeout of 1200000 ms.

- [ ] **Step 1: Ignore the output directory**

Append `/parity-out/` to `.gitignore`.

Run: `git check-ignore parity-out/x`
Expected: `parity-out/x`

- [ ] **Step 2: Two runs of the same commit must not differ**

Run: `python3 -m tools.parity run --target port --template inscribe --format workshop --out parity-out/a`
Expected: last line `run port: 41 scenario(s), <s> steps, <t> s, exit <0|1>` (exit 1 is allowed here: failed steps are recorded behaviour). Record `<t>`.

Run: `python3 -m tools.parity run --target port --template inscribe --format workshop --out parity-out/b`
Expected: the same `41 scenario(s)` line.

Run: `python3 -m tools.parity diff parity-out/a/port parity-out/b/port --out parity-out/ab`
Expected: `diff: 0 rows, 0 accepted, 0 unaccepted, 0 info`, exit 0.

If it lists rows, the port target is not deterministic at those steps. Fix it in the target's `settle` (wait for the named condition), or declare the event `count_stable = false` in `docs/parity/state-matrix.toml`. Never accept such a row. Repeat until two runs diff clean.

Run the same three commands with `--target port-production --format production` and the outputs `parity-out/pa`, `parity-out/pb`, `parity-out/pab`.
Expected: `run port-production: 4 scenario(s), …` twice, and `diff: 0 rows, 0 accepted, 0 unaccepted, 0 info`.

- [ ] **Step 3: Promote the first baselines**

Run: `python3 -m tools.parity baseline-promote parity-out/a/port --to docs/parity/baselines/inscribe-workshop`
Expected: `promoted: docs/parity/baselines/inscribe-workshop/snapshot.jsonl`

Run: `python3 -m tools.parity baseline-promote parity-out/pa/port-production --to docs/parity/baselines/inscribe-production`
Expected: `promoted: docs/parity/baselines/inscribe-production/snapshot.jsonl`

- [ ] **Step 4: Write the test on the committed baselines**

```python
# tests/test_parity_baselines_committed.py
"""ADR 0035 rule 6: the public baselines are structure only and cover exactly the current scenario set."""
import json

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import baseline, matrix, report, scenario  # noqa: E402

DOC = matrix.load()


@pytest.mark.parametrize("fmt", ["workshop", "production"])
def test_baseline_is_structure_only_and_current(fmt):
    rows = [json.loads(line) for line in (baseline.BASELINES / f"inscribe-{fmt}" / baseline.SNAPSHOT)
            .read_text(encoding="utf-8").splitlines() if line.strip()]
    vocab = report._vocab_values(DOC)
    for r in rows:
        assert r["kind"] in ("step", "view")
        if r["kind"] == "view":
            assert r["png"] is None
            assert all(report._safe(v, vocab) for v in r["facts"].values()), r["scenario"]
            assert all(e["name"] in DOC["events"] or e["name"] == "ev.unmapped" for e in r["events"])
    assert {r["scenario"] for r in rows} == {s.id for s in scenario.for_format("inscribe", fmt)}
```

Run: `python3 -m pytest -q tests/test_parity_baselines_committed.py`
Expected: `2 passed`

- [ ] **Step 5: The check passes against the committed baselines**

Run: `python3 -m tools.parity check inscribe workshop --out parity-out/check-ws`
Expected: a `run port: 41 scenario(s), …` line, then `diff: 0 rows, 0 accepted, 0 unaccepted, 0 info`, exit 0.

Run: `python3 -m tools.parity check inscribe production --out parity-out/check-pr`
Expected: a `run port-production: 4 scenario(s), …` line, then `diff: 0 rows, 0 accepted, 0 unaccepted, 0 info`, exit 0.

- [ ] **Step 6: The CI step**

In `.github/workflows/tests.yml`, after the `annotate root failures` step, add:

```yaml
      - name: parity level 3
        run: |
          python -m tools.parity check inscribe workshop --out parity-out/workshop
          python -m tools.parity check inscribe production --out parity-out/production
```

Run: `python3 -c "import yaml; d = yaml.safe_load(open('.github/workflows/tests.yml')); print([s.get('name') for s in d['jobs']['suite']['steps'] if s.get('name')])"`
Expected: a list that contains `'parity level 3'` right after `'annotate root failures'`.

- [ ] **Step 7: Commit**

The commit body names the measured run times from Step 2.

```bash
git add .gitignore .github/workflows/tests.yml docs/parity/baselines tests/test_parity_baselines_committed.py
git commit -s -m "test(parity): first public level-3 baselines and the CI step" -m "Two consecutive port runs diffed clean before promotion. Run time: workshop <t> s, production <t> s.

Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task T1: `docs/testing.md` (ADR 0035 Consequences)

**Files:**
- Create: `docs/testing.md`

- [ ] **Step 1: Write the page**

```markdown
# Testing: declared states, variants and level 3

ADR 0022 defines the four test levels; ADR 0035 adds what levels 1 and 3 must cover. This page is
the how-to.

## Declare states and variants

Each surface declares them in `surfaces/<surface>/surface.toml` (format: `docs/surface-contract.md`,
section "Declared states and variants").

- A **state** is something a participant or operator can see or do. Write it as `when` (facts)
  plus `trigger` (the condition in words), with `evidence` and the tests that pin it.
- A **variant** is a dimension a session can differ in, with its values (the first is the
  default). For each value, give the scenario `steps` it adds (`at` = the cue or phase they follow)
  and any `set` placeholders. Mark values that are slow, or that need a macro no target has yet,
  as `listed_only`.

Check: `python3 -m tools.parity matrix-check` and `python3 -m pytest -q tests/test_parity_variants.py`.

## How level 3 generates scenarios

A template's profile `templates/<template>/level3.toml` names, per format, the surfaces whose
variants are combined, the views to capture, the skeleton of cues or phases, and the listed
combinations. `python3 -m tools.parity scenarios <template> <format>` prints the scenario ids:

- every pair of values of two variants appears in at least one scenario (pairwise, `allpairspy`);
- every listed combination is a scenario of its own; it may carry `expect` (declared states a
  generated step must reach) and a stable `name`;
- the same declarations always give the same ids and steps.

Hand-written scenarios in `tools/parity/scenarios/` remain for sequences no single variant value
expresses. `python3 -m tools.parity coverage` fails when a declared state is expected nowhere.

## Run level 3 and compare with the baseline

- `python3 -m tools.parity check <template> <format> --out parity-out/<name>` runs the port over the
  format's scenarios and compares the run with `docs/parity/baselines/<template>-<format>/`. It
  prints the run time. Exit 0: no difference that `docs/parity/accepted.toml` does not list.
- `--listed-only` runs only the listed combinations and the hand-written files.
- The pass criterion is the structured record (facts, reached states, messages). Screenshots
  are evidence only.

## Accept a difference

The tools never write `docs/parity/accepted.toml`. To accept a difference, a maintainer:

1. adds an `[[accepted]]` entry (`key`, `reason`, `issue`, `against = "baseline"`) by hand;
2. runs `python3 -m tools.parity baseline-promote parity-out/<name>/port --to docs/parity/baselines/<template>-<format>`;
3. deletes the entries it prints as `stale accepted`;
4. commits all of this in one reviewed pull request.

## An instance runs the same level 3

A private instance repository keeps its own content, its own `level3.toml` profile and its own
baselines, and runs the same commands against them in its own CI (ADR 0015). Its baselines and
content stay private. When an instance replaces an older build, that build's behaviour is recorded
once with the same runner (a plugin target, `--plugin PATH`). The recording is the first baseline
(`diff --against original`), and every test of the older build gets a verdict in a test-port list.
```

- [ ] **Step 2: Check the links resolve**

Run: `python3 -c "from pathlib import Path; import re; t = Path('docs/testing.md').read_text(); print([p for p in re.findall(r'\x60((?:docs|templates|tools|surfaces)/[^\x60<>*]+)\x60', t) if not Path(p).exists()])"`
Expected: `[]`

- [ ] **Step 3: Commit**

```bash
git add docs/testing.md
git commit -s -m "docs: how to declare states and variants and run level 3" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task C1

- [ ] **C1:** execute P Task C1 unchanged.

### Task C2: test-port list format, rules and generated twin (replaces P Task C2)

**Files:**
- Create: `tools/parity/test_port.py`
- Modify: `tools/parity/__main__.py` (subcommands `test-port-check`, `test-port-draft`, `test-port-md`)
- Test: `tests/test_parity_test_port.py`

**Interfaces:**
- Consumes: `matrix.read_modules()`, `matrix.load()`, `scenario.load_all()` (G2).
- Produces: `SCHEMA = "cothinker-parity-test-port/1"`, `VERDICTS = ("ported", "not-applicable")`, `TEST_PORT = docs/parity/test-port.toml`; `parse(text)`, `load(path=TEST_PORT) -> dict[str, dict]`; `check(entries, *, modules, scenarios, states, repo) -> set[str]` with rule ids `T-complete`, `T-one-verdict`, `T-target-exists`, `T-reason`; `expected_states(doc, scenarios) -> set[str]` (live state ids some step expects); `draft(doc, modules) -> str`; `render_md(entries) -> str`. A `ported` target is `scenario:<id>`, `state:<id>` (a live declared state some scenario step expects) or `tests/<path>.py::<name>`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_parity_test_port.py
"""ADR 0035 rule 7: every original test module is ported or not applicable, with a reason."""
import copy
from pathlib import Path

import pytest

from tools.parity import matrix, test_port

REPO = Path(__file__).resolve().parents[1]
MODULES = {"hub_pass_turn", "hub_config", "wall_hint_timer", "interview:web_ticker"}
SCEN = {"pass-turn", "production-interview"}
STATES = {"M-wall-hint-interview", "M-wall-hint-prologue"}
GOOD = {
    "hub_pass_turn": {"verdict": "ported", "to": ["scenario:pass-turn"]},
    "hub_config": {"verdict": "not-applicable", "reason": "module absent at the original commit"},
    "wall_hint_timer": {"verdict": "ported", "to": ["state:M-wall-hint-interview", "state:M-wall-hint-prologue"]},
    "interview:web_ticker": {"verdict": "ported", "to": ["tests/test_parity_test_port.py::test_good_list"]},
}


def check(entries):
    return test_port.check(entries, modules=MODULES, scenarios=SCEN, states=STATES, repo=REPO)


def test_good_list():
    assert check(GOOD) == set()


def broken(fn):
    def make():
        e = copy.deepcopy(GOOD)
        fn(e)
        return e
    return make


CASES = [
    ("T-complete", broken(lambda e: e.pop("hub_config"))),
    ("T-one-verdict", broken(lambda e: e["hub_pass_turn"].update(verdict="covered"))),
    ("T-target-exists", broken(lambda e: e["hub_pass_turn"].update(to=["scenario:nope"]))),
    ("T-reason", broken(lambda e: e["hub_config"].update(reason=" "))),
]


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert check(make()) == {rule}


def test_unknown_module_is_not_complete():
    e = dict(GOOD, not_in_list={"verdict": "not-applicable", "reason": "x"})
    assert check(e) == {"T-complete"}


def test_missing_node_id_is_reported():
    e = copy.deepcopy(GOOD)
    e["interview:web_ticker"]["to"] = ["tests/test_parity_test_port.py::no_such_test"]
    assert check(e) == {"T-target-exists"}


def test_a_state_target_must_be_expected():
    e = copy.deepcopy(GOOD)
    e["wall_hint_timer"]["to"] = ["state:M-wall-nope"]
    assert check(e) == {"T-target-exists"}


def test_draft_ports_pinned_modules_to_their_states_and_leaves_the_rest_unclassified():
    doc = {"rows": [{"id": "M-wall-hint-interview", "pinned_by": ["wall_hint_timer"]}]}
    entries = test_port.parse(test_port.draft(doc, {"wall_hint_timer", "hub_config", "interview:web_ticker"}))
    assert entries["wall_hint_timer"] == {"verdict": "ported", "to": ["state:M-wall-hint-interview"]}
    assert entries["hub_config"]["verdict"] == "unclassified"
    assert entries["interview:web_ticker"]["verdict"] == "unclassified"


def test_the_committed_list_is_complete_and_valid():
    pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")
    from tools.parity import scenario
    doc, scens = matrix.load(), scenario.load_all()
    got = test_port.check(test_port.load(), modules=matrix.read_modules(), scenarios={s.id for s in scens},
                          states=test_port.expected_states(doc, scens), repo=REPO)
    assert got == set()


def test_the_seven_absent_modules_are_not_applicable():
    e = test_port.load()
    absent = {"hub_config", "hub_feedback_keywords_reset", "wall_q8_cross_table_merge", "wall_q8_open_page_sync",
              "wall_term_growth_367", "workshop_hub_echo_pairs", "workshop_login_line_gate_browser"}
    assert {n for n in absent if e[n] == {"verdict": "not-applicable",
                                          "reason": "module absent at the original commit"}} == absent
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_parity_test_port.py`
Expected: collection error (`cannot import name 'test_port'`).

- [ ] **Step 3: Write the implementation**

```python
# tools/parity/test_port.py
"""The test-port list (ADR 0035 rule 7): every original test module is ported or not applicable."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SCHEMA = "cothinker-parity-test-port/1"
VERDICTS = ("ported", "not-applicable")
TEST_PORT = Path(__file__).resolve().parents[2] / "docs" / "parity" / "test-port.toml"
_NODE = re.compile(r"^(tests/[A-Za-z0-9_/]+\.py)::([A-Za-z_][A-Za-z0-9_]*)$")


def parse(text: str) -> dict[str, dict]:
    doc = tomllib.loads(text)
    out = {name: dict(e) for name, e in doc.get("workshop", {}).items()}
    out.update({f"interview:{name}": dict(e) for name, e in doc.get("interview", {}).items()})
    return out


def load(path: Path = TEST_PORT) -> dict[str, dict]:
    return parse(Path(path).read_text(encoding="utf-8"))


def expected_states(doc: dict, scenarios) -> set[str]:
    live = {r["id"] for r in doc["rows"] if not r.get("retired")}
    return live & {rid for s in scenarios for st in s.steps for ids in st.expect.values() for rid in ids}


def _target_ok(t: str, scenarios: set[str], states: set[str], repo: Path) -> bool:
    if t.startswith("scenario:"):
        return t.split(":", 1)[1] in scenarios
    if t.startswith("state:"):
        return t.split(":", 1)[1] in states
    m = _NODE.match(t)
    if not m or not (repo / m.group(1)).is_file():
        return False
    return f"def {m.group(2)}(" in (repo / m.group(1)).read_text(encoding="utf-8")


def check(entries: dict, *, modules: set[str], scenarios: set[str], states: set[str], repo: Path) -> set[str]:
    failed: set[str] = set()
    if set(entries) != set(modules):
        failed.add("T-complete")
    for e in entries.values():
        v = e.get("verdict")
        if v not in VERDICTS or "rows" in e or (v == "ported" and "reason" in e) or (v == "not-applicable" and "to" in e):
            failed.add("T-one-verdict")
            continue
        if v == "ported" and (not e.get("to") or not all(_target_ok(t, scenarios, states, repo) for t in e["to"])):
            failed.add("T-target-exists")
        if v == "not-applicable" and not str(e.get("reason", "")).strip():
            failed.add("T-reason")
    return failed


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def draft(doc: dict, modules: set[str]) -> str:
    pins: dict[str, list[str]] = {}
    for r in doc["rows"]:
        for m in r.get("pinned_by", []):
            pins.setdefault(m, []).append(r["id"])
    lines = [f'schema = "{SCHEMA}"', ""]
    for name in sorted(modules, key=lambda n: (n.startswith("interview:"), n)):
        section, _, bare = name.rpartition(":")
        lines.append(f"[{section or 'workshop'}.{bare}]")
        if name in pins:
            lines += ['verdict = "ported"', "to = [" + ", ".join(_q("state:" + r) for r in pins[name]) + "]"]
        else:
            lines.append('verdict = "unclassified"')
        lines.append("")
    return "\n".join(lines)


def render_md(entries: dict) -> str:
    out = ["# Test-port list", "", "Generated from `docs/parity/test-port.toml`; do not edit by hand.", "",
           "| module | verdict | where |", "|---|---|---|"]
    for name in sorted(entries, key=lambda n: (n.startswith("interview:"), n)):
        e = entries[name]
        where = ", ".join(e.get("to", [])) or e.get("reason", "")
        out.append(f"| `{name}` | {e['verdict']} | {where} |")
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in VERDICTS}
    out += ["", "Totals: " + ", ".join(f"{v} {n}" for v, n in counts.items()), ""]
    return "\n".join(out)
```

```python
# tools/parity/__main__.py (added)
def _test_port_check(argv: list[str]) -> int:
    from tools.parity import scenario, test_port
    doc, scens = matrix.load(), scenario.load_all()
    entries = test_port.load()
    failed = test_port.check(entries, modules=matrix.read_modules(), scenarios={s.id for s in scens},
                             states=test_port.expected_states(doc, scens), repo=Path(__file__).resolve().parents[2])
    for rule in sorted(failed):
        print(f"FAIL {rule}")
    if failed:
        return 1
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in test_port.VERDICTS}
    print(f"test-port ok: {len(entries)} modules, " + ", ".join(f"{v} {n}" for v, n in counts.items()))
    return 0


def _test_port_draft(argv: list[str]) -> int:
    from tools.parity import test_port
    print(test_port.draft(matrix.load(), matrix.read_modules()))
    return 0


def _test_port_md(argv: list[str]) -> int:
    from tools.parity import test_port
    target = test_port.TEST_PORT.with_suffix(".md")
    target.write_text(test_port.render_md(test_port.load()), encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS["test-port-check"] = _test_port_check
SUBCOMMANDS["test-port-draft"] = _test_port_draft
SUBCOMMANDS["test-port-md"] = _test_port_md
```

- [ ] **Step 4: Run the unit tests (the two tests on the committed list still fail)**

Run: `python3 -m pytest -q tests/test_parity_test_port.py -k "not committed and not seven"`
Expected: `9 passed, 2 deselected`

Mutants (by hand, revert each): drop one rule's `failed.add(...)` and only that rule's `test_each_rule_fails_alone[...]` case fails.

- [ ] **Step 5: Commit**

```bash
git add tools/parity/test_port.py tools/parity/__main__.py tests/test_parity_test_port.py
git commit -s -m "feat(parity): test-port list format and rules" -m "Reason: issue #384 (Parity harness: run the same workshop scenarios against the original build and the port, and diff behaviour)"
```

### Task C3 with correction C3-a

- [ ] **C3:** execute P Task C3, with correction C3-a.

**C3-a.** The input list is the committed `docs/parity/original-test-modules.txt`: 259 workshop and 47 interview modules, 306 in all. There is no other list. Apply these changes to P Task C3:

- Step 1: the draft now gives `ported` with `to = ["state:…"]` for modules pinned by a declared state, not `covered`.
- Step 2: replace the two table rows for `covered` and for scenario behaviour with these:

| the module ... | verdict | fields |
|---|---|---|
| checks a visible state a declared state describes (fact value or `trigger`) | `ported` | `to = ["state:<id>", …]`; the state must be expected by some scenario step (else add the `expect`) |
| checks a behaviour across steps (an order of events, a timeout, a reconnect) that a scenario performs | `ported` | `to = ["scenario:<id>"]`: a hand-written file, a listed `name`, or a generated `g.…` id from `python3 -m tools.parity scenarios inscribe workshop` |

- The fallback adds a missing state to the surface manifest (`surfaces/<surface>/surface.toml`, `[views.<view>] states`), not to `docs/parity/matrix/<surface>.toml`.
- Step 3 expects `test-port ok: 306 modules, ported <p>, not-applicable <n>` with p + n = 306 and n ≥ 7, and `11 passed` for `tests/test_parity_test_port.py`.
- The commit adds the touched `surface.toml` files instead of `docs/parity/matrix/<surface>.toml`.

### Task H1: hygiene and the pull request (replaces P Tasks B17 and C4)

- [ ] **Step 1: Forbidden patterns**

Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve' -- tools/parity docs/parity docs/testing.md docs/surface-contract.md templates/inscribe/level3.toml 'surfaces/*/surface.toml' 'tests/test_parity_*.py'`
Expected: no output.

- [ ] **Step 2: Publish check and secrets**

Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0.

Run: `detect-secrets-hook --baseline .secrets.baseline docs/parity/baselines/inscribe-workshop/snapshot.jsonl docs/parity/baselines/inscribe-production/snapshot.jsonl`
Expected: exit 0.

- [ ] **Step 3: Full suite and both level-3 checks**

Run: `python3 -m pytest -q`
Expected: no failures. Browser tests skip only where Chromium is missing.

Run: `cd stt && python3 -m pytest -q` only if the branch touched `stt/` (it should not: `git diff --name-only origin/main... -- stt` prints nothing).

Run: `python3 -m tools.parity check inscribe workshop --out parity-out/final-ws` and the same for `production`.
Expected: exit 0 for both, and the summary `diff: 0 rows, 0 accepted, 0 unaccepted, 0 info`.

Run: `python3 -m tools.parity accept 383 --out parity-out/accept-383`
Expected: the last line starts with `accept 383: conform`. Record the `CONFORM` count: it is #383's work list. Do the same for 382 and 381.

- [ ] **Step 4: The PR**

Title: `Parity harness: declared variants, generated level-3 scenarios, baselines and the test-port list (part of #384)`.

The body states:

- what each command does (`scenarios`, `run`, `diff`, `check`, `baseline-promote`, `conform`, `accept`, `coverage`, `reproduce`, `test-port-check`), with exit codes;
- that states and variants now live in the surface manifests;
- the measured run times;
- the `test-port ok: …` totals line;
- the three `accept <chain>: conform …` lines;
- the tolerance table T1..T5;
- the sentence "The original target is a private plugin; without it, `run --target original` exits 2 with `plugin not found` and the public tests skip.";
- the sentence "The recorded-run comparison and the original baselines run in the private instance repository."

It ends with `Refs #384`, never `Closes #384`.

The calling shell pushes the branch and opens the PR as a draft. Agents do not push.

---

# Part C-private: the original targets (the private instance repository)

Every P "Part C-private" rule holds: nothing from this part is committed publicly, pushed or opened as a PR by an agent, and no private name or path enters a public file.

**Base.** Start with `git switch -c parity-original-target f37cab2`. `f37cab2` is the private repository's rig v2 head, 14 commits ahead of its main and not merged there. It contains the sibling rig line as an ancestor (5 commits ahead of it), and the 2026-12-09 rig line numbers (`go_to` at `drive.py:180`, `_run_sequence` at `:794`, `BehaviourLog` at `common.py:264`) match it exactly. The private repository's main has an older rig, so do not branch from it.

**Environment** (in addition to P's):

- Set both rig variables explicitly. The variables are named in the rig's bootstrap module, as `SHOW_ENV` and its sibling constant. The default worktree path baked into the rig no longer exists. Point them at a checkout of the original at `2da3bf02`; the rig's show tag resolves to that commit.
- `PARITY_PUBLIC_REPO` points at a public checkout with the public chain merged, or at its branch head.
- Before this part, the test command gives `109 passed` (the 109 test functions at `f37cab2`).

- [ ] **P1:** execute P Task P1, with this correction. The rig modules sit flat in `reference-rig/`, with no package directory under it. `rig._package_dir()` (P plan line 6955) finds nothing. Replace `_package_dir` and `package` with:

```python
# reference-rig/parity/rig.py (replaces _package_dir and package)
def package():
    """The rig's package, registered under its own name by the bootstrap module's install()."""
    global _pkg
    if _pkg is None:
        if str(RIG_DIR) not in sys.path:
            sys.path.insert(0, str(RIG_DIR))
        boot = importlib.import_module("show_bootstrap")
        boot.install()
        _pkg = importlib.import_module(boot.PACKAGE)
    return _pkg
```

`show_bootstrap` stands for the file stem of the rig module that defines `install()` and the package-name constant; use the real stem and constant name from the rig. Rename the first test to `test_rig_package_comes_from_the_bootstrap`, with the same assertion. Run and Expected as in P (`2 passed`).

- [ ] **P2:** execute P Task P2, with these corrections (rig at `f37cab2`):
  - `SeatPhones` methods take the table first: `connect(nn, seat)` at `seat_phone.py:156`, `allow_mic(nn, seat)` at `:167`, `set_mic(nn, seat, on)` at `:181`. `close()` at `:192` closes all phones and has no per-seat form. Add `close_seat(nn, seat)` to the rig with its own test in `reference-rig/tests/`, and use it for `leave` and `reconnect`.
  - Seat phones: use `cap.seat_phones` once the sequence has made them (`drive.py:216`, set at `:831`), or create `SeatPhones(room.hub.port, stack.tokens)` as `drive.py:831` does. `Stack` has no `seat_phones`.
  - STT servers: `stack.stt` (`stack.py:192`, set at `:219`), not `stack.stt_servers`. Add `drop(nn)` and `restore(nn)` to `ReactiveSttServers` (`fake_stt.py:192`), with a test. Use the synchronous `ReactiveSttServers.say(nn, text, **kw)` (`:215`), not the async `ReactiveStt.say`.
  - Macros are `Conductor` methods: `q3_round` (`conductor.py:221`), `q5_discussion` (`:295`) and `q8_feedback` (`:311`). They are not `drive.run_sequence` helpers. The conductor is created at cue 3 inside `_run_sequence`; create it the same way in the target. `release-accept`, `release-withdraw`, `feedback-record`, `feedback-upload-fail`, `floor-*`, `room-projection` and `interview-on` map to the original's own operator paths where one exists; otherwise `UnsupportedAction("macro_<name>")`.
  - `Capturer` has no `views()`, `phone_page`, `last_turn` or `frames_since`, and `pages` is a dict attribute (`drive.py:~209`). `open_phone(seat)` (`:304`) takes no init script. Add thin methods and an `init_script` parameter, each with a test.
  - `render_all.make_run` does not exist. Use `out / "run"`, as `render_all.py:95` does.
  - The public `probes.PHONE_JS` now calls `micButton(last, {seatMode: true})` (public B10-a). An extra argument is harmless to the original's one-argument function.

- [ ] **P3:** execute P Task P3, with these corrections:
  - **Step 0 (new): record the reference run.** No recorded run is on disk any more. Run the rig's own full run once, as its README documents in the `behaviour.jsonl` section, into the private output area. Write the file's `sha256sum` line to `reference-rig/parity/recorded-run.sha256` (committed, private), and set `PARITY_RECORDED_RUN` to that output directory. Then print the counts:
    Run: `python3.11 -c "import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(dict.fromkeys(x['checkpoint'] for x in r)), len(r))" <recorded run>/behaviour.jsonl`
    Expected: two numbers `<c> <r>`. The earlier recording measured `63 871`. Use the numbers printed here in every later Expected line.
  - The 63 checkpoint names: the rig's `drive.checkpoint_names()` (`drive.py:787`) returns only the 16 literal names, because the rest are f-strings. Take the names from the recording, as P Task P3 Step 1's command already does. Expected: `True <c>`.
  - Smoke test: replace the last assertion with `assert lines[-2].startswith("reproduce: 4/") and ", 92/" in lines[-2]`. The prefix `0`..`0b` is the measured part, and its total depends on the new recording.
  - Step 4 Expected: `reproduce: <c>/<c> checkpoints, <r>/<r> rows equal`, then the tolerance line T1..T5.

- [ ] **P4:** execute P Task P4, with one correction. The public `probes.GROUP_JS`, `MONITOR_JS` and `TICKER_JS` now read the port's DOM (public B12-b). `InterviewTarget` therefore uses its own probes in `reference-rig/parity/interview_target.py`, written against the original's DOM (`web_vereint.py:2609-2652`, `web.py:2398-2405`, `:2413`, `:2550-2627`, `:2768`, `:2790`). `InterviewExtractor` maps them to the same facts.

- [ ] **P5:** execute P Task P5, with these corrections:
  - Step 1: `python3.11 -m tools.parity run --target original --plugin <private>/reference-rig/parity --template inscribe --format workshop --out <private>/out/parity/original-workshop`. Expected: `run original: 41 scenario(s), <s> steps, <t> s, exit 0`. Run the same for `--target original-interview --format production`. Expected: `run original-interview: 4 scenario(s), …`. A failed step on the original is a defect of the original target. Fix it in P2; it is never accepted.
  - Step 2: the same with `--target port` and `--target port-production`.
  - Step 3: `python3.11 -m tools.parity diff <private>/out/parity/original-workshop/original <private>/out/parity/port-workshop/port --against original --out <private>/out/parity/report-workshop --full --private <private>/out/parity/report-workshop-private`. Expected: last line `diff: <n> rows, 0 accepted, <u> unaccepted, <i> info`, exit 1.
  - Step 3b (new; ADR 0035 rule 7): make the original's recording the first baseline of the port. Run `python3.11 -m tools.parity baseline-promote <private>/out/parity/original-workshop/original --to <private>/baselines/original-inscribe-workshop --against original`. Expected: `promoted: …`. Do the same for production. These baselines live only in the private instance repository.
  - Step 5: the maintainer attaches the two public `report.md`, the P3 reproduce output and `docs/parity/test-port.md` to #384, then closes #384.

---

# Chain split

| # | title | size | repository | depends on | test command |
|---|---|---|---|---|---|
| 1 | Surface manifests, declared variants, pairwise generator (M1, V1, G1) | M | public, branch `384-parity-harness-parts-b-and-c-level-3-sce` | — | `python3 -m pytest -q tests/test_parity_manifests.py tests/test_parity_variants.py tests/test_parity_generate.py tests/test_parity_matrix.py` and `python3 -m tools.parity matrix-check` |
| 2 | Runner core (B1..B6, G2, R1) | M | public, same branch | 1 | `python3 -m pytest -q tests/test_parity_scenario.py tests/test_parity_rows.py tests/test_parity_plugins.py tests/test_parity_netguard.py tests/test_parity_extract.py tests/test_parity_runner.py tests/test_parity_generated_scenarios.py` |
| 3 | Fakes and port targets (B7..B12 with corrections) | L | public, same branch | 2 | `python3 -m pytest -q tests/test_parity_mic_shim.py tests/test_parity_scripted_stt.py tests/test_parity_port_seat.py tests/test_parity_extract_port.py tests/test_parity_port_target.py tests/test_parity_port_production.py` |
| 4 | Diff, report, scenarios, coverage, chain acceptance, baselines (B13, B14, S1, B16, D1, L1, T1) | L | public, same branch | 3 | `python3 -m pytest -q tests/test_parity_diff.py tests/test_parity_report.py tests/test_parity_coverage.py tests/test_parity_accept.py tests/test_parity_baseline.py tests/test_parity_baselines_committed.py`, `python3 -m tools.parity coverage`, `python3 -m tools.parity check inscribe workshop --out parity-out/c` |
| 5 | Recorded-run check and test-port list (C1, C2, C3), hygiene and PR (H1) | M | public, same branch | 4 | `python3 -m pytest -q tests/test_parity_reproduce.py tests/test_parity_test_port.py` and `python3 -m tools.parity test-port-check`; then `python3 -m pytest -q` |
| 6 | Original workshop target over rig v2 (P1, P2) | L | the private instance repository, branch `parity-original-target` from `f37cab2` | public 4 | `python3.11 -m pytest -q reference-rig/tests` (rig variables, `PARITY_PUBLIC_REPO`, `PARITY_ORIGINAL_WORKSHOP_TREE`) |
| 7 | Reference recording and its reproduction (P3) | M | private, same branch | public 5, 6 | the P3 smoke test plus `reproduce` → `<c>/<c> checkpoints, <r>/<r> rows equal` |
| 8 | Interview-theater original target (P4) | M | private, same branch | public 4, 6 | `python3.11 -m pytest -q reference-rig/tests` (plus `PARITY_ORIGINAL_INTERVIEW_TREE`) |
| 9 | Original snapshots, first original baselines, first reports (P5) | S | private (outputs and baselines) | 7, 8 | the P5 `run`, `diff --against original` and `baseline-promote` commands |

Rows 1 to 5 are one public PR (`Refs #384`). Rows 2 to 4 are its review slices. They are public; rows 6 to 9 are private. Each port chain (#381, #382, #383, #358, #359) needs only row 4 to start. It uses `python3 -m tools.parity accept <chain> --out <dir>` for conform and `check` for regressions against the public baseline. It gets the diff against the original once row 9 exists. A chain that changes the port's behaviour changes the public baseline in its own PR, by hand acceptance plus `baseline-promote` (`docs/testing.md`, "Accept a difference").

---

# Replay (2026-12-11)

The NEW manifest-move task (M1) and the NEW pairwise-generator task (G1, with its declarations from V1) were applied verbatim in a detached scratch worktree of `origin/main` at `62af6e05`. Their Run commands were then executed. The scratch worktree was removed afterwards.

| command | outcome |
|---|---|
| M1 Step 4 `pytest tests/test_parity_manifests.py` (loader changed, files not yet moved) | `4 failed` |
| M1 Step 5 move script | no output; 11 matrix files removed, 5 manifests written |
| M1 Step 6 `matrix-md` | `wrote state-matrix.md`; the diff is only the header sentence |
| M1 Step 7 JSON before/after | `True` |
| M1 Step 7 `matrix-check` | `matrix ok: 202 rows, 106 facts, 33 events, 11 surfaces` |
| M1 Step 7 `matrix-md --check` | `matrix-md: up to date` |
| M1 Step 7 pytest (5 files) | `58 passed, 2 skipped` |
| V1 tests before the declarations | `2 failed, 7 passed` with the first draft, whose V-values mutant broke more than one rule; the mutant was corrected to the form above, leaving only `test_the_adr_examples_are_declared` (`KeyError: 'people'`) failing |
| V1 after the declarations | `9 passed`. The replay caught a variant named with `_` (rule `V-values`); it is `floor-toggle` above |
| G1 + V1 tests with `allpairspy` 2.5.1 | `22 passed` (the determinism test compares PYTHONHASHSEED 1, 2, 3) |
| G1 + V1 tests without `allpairspy` | `9 passed, 1 skipped` |
| `scenarios inscribe workshop` | `scenarios inscribe-workshop: 31 (9 named listed), 448 steps` |
| `scenarios inscribe workshop --listed-only` | `scenarios inscribe-workshop: 11 (9 named listed), 136 steps` |
| `scenarios inscribe production` | `scenarios inscribe-production: 2 (0 named listed), 5 steps` |
| surface suites with the new manifests (`surfaces/{guest_view,feedback_recorder,external_display,inscribe_workshop,inscribe_production}`, `tests/test_external_display.py`, `tests/test_inscribe_production_format.py`, `tests/test_public_text_hygiene.py`) | `696 passed` |
| extra: G2 with P Task B1's `scenario.py` copied verbatim from the P plan | `4 passed`: every generated scenario and every declared value passes the B1 scenario rules |

---

# Final task: hygiene of this plan's own branch

- [ ] **Step 1:** Run: `git grep -nE 't_[0-9a-f]{8}|/m[n]t/|/h[o]me/|fac[t]ory|arch[i]ve|[Ss]ofia' -- docs/superpowers/specs/2026-12-11-* docs/superpowers/plans/2026-12-11-*`
Expected: no output.
- [ ] **Step 2:** Run: `detect-secrets-hook --baseline .secrets.baseline docs/superpowers/specs/2026-12-11-parity-harness-adr0035-delta.md docs/superpowers/plans/2026-12-11-parity-harness-parts-b-c.md`
Expected: exit 0.
- [ ] **Step 3:** Run: `python3 tools/publish_check.py --repo . --public-only`
Expected: exit 0.
