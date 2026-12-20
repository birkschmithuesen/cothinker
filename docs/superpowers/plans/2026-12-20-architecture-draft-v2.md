# Architecture draft_v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the repository towards architecture draft_v2. One kernel
carries every connection. Plugins declare their inputs and outputs and never
call each other. The meeting glossary is the first plugin. Around the move
come a drift audit, a development glossary with a vocabulary lint, ADR 0038,
a safety net of characterization tests, and parked refactor chains.

**Architecture:** Design spec:
[`docs/superpowers/specs/2026-12-20-architecture-draft-v2-design.md`](../specs/2026-12-20-architecture-draft-v2-design.md).
Numbers:
[`docs/superpowers/specs/2026-12-20-architecture-draft-v2-measurements.md`](../specs/2026-12-20-architecture-draft-v2-measurements.md)
(M1–M5). Draft_v2 sharpens `docs/architecture/target.md` rather than
replacing it. The plan therefore covers only the delta Δ1–Δ8 (spec §2).
Every work package (WP) is one GitHub issue and one pull request.

**Tech Stack:**
- Python 3.11, stdlib-first (`tomllib`, `ast`, `re`, `subprocess`)
- pytest (`python3 -m pytest -q`)
- Vale (a pinned release binary in CI) for the prose vocabulary lint
- the existing harnesses: `tests/consumer_harness.py`, `tests/fake_worker.py`,
  `tests/fake_openai.py`, `tests/fixtures/reflect*.jsonl`

## Global Constraints

- **Public repository rules** (AGENTS.md 2, 5, 7, 8). They apply to every
  text a WP drafts: issue bodies, PR bodies, docs and commit messages.
  - Write in English.
  - No internal task ids, no tool, factory or workflow words.
  - Name no person other than the maintainer, and no real event or
    deployment.
- **Commits.** Author and committer are `Robo
  <8000653+birkschmithuesen@users.noreply.github.com>` (FACTORY.yaml). Use
  `git commit -s` so every commit carries `Signed-off-by:` with that
  identity. Add no `Co-Authored-By:` trailer that names a real mailbox.
- **One PR per WP.** Open the PR as a draft and put `Closes #<issue>` in its
  body. Every issue gets the label `from:robo` and the assignee
  `birkschmithuesen`.
- **Suite command for coder WPs:** `python3 -m pytest -q`. A WP that changes
  anything under `stt/` also runs `cd stt && python -m pytest -q`
  (AGENTS.md 12).
- **UI changes** take colour, type and spacing only from
  `surfaces/design/tokens.yaml` (AGENTS.md 11).
- **Merge rule D3.** These WPs may merge before ADR 0038: W1, W1f, W2, G1–G4
  and S1–S3. These may not: A1 itself, anything that touches `docs/adr/`,
  and every R-* WP.
- **Merge rule D2.** The ADR 0038 PR is never merged by an agent.
- **Migration rule D4.** No WP removes an old path before that path's
  equivalence test is green.
- **Method D5.** Freeze, then write characterization tests, then split in
  small steps with small diffs.
- **Two glossaries (D6).** The meeting glossary is a runtime plugin. The
  development glossary is `docs/glossary.md`. They are never one file.
- **ADR number.** 0038, unless it is taken when A1 runs. Re-check with
  `ls docs/adr` and `gh pr list --state open --json number,title,files`.
- **`ANNAHME:`** marks a fact this plan could not verify. The step that
  depends on it checks it first.

---

## Order, dependencies, hot spots

```
                 ┌── W1 ──► W1f (n small doc PRs)
 (parallel, all  ├── W2 (#94)
  before ADR)    ├── G1 ──► G2 ──► G3
                 │           └───► G4 (closes #365)
                 ├── S1
                 ├── S2
                 └── G1 ──► S3
 A1 (ADR 0038, proposed; needs S1 numbers + M3 table) ── maintainer merges ──►
   R-g (rename + shim, lint → fail) ──► R-a ──► R-b ──► R-c ──► R-d
                                                         └──► R-e ──► R-f
```

| WP | Before ADR? | Depends on | Size | Hot-spot files (serialise on these) |
|---|---|---|---|---|
| W1 Drift audit report | yes | — | L | `docs/architecture/*.md` |
| W1f Doc-fix PRs | yes | W1 | S each | the doc each one fixes |
| W2 Diagram names + stale PNG (#94) | yes | — | S | `docs/architecture/blocks-inventory.{html,png,md}`, `arch-en-v3.*` |
| G1 Plugin manifests + check (a) | yes | — | M | `blocks/*/block.toml` (new), `shared/block_registry.py` (read only) |
| G2 Glossary + generator + check (b) | yes | G1 | M | `docs/glossary.md`, `tools/glossary.py` |
| G3 Vocabulary lint (c), warn-only | yes | G2 | S | `.github/workflows/tests.yml`, `.vale.ini` |
| G4 UI terms + README link (closes #365) | yes | G2 | S | `README.md`, `docs/glossary.md` |
| D1 "How a meeting is processed" page (#366) | yes | G3, W1, W2 | S | `README.md`, `docs/how-it-works.md` |
| S1 Characterization: fan-out and model requests | yes | — | M | `tests/consumer_harness.py` |
| S2 Characterization: stage state and writer guard | yes | — | M | `tests/` only |
| S3 Block → plugin slot table | yes | G1 | S | `docs/architecture/blocks-inventory.md`, `docs/architecture/inventory_check.py` |
| A1 ADR 0038 proposal | **no** (it *is* the ADR) | S1, M3 | S | `docs/adr/0038-*.md`, `docs/adr/README.md` |
| R-g Rename codemod + shim | no | A1 merged, G3 | L | everything; **no other R-* PR open** |
| R-a Declared ports in `Kernel` | no | R-g, S1, S2, S3 | L | `shared/kernel.py`, `shared/session_runtime.py` |
| R-b Meeting glossary plugin | no | R-a | M | `plugins/glossary/`, `templates/reflect/template.toml` |
| R-c Summary + to-do on the contract, AI-need dedup | no | R-b | L | `gateway/consumer.py`, `plugins/condense`, `plugins/decisions_tasks_questions` |
| R-d Task distributor + side-effect tools | no | R-c | M | `plugins/task_distributor/` (new), `shared/kernel.py` |
| R-e Remove the `StageState` multi-writer | no | R-c, S2 | L | `gateway/call_lane.py`, `gateway/stage_surface.py`, `gateway/consumer.py`, `plugins/decisions_tasks_questions/policy_runner.py` |
| R-f Delete the old fan-out path | no | R-c, R-e | M | `gateway/consumer.py`, `shared/kernel.py` |

Three groups of WPs share hot spots and must run one after another:

- `gateway/consumer.py`: S1 (test-only; it touches the harness),
  then R-c, R-e, R-f;
- `gateway/stage_surface.py` / `gateway/stage_state.py`: R-e;
- `shared/kernel.py`: R-g, R-a, R-d, R-f.

All WPs that may merge before the ADR are independent of each other, except
G1 → G2 → G3/G4 and G1 → S3.

**Reorder against the brief's list.** The rename (g) runs first after the
ADR instead of last (spec §10). Reason: the codemod touches 1170 `blocks/`
paths and 2430 identifiers (M3). It can only run while no other chain is
open. If it runs first, the kernel and the glossary plugin are written with
their canonical names from the start.

---

## WP W1: Drift audit report

**Before ADR:** yes · **Depends on:** — · **Size:** L · **Hot spots:** `docs/architecture/*.md`

**GitHub issue**

- Title: `Drift audit: check every factual claim in the docs against the code`
- Labels: `documentation`, `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > The architecture docs, READMEs and accepted ADRs name paths, modules,
  > commands, ports, environment variables, block names and API names.
  > Several of them no longer match the code. For example,
  > `docs/architecture/gap-analysis.md` still describes the `workshop/` tree,
  > which no longer exists, and `blocks-inventory.md` lists four blocks twice.
  > Nobody can tell which statements still hold.
  >
  > ## What
  > - A script, `tools/drift_audit.py`, extracts every checkable claim from
  >   AGENTS.md, README.md, `docs/architecture.md`, `docs/architecture/*.md`,
  >   `docs/*-format.md`, every `*/README.md` (except vendored code) and
  >   every accepted ADR. It verifies each claim mechanically where it can.
  > - Prose claims are judged by hand in a table:
  >   `claim | source file:line | code evidence | verdict`. The verdict is
  >   TRUE, FALSE, STALE or UNVERIFIABLE.
  > - The report goes to `docs/architecture/drift-audit-2026-12.md`, with
  >   the counts: claims checked, false, stale, fixed.
  > - One follow-up issue per FALSE/STALE cluster. Pure doc errors are fixed
  >   in small follow-up PRs. Code-side discrepancies stay issues.
  >
  > ## Acceptance
  > - `python3 -m pytest -q tests/test_drift_audit.py` passes.
  > - `python3 tools/drift_audit.py extract | python3 tools/drift_audit.py verify -`
  >   ends with a summary line `claims: N  true: T  false: F  stale: S  unverifiable: U`,
  >   with N ≥ 2500.
  > - The report exists and its counts line matches the script's summary.
  > - Every FALSE/STALE cluster has an issue, linked in the report.

**Files**
- Create: `tools/drift_audit.py`
- Create: `tests/test_drift_audit.py`
- Create: `docs/architecture/drift-audit-2026-12.md` (generated, plus a hand-judged section)
- Create: `docs/architecture/drift-audit-2026-12.judged.md` (hand-written table, merged into the report by `report`)
- Modify: `tools/README.md` (one line naming the new tool)

**Interfaces**
- Consumes: the source rules and regexes of the M5 probe (`docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m5-claims.py.txt`). Copy them over and promote them into the tool.
- Produces:
  - `extract(root: Path, sources: list[str] | None = None) -> list[Claim]`
  - `verify(claims: list[Claim], root: Path) -> list[Claim]`
  - `report(claims: list[Claim], judged_md: str) -> str`
  - CLI: `python3 tools/drift_audit.py {extract,verify,report} ...` (stdin `-` allowed)
  - `Claim`: `@dataclass(frozen=True) Claim(id: str, source: str, line: int, kind: str, text: str, value: str, verdict: str = "", evidence: str = "")`
  - `kind` is one of `path module command port env block symbol prose`
  - `verdict` is one of `TRUE FALSE STALE UNVERIFIABLE`

### Task W1.1: Extraction and mechanical verification

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_drift_audit.py
"""Level-1 tests for tools/drift_audit.py on a throw-away git repo (no network)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import drift_audit as da  # noqa: E402


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return tmp_path


def test_path_claims_resolve_from_root_and_from_the_source_dir(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "See `pkg/mod.py` and `pkg/gone.py`.\n",
        "pkg/README.md": "Local: `mod.py`.\n",
        "pkg/mod.py": "X = 1\n",
    })
    claims = da.verify(da.extract(root), root)
    by_value = {(c.source, c.value): c.verdict for c in claims if c.kind == "path"}
    assert by_value[("README.md", "pkg/mod.py")] == "TRUE"
    assert by_value[("README.md", "pkg/gone.py")] in ("FALSE", "STALE")
    assert by_value[("pkg/README.md", "mod.py")] == "TRUE"


def test_stale_means_the_path_existed_in_history(tmp_path):
    root = _repo(tmp_path, {"README.md": "Old: `old/thing.py`.\n", "old/thing.py": "\n"})
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "a"], check=True, env=env)
    subprocess.run(["git", "-C", str(root), "rm", "-q", "old/thing.py"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "b"], check=True, env=env)
    [c] = [c for c in da.verify(da.extract(root), root) if c.value == "old/thing.py"]
    assert c.verdict == "STALE"


def test_symbol_claims_use_ast(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "Call `make_block()` from `pkg/mod.py`; `NoSuch()` does not exist.\n",
        "pkg/mod.py": "def make_block():\n    return 1\n",
    })
    verdicts = {c.value: c.verdict for c in da.verify(da.extract(root), root) if c.kind == "symbol"}
    assert verdicts["make_block"] == "TRUE"
    assert verdicts["NoSuch"] == "FALSE"


def test_commands_are_parsed_never_run(tmp_path):
    root = _repo(tmp_path, {"README.md": "```bash\npython3 tools/missing.py --x\nrm -rf /\n```\n"})
    cmds = [c for c in da.verify(da.extract(root), root) if c.kind == "command"]
    assert {c.value for c in cmds} == {"python3 tools/missing.py --x", "rm -rf /"}
    assert next(c for c in cmds if "missing" in c.value).verdict == "FALSE"
    assert next(c for c in cmds if c.value.startswith("rm")).verdict == "UNVERIFIABLE"


def test_only_accepted_adrs_are_sources(tmp_path):
    root = _repo(tmp_path, {
        "docs/adr/0001-a.md": "- **Status:** accepted\n`x/y.py`\n",
        "docs/adr/0002-b.md": "- **Status:** proposed\n`x/z.py`\n",
    })
    sources = {c.source for c in da.extract(root)}
    assert "docs/adr/0001-a.md" in sources
    assert "docs/adr/0002-b.md" not in sources
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `python3 -m pytest -q tests/test_drift_audit.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'tools.drift_audit'`

- [ ] **Step 3: Implement `tools/drift_audit.py`.**
  - Start from the M5 probe's `sources()`, `RX` and `path_resolves()`, and
    keep the M5 source rules unchanged.
  - Add the verifiers:
    - **path:** tracked → TRUE. Not tracked, but
      `git log --all --format=%h -1 -- <path>` prints a commit → STALE.
      Otherwise → FALSE. A bare name inside a table row resolves against the
      directory of the row's first full path.
    - **symbol:** collect every top-level `def`/`class`/assignment name of
      every tracked `.py` with `ast`. Found → TRUE, else FALSE.
    - **module:** turn the dotted name into a path (`a/b.py` or
      `a/b/__init__.py`). Exists → TRUE, else STALE/FALSE by the same
      history rule.
    - **env:** grep the tracked `.py`/`.sh`/`.yml`/`.yaml`/`.env.example`/`compose.yaml`
      files for the name. Found → TRUE, else FALSE.
    - **port:** grep `compose.yaml`, `deploy/` and `.py` for the number.
      Found → TRUE, else UNVERIFIABLE.
    - **block:** `blocks/<name>/` exists, or the id is in a `template.toml` →
      TRUE, else FALSE.
    - **command:** `shlex.split`. The first token is `python`/`python3` and
      the second a path → that path must be tracked (TRUE/FALSE). Any other
      command → UNVERIFIABLE. Never run anything.
    - **prose:** always UNVERIFIABLE.
  - CLI:
    - `extract` prints JSON lines.
    - `verify -` reads JSON lines from stdin, prints JSON lines, and ends
      with the summary line on **stderr**:
      `claims: N  true: T  false: F  stale: S  unverifiable: U`.
    - `report verdicts.jsonl judged.md` prints the report Markdown, built
      from: header, counts, a table per verdict for the mechanical kinds
      (grouped by source), the judged table pasted verbatim, and a
      "Clusters" list.

- [ ] **Step 4: Run the tests to see them pass**

Run: `python3 -m pytest -q tests/test_drift_audit.py`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add tools/drift_audit.py tests/test_drift_audit.py tools/README.md
git commit -s -m "feat(tools): drift audit extracts doc claims and verifies them against the code"
```

### Task W1.2: Run the audit, judge the prose, write the report

- [ ] **Step 1: Run the extraction on the real tree**

Run: `python3 tools/drift_audit.py extract > /tmp/claims.jsonl` and then
`python3 tools/drift_audit.py verify /tmp/claims.jsonl > /tmp/verdicts.jsonl`
Expected (stderr): `claims: N ...` with N between 2500 and 3200 (M5 measured
2837 candidates on `f1f270cad`).

- [ ] **Step 2: Judge the prose claims.**
  - Write `docs/architecture/drift-audit-2026-12.judged.md`, one row per
    prose claim, with the columns
    `claim | source file:line | code evidence | verdict`.
  - Cover at least: every sentence in `docs/architecture/target.md` §1–§9
    that states how the code behaves today; `README.md` "What happens
    where"; `AGENTS.md` rules that name files or commands; the "Decision"
    sections of accepted ADRs 0001, 0002, 0007, 0008, 0017, 0018, 0022 and
    0029.
  - Known seeds from the measurements:
    - `blocks-inventory.md:30` expects `89 source files` (real: 399) → STALE.
    - `blocks-inventory.md:36-38` says "`blocks/`, `templates/` and
      `surfaces/` do not exist yet" → STALE.
    - `blocks-inventory.md` has the duplicate rows `status line`,
      `minutes document`, `write text` and `graph` → FALSE.
    - `gap-analysis.md` as a whole describes the `workshop/` tree → STALE
      cluster.
    - `target.md:172-173` "the session host is the only writer of
      `buehne.json`" → TRUE (M2).
    - The README data-path table "cuts speech into blocks" → TRUE, but it
      uses the segment sense of "block" (M3).
- [ ] **Step 3: Generate the report.**

Run: `python3 tools/drift_audit.py report /tmp/verdicts.jsonl docs/architecture/drift-audit-2026-12.judged.md > docs/architecture/drift-audit-2026-12.md`
Expected: the file starts with `# Drift audit 2026-12`, and its counts line
equals the stderr summary of Step 1 plus the judged rows.

- [ ] **Step 4: File one issue per FALSE/STALE cluster.** A cluster is one
  source file, or one cause, e.g. "pre-port `workshop/` paths".
  - Command:
    `gh issue create --title "<doc>: <cluster>" --label documentation --label from:robo --assignee birkschmithuesen --body-file <file>`.
  - Each body lists the claims (file:line, verdict, evidence) and says
    whether it is a doc fix (a W1f PR) or a code-side issue.
  - Write each issue number into the report's "Clusters" list.
- [ ] **Step 5: Commit and open the draft PR**

```bash
git add docs/architecture/drift-audit-2026-12.md docs/architecture/drift-audit-2026-12.judged.md
git commit -s -m "docs(architecture): drift audit 2026-12 with per-claim verdicts and follow-up issues"
```

**Run/Expected (acceptance, replayable)**
- Run: `python3 -m pytest -q tests/test_drift_audit.py` → `5 passed`
- Run: `python3 tools/drift_audit.py extract | python3 tools/drift_audit.py verify - > /dev/null` → stderr `claims: N  true: T  false: F  stale: S  unverifiable: U`, N ≥ 2500

---

## WP W1f: Doc-fix PRs (one per FALSE/STALE doc cluster)

**Before ADR:** yes · **Depends on:** W1 · **Size:** S each · **Hot spots:** the one doc each PR fixes

Each PR fixes exactly one cluster issue from W1 and touches only that
documentation. It never touches `docs/adr/` (the accepted ADRs are
immutable; an ADR claim that is wrong becomes a code-side or new-ADR
issue).

- Issue: created in W1 Step 4 (its title is the PR's subject).
- PR body template:

  > Fixes the claims listed in #<n> in `<doc>`. Each changed line now
  > matches the code at `<commit>`; the drift audit's verify step reports 0
  > FALSE/STALE for this file.
  >
  > Closes #<n>

**Run/Expected (per PR)**
- Run: `python3 tools/drift_audit.py extract --sources <doc> | python3 tools/drift_audit.py verify - > /dev/null`
- Expected (stderr): `false: 0  stale: 0` for that source.
- Run: `python3 docs/architecture/inventory_check.py` → `OK`. This is needed
  when the fixed doc is `blocks-inventory.md`.

---

## WP W2: Architecture diagrams: event names and the stale PNG (#94)

**Before ADR:** yes · **Depends on:** — · **Size:** S · **Hot spots:** `docs/architecture/blocks-inventory.{html,png}`, `docs/architecture/arch-en-v3.{html,png}`, `docs/architecture/render_png.py`

**State found (measurements, "Other facts").**
- The root-cause rule of #94 is already merged: `tools/publish_check.py`
  `missing_image_sources` with `tests/test_publish_check_image_sources.py`
  (commit `e0b878dff`).
- `python3 tools/publish_check.py --tree docs/architecture --skip-detect-secrets`
  → `CLEAN: 0 hits, 2 lists`.
- What is left: `blocks-inventory.png` still shows the pre-port tree
  (`workshop/…` paths, `gateway/decide.py`, a release tag of a past
  production) and has to be regenerated from a corrected source. #94's
  visual check of both PNGs was never recorded.

**GitHub issue:** reuse #94. Update its body with the "State found"
paragraph above, so the issue stays the task description (AGENTS.md 2).

**Files**
- Modify: `docs/architecture/blocks-inventory.html` (current blocks from `blocks-inventory.md`, neutral names only)
- Regenerate: `docs/architecture/blocks-inventory.png`, `docs/architecture/arch-en-v3.png` (`python3 docs/architecture/render_png.py`)
- Modify: `docs/architecture/target.md` only if it still names an event (check with the publish check)
- Test: `tests/test_architecture_diagram_text.py` (new)

**Interfaces**
- Consumes: `tools/publish_check.py` `missing_image_sources(repo) -> list[str]`
- Produces: none (docs)

### Task W2.1: Pin "diagram text comes from current code"

- [ ] **Step 1: Write the failing test.** It checks that every repository
  path printed in the HTML source exists. The PNG is rendered from the
  source, so a stale source means a stale PNG.

```python
# tests/test_architecture_diagram_text.py
"""The diagram sources name only paths that exist (issue #94): the PNGs are
rendered from them, and the publish check scans the source, not the pixels."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["docs/architecture/blocks-inventory.html", "docs/architecture/arch-en-v3.html"]
PATH_RE = re.compile(r"\b((?:blocks|gateway|stage|shared|surfaces|templates|stt|workshop)/[\w./-]+\.py)\b")


def tracked() -> set[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True,
                         text=True, check=True).stdout
    return set(out.splitlines())


def test_every_path_in_a_diagram_source_exists():
    files = tracked()
    missing = {(src, p) for src in SOURCES
               for p in PATH_RE.findall((ROOT / src).read_text(encoding="utf-8"))
               if p not in files}
    assert not missing, sorted(missing)
```

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_architecture_diagram_text.py`
Expected: FAIL. The list includes `('docs/architecture/blocks-inventory.html', 'workshop/…')` entries.

- [ ] **Step 3: Rewrite `blocks-inventory.html`** from the current
  `blocks-inventory.md` "Blocks" table. Group by the same rows (Capture,
  Condense + write, Agent behaviour, …). Use one path per block, from
  `blocks/<folder>/`. Drop the release tag line and the "M/W/I/K" code-base
  badges, because there is one code base now. Then run
  `python3 docs/architecture/render_png.py`.
- [ ] **Step 4: Run the test and the publish check**

Run: `python3 -m pytest -q tests/test_architecture_diagram_text.py tests/test_publish_check_image_sources.py`
Expected: `passed` (all)
Run: `python3 tools/publish_check.py --tree docs/architecture --skip-detect-secrets`
Expected: `CLEAN: 0 hits, 2 lists`

- [ ] **Step 5: Visual check.** Open both PNGs and confirm that no event
  name, release tag or person name is visible. Put the result in the PR
  body, as one sentence per image.
- [ ] **Step 6: Commit**

```bash
git add docs/architecture/blocks-inventory.html docs/architecture/blocks-inventory.png docs/architecture/arch-en-v3.png tests/test_architecture_diagram_text.py
git commit -s -m "docs(architecture): regenerate the block inventory diagram from current code"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_architecture_diagram_text.py tests/test_publish_check_image_sources.py` → all passed
- `python3 tools/publish_check.py --tree docs/architecture --skip-detect-secrets` → `CLEAN: 0 hits, 2 lists`
- ANNAHME: the CI run with `--hmac ci-denylist.hmac` (needs the
  `COTHINKER_DENYLIST_KEY` secret) is clean too. Check this in the PR's
  `publish-check` job.

---

## WP G1: Plugin manifests (`block.toml`) and check (a)

**Before ADR:** yes · **Depends on:** — · **Size:** M · **Hot spots:** `blocks/*/block.toml` (41 new files)

**GitHub issue**

- Title: `Every block declares its name and a one-sentence description in a block.toml manifest`
- Labels: `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > A block's name and purpose are written only in its README prose. Nothing
  > machine-readable says what a block is called or what it does, so a
  > glossary or an overview has to be written and kept up to date by hand.
  > ADR 0035 (accepted) already names `block.toml` as the block manifest,
  > for declared states and variants, but no block has one yet.
  >
  > ## What
  > - `blocks/<folder>/block.toml` for all 41 blocks, with a `[block]`
  >   section: `name` (the template id), `title` (the human term),
  >   `description` (one sentence), `audience` (`user` or `developer`).
  > - A level-1 test fails when a block folder has no manifest, when a field
  >   is missing or empty, when `name` does not match the folder, or when the
  >   description is not one sentence.
  > - `docs/module-format.md` documents the manifest.
  >
  > `PROVENANCE.toml` stays as it is. It records imported prompt files, a
  > different concern.
  >
  > ## Acceptance
  > `python3 -m pytest -q tests/test_block_manifests.py` passes, and
  > `git ls-files "blocks/*/block.toml" | wc -l` prints 41.

**Files**
- Create: `blocks/<folder>/block.toml` × 41 (folder list: `python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m4-blocks.py.txt`, table section)
- Create: `shared/manifest.py`
- Create: `tests/test_block_manifests.py`
- Modify: `docs/module-format.md` (new section "`block.toml`")

**Interfaces**
- Produces (used by G2, S3, R-a and R-g):

```python
# shared/manifest.py
@dataclass(frozen=True)
class Manifest:
    folder: str          # "condense"
    name: str            # "condense" (template id; dashes)
    title: str           # "Condense"
    description: str     # one sentence
    audience: str        # "user" | "developer"
    raw: Mapping[str, object]   # the whole parsed TOML ([io], [ai], [tools], [states], ... later)

MANIFEST_FILES = ("block.toml",)          # R-g prepends "plugin.toml"
def load_manifest(folder: Path) -> Manifest: ...            # raises ManifestError
def load_all(root: Path, parent: str = "blocks") -> list[Manifest]: ...
def manifest_errors(root: Path, parent: str = "blocks") -> list[str]: ...  # "" -> ok
class ManifestError(ValueError): ...
```

### Task G1.1: Loader and check

- [ ] **Step 1: Write the failing test**

```python
# tests/test_block_manifests.py
"""ADR 0035 / glossary check (a): every block folder has a block.toml with
name, title, one-sentence description and audience; name matches the folder."""
from pathlib import Path

import pytest

from shared.manifest import ManifestError, load_manifest, manifest_errors

ROOT = Path(__file__).resolve().parents[1]


def test_every_block_folder_has_a_valid_manifest():
    assert manifest_errors(ROOT) == []


def _write(tmp_path, body):
    d = tmp_path / "blocks" / "my_block"
    d.mkdir(parents=True)
    (d / "__init__.py").write_text("", encoding="utf-8")
    (d / "block.toml").write_text(body, encoding="utf-8")
    return d


def test_name_must_match_the_folder(tmp_path):
    d = _write(tmp_path, '[block]\nname = "other"\ntitle = "X"\n'
                         'description = "Does one thing."\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="does not match folder"):
        load_manifest(d)


@pytest.mark.parametrize("desc", ["", "No full stop", "One. Two.", "x" * 199 + "."])
def test_description_is_one_short_sentence(tmp_path, desc):
    d = _write(tmp_path, f'[block]\nname = "my-block"\ntitle = "X"\n'
                         f'description = "{desc}"\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="description"):
        load_manifest(d)


def test_missing_manifest_is_reported(tmp_path):
    (tmp_path / "blocks" / "bare").mkdir(parents=True)
    (tmp_path / "blocks" / "bare" / "__init__.py").write_text("", encoding="utf-8")
    assert manifest_errors(tmp_path) == ["blocks/bare: no block.toml"]
```

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_block_manifests.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'shared.manifest'`

- [ ] **Step 3: Implement `shared/manifest.py`.**
  - Use stdlib only: `tomllib`, `dataclasses`, `re`.
  - Description rule: non-empty, ends with `.`, contains no other `. `
    (sentence end) before the final character, and is at most 200
    characters long.
  - `audience` must be in `{"user", "developer"}`.
  - The folder name with `_`→`-` must equal `name`.
  - `load_all` skips `__pycache__` and every name starting with `_`.
  - Add the copyright header in the style of `shared/blocks.py`.

- [ ] **Step 4: Write the 41 manifests.** For each folder, take `title` and
  `description` from the first sentence of its `README.md` (rewrite it into
  one sentence that a stranger can read). Use `audience = "user"` only for
  blocks whose output a participant sees by name in a UI (e.g. `timer`,
  `speaker_queue`, `live_transcript`, `meeting_chat`). Example:

```toml
# blocks/condense/block.toml
# CoThinker — block manifest (ADR 0035; glossary: docs/glossary.md is generated from this)
[block]
name = "condense"
title = "Condense"
description = "Turns the segments of one topic into a short text with verbatim quotes."
audience = "developer"
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `python3 -m pytest -q tests/test_block_manifests.py tests/test_components_have_tests.py tests/test_architecture_inventory.py`
Expected: all passed. `inventory_check.py` ignores `.toml` files, so the
inventory stays `OK`.

- [ ] **Step 6: Document the manifest in `docs/module-format.md`.** Add a
  section "`block.toml`" with the four fields and the rules from Step 3.
  Add a note that `[states]`/`[variants]` (ADR 0035) and the contract
  sections (ADR 0038, proposed) join the same file later.
- [ ] **Step 7: Commit**

```bash
git add shared/manifest.py tests/test_block_manifests.py blocks/*/block.toml docs/module-format.md
git commit -s -m "feat(blocks): block.toml manifest with name, title, description, audience for every block"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_block_manifests.py` → `7 passed`
- `git ls-files "blocks/*/block.toml"` → 41 lines

---

## WP G2: Development glossary, generator and check (b)

**Before ADR:** yes · **Depends on:** G1 · **Size:** M · **Hot spots:** `docs/glossary.md`, `tools/glossary.py`

**GitHub issue**

- Title: `Development glossary: one word per concept, with code references and a generated plugin section`
- Labels: `documentation`, `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > The same concept has several names across code, docs, ADRs and UI. For
  > example, "block" means both a working unit (`blocks/`) and a piece of
  > transcript (`gateway/segmenter.py` `Block`). "stage" means both the
  > meeting web view and a step of the speech pipeline. "glossary" already
  > names the correction stage's list of names. A new contributor cannot
  > tell which word to use.
  >
  > ## What
  > - `docs/glossary.md`: one row per concept, with the columns canonical
  >   term, definition (1-2 sentences), deprecated synonyms, implementing
  >   code (`path` or `path::Symbol`), and audience (user / developer).
  > - It uses today's terms, plus a "Proposed canonical" column for the
  >   renames that ADR 0038 will propose (e.g. block → plugin). The rename
  >   itself is a separate change after that ADR.
  > - The plugin section is generated from the `block.toml` manifests by
  >   `python3 tools/glossary.py generate`, never written by hand.
  > - A level-1 test checks that the generated section is up to date and
  >   that every code reference resolves (the file exists, and the symbol
  >   exists in that file).
  >
  > This glossary is about the project's vocabulary. It is not the meeting
  > glossary, which is a runtime feature that collects terms from a
  > meeting's content.
  >
  > ## Acceptance
  > `python3 -m pytest -q tests/test_glossary.py` passes, and
  > `python3 tools/glossary.py check` prints `glossary ok`.

**Files**
- Create: `docs/glossary.md`
- Create: `tools/glossary.py`
- Create: `tests/test_glossary.py`

**Interfaces**
- Consumes: `shared.manifest.load_all(root) -> list[Manifest]` (G1)
- Produces (used by G3, G4 and R-g):

```python
# tools/glossary.py
LINT_MODE = "warn"                    # R-g sets "fail"
GLOSSARY = Path("docs/glossary.md")
BEGIN = "<!-- BEGIN GENERATED: plugins (tools/glossary.py generate; do not edit) -->"
END = "<!-- END GENERATED: plugins -->"

@dataclass(frozen=True)
class Entry:
    section: str            # "user" | "developer"
    term: str
    definition: str
    deprecated: tuple[str, ...]
    code: tuple[str, ...]   # "path" or "path::Symbol"
    extra: tuple[str, ...]  # user: UI labels; developer: proposed canonical term(s)

def parse(text: str) -> list[Entry]: ...
def render_plugins(manifests: list[Manifest]) -> str: ...      # the table between BEGIN/END
def regenerate(text: str, manifests: list[Manifest]) -> str: ...
def code_ref_errors(entries: list[Entry], root: Path) -> list[str]: ...
def check(root: Path) -> list[str]: ...                       # [] -> ok
def main(argv: list[str] | None = None) -> int: ...           # generate | check | lint
```

### Task G2.1: Parser, generator, code-reference check

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_glossary.py
"""Glossary checks (a, b) and the generated plugin section (level 1, no network)."""
from pathlib import Path

from tools import glossary as g

ROOT = Path(__file__).resolve().parents[1]

SAMPLE = """# Glossary

## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| stage | The meeting web view. | Bühne, buehne | `stage/stage.py::stage_parts` | Stage |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| block host | Routes events to blocks. | event bus | `shared/blocks.py::BlockHost` | kernel |
| ghost | Not real. | — | `shared/blocks.py::NoSuchThing` | — |
"""


def test_parse_reads_both_sections():
    entries = g.parse(SAMPLE)
    assert [(e.section, e.term) for e in entries] == [
        ("user", "stage"), ("developer", "block host"), ("developer", "ghost")]
    assert entries[0].deprecated == ("Bühne", "buehne")
    assert entries[1].extra == ("kernel",)


def test_code_refs_must_resolve_file_and_symbol():
    errors = g.code_ref_errors(g.parse(SAMPLE), ROOT)
    assert errors == ["ghost: shared/blocks.py has no symbol NoSuchThing"]


def test_generated_section_is_idempotent():
    from shared.manifest import load_all
    text = (ROOT / "docs/glossary.md").read_text(encoding="utf-8")
    assert g.regenerate(text, load_all(ROOT)) == text


def test_repository_glossary_is_clean():
    assert g.check(ROOT) == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q tests/test_glossary.py`
Expected: FAIL, `ImportError` (no `tools/glossary.py`)

- [ ] **Step 3: Implement `tools/glossary.py`.**
  - `parse` reads the two `##` sections by heading prefix ("Terms you will
    see" → user, "Terms for developers" → developer). It splits the table
    rows on `|`. Cells hold comma-separated lists; `—` means empty. Inline
    code backticks are stripped from the code cells.
  - `code_ref_errors`:
    - The file must be tracked (`git ls-files`).
    - For `.py`, the symbol must be a top-level `FunctionDef`,
      `AsyncFunctionDef`, `ClassDef` or `Assign` target name, or a
      `ClassDef` body name, found with `ast`.
    - For any other suffix, a whole-word regex must match.
    - Error format: `"<term>: <path> has no symbol <Symbol>"` or
      `"<term>: <path> is not a tracked file"`.
  - `render_plugins` renders `| Plugin | Description | Folder | Audience |`,
    one row per manifest, sorted by `title`.
  - `check` returns `manifest_errors(root)`, plus `code_ref_errors`, plus
    `"docs/glossary.md: generated plugin section is stale; run python3 tools/glossary.py generate"`
    when `regenerate(text) != text`.
  - `main`:
    - `generate` writes `docs/glossary.md` (and, from G3 on, the Vale
      styles).
    - `check` prints each error and exits 1, or prints `glossary ok` and
      exits 0.

- [ ] **Step 4: Write `docs/glossary.md`.** Intro paragraph: what this file
  is, and that it is *not* the meeting glossary. Then the two
  hand-written sections and the generated section (run
  `python3 tools/glossary.py generate`).
  - **User section.** At least the terms of #365: stage, operator console,
    template, block (as the thing a template lists), module, contract
    (surface contract), and consumer (a row that says "developer term; you
    will not see it"). Add every UI term that G4 finds.
  - **Developer section.** One row for each row of the spec's rename table
    (§6), using **today's** term in "Term" and the proposed canonical term
    in "Proposed canonical". The two-meaning terms get two rows:
    - `block (working unit)` → plugin, code `shared/blocks.py::Block`;
    - `block (segment)` → segment, code `gateway/segmenter.py::Block`;
    - `stage (web view)`, code `stage/stage.py::stage_parts`, and
      `pipeline stage`, code `shared/stt.py::TranscriptStage`
      (`shared/stt.py:98`);
    - `glossary (correction)` → name list, code
      `gateway/correction.py::build_glossary`;
    - `plugin (parity)` → target directory, code
      `tools/parity/plugins.py::plugin_dir`;
    - `meeting glossary` (future plugin): code `blocks/capture_terms/table.py`
      until R-b.

- [ ] **Step 5: Run the tests to see them pass**

Run: `python3 -m pytest -q tests/test_glossary.py tests/test_block_manifests.py`
Expected: all passed
Run: `python3 tools/glossary.py check`
Expected: `glossary ok`

- [ ] **Step 6: Commit**

```bash
git add tools/glossary.py tests/test_glossary.py docs/glossary.md
git commit -s -m "docs: development glossary with code references and a plugin section generated from block.toml"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_glossary.py` → `4 passed`
- `python3 tools/glossary.py check` → `glossary ok`, exit 0

---

## WP G3: Vocabulary lint (c), warn-only

**Before ADR:** yes · **Depends on:** G2 · **Size:** S · **Hot spots:** `.github/workflows/tests.yml`, `.vale.ini`, `.vale/styles/CoThinker/`

**GitHub issue**

- Title: `Vocabulary lint: report deprecated terms in docs, READMEs and UI strings (warn-only for now)`
- Labels: `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > A glossary that nobody checks drifts. Deprecated synonyms keep coming
  > back in new docs and UI strings.
  >
  > ## What
  > - A Vale style, generated from `docs/glossary.md`, reports deprecated
  >   synonyms (and the renames that ADR 0038 will propose) in `docs/`,
  >   `README.md`, `AGENTS.md` and every module README. Code spans and code
  >   blocks are not checked.
  > - UI strings (`surfaces/*/texts.js`, `gateway/stage_texts.py`) are
  >   checked against the same list by a small check in `tools/glossary.py`.
  >   Vale does not read string values in source code.
  > - Not checked: `docs/adr/` (accepted ADRs are immutable), changelogs,
  >   `docs/superpowers/` (plan history), vendored files.
  > - **Warn-only:** the lint prints its findings and exits 0. It switches to
  >   failing when the rename that ADR 0038 proposes has landed.
  > - A CI step runs it on every pull request.
  >
  > ## Acceptance
  > - `python3 -m pytest -q tests/test_glossary_lint.py` passes.
  > - `python3 tools/glossary.py lint` exits 0 and prints
  >   `vocabulary lint (warn): N findings`.
  > - The CI log shows the same line.

**Files**
- Create: `.vale.ini`
- Create (generated): `.vale/styles/CoThinker/Deprecated.yml`, `.vale/styles/CoThinker/Proposed.yml`, `.vale/styles/CoThinker/TwoMeanings.yml`
- Modify: `tools/glossary.py` (functions `vale_styles`, `ui_strings`, `ui_hits`, `lint`)
- Create: `tests/test_glossary_lint.py`
- Modify: `.github/workflows/tests.yml` (one step)

**Interfaces**
- Consumes: `tools.glossary.parse`, `Entry` (G2)
- Produces:

```python
def vale_styles(entries: list[Entry]) -> dict[str, str]: ...   # file name -> YAML text
def ui_strings(root: Path) -> list[tuple[str, int, str]]: ...  # (file, line, string value)
def ui_hits(entries: list[Entry], strings) -> list[str]: ...   # "file:line: 'old' -> use 'new'"
def lint(root: Path, mode: str = LINT_MODE) -> int: ...        # exit code
```

The `.vale.ini` content:

```ini
# CoThinker vocabulary lint (docs/glossary.md is the source; tools/glossary.py generate writes the styles)
StylesPath = .vale/styles
MinAlertLevel = suggestion

[*.md]
BasedOnStyles = CoThinker

[docs/adr/*.md]
BasedOnStyles =

[docs/superpowers/**/*.md]
BasedOnStyles =

[CHANGELOG*.md]
BasedOnStyles =

[stage/static/vendor/**/*.md]
BasedOnStyles =
```

Generated style shapes (the values come from the glossary rows):

```yaml
# .vale/styles/CoThinker/Deprecated.yml  (generated; do not edit)
extends: substitution
message: "Use '%s' instead of '%s' (docs/glossary.md)."
level: warning
ignorecase: true
swap:
  Bühne: stage
  buehne: stage
  operator view: operator console
```

```yaml
# .vale/styles/CoThinker/TwoMeanings.yml  (generated from rows whose "Proposed canonical" has two terms)
extends: existence
message: "'%s' is being renamed (ADR 0038, proposed): 'plugin' for the working unit, 'segment' for a piece of transcript."
level: suggestion
ignorecase: true
tokens:
  - blocks?
```

`Proposed.yml` is a `substitution` at level `suggestion`, built from every
developer row with one proposed canonical term. Examples: `block host:
kernel`, `event bus: kernel`, `consumer: session host`.

### Task G3.1: Styles, UI check and lint command

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_glossary_lint.py
from pathlib import Path

from tools import glossary as g

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = g.parse("""## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| operator console | The operator's page. | operator view | `surfaces/operator_console/texts.js` | Operator |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| block | Unit or segment. | — | `shared/blocks.py::Block` | plugin, segment |
| block host | Router. | — | `shared/blocks.py::BlockHost` | kernel |
""")


def test_styles_are_generated_from_the_glossary():
    styles = g.vale_styles(ENTRIES)
    assert "operator view: operator console" in styles["Deprecated.yml"]
    assert "block host: kernel" in styles["Proposed.yml"]
    assert "- blocks?" in styles["TwoMeanings.yml"]


def test_ui_hits_find_deprecated_words_in_string_values(tmp_path):
    hits = g.ui_hits(ENTRIES, [("surfaces/x/texts.js", 3, "Open the operator view")])
    assert hits == ["surfaces/x/texts.js:3: 'operator view' -> use 'operator console'"]


def test_ui_strings_reads_texts_js_values():
    strings = g.ui_strings(ROOT)
    assert ("surfaces/operator_console/texts.js", 10, "Meeting chat") in strings


def test_warn_mode_always_exits_zero(capsys):
    assert g.lint(ROOT, mode="warn") == 0
    assert "vocabulary lint (warn):" in capsys.readouterr().out


def test_committed_styles_are_up_to_date():
    text = (ROOT / "docs/glossary.md").read_text(encoding="utf-8")
    for name, body in g.vale_styles(g.parse(text)).items():
        assert (ROOT / ".vale/styles/CoThinker" / name).read_text(encoding="utf-8") == body
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q tests/test_glossary_lint.py`
Expected: FAIL, `AttributeError: module 'tools.glossary' has no attribute 'vale_styles'`

- [ ] **Step 3: Implement the four functions.**
  - `ui_strings` reads:
    - every `surfaces/*/texts.js`: double-quoted string literals inside the
      `export const TEXT = {…}` object, with their line numbers;
    - `gateway/stage_texts.py`: `ast` string constants inside the `STATES`
      and `WARNINGS` dict literals.
  - `lint(root, mode)`:
    1. `shutil.which("vale")`. If present, run
       `vale --no-exit --output=line docs README.md AGENTS.md <every tracked */README.md>`
       and count the output lines. If absent, print
       `vale not installed, prose lint skipped`.
    2. Run the UI check and print its hits.
    3. Print `vocabulary lint (<mode>): N findings`.
    4. Return 0 in `warn` mode. In `fail` mode, return 1 if N > 0, and 2
       when Vale is missing.
  - Extend `main` with `generate` (it also writes `.vale/styles/CoThinker/*.yml`)
    and `lint`.
- [ ] **Step 4: ANNAHME check.** Vale must skip inline code and fenced code
  in Markdown. Write `/tmp/v.md` with one prose line `the block host
  routes` and one line with `` `BlockHost` `` in backticks. Then run
  `vale --config .vale.ini /tmp/v.md`. Expected: exactly 1 alert, on line 1.
  If Vale flags the backticked line, add `IgnoredScopes = code, tt` to
  `[*.md]` and re-run.
- [ ] **Step 5: Run the generator and the tests**

Run: `python3 tools/glossary.py generate` then `python3 -m pytest -q tests/test_glossary_lint.py tests/test_glossary.py`
Expected: all passed

- [ ] **Step 6: Add the CI step** to `.github/workflows/tests.yml`, after
  the install steps and before `pytest (root)`. Pin the Vale version and its
  sha256 at implementation time, and write both into the step. ANNAHME: Vale
  3.x publishes `vale_<version>_Linux_64-bit.tar.gz` on its GitHub releases
  page; check the asset name before pinning.

```yaml
      - name: vocabulary lint (warn-only until the ADR 0038 rename lands)
        run: |
          curl -fsSL -o /tmp/vale.tgz https://github.com/errata-ai/vale/releases/download/v<VERSION>/vale_<VERSION>_Linux_64-bit.tar.gz
          echo "<SHA256>  /tmp/vale.tgz" | sha256sum -c -
          tar -xzf /tmp/vale.tgz -C /usr/local/bin vale
          python3 tools/glossary.py lint
```

- [ ] **Step 7: Commit**

```bash
git add .vale.ini .vale/styles/CoThinker tools/glossary.py tests/test_glossary_lint.py .github/workflows/tests.yml
git commit -s -m "ci: vocabulary lint from the glossary, warn-only (Vale for prose, UI strings checked by tools/glossary.py)"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_glossary_lint.py` → `5 passed`
- `python3 tools/glossary.py lint` → exit 0, last line `vocabulary lint (warn): N findings`

---

## WP G4: UI term coverage and the README link (closes #365)

**Before ADR:** yes · **Depends on:** G2 · **Size:** S · **Hot spots:** `README.md`, `docs/glossary.md`

**GitHub issue:** #365 (exists). Comment on it with the plan: "Implemented
by the development glossary `docs/glossary.md` (user section) and a test
that every stage and operator-console term appears in it."

**Files**
- Create: `tests/test_glossary_ui_terms.py`
- Modify: `docs/glossary.md` (user rows for every missing UI term, with German and English labels in "UI labels")
- Modify: `README.md` (in "Quickstart", after the first paragraph: `New to the words on screen? See the [glossary](docs/glossary.md).`)

**Interfaces**
- Consumes: `tools.glossary.parse`, `Entry.extra` (UI labels) from G2
- Produces:
  - `operator_console_terms(root) -> set[str]`
  - `stage_terms(root, fixture: Path) -> set[str]`
  - both in `tests/test_glossary_ui_terms.py`

### Task G4.1: The coverage test

- [ ] **Step 1: Check the stage rendering seam (ANNAHME from the spec
  §5.5).** Read `stage/stage.py:547-600` (`stage_file`, `read_stage`) and
  `:1255` (`stage_parts`). Find out how a test can point the stage at a
  fixture file, e.g. the env var or module global `stage_file()` reads.
  `tests/test_stage.py:56-58` writes a `buehne.json` and sets up the stage.
  Copy that setup.
- [ ] **Step 2: Write the failing test**

```python
# tests/test_glossary_ui_terms.py
"""#365: every term shown in the stage and operator console UI appears in
docs/glossary.md (as a user term or in a user row's "UI labels")."""
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

from tools import glossary as g

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/live_session/step-2.json"


def glossary_words() -> set[str]:
    words = set()
    for e in g.parse((ROOT / "docs/glossary.md").read_text(encoding="utf-8")):
        if e.section == "user":
            words.add(e.term.casefold())
            words.update(x.casefold() for x in e.extra)
    return words


def operator_console_terms(root: Path) -> set[str]:
    text = (root / "surfaces/operator_console/texts.js").read_text(encoding="utf-8")
    terms = set()
    for key in ("panels", "label"):
        block = re.search(key + r":\s*\{(.*?)\}", text, re.S).group(1)
        terms.update(re.findall(r'"([^"]+)"', block))
    terms.update(re.findall(r'chatFrame:\s*"([^"]+)"', text))
    terms.update(t.strip() for t in re.search(r'brand:\s*"([^"]+)"', text).group(1).split("·"))
    return terms


class _Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.terms, self._in = set(), None

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self._in = tag
        label = dict(attrs).get("aria-label")
        if label:
            self.terms.add(label.strip())

    def handle_endtag(self, tag):
        if tag == self._in:
            self._in = None

    def handle_data(self, data):
        if self._in and data.strip():
            self.terms.add(data.strip())


def stage_terms(root: Path, fixture: Path, tmp_path: Path, monkeypatch) -> set[str]:
    from stage import stage as st
    session = tmp_path / "sessions" / "s1"
    session.mkdir(parents=True)
    shutil.copy(fixture, session / "buehne.json")
    # The seam found in Step 1 goes here, e.g.:
    monkeypatch.setattr(st, "stage_file", lambda: session / "buehne.json")
    parts = st.stage_parts()
    parser = _Headings()
    parser.feed(json.dumps(parts) if not isinstance(parts, dict) else
                "".join(v for v in parts.values() if isinstance(v, str)))
    return parser.terms


def test_operator_console_terms_are_in_the_glossary():
    missing = sorted(t for t in operator_console_terms(ROOT) if t.casefold() not in glossary_words())
    assert not missing, missing


def test_stage_terms_are_in_the_glossary(tmp_path, monkeypatch):
    terms = stage_terms(ROOT, FIXTURE, tmp_path, monkeypatch)
    assert terms, "the stage rendered no headings: fix the seam in stage_terms()"
    missing = sorted(t for t in terms if t.casefold() not in glossary_words())
    assert not missing, missing
```

- [ ] **Step 3: Run the test.** Expected: FAIL with lists of missing terms,
  e.g. `['Agenda item', 'Engine', ...]` and stage headings like
  `'Offene Fragen'`.

Run: `python3 -m pytest -q tests/test_glossary_ui_terms.py`

- [ ] **Step 4: Add the missing user rows.** Each row gets a definition in
  plain words and the German and English labels in "UI labels". Example:
  `| open questions | Questions the room raised and has not answered yet. | — | `gateway/stage_state.py::StageState` | Offene Fragen, Open questions |`.
  Where a UI label leaks a developer term (#365's "rename where a
  developer term leaks into the UI"), do not rename it in this PR. List it
  in the PR body as a follow-up issue instead: a UI rename touches design
  references.
- [ ] **Step 5: Add the README link** (the line above) and run the tests

Run: `python3 -m pytest -q tests/test_glossary_ui_terms.py tests/test_glossary.py`
Expected: all passed
Run: `grep -n "docs/glossary.md" README.md`
Expected: one line inside the Quickstart section (between `## Quickstart` and `### Without Docker`)

- [ ] **Step 6: Commit**

```bash
git add tests/test_glossary_ui_terms.py docs/glossary.md README.md
git commit -s -m "docs: every stage and operator console term is in the glossary, linked from the quickstart"
```

**Run/Expected (acceptance, closes #365)**
- `python3 -m pytest -q tests/test_glossary_ui_terms.py` → `2 passed`
- `grep -c "docs/glossary.md" README.md` → `1` or more, one of them in Quickstart

---

## WP D1: "How a meeting is processed" page (#366, non-terminology part)

**Before ADR:** yes · **Depends on:** G3 (lint, implies G1/G2), W1 (drift-audit tool), W2 (the graphic of question 4) · **Size:** S · **Hot spots:** `README.md`, `docs/how-it-works.md` (new)

Added by the planner after the plan run: #366 belongs to this effort. Its
terminology part is covered by G2/G4. Its four questions are answered here,
from today's code, so users get answers now. The refactor chains update the
page when the behaviour changes (R-a, R-c name it in their files list).

**GitHub issue:** #366 (exists). Comment on it: "The terminology part is
covered by `docs/glossary.md`; this PR answers questions 1–4."

**Files**
- Create: `docs/how-it-works.md`, one section per question of #366:
  1. why utterances are grouped (the segment cut: pause, maximum length,
     wake word; `gateway/segmenter.py`, measurements M1 "Terms");
  2. when blocks run and what each receives (during the session,
     `BlockHost.dispatch` on every event; the per-segment model requests of
     measurements M1; "code decides, the model only proposes");
  3. several blocks: one result per block, how the stage combines them
     (stage state, measurements M2);
  4. the modularity graphic: what a line means (caption for the regenerated
     diagram of W2).
- Modify: `README.md` (one link next to the glossary link of G4).

**Run/Expected**
- Run: `grep -c '^## ' docs/how-it-works.md` → `4` or more, one per question.
- Run: `python3 tools/drift_audit.py extract --sources docs/how-it-works.md | python3 tools/drift_audit.py verify - > /dev/null` → stderr shows `false: 0  stale: 0`.
- Run: `python3 tools/glossary.py lint` → no finding in `docs/how-it-works.md` (warn mode prints findings; there must be none for this file).
- Run: `grep -n 'how-it-works.md' README.md` → one hit.
- Run: `python3 tools/publish_check.py --tree docs --skip-detect-secrets` → `CLEAN`.

---

## WP S1: Characterization: segment fan-out and model requests per segment

**Before ADR:** yes · **Depends on:** — · **Size:** M · **Hot spots:** `tests/consumer_harness.py` (a new optional parameter only)

**GitHub issue**

- Title: `Characterization tests: how many model requests one segment causes today`
- Labels: `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > Before the session host's segment fan-out is restructured, its current
  > behaviour must be pinned by tests. That behaviour is which code paths
  > send a model request when one segment of transcript arrives, and how
  > many. Measured today:
  > - code defaults: 1 agent turn per segment, which replays the whole
  >   session history;
  > - demo profile (`--lanes --policy` with a decider): 1–2 requests per
  >   ordinary segment.
  >
  > ## What
  > Tests that replay a recorded fixture through the real session host
  > (fake speech-to-text, fake agent, no network) and assert, per profile:
  > - agent turns per segment;
  > - decider calls per segment;
  > - extra policy calls;
  > - condense calls per topic, counted on the fake OpenAI-compatible
  >   server.
  >
  > ## Acceptance
  > `python3 -m pytest -q tests/test_characterization_model_requests.py`
  > passes with no network access and no API key.

**Files**
- Create: `tests/test_characterization_model_requests.py`
- Modify: `tests/consumer_harness.py`. Add the parameter
  `finals_spacing_s: float = 0.05` to `fake_stt(finals)` (`:67`) and
  `run_consumer` (`:124`). It replaces the hard-coded `time.sleep(0.05)`
  at `:55`, so a fixture can keep real gaps (R-f needs that).

**Interfaces**
- Consumes:
  - `consumer_harness.run_consumer(tmp_path, *, finals, extra_args, timeout_s, wait_for_worker_turns, seed, env_extra, until) -> ConsumerRun`
  - `ConsumerRun.log`, `.session_dir`, `.worker_log`, `.project`
  - `tests/fake_openai.py`: start it as a subprocess and read
    `GET /requests` → `{"chat_completions": n}` (`tests/fake_openai.py:12`)
- Produces:
  - `segments(run) -> int`. It counts the log lines matching
    `\bblock (?:#\d+ )?\(\w+, \d+ chars\)`, written at
    `gateway/consumer.py:4100` (lanes) and `:4141` (serial).
  - `agent_turns(run) -> int`
  - `decider_calls(run) -> int`

### Task S1.1: Pin the per-segment ratios

- [ ] **Step 1: Write the test** (characterization: it must pass on today's
  code. If it fails, the test is wrong, not the code.)

```python
# tests/test_characterization_model_requests.py
"""Characterization (ADR 0038 input, design spec Δ2): model requests per
segment on today's code. Written BEFORE the kernel refactor; it pins
behaviour, it does not judge it. Numbers: measurements file, M1."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from consumer_harness import run_consumer  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "reflect_meeting.jsonl"
SEGMENT_RE = re.compile(r"\bblock (?:#\d+ )?\(\w+, \d+ chars\)")
RULES = {"default": 0.0, "rules": [{"match": "Tagesordnung", "answers": {"beschluss": 0.9}}]}


def finals() -> list[str]:
    return [json.loads(l)["text"] for l in FIXTURE.read_text(encoding="utf-8").splitlines() if l.strip()]


def _lines(p: Path | None) -> list[str]:
    return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p and p.exists() else []


def segments(run) -> int:
    return len(SEGMENT_RE.findall(run.log))


def agent_turns(run) -> int:
    return len(_lines(run.worker_log))


def decider_calls(run) -> int:
    return sum(len(_lines(p)) for p in run.project.rglob("decisions-*.jsonl"))


def test_default_profile_one_agent_turn_per_segment(tmp_path):
    run = run_consumer(tmp_path, finals=finals(), timeout_s=45)
    assert not run.timed_out and run.returncode == 0
    n = segments(run)
    assert n >= 1
    assert agent_turns(run) == n          # M1: 1 per segment (no backlog merge at this pace)
    assert decider_calls(run) == 0        # COTHINKER_DECIDER unset -> no decider


def test_serial_turn_replays_history():
    """Source-level characterization: the serial worker is built WITHOUT
    --no-history (gateway/consumer.py:3673-3681), and the worker replays the
    session history on every turn (gateway/worker.py:564)."""
    root = Path(__file__).resolve().parents[1]
    consumer = (root / "gateway/consumer.py").read_text(encoding="utf-8")
    block = consumer.split("worker = WorkerClient(", 1)[1].split("session_id=session_id", 1)[0]
    assert "--no-history" not in block
    assert "conversation_history=load_history()" in (root / "gateway/worker.py").read_text(encoding="utf-8")


def test_demo_profile_one_decider_call_per_segment(tmp_path):
    script = tmp_path / "rules.json"
    script.write_text(json.dumps(RULES), encoding="utf-8")
    run = run_consumer(tmp_path, finals=finals(), extra_args=("--lanes", "--policy"), timeout_s=45,
                       env_extra={"COTHINKER_DECIDER": "script", "COTHINKER_DECIDER_SCRIPT": str(script)})
    n = segments(run)
    assert n >= 1
    assert decider_calls(run) == n        # M1: decider once per segment
    assert agent_turns(run) <= n          # lanes: no serial turn per segment
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_characterization_model_requests.py`
Expected: `3 passed`. If `agent_turns == n` fails because of a backlog
merge, assert `1 <= agent_turns(run) <= n` and record the measured pair in
a comment.

- [ ] **Step 3: Policy extra calls.** Add a test that counts the policy
  runner's `decide_fn` calls in-process. Construct `PolicyRunner` as
  `tests/test_policy_runner.py` does (copy its fixture setup), with a
  counting `decide_fn`. Feed 3 decider results inside the first 300 s, and
  assert 3 extra calls (M1, `policy_runner.py:150-166`).
- [ ] **Step 4: Condense per topic.**
  - Start `tests/fake_openai.py` as a subprocess on a free port (as
    `tests/test_deploy_ci.py:77-90` does).
  - Run the demo profile with
    `env_extra={"INFOMANIAK_API_KEY": "x", "COTHINKER_INFOMANIAK_BASE": "http://127.0.0.1:<port>/v1", ...}`.
  - Assert that the number of chat requests is ≤ 2 × the number of
    `topic` outputs in `stage-events.jsonl`. The fake reply does not match
    condense's schema, so expect 1 retry.
- [ ] **Step 5: Run everything and commit**

Run: `python3 -m pytest -q tests/test_characterization_model_requests.py tests/test_serial_turn_characterization.py`
Expected: all passed

```bash
git add tests/test_characterization_model_requests.py tests/consumer_harness.py
git commit -s -m "test: characterize model requests per segment on today's session host"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_characterization_model_requests.py` → `5 passed`, no network

---

## WP S2: Characterization: stage state writes and the stage-file writer guard

**Before ADR:** yes · **Depends on:** — · **Size:** M · **Hot spots:** `tests/` only

**GitHub issue**

- Title: `Characterization tests: every path that changes the stage state, and a guard for the single stage-file writer`
- Labels: `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > `buehne.json` has one disk writer (`StageWriter.write()`). But four
  > modules change the in-memory stage state behind it: the session host,
  > the call lane, the policy runner and the stage surface. Two of them do
  > it without the writer's lock. Before that is cleaned up, today's
  > behaviour must be pinned.
  >
  > ## What
  > - For each of the four modules, a test drives it and records the
  >   `StageState.content()` snapshot (without the timestamp) after each
  >   step, compared with a stored golden file.
  > - A guard test fails when a new non-test module writes `buehne.json`
  >   directly or calls `write_stage`.
  >
  > ## Acceptance
  > `python3 -m pytest -q tests/test_characterization_stage_state.py tests/test_stage_file_single_writer.py`
  > passes.

**Files**
- Create: `tests/test_characterization_stage_state.py`
- Create: `tests/golden/stage_state/*.json` (written once by the test with `--update-golden`, then committed)
- Create: `tests/test_stage_file_single_writer.py`

**Interfaces**
- Consumes:
  - `gateway.stage_state.StageState(now, clock)`, `.apply(action, spoken)`, `.content()`, `.tick()`
  - `gateway.consumer.StageWriter(project_dir, state, *, proposals, log, events)`, `.write()`, `.ingest(...)`
  - `gateway.stage_surface.StageSurface(writer, state, log)`, `.render(intents)`
  - `shared.surface.ViewIntent(id, block, kind, audience, payload)`
- Produces: `snapshot(state) -> dict` (content without `updated`)

### Task S2.1: The writer guard

- [ ] **Step 1: Write the test** (it must pass today. The allow-list is
  exactly the M2 result.)

```python
# tests/test_stage_file_single_writer.py
"""buehne.json has one production disk writer: StageWriter.write() in
gateway/consumer.py (measurements M2). A new direct writer fails here."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISK_WRITE = re.compile(r"\bwrite_stage\(|buehne\.json\"\)?\s*\)?\.write_text\(")
ALLOWED = {
    "gateway/consumer.py",              # StageWriter.write() -> write_stage (the one writer)
    "scripts/demo-stage.py",            # dev sample, not a live session
    "surfaces/meet_dev/screenshots.py", # dev sample, not a live session
}


def test_only_the_stage_writer_writes_the_stage_file():
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.py"], capture_output=True,
                           text=True, check=True).stdout.splitlines()
    writers = {f for f in files
               if "/tests/" not in f and not f.startswith("tests/")
               and any(DISK_WRITE.search(l) for l in (ROOT / f).read_text(encoding="utf-8").splitlines()
                       if not l.lstrip().startswith(("#", "def ")))}
    assert writers == ALLOWED
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_stage_file_single_writer.py`
Expected: `1 passed`

### Task S2.2: State snapshots per feeder

- [ ] **Step 1: Write the test.** It has one function per feeder:
  `StageSurface.render`, `StageWriter.ingest`, `PolicyRunner._apply` (via
  its public entry, set up as in `tests/test_policy_runner.py`), and
  `call_lane` `on_topic` (set up as in `tests/test_lane_orders.py`).

```python
# tests/test_characterization_stage_state.py
"""Characterization: the stage state each feeder produces today (design spec
Δ3; refactor chain e moves these writes). Golden files under
tests/golden/stage_state/. Regenerate only on purpose:
    python3 -m pytest -q tests/test_characterization_stage_state.py --update-golden
"""
import json
from datetime import datetime
from pathlib import Path

import pytest

from gateway.stage_state import StageState
from gateway.stage_surface import StageSurface
from shared.surface import ViewIntent

GOLDEN = Path(__file__).resolve().parent / "golden" / "stage_state"
T0 = datetime(2026, 1, 1, 10, 0, 0)


def snapshot(state: StageState) -> dict:
    return {k: v for k, v in state.content().items() if k != "updated"}


def check(name: str, steps: list[dict], update: bool) -> None:
    path = GOLDEN / f"{name}.json"
    if update:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(steps, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    assert steps == json.loads(path.read_text(encoding="utf-8"))


class CountingWriter:
    def __init__(self, state):
        self.state, self.writes = state, 0
    def write(self):
        self.writes += 1
        return True
    def announce(self, kind, label):
        return self.state.announce(kind, label)
    def settle(self, pending_id, outcome):
        return self.state.settle(pending_id, outcome)
    def warn(self, text): pass
    def clear_warning(self, only=""): pass
    def warning(self): return ""
    def set_status(self, state, *, at="", count=0, failed=None): pass


def test_stage_surface_render_sequence(request):
    state = StageState(now=lambda: 0.0, clock=lambda: T0)
    writer = CountingWriter(state)
    surface = StageSurface(writer, state, lambda *_: None)
    steps = []
    for intent in [
        ViewIntent(id="mirror:1", block="mirroring-coach", kind="prompt", audience="room", payload={"text": "A mirror."}),
        ViewIntent(id="timer:main", block="timer", kind="timer", audience="room", payload={"remaining_s": 600}),
        ViewIntent(id="status:line", block="status-line", kind="status", audience="room", payload={"text": "listening"}),
    ]:
        surface.render([intent])
        steps.append({"intent": intent.id, "writes": writer.writes, "state": snapshot(state)})
    check("stage_surface_render", steps, request.config.getoption("--update-golden"))


def test_apply_actions_sequence(request):
    state = StageState(now=lambda: 0.0, clock=lambda: T0)
    steps = []
    for action in [{"action": "topic", "text": "Budget"}, {"action": "decision", "text": "We buy the lamp."},
                   {"action": "question", "text": "Who orders it?"}, {"action": "resolve", "text": "Who orders it?"}]:
        reason = state.apply(action)          # "" = accepted, else a short reason (stage_state.py:678)
        steps.append({"action": action["action"], "reason": reason, "state": snapshot(state)})
    check("apply_actions", steps, request.config.getoption("--update-golden"))
```

- [ ] **Step 2: Add the `--update-golden` option.** `tests/conftest.py` has
  no `pytest_addoption` hook yet (checked with
  `grep -n pytest_addoption tests/conftest.py`), so add one:

```python
# tests/conftest.py  (add)
def pytest_addoption(parser):
    parser.addoption("--update-golden", action="store_true", default=False,
                     help="rewrite tests/golden/stage_state/*.json from the current code")
```

  `testpaths` collects several roots. If pytest reports "no such option"
  when it runs from the repository root, move the hook into a root-level
  `conftest.py`.
- [ ] **Step 3: Generate the goldens once and inspect them.**

Run: `python3 -m pytest -q tests/test_characterization_stage_state.py --update-golden`, then `python3 -m pytest -q tests/test_characterization_stage_state.py`
Expected: passed both times. Then open the golden files and check that
each step changed what its name says, e.g. `mirror:1` sets `mirror`. Every
`reason` must be `""`. A non-empty reason means the action or the intent
payload has the wrong shape. Take the field names from
`tests/test_stage_state.py` (actions) and `tests/test_stage_surface.py`
(intent payloads per prefix rule, `gateway/stage_surface.py:16-51`), fix
the input, and regenerate. A characterization of rejected input pins
nothing useful.

- [ ] **Step 4: Add the two remaining feeders** (`StageWriter.ingest` from
  a `vorschlag.jsonl` with the actions above; `PolicyRunner` and
  `call_lane.on_topic` set up as in their existing tests), each with its
  own golden.
- [ ] **Step 5: Commit**

```bash
git add tests/test_characterization_stage_state.py tests/test_stage_file_single_writer.py tests/golden/stage_state tests/conftest.py
git commit -s -m "test: characterize every stage-state feeder and guard the single stage-file writer"
```

**Run/Expected (acceptance)**
- `python3 -m pytest -q tests/test_characterization_stage_state.py tests/test_stage_file_single_writer.py` → `6 passed` (stage surface, apply sequence, ingest, policy runner, call lane, writer guard)

---

## WP S3: Block → plugin slot table, checked by `inventory_check.py`

**Before ADR:** yes · **Depends on:** G1 · **Size:** S · **Hot spots:** `docs/architecture/blocks-inventory.md`, `docs/architecture/inventory_check.py`

**GitHub issue**

- Title: `Block inventory: a machine-checked table of each block's inputs, outputs, AI use and draft_v2 slot`
- Labels: `documentation`, `from:robo` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > Moving blocks onto declared inputs and outputs (the plugin contract
  > proposed in ADR 0038) needs an exact list of what each block consumes
  > and produces today. Today that is only visible inside each block's
  > `on_event` code. 13 blocks select events by the name of another block.
  >
  > ## What
  > - A fenced `plugins` table in `docs/architecture/blocks-inventory.md`,
  >   one row per block folder, with: event kinds consumed, outputs, whether
  >   it calls an AI model, side effects, and the slot in the target
  >   picture. `capture_terms` and `merge_terms` both map to the "glossary"
  >   slot.
  > - `python3 docs/architecture/inventory_check.py --plugins` checks the
  >   table against the code: one row per folder; consumed event kinds equal
  >   the `ev.kind` literals in the folder; the AI flag equals whether the
  >   folder uses `ctx.llm`/`ctx.agent`.
  >
  > ## Acceptance
  > `python3 docs/architecture/inventory_check.py --plugins` prints
  > `plugins: 41 rows, 41 folders, 0 mismatches` and `OK`.

**Files**
- Modify: `docs/architecture/inventory_check.py` (new function `check_plugins`, flag `--plugins`)
- Modify: `docs/architecture/blocks-inventory.md` (new section "Block → plugin slots" with the fenced `plugins` block; fix the duplicate rows and the stale "Expected output" example, W1 seeds)
- Modify: `tests/test_architecture_inventory.py` (one test calling `--plugins`)

**Interfaces**
- Consumes: `shared.manifest.load_all` (G1), only to list the folders
- Produces:
  - `parse_plugins(text) -> dict[str, PluginRow]`
  - `PluginRow(folder, inputs: frozenset[str], outputs: str, ai: bool, side_effects: str, slot: str)`
  - `kinds_in(folder: Path) -> frozenset[str]`, using the regex
    `(?:ev|event)\.kind (?:==|!=) "(\w+)"|(?:ev|event)\.kind (?:in|not in) \(([^)]*)\)`
  - `uses_ai(folder) -> bool`, using `ctx\.llm|ctx\.agent|self\._llm|llm\.complete|\.submit\(`

### Task S3.1

- [ ] **Step 1: Write the failing test**

```python
# tests/test_architecture_inventory.py  (add)
def test_plugin_slot_table_matches_the_code():
    out = subprocess.run([sys.executable, str(ROOT / "docs/architecture/inventory_check.py"), "--plugins"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "0 mismatches" in out.stdout
```

(Use the module's existing imports. If `subprocess`/`sys`/`ROOT` are
missing, add them as in the file's current style.)

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_architecture_inventory.py`
Expected: FAIL, `unrecognized arguments: --plugins`

- [ ] **Step 3: Implement `check_plugins`.**
  - The fenced block is ```` ```plugins ````. Each row has the columns
    `folder inputs outputs ai side_effects slot`.
  - In `inputs`, `block_output:<from>` counts as `block_output` for the
    comparison.
  - Print `plugins: R rows, F folders, M mismatches`, then each mismatch
    as `  <folder>: inputs table={...} code={...}` or
    `  <folder>: ai table=yes code=no`.
- [ ] **Step 4: Write the 41 rows.** Generate a first draft with
  `kinds_in`/`uses_ai`, then fill in `outputs`, `side_effects` and `slot`
  by reading each block's emit and `block_output` code. The slot values
  are `glossary` (capture_terms, merge_terms), `summary` (condense),
  `to-do` (decisions_tasks_questions), `task distributor` (none today) and
  `-` for every other block.
- [ ] **Step 5: Run the checks**

Run: `python3 docs/architecture/inventory_check.py --plugins` then `python3 docs/architecture/inventory_check.py`
Expected: `plugins: 41 rows, 41 folders, 0 mismatches` / `OK`, and `cothinker@HEAD: ... 0 unmapped, 0 stale, 0 unknown targets` / `OK`

- [ ] **Step 6: Commit**

```bash
git add docs/architecture/inventory_check.py docs/architecture/blocks-inventory.md tests/test_architecture_inventory.py
git commit -s -m "docs(architecture): machine-checked block-to-plugin slot table (inputs, outputs, AI use, draft_v2 slot)"
```

**Run/Expected (acceptance)**
- `python3 docs/architecture/inventory_check.py --plugins` → `plugins: 41 rows, 41 folders, 0 mismatches` and `OK`

---

## WP A1: ADR 0038 proposal (own PR, never merged by an agent)

**Before ADR:** it *is* the ADR. Status `proposed`. Only the maintainer merges it.
**Depends on:** S1 merged (its numbers are cited), M3 table · **Size:** S · **Hot spots:** `docs/adr/0038-*.md`, `docs/adr/README.md`, the status lines of 0001, 0007, 0008, 0017, 0018, 0022, 0035

**GitHub issue**

- Title: `ADR 0038: the kernel wires plugins by their declared inputs and outputs`
- Labels: `from:robo`, `needs-human` · Assignee: birkschmithuesen
- Body:

  > ## Why
  > Blocks already talk only through events the host routes. But nothing
  > declares which block needs what. Every event goes to every block, 13
  > blocks pick events by another block's name, and no layer deduplicates
  > model calls. In the demo profile one segment reaches the model up to
  > 5–6 times. Several modules also change the shared stage state.
  >
  > ## What
  > A proposed ADR that decides:
  > - the plugin contract (declared inputs, outputs, AI needs, side-effect
  >   tools, in the plugin's manifest);
  > - the kernel as the only router;
  > - one model call per segment per need;
  > - no shared writable state between plugins (results owned by the
  >   kernel);
  > - the meeting glossary as the first plugin whose output feeds others;
  > - results persisted;
  > - the rename block → plugin and the other renames, with a compatibility
  >   shim;
  > - which accepted ADRs it amends (status lines only).
  >
  > ## Acceptance
  > - The ADR file exists with status `proposed`.
  > - `python scripts/check_adr_immutable.py` passes.
  > - The maintainer has reviewed it. It is merged only by the maintainer.

**Files**
- Create: `docs/adr/0038-kernel-wires-plugins-by-declared-inputs-and-outputs.md` (text below)
- Modify: `docs/adr/README.md`. Add the row
  `| [0038](0038-kernel-wires-plugins-by-declared-inputs-and-outputs.md) | Kernel wires plugins by declared inputs and outputs | proposed |`.
- Modify (status line only, **in this PR, so the maintainer reviews it together**):
  - 0001, 0007, 0008, 0017, 0018 and 0035: `accepted` → `accepted, amended by ADR 0038`
  - 0022: `accepted, amended by ADR 0025` → `accepted, amended by ADR 0025, ADR 0038`
  - ANNAHME: `check_adr_immutable.py` accepts a status-line change on an
    accepted ADR while the amending ADR is only `proposed`. Check by running
    the script. If it refuses, leave the status lines out of this PR and
    note "status lines follow on acceptance" in the ADR's Consequences.

### Task A1.1: File the ADR

- [ ] **Step 1: Re-check the number.** Run `ls docs/adr` and
  `gh pr list --state open --json number,title,files`. If 0038 is taken,
  use the next free number everywhere in this WP.
- [ ] **Step 2: Fill in the two numbers from S1.** Replace
  `<S1: default>` and `<S1: demo>` with the ratios that S1's tests assert.
- [ ] **Step 3: Write the file with the text below.**
- [ ] **Step 4: Check**

Run: `python scripts/check_adr_immutable.py`
Expected: exit 0
Run: `python3 tools/publish_check.py --tree docs/adr --skip-detect-secrets`
Expected: `CLEAN: 0 hits, 2 lists`

- [ ] **Step 5: Commit and open a draft PR.** The PR body says: "Proposed
  ADR. Merged by the maintainer only. It amends ADR 0018's migration rule;
  see the section 'Migration'." Then stop. Do not merge.

```bash
git add docs/adr/0038-kernel-wires-plugins-by-declared-inputs-and-outputs.md docs/adr/README.md docs/adr/0001-*.md docs/adr/0007-*.md docs/adr/0008-*.md docs/adr/0017-*.md docs/adr/0018-*.md docs/adr/0022-*.md docs/adr/0035-*.md
git commit -s -m "docs(adr): propose ADR 0038, the kernel wires plugins by declared inputs and outputs"
```

**ADR text (filed verbatim, after Step 2):**

````markdown
# ADR 0038: Kernel wires plugins by declared inputs and outputs

- **Status:** proposed
- **Date:** <filing date>

## Context

Source: decision by Birk, 2026-12-20 (architecture draft_v2), and the measurements in
`docs/superpowers/specs/2026-12-20-architecture-draft-v2-measurements.md`.

ADR 0008 made every working unit a block that talks to other blocks only through events the host routes. That
holds today (`shared/blocks.py` `BlockHost`), but three things are missing:

- **Nothing is declared.** `BlockHost.dispatch` sends every event to every active block, and each block filters
  inside `on_event`. 32 of 41 blocks react to the catch-all `block_output`; 13 of them select it by the producing
  block's id, a dependency by name that no file records.
- **Nothing deduplicates model calls.** Under the code defaults one segment causes <S1: default> model request (one
  agent turn that replays the whole session history). In the deployed demo profile (`--lanes --policy` with a
  decider) an ordinary segment causes <S1: demo>, and up to about 5–6 in the worst case (decider, policy runner,
  orders turn, coach, condense), sending overlapping transcript text to up to 5 destinations.
- **Shared writable state.** `buehne.json` has one disk writer, but the in-memory stage state behind it is changed
  by four modules at 24 sites, two of them without the writer's lock. `results.sqlite3` has two writers.

The vocabulary has drifted too: "block" names both the working unit and a transcript segment
(`gateway/segmenter.py` `Block`), "stage" both the meeting web view and a speech-pipeline step, and "glossary"
already names the correction stage's list of names.

## Decision

1. **Plugin contract.** The working unit is called a **plugin**. A plugin keeps the small fixed API of ADR 0008
   (`start`, `on_event`, `stop`, a context) and declares in its manifest (`plugin.toml`, the file ADR 0035 calls
   `block.toml`):
   - `[plugin] name, title, description, audience`;
   - `[io] inputs, outputs`: port names. A port is a data kind (`transcript.segment`, `glossary`, `summary`,
     `todos`, `tasks`), never a plugin id;
   - `[ai] needs`: named model needs;
   - `[tools] side_effects`: the side-effect tools it may call.
2. **The kernel is the only router.** It routes a published port value to the plugins that declared that input,
   and to no one else. It refuses to start when an input has no producer, a port has two producers, or a manifest
   does not match its plugin. Plugins never import, call or name each other.
3. **One model call per segment per need.** A plugin asks the kernel for a need (`ctx.ai(need, key, build)`); the
   first request for a (need, key) pair runs one model call, every other plugin with the same need gets that reply.
   The kernel counts every model request in the trace.
4. **No shared writable state between plugins.** Every output port has exactly one producer; the kernel owns the
   latest value and is the only writer of `results/` in the session folder. Surfaces render from results and view
   intents; the stage file becomes the stage surface's own projection with one writer.
5. **Results are persisted.** A port declared `persist = "project"` is saved back to the instance's project folder
   and read again at the next session's start.
6. **The meeting glossary is the first plugin.** In: `transcript.segment` and the persisted glossary file; out:
   `glossary`. Summary and to-do take `glossary` as an input. It is built from today's capture-terms and
   merge-terms blocks.
7. **Side effects only through declared tools.** A plugin reaches the outside world (for example a task
   distributor sending tasks to persons through a messenger) only through a tool the kernel binds from the
   instance's configuration. The default implementation records the call and sends nothing. Choosing a concrete
   messenger is its own decision (ADR 0013 parks Telegram).

### Naming

| Today | Canonical | Sense |
|---|---|---|
| block, `blocks/`, `Block*` | plugin, `plugins/`, `Plugin*` | working unit |
| plugin (parity harness, `tools/parity/plugins.py`, `--plugin`, `PARITY_PLUGIN_PATH`) | target directory (`--targets`, `PARITY_TARGETS_PATH`) | where the parity runner finds original targets |
| block (`Block`, `BlockBuilder`, `block_done`) | segment | piece of transcript |
| block host, `BlockHost` | kernel, `Kernel` | the router |
| event bus (outside `stt/`) | kernel | — |
| consumer (as a name) | session host | the process that runs a session |
| Bühne, buehne (in English text) | stage | meeting web view (the file `buehne.json` keeps its name until it is replaced) |
| stage (speech pipeline) | pipeline stage | always qualified |
| operator view | operator console | `surfaces/operator_console/` |
| contract (bare) | surface contract / plugin contract | always qualified |
| hook (output → input) | connection | kernel wiring |
| glossary (correction) | name list | `build_glossary` |
| terms (meeting content) | glossary, glossary entry | the meeting glossary plugin |

Unchanged: module (packaging unit, ADR 0001), surface, screens, session host, lane (until the lanes become AI
needs).

The rename lands as one codemod with a **compatibility shim**: `blocks.<x>` imports resolve to `plugins.<x>`
(same module object), `BlockHost`/`Block`/`BlockContext` stay as aliases, templates may still use `[[blocks]]`,
instances `[blocks.<id>]`, plugins `block.toml`, each with a `DeprecationWarning`. This repository runs its tests
with that warning as an error. The shim is removed by its own pull request once the vocabulary lint fails on any
deprecated term and is green, at least one tagged release carried the shim, and the maintainer confirms that the
known instance repositories run without the warning.

### Migration

ADR 0018's rule "no dual structure" is amended for the chains below: old and new paths may coexist while a chain
is open, bounded by a named equivalence test and a named removal pull request. A plugin without an `[io]` section
keeps today's broadcast until the last plugin has moved; the old fan-out path in the session host is deleted only
after a replayed recorded session gives the same outputs on the old and the new path. The old path never gets new
features.

Chains, in order: rename with shim; declared ports in the kernel; meeting glossary plugin; summary and to-do on the
contract with need deduplication; task distributor behind the side-effect tool seam; removal of the stage-state
multi-writer; deletion of the old fan-out path.

## Consequences

- Amends ADR 0008 (the contract gains declarations; the term becomes plugin), ADR 0018 (migration rule, see
  above), ADR 0035 (manifest file name `plugin.toml`), and the naming in ADRs 0001, 0007, 0017 and 0022. Their
  decisions stay; only their status lines change.
- `docs/architecture/target.md` §5 and the block inventory are updated by the chains that implement this.
- The number of model requests per segment becomes a test assertion (characterization tests first, then the
  kernel's trace).
- Reflect gains a glossary plugin; the template's plugin count (ADR 0010 says 12; 16 today) is the maintainer's
  call when that chain lands.
- Writing a plugin costs a manifest with declarations; in return the wiring of a template is readable and checked
  at start.

## Rejected options

- **Keep the broadcast, document dependencies in READMEs:** the 13 by-name dependencies exist precisely because
  nothing checks them.
- **A message broker or event bus process:** ADR 0017 keeps plugins in-process; routing by declaration needs a
  table, not a broker.
- **Plugins call each other through an interface:** reintroduces the coupling ADR 0008 removed.
- **Rename without a shim:** breaks every instance repository in one step.
- **Extend `PROVENANCE.toml` as the manifest:** it records imported prompt files (12 of 41 folders), a different
  concern; ADR 0035 already names a separate manifest.
````

**Run/Expected (acceptance)**
- `python scripts/check_adr_immutable.py` → exit 0
- `python3 -m pytest -q tests/test_adr_immutable.py` → passed
- The PR is open as a draft, carries the label `needs-human`, and is **not** merged by an agent

---

## Refactor chains (parked until ADR 0038 is merged by the maintainer)

Each chain is one issue and one PR. Every issue body starts with "Parked
until ADR 0038 is accepted." and carries `Closes #n` in its PR. The
interfaces below are the contract between the chains. A separate step cuts
each chain into a detailed TDD task list (D1). The Run/Expected line is the
acceptance command for each chain.

### WP R-g: Rename codemod blocks → plugins, with shim; lint switches to fail

**Before ADR:** no · **Depends on:** A1 merged, G3 · **Size:** L · **Hot spots:** every file; **no other R-* PR may be open**

- Issue title: `Rename blocks to plugins (ADR 0038), with a compatibility shim for instance repositories`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > ADR 0038 renames the working unit from "block" to "plugin", plus the
  > other renames in its naming table. This change does the rename in one
  > go:
  > - `blocks/` → `plugins/`, the identifiers, the docs and the UI strings
  >   in the table;
  > - a compatibility shim, so an instance repository that still uses the
  >   old names keeps working and gets a deprecation warning.
  >
  > The vocabulary lint switches from warn-only to failing.
  >
  > Acceptance: the suite passes; `python3 tools/glossary.py lint` exits 0
  > in fail mode; an import of `blocks.condense` still works and warns.

- **Files:**
  - `git mv blocks plugins`
  - New: `blocks/__init__.py` (shim finder only)
  - Moved: `shared/blocks.py` → `shared/kernel.py` (`Kernel`, `Plugin`,
    `PluginContext`). `shared/blocks.py` stays with the aliases and the
    warning class.
  - Renamed: `shared/block_registry.py` → `shared/plugin_registry.py`. The
    old name stays as a re-export.
  - `shared/templates.py` (`[[plugins]]` plus the alias), `shared/instance.py`
    (`plugin_config` plus the alias), `shared/manifest.py`
    (`MANIFEST_FILES = ("plugin.toml", "block.toml")`, error if both exist)
  - `blocks/*/block.toml` → `plugins/*/plugin.toml`
  - `pyproject.toml` (`testpaths`, `filterwarnings`)
  - `docs/glossary.md` (swap columns: canonical term into "Term")
  - `tools/glossary.py` (`LINT_MODE = "fail"`)
  - `docs/architecture/inventory_check.py` (scope `plugins`)
  - `tests/test_components_have_tests.py` (`COMPONENT_ROOTS`)
  - `gateway/segmenter.py` (`Block` → `Segment`, alias kept)
  - `tools/parity/plugins.py` → `tools/parity/targets_dir.py`. The flag
    `--plugin` becomes `--targets` and `PARITY_PLUGIN_PATH` becomes
    `PARITY_TARGETS_PATH`; both old names are kept as aliases with a
    warning. This runs **first** inside this PR, so "plugin" has one meaning
    when the codemod runs. It also touches `.github/workflows/tests.yml` if
    the parity steps pass the flag (check with
    `grep -n "plugin" .github/workflows/tests.yml`).
  - every doc and UI string the lint flags
- **Interface (shim):**

```python
# blocks/__init__.py
"""Compatibility alias (ADR 0038 §Naming): `blocks.<x>` is `plugins.<x>`.
Removed by its own PR once the removal condition in ADR 0038 holds."""
import importlib, importlib.abc, importlib.util, sys, warnings
from shared.blocks import CoThinkerRenameWarning

class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.startswith("blocks."):
            return importlib.util.spec_from_loader(name, self)
        return None
    def create_module(self, spec):
        new = "plugins." + spec.name[len("blocks."):]
        warnings.warn(f"{spec.name} is now {new} (ADR 0038)", CoThinkerRenameWarning, stacklevel=3)
        return importlib.import_module(new)
    def exec_module(self, module):
        sys.modules[module.__spec__.name if module.__spec__ else module.__name__] = module

sys.meta_path.insert(0, _Alias())
```

- **Shim tests:** `tests/test_rename_shim.py`:
  - `import blocks.condense` warns with `CoThinkerRenameWarning`, and
    `blocks.condense is plugins.condense`;
  - a template with `[[blocks]]` loads and warns; one with both keys raises;
  - an instance `[blocks.timer]` is returned by `plugin_config("timer")`
    with a warning;
  - a folder holding only `block.toml` loads with a warning; a folder
    holding both files raises.
- **Run/Expected:**
  - `python3 -m pytest -q` → all passed, no `CoThinkerRenameWarning`
    raised from repository code;
  - `python3 -m pytest -q tests/test_rename_shim.py` → `5 passed`;
  - `python3 tools/glossary.py lint` → exit 0, `vocabulary lint (fail): 0 findings`;
  - `python3 docs/architecture/inventory_check.py` → `OK`;
  - `cd stt && python -m pytest -q` → passed (the codemod touches `stt/`
    only if the lint flags something there; run it anyway, AGENTS.md 12).

### WP R-a: Declared-port routing inside `Kernel`

**Before ADR:** no · **Depends on:** R-g, S1, S2, S3 · **Size:** L · **Hot spots:** `shared/kernel.py`, `shared/session_runtime.py`

- Issue title: `Kernel routes plugin outputs to the plugins that declared them as inputs (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > Adds routing by declared ports to the kernel. A plugin with an `[io]`
  > section receives only the ports it declared. A plugin without one keeps
  > the old broadcast. The kernel refuses to start on an unconnected input
  > or a port with two producers.
  >
  > Acceptance: `python3 -m pytest -q tests/test_kernel_ports.py` passes,
  > and the characterization tests are unchanged and green.

- **Files:** `shared/kernel.py`, `shared/manifest.py` (`io_of(m) -> tuple[frozenset[str], frozenset[str]]`), `shared/blocks.py` (`EVENT_KINDS` gets `"port"`), new `tests/test_kernel_ports.py`
- **Interface:**

```python
CORE_PORTS = frozenset({"transcript.utterance", "transcript.segment", "transcript.partial",
                        "phase", "tick", "action", "agent.reply", "glossary.file"})
class WiringError(Exception): ...
class Kernel:
    def __init__(self, plugins, *, ctx_for, log=print, clock=time.time, observe=None,
                 manifests: Mapping[str, Manifest] | None = None) -> None: ...
    def routes(self) -> Mapping[str, tuple[str, ...]]: ...            # port -> subscriber ids
    def publish(self, port: str, data: Mapping[str, object], *, source: str) -> int: ...
    def dispatch(self, ev: CoreEvent) -> int: ...                       # legacy broadcast, unchanged
```

- **Test skeleton:**

```python
def test_unconnected_input_refuses_start():
    with pytest.raises(WiringError, match="input 'glossary' of 'summary' has no producer"):
        Kernel([summary_plugin()], ctx_for=ctx, manifests={"summary": m(inputs={"glossary"})}).start({})

def test_two_producers_refuse_start(): ...
def test_publish_reaches_only_declared_subscribers(): ...
def test_legacy_plugin_without_io_still_gets_every_dispatch(): ...
```

- **Run/Expected:**
  - `python3 -m pytest -q tests/test_kernel_ports.py tests/test_characterization_model_requests.py tests/test_characterization_stage_state.py` → all passed;
  - `python3 docs/architecture/inventory_check.py --plugins` → `0 mismatches`.

### WP R-b: Meeting glossary plugin

**Before ADR:** no · **Depends on:** R-a · **Size:** M · **Hot spots:** `plugins/glossary/` (new), `templates/reflect/template.toml`, `plugins/capture_terms/table.py`, `plugins/merge_terms/term_merge.py`

- Issue title: `Meeting glossary plugin: collect terms from the meeting and keep them across sessions (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > A `glossary` plugin for the meeting template:
  > - in: transcript segments and the glossary file from earlier sessions;
  > - out: the glossary, saved back to the instance's project folder.
  >
  > It reuses the term extraction of capture-terms and the merging of
  > merge-terms. Both stay available to InScribe unchanged.
  >
  > Acceptance: `python3 -m pytest -q plugins/glossary/tests` passes;
  > replaying the Reflect fixture writes `results/glossary.json` and
  > updates the project glossary file.

- **Files:** `plugins/glossary/{__init__.py,plugin.toml,README.md,tests/test_glossary_plugin.py}`, `templates/reflect/template.toml` (one entry), `shared/kernel.py` (`persist = "project"` writes)
- **Interface:** `plugin.toml`
  - `[io] inputs = ["transcript.segment", "glossary.file"]`, `outputs = ["glossary"]`
  - `[io.persist] glossary = "project"`
  - `[ai] needs = ["term-extraction"]`
  - output payload: `{"entries": [{"term": str, "definition": str, "first_seen": str, "count": int}]}`
- **Run/Expected:**
  - `python3 -m pytest -q plugins/glossary/tests tests/test_reflect_end_to_end.py` → passed;
  - `python3 docs/architecture/inventory_check.py --plugins` → `0 mismatches` (a new row `glossary`).

### WP R-c: Summary and to-do on the contract; AI-need deduplication

**Before ADR:** no · **Depends on:** R-b · **Size:** L · **Hot spots:** `gateway/consumer.py` (`block_done` region `:4060-4140`), `plugins/condense/__init__.py`, `plugins/decisions_tasks_questions/__init__.py`, `shared/kernel.py`

- Issue title: `Summary and to-do plugins declare their inputs, take the glossary, and share one model call per need (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > The condense (summary) and decisions-tasks-questions (to-do) plugins:
  > - declare their inputs and outputs;
  > - take the meeting glossary as an input;
  > - ask the kernel for their model needs instead of calling the model
  >   directly.
  >
  > The kernel makes one call per segment or topic per need and counts it.
  >
  > Acceptance: the model-request characterization test is updated in the
  > same PR to the new, lower or equal counts; the old path stays reachable
  > for legacy plugins.

- **Interface:** `ctx.ai(need: str, key: str, build: Callable[[], str]) -> str` on `PluginContext`; kernel trace `ai_request(need, key, cached: bool)`
- **Run/Expected:**
  - `python3 -m pytest -q tests/test_characterization_model_requests.py tests/test_kernel_ai_needs.py` → passed;
  - every count in the updated characterization test is ≤ the S1 count for the same profile, and the PR body lists before/after per profile.

### WP R-d: Task distributor and the side-effect tool seam

**Before ADR:** no · **Depends on:** R-c · **Size:** M · **Hot spots:** `plugins/task_distributor/` (new), `shared/kernel.py`, `shared/instance.py`

- Issue title: `Task distributor plugin: to-dos become tasks, sent through a declared side-effect tool (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > A task distributor plugin:
  > - in: to-dos; out: tasks;
  > - sends each task through `messenger.send`, a side-effect tool the
  >   kernel binds from the instance configuration.
  >
  > The default implementation records the call in the session folder and
  > sends nothing. A real messenger needs its own decision.
  >
  > Acceptance: `python3 -m pytest -q plugins/task_distributor/tests` passes,
  > and a plugin that calls an undeclared tool gets an error.

- **Interface:**
  - `ctx.tool(name: str) -> Callable[..., Mapping]` raises `ToolNotDeclared`
  - `[tools] side_effects = ["messenger.send"]`
  - instance: `[tools.messenger] impl = "log"`
  - the log implementation appends `{"tool", "to", "text", "at"}` to
    `side-effects.jsonl`
- **Run/Expected:** `python3 -m pytest -q plugins/task_distributor/tests tests/test_kernel_tools.py` → passed.

### WP R-e: Remove the stage-state multi-writer

**Before ADR:** no · **Depends on:** R-c, S2 · **Size:** L · **Hot spots:** `gateway/call_lane.py` (609, 856–923), `gateway/stage_surface.py` (230, 330, 378), `plugins/decisions_tasks_questions/policy_runner.py` (354, 373, 588, 597), `gateway/consumer.py` (`StageWriter`)

- Issue title: `Only the stage surface changes the stage state; the other modules publish results or intents (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > Today four modules change the in-memory stage state directly, two of
  > them without the writer's lock. After this change:
  > - the call lane and the policy runner publish view intents or kernel
  >   results;
  > - only the stage surface adapter turns them into stage state, under one
  >   lock.
  >
  > Acceptance: the stage-state characterization goldens are unchanged,
  > and a new guard test finds no `state.apply(`/`setattr(self._state` call
  > outside `gateway/stage_surface.py` and `gateway/stage_state.py`.

- **Run/Expected:**
  - `python3 -m pytest -q tests/test_characterization_stage_state.py tests/test_stage_file_single_writer.py tests/test_stage_state_single_mutator.py` → passed, goldens unchanged (`git diff --exit-code tests/golden/stage_state`);
  - `python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m2-stage-file.py.txt` → `state-mutate:` lists only `gateway/stage_surface.py`.

### WP R-f: Delete the old fan-out path after equivalence

**Before ADR:** no · **Depends on:** R-c, R-e · **Size:** M · **Hot spots:** `gateway/consumer.py`, `shared/kernel.py`

- Issue title: `Delete the old segment fan-out once a replayed session gives the same outputs on both paths (ADR 0038)`
- Issue body:

  > Parked until ADR 0038 is accepted.
  >
  > First an equivalence test: one recorded session is replayed through the
  > old broadcast path and the new declared-port path. It compares the
  > minutes, the stage file and the results. Only when that test is green,
  > the broadcast for legacy plugins and the old fan-out in the session host
  > are deleted, in the same PR as the test's switch from "both paths" to
  > "new path".
  >
  > Acceptance: the equivalence test was green on the commit before the
  > deletion (named in the PR); after the deletion the suite and the
  > characterization tests pass.

- **Files:** new `tests/test_equivalence_old_new_fanout.py`, which uses
  `consumer_harness.run_consumer(..., finals_spacing_s=<scaled t_start gaps>)`
  from S1 and runs once with `--fanout old` and once with `--fanout new`
  (a temporary flag, deleted in this PR).
- **Run/Expected:**
  - before the deletion commit: `python3 -m pytest -q tests/test_equivalence_old_new_fanout.py` → passed;
  - after: `python3 -m pytest -q` → all passed;
  - `grep -n "def dispatch" shared/kernel.py` → nothing (the broadcast is gone), or only a delegate to `publish`.

---

## Planner review (after the plan run)

Re-measured by the planner on `f1f270cad`, not taken from the plan run's report:

- M2 (`probe-m2-stage-file.py.txt`) and M4 (`probe-m4-blocks.py.txt`) re-run: identical counts
  (3 disk-write sites / 17 publish sites in 4 files / 24 state-mutate sites in 4 files; 41 block
  folders, 12 `PROVENANCE.toml`). `grep -rln 'kind (==|!=) "block_output"' blocks` → 32 folders.
- `gateway/consumer.py:4060/4075/4098/4140/2913` and `shared/blocks.py:171-175` read: they match
  the cited roles. `git ls-files '*block.toml'` → 0; ADR 0035 line 29 names `block.toml`.
- Added WP D1 (#366, the four user questions). This effort owns #366, and its terminology part is
  covered by G2/G4.
- Every task above carries Run/Expected lines (`### Task` and `### WP R-*` sections, checked by a
  script that counts the `Run`/`Expected` lines per section).

## Self-review against the spec

| Spec section | Covered by |
|---|---|
| §1 picture A checked | measurements M1/M2; W1 judged rows cite them |
| §2 Δ1 declared ports | S3, A1, R-a |
| §2 Δ2 one call per need | S1, A1, R-c |
| §2 Δ3 no shared writable state | S2, A1, R-e |
| §2 Δ4/Δ5 meeting glossary, persisted | A1, R-b |
| §2 Δ6 side-effect tools | A1, R-d |
| §2 Δ7 vocabulary | G2, G3, A1 §Naming, R-g |
| §2 Δ8 strangler fig | A1 §Migration, R-a (legacy broadcast), R-f (equivalence before deletion) |
| §3 ADR conflicts | A1 (status lines, 0018 amendment, 0013 note) |
| §5 glossary B, manifest, generator, checks a/b/c, UI coverage | G1, G2, G3, G4 |
| §6 rename table | G2 (columns), A1 (decision), R-g (codemod) |
| §7 shim | R-g |
| §8 drift audit, #94 | W1, W1f, W2 |
| §9 safety net, slot table | S1, S2, S3 |
| §11 assumptions | the ANNAHME steps in G3 (Vale scopes, release asset), G4 (stage seam), S1 (fake_stt spacing, fake_openai route), A1 (immutability check), W2 (CI key) |
