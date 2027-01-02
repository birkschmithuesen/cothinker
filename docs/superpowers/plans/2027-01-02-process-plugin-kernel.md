# Process-plugin kernel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the process-plugin kernel into this repository and move every plugin onto it, one checkable pull request
at a time, while `main` can always run Meet Dev.

**Architecture:** The new side is imported unedited into one folder, `next/`, and runs beside the old code. Every plugin is
ported on its own and compared with a recording of the old plugin. A template switches when all its plugins pass, then its
old path is removed. Design: [design spec](../specs/2027-01-02-process-plugin-kernel-design.md); all plugins:
[inventory](../specs/2027-01-02-process-plugin-kernel-inventory.md); missing kernel parts:
[gaps](../specs/2027-01-02-process-plugin-kernel-gaps.md).

**Tech Stack:** Rust 1.100.1, cargo-nextest 0.9.154, cargo-deny 0.22.3; Python 3.13 with uv 0.11.32 on the new side, Python
3.11 on the old one; Node 22.24.0 with pnpm 10.28.0; GitHub Actions.

## Global Constraints

- One task is one pull request from `main`, opened as a draft, for one issue (`Closes #n`). The issue needs `agent-ready`.
- **`meet-dev` is green before every merge.** Until Task 17 no task changes `gateway/`, `shared/`, `stage/`, `blocks/`
  (later `plugins/`), `surfaces/` or `templates/`.
- Anything under `next/kernel/` or `next/protocol/` needs an approving review by the kernel maintainer.
- Imported files are not edited, with the one exception of Task 13. Our own files sit beside them.
- Every text is English and names no person, no login, no real event and no internal tool.
- Commits: `git commit -s`, no `Co-Authored-By:` trailer with a real mailbox.
- New `.py` files outside `next/` start with the licence header that `tools/glossary.py` has, with the year 2027. It is left
  out below.
- Code under `next/` has no comments and passes ruff, pyright (strict), biome and tsc with the imported settings.
- Plugin types use only object, list, string, string with fixed values, number and integer. No plugin declares a
  permission before the kernel can grant one, and none works around that.
- `ANNAHME:` marks a fact nobody could check yet; the step that needs it checks it.

**What is tested.** Tasks 2 to 13 were applied to a fresh copy of this repository with the code taken from this text: all
new and imported tests of the new side pass (377), and so do the Meet Dev list and the new root tests. The workflow files and
the service files have not run. Tasks 14 to 18 wait on kernel parts that do not
exist; they fix the interface and the proof, not the code. Before each of them starts, its gap issue gets a short plan of
its own.

## Files and what they are for

| File | Responsibility | Task |
|---|---|---|
| `.github/CODEOWNERS` | who owns which path | 2 |
| `scripts/check_owner_approval.py`, `.github/workflows/owner-approval*.yml` | no owned change without its owner | 2 |
| `next/kernel-snapshot.toml` | which snapshot, which paths | 3 |
| `scripts/replay_snapshot.py` | carry a later snapshot to `main` | 3 |
| `.github/workflows/next.yml` | the job `new-kernel` | 4, 5 |
| `tools/glossary_terms.py`, `docs/glossary-map.toml` | terms from one source | 7 |
| `tools/port_baseline.py`, `tests/port_baselines/` | what the old plugins do | 8 |
| `next/plugins/<name>-python/` | one ported plugin each | 9 to 12, 15, 16 |
| `next/tests/replayed.py` | plays the recording into a ported plugin | 9 |
| `next/tests/meet_dev_gate.txt` | the Meet Dev tests of the new side | 9 and every later Meet Dev task |

---

# Wave 0: import, checks, glossary

Order: 1 and 2 at once; 3; 4; 5; then 6 and 7 in any order. Task 7 also waits for pull request #482.

### Task 1: Install the new side's tools on the development machine

An operations task without a pull request. CI does not need it. No other task may assume `cargo` on that machine before
it is done.

**Files:**
- Create (on the machine, not in the repository): `~/.local/opt/rust-1.100.1/`, `~/.local/opt/kernel-crates/`,
  `~/.local/opt/new-kernel.env`

**Interfaces:**
- Produces: `. ~/.local/opt/new-kernel.env` puts `cargo`, `cargo-nextest`, `cargo-deny`, `pnpm` on the path and points cargo
  at the vendored crates.

- [ ] **Step 1: Fetch three archives**

Use the machine's checked download route. With direct access, `curl -fLO` does the same:

```
https://static.rust-lang.org/dist/rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz
https://github.com/nextest-rs/nextest/releases/download/cargo-nextest-0.9.154/cargo-nextest-0.9.154-x86_64-unknown-linux-gnu.tar.gz
https://github.com/EmbarkStudios/cargo-deny/releases/download/0.22.3/cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz
```

- [ ] **Step 2: Check them**

Save as `new-kernel.sha256` beside the archives:

```
cf0d1dc00dbccc0bc63ec0bdb3da8bafe3e969cb3fbfa36dc5e6205467a50fea  rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz
4168dffaa1d41dd9490c7027e4f59fe654d0a139cebcc96bf418d42c7c4b0e31  cargo-nextest-0.9.154-x86_64-unknown-linux-gnu.tar.gz
f035cdae94653ba549241b4ef9e442b35649e9f7f5c1ee462381571763a9ff8c  cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz
```

Run: `sha256sum -c new-kernel.sha256`
Expected: three lines ending in `OK`

- [ ] **Step 3: Install them without root**

```bash
mkdir -p rust-archive ~/.local/opt/rust-1.100.1
tar -xJf rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz -C rust-archive --strip-components=1
bash rust-archive/install.sh --prefix="$HOME/.local/opt/rust-1.100.1" --disable-ldconfig \
  --components=rustc,cargo,rust-std-x86_64-unknown-linux-gnu,clippy-preview,rustfmt-preview
tar -xzf cargo-nextest-0.9.154-x86_64-unknown-linux-gnu.tar.gz -C ~/.local/opt/rust-1.100.1/bin
tar -xzf cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz -C ~/.local/opt/rust-1.100.1/bin \
  --strip-components=1 --wildcards '*/cargo-deny'
```

- [ ] **Step 4: Vendor the crates**

The script checks every crate against `Cargo.lock`. Its last argument is the download command of the machine; it is called
with `<url> --sha256 <sum> -o <file>`.

```bash
git fetch origin kernel-fork
git show origin/kernel-fork:Cargo.lock > /tmp/kernel-Cargo.lock
python3 -I docs/superpowers/specs/2027-01-02-process-plugin-kernel-design-probe-fetch-crates.py.txt \
  /tmp/kernel-Cargo.lock ~/.local/opt/kernel-crates <download command>
```

Expected: `100 of 100 crates fetched and verified`

- [ ] **Step 5: Python, pnpm and the environment file**

`--no-bin` matters: without it uv also puts a `python3.13` link into `~/.local/bin`.

```bash
uv python install 3.13 --no-bin
npm install --prefix ~/.local/opt/pnpm pnpm@10.28.0
mkdir -p ~/.local/opt/new-kernel-cargo
cat > ~/.local/opt/new-kernel-cargo/config.toml <<EOF
[source.crates-io]
replace-with = "vendored"
[source.vendored]
directory = "$HOME/.local/opt/kernel-crates/vendor"
EOF
cat > ~/.local/opt/new-kernel.env <<'EOF'
export CARGO_HOME="$HOME/.local/opt/new-kernel-cargo"
export PATH="$HOME/.local/opt/rust-1.100.1/bin:$HOME/.local/opt/pnpm/node_modules/.bin:$PATH"
EOF
```

- [ ] **Step 6: Prove it with a build outside the repository**

```bash
mkdir -p /tmp/kernel-build
git archive origin/kernel-fork Cargo.toml Cargo.lock rust-toolchain.toml deny.toml kernel protocol | tar -x -C /tmp/kernel-build
. ~/.local/opt/new-kernel.env
cargo build --locked --offline --manifest-path /tmp/kernel-build/Cargo.toml
```

Run: `/tmp/kernel-build/target/debug/cothinker --help`
Expected: first line `Runs meetings in which plugins listen, think and show results`

When `Cargo.lock` changes later, steps 4 and 6 are repeated into a new, empty folder.

### Task 2: No kernel change without the kernel maintainer

**Files:**
- Create: `.github/CODEOWNERS`, `scripts/check_owner_approval.py`, `.github/workflows/owner-approval.yml`,
  `.github/workflows/owner-approval-again.yml`
- Test: `tests/test_owner_approval.py`

**Interfaces:**
- Produces: `python3 scripts/check_owner_approval.py <owner/repo> <number>`, exit 0 or 1; the check `owner-approval`.

**Meet Dev stays startable:** no runtime file changes. **Must not touch:** anything outside the files above.
**Waits on:** the decision "The kernel lives in this repository and changes only with the kernel maintainer's approval" is
accepted, with the paths `next/kernel/` and `next/protocol/`.

- [ ] **Step 1: Write the failing tests**

`tests/test_owner_approval.py`:

```python
"""python3 -m pytest -q tests/test_owner_approval.py"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_owner_approval as check  # noqa: E402

RULES = check.parse("# owners\n/next/kernel/ @Kernel-Owner\n")
KERNEL = [{"filename": "next/kernel/src/main.rs"}]


def review(who, state="APPROVED", commit="head"):
    return {"user": {"login": who}, "state": state, "commit_id": commit}


def missing(files=KERNEL, reviews=(), author="someone"):
    return check.missing(list(files), list(reviews), author, "head", RULES)


def test_a_change_outside_the_owned_paths_needs_nothing():
    assert missing([{"filename": "tools/x.py"}, {"filename": "next/kernel-snapshot.toml"}]) == []


def test_a_kernel_change_without_a_review_is_reported():
    assert missing() == ["next/kernel/src/main.rs"]


def test_the_owners_approval_counts_in_any_case():
    assert missing(reviews=[review("kernel-owner")]) == []


def test_someone_elses_approval_does_not_count():
    assert missing(reviews=[review("somebody")]) != []


def test_an_approval_of_an_older_commit_does_not_count():
    assert missing(reviews=[review("kernel-owner", commit="older")]) != []


@pytest.mark.parametrize("state", ["CHANGES_REQUESTED", "DISMISSED"])
def test_a_later_verdict_replaces_the_approval(state):
    assert missing(reviews=[review("kernel-owner"), review("kernel-owner", state)]) != []


def test_a_later_comment_keeps_the_approval():
    assert missing(reviews=[review("kernel-owner"), review("kernel-owner", "COMMENTED")]) == []


def test_the_owners_own_pull_request_passes():
    assert missing(author="Kernel-Owner") == []


def test_moving_a_file_out_of_the_kernel_is_a_kernel_change():
    moved = [{"filename": "x.rs", "previous_filename": "next/kernel/src/x.rs"}]
    assert missing(moved) == ["next/kernel/src/x.rs"]


def test_a_pattern_the_check_cannot_read_is_an_error():
    with pytest.raises(ValueError):
        check.parse("*.rs @kernel-owner\n")
```


- [ ] **Step 2: Run them**

Run: `python3 -m pytest -q tests/test_owner_approval.py`
Expected: an error, `No module named 'scripts.check_owner_approval'`

- [ ] **Step 3: Write the check and the owners**

`scripts/check_owner_approval.py`:

```python
"""Fail when a pull request changes an owned path without its owner's approval.

Owners come from `.github/CODEOWNERS` only. The workflow runs this file and
CODEOWNERS from the base branch, so a pull request cannot change its own rule.
An owner's own pull request counts as approved (GitHub does not let an author
approve it). An approval counts only for the newest commit.

No maintained action because: GitHub's own code-owner rule ignores an owner
without write access, and the maintained alternatives read their own file
format, which would be a second list of owners.

    python3 scripts/check_owner_approval.py <owner/repo> <pull request number>

Exit: 0 approved or nothing owned is touched, 1 an approval is missing.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CODEOWNERS = Path(__file__).resolve().parents[1] / ".github" / "CODEOWNERS"


def parse(text: str) -> list[tuple[str, frozenset[str]]]:
    """(path prefix, owners) per line. Only `/folder/` and `/file` are allowed."""
    rules = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].split()
        if not line:
            continue
        pattern, owners = line[0], frozenset(o.lstrip("@").lower() for o in line[1:])
        if not pattern.startswith("/") or "*" in pattern or not owners:
            raise ValueError(f"CODEOWNERS: cannot check {raw!r}; use /folder/ or /file")
        rules.append((pattern[1:], owners))
    return rules


def owners_of(path: str, rules: list[tuple[str, frozenset[str]]]) -> frozenset[str]:
    """The last matching line wins, as on GitHub."""
    found: frozenset[str] = frozenset()
    for prefix, owners in rules:
        if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
            found = owners
    return found


def missing(files: list[dict], reviews: list[dict], author: str, head: str,
            rules: list[tuple[str, frozenset[str]]]) -> list[str]:
    last: dict[str, dict] = {}
    for review in reviews:                      # the API lists them oldest first
        if review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED") and review["user"]:
            last[review["user"]["login"].lower()] = review
    approved = {who for who, review in last.items()
                if review["state"] == "APPROVED" and review["commit_id"] == head}
    approved.add(author.lower())
    paths = {name for file in files
             for name in (file["filename"], file.get("previous_filename")) if name}
    return sorted(path for path in paths
                  if (owners := owners_of(path, rules)) and not owners & approved)


def api(path: str) -> list[dict]:
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", path],
                         check=True, capture_output=True, text=True).stdout
    return [item for page in json.loads(out)
            for item in (page if isinstance(page, list) else [page])]


def main(argv: list[str]) -> int:
    repo, number = argv
    pull = api(f"repos/{repo}/pulls/{number}")[0]
    open_paths = missing(
        api(f"repos/{repo}/pulls/{number}/files?per_page=100"),
        api(f"repos/{repo}/pulls/{number}/reviews?per_page=100"),
        pull["user"]["login"], pull["head"]["sha"], parse(CODEOWNERS.read_text("utf-8")))
    for path in open_paths:
        print(f"{path}: needs an approving review by its owner in .github/CODEOWNERS")
    if not open_paths:
        print("owner approval ok")
    return 1 if open_paths else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```


`.github/CODEOWNERS`:

```
# The one list of owners. scripts/check_owner_approval.py reads it.
# Only /folder/ and /file patterns; the last matching line wins.
/next/kernel/    @<kernel-maintainer>
/next/protocol/  @<kernel-maintainer>
```

The maintainer puts the account in. As long as the placeholder stands there, every change to those folders is refused.

- [ ] **Step 4: Run the tests**

Run: `python3 -m pytest -q tests/test_owner_approval.py`
Expected: `11 passed`

- [ ] **Step 5: Write the workflows**

Both run code from the base branch only, never from the pull request.

`.github/workflows/owner-approval.yml`:

```yaml
name: owner-approval
on:
  pull_request_target:
    branches: [main]
    types: [opened, synchronize, reopened, ready_for_review, edited]

permissions:
  contents: read
  pull-requests: read

jobs:
  owner-approval:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      # The base branch on purpose: a pull request must not change its own rule.
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          persist-credentials: false
      - env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          NUMBER: ${{ github.event.pull_request.number }}
        run: python3 scripts/check_owner_approval.py "$REPO" "$NUMBER"
```

`.github/workflows/owner-approval-again.yml`:

```yaml
# A review does not start owner-approval by itself, so this runs it again.
name: owner-approval-again
on:
  pull_request_review:
    types: [submitted, dismissed]

permissions:
  actions: write

jobs:
  again:
    # A fork's token may not do this; there the maintainer runs the check again by hand.
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          BRANCH: ${{ github.event.pull_request.head.ref }}
        run: |
          run=$(gh run list --repo "$REPO" --workflow owner-approval.yml --branch "$BRANCH" \
            --limit 1 --json databaseId --jq '.[0].databaseId')
          test -n "$run"
          gh run rerun "$run" --repo "$REPO"
```

Run: `python3 -c "import yaml; [yaml.safe_load(open(f'.github/workflows/owner-approval{x}.yml')) for x in ('', '-again')]"`
Expected: no output

- [ ] **Step 6: Commit**

```bash
git add .github/CODEOWNERS .github/workflows/owner-approval.yml .github/workflows/owner-approval-again.yml scripts/check_owner_approval.py tests/test_owner_approval.py
git commit -s -m "ci: refuse a kernel change without its owner's approval" -m "Reason: GitHub's own code-owner rule ignores an owner without write access."
```

- [ ] **Step 7: Drill, after the merge**

`pull_request_target` runs only once the workflow is on `main`. Three checks, on a pull request that is closed afterwards
and that adds `next/kernel/drill.txt`:

1. The check `owner-approval` is red and names the file.
2. After an approval by the owner it turns green without a push. ANNAHME: `gh run list --branch` finds the run of a
   `pull_request_target` event. If not, use `--json headBranch,databaseId` without `--branch` and pick the run by its title.
3. An approval from the owner **without write access** is reported as `APPROVED`:
   `gh api repos/<owner/repo>/pulls/<n>/reviews --jq '.[].state'`. If not, write access is required, not only recommended.

- [ ] **Step 8: Hand steps of the maintainer**

Replace the placeholder; invite the account; add the ruleset for `main` with the checks `meet-dev` and `owner-approval`,
later also `new-kernel` (Task 5).

### Task 3: A record of the snapshot and a way to take the next one

**Files:**
- Create: `next/kernel-snapshot.toml`, `next/README.md`, `scripts/replay_snapshot.py`
- Modify: `README.md` (repo map, one line)
- Test: `tests/test_replay_snapshot.py`

**Interfaces:**
- Produces: `python3 scripts/replay_snapshot.py check` and `... replay <commit>`; the record with `commit` and `paths`,
  paths relative to the snapshot's root.

**Meet Dev stays startable:** no runtime file changes. **Must not touch:** anything outside the files above.

- [ ] **Step 1: Write the failing tests**

`tests/test_replay_snapshot.py`:

```python
"""python3 -m pytest -q tests/test_replay_snapshot.py"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import replay_snapshot  # noqa: E402

LINES = "".join(f"line {n}\n" for n in range(1, 21))


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def commit_files(root: Path, files: dict[str, str]) -> str:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "c")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    """(root, second snapshot): next/ holds the first one; histories are unrelated."""
    root = tmp_path / "r"
    root.mkdir()
    git(root, "init", "-q", "-b", "kernel-fork")
    first = commit_files(root, {"kernel/a.rs": LINES, "notes/n.md": "n\n"})
    second = commit_files(root, {"kernel/a.rs": LINES + "line 21\n",
                                 "kernel/b.rs": "new\n", "notes/n.md": "changed\n"})
    git(root, "checkout", "-q", "--orphan", "main")
    git(root, "rm", "-rqf", ".")
    commit_files(root, {"next/kernel/a.rs": LINES, "next/kernel-snapshot.toml":
                        f'commit = "{first}"\npaths = ["kernel"]\n'})
    return root, second


def test_replays_changed_and_new_files_and_moves_the_record(repo, capsys):
    root, second = repo
    assert replay_snapshot.replay(root, second) == 0
    assert (root / "next/kernel/a.rs").read_text().endswith("line 21\n")
    assert (root / "next/kernel/b.rs").read_text() == "new\n"
    assert not (root / "notes").exists() and not (root / "next/notes").exists()
    assert replay_snapshot.read_record(root)[0] == second
    assert "not imported at the top level: notes" in capsys.readouterr().out
    assert replay_snapshot.check(root) == []


def test_keeps_our_own_change(repo):
    root, second = repo
    commit_files(root, {"next/kernel/a.rs": "ours\n" + LINES})
    assert replay_snapshot.replay(root, second) == 0
    text = (root / "next/kernel/a.rs").read_text()
    assert text.startswith("ours\n") and text.endswith("line 21\n")


def test_reports_a_conflict_on_the_same_line(repo):
    root, second = repo
    commit_files(root, {"next/kernel/a.rs": LINES + "ours\n"})
    assert replay_snapshot.replay(root, second) == 1
    assert "UU next/kernel/a.rs" in git(root, "status", "--short")


def test_refuses_a_snapshot_that_does_not_descend_from_the_recorded_one(repo):
    root, _ = repo
    assert replay_snapshot.replay(root, "main") == 2


def test_check_names_a_missing_import(repo):
    root, _ = repo
    record = root / "next/kernel-snapshot.toml"
    record.write_text(record.read_text().replace('["kernel"]', '["kernel", "gone"]'))
    assert len(replay_snapshot.check(root)) == 2


def test_with_nothing_imported_only_the_record_moves(repo):
    root, second = repo
    record = root / "next/kernel-snapshot.toml"
    commit_files(root, {"next/kernel-snapshot.toml":
                        record.read_text().replace('["kernel"]', "[]")})
    assert replay_snapshot.replay(root, second) == 0
    assert git(root, "diff", "--cached", "--name-only") == "next/kernel-snapshot.toml"
```


- [ ] **Step 2: Run them**

Run: `python3 -m pytest -q tests/test_replay_snapshot.py`
Expected: an error, `No module named 'scripts.replay_snapshot'`

- [ ] **Step 3: Write the script, the record and the folder's README**

`scripts/replay_snapshot.py`:

```python
"""Carry a later kernel snapshot to this branch (no shared history needed).

`next/kernel-snapshot.toml` records the snapshot commit `next/` was taken from
and the imported paths. This script applies what changed between that commit
and a newer snapshot to `next/`, and moves the record. A conflict stays in the
working tree as a normal three-way conflict.

    python3 scripts/replay_snapshot.py check
    python3 scripts/replay_snapshot.py replay <new snapshot commit>

Exit: 0 done, 1 conflicts or a failed check, 2 wrong use.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

RECORD = Path("next/kernel-snapshot.toml")
PREFIX = "next"


def git(root: Path, *args: str, data: bytes | None = None, check: bool = True):
    return subprocess.run(["git", *args], cwd=root, input=data, check=check,
                          capture_output=True)


def read_record(root: Path) -> tuple[str, list[str]]:
    record = tomllib.loads((root / RECORD).read_text(encoding="utf-8"))
    return record["commit"], list(record["paths"])


def check(root: Path) -> list[str]:
    """Every recorded path exists in the recorded snapshot and under next/."""
    commit, paths = read_record(root)
    errors = []
    for path in paths:
        if git(root, "cat-file", "-e", f"{commit}:{path}", check=False).returncode:
            errors.append(f"{path}: not in snapshot {commit[:9]}")
        if not (root / PREFIX / path).exists():
            errors.append(f"{PREFIX}/{path}: recorded as imported, but missing")
    return errors


def replay(root: Path, new: str) -> int:
    old, paths = read_record(root)
    new = git(root, "rev-parse", "--verify", f"{new}^{{commit}}").stdout.decode().strip()
    if git(root, "merge-base", "--is-ancestor", old, new, check=False).returncode:
        print(f"{new[:9]} does not descend from the recorded snapshot {old[:9]}")
        return 2
    if git(root, "status", "--porcelain", "--untracked-files=no").stdout:
        print("commit or drop your local changes first")
        return 2
    patch = b""
    if paths:  # without a path, git would compare the whole snapshot
        patch = git(root, "diff", "--binary", "--full-index", old, new, "--", *paths).stdout
    rc = 0
    if patch:
        done = git(root, "apply", "--3way", "--index", f"--directory={PREFIX}",
                   data=patch, check=False)
        rc = 1 if done.returncode else 0
        sys.stdout.write(done.stderr.decode())
    record = root / RECORD
    text = record.read_text(encoding="utf-8")
    record.write_text(re.sub(r'(?m)^commit = ".*"$', f'commit = "{new}"', text),
                      encoding="utf-8")
    git(root, "add", str(RECORD))
    top = git(root, "ls-tree", "--name-only", new).stdout.decode().split("\n")
    known = {path.split("/")[0] for path in paths}
    print("not imported at the top level: "
          + ", ".join(name for name in top if name and name not in known))
    print("conflicts: resolve them, then commit" if rc else f"replayed {old[:9]}..{new[:9]}")
    return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    commands.add_parser("replay").add_argument("commit")
    args = parser.parse_args(argv)
    if args.command == "replay":
        return replay(args.root, args.commit)
    errors = check(args.root)
    print("\n".join(errors) or "snapshot record ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
```


`next/kernel-snapshot.toml`:

```toml
# Which snapshot of the migration repository next/ was taken from, and what.
# Changed by scripts/replay_snapshot.py and by the import pull requests only.
commit = "4cb8c369ad6cc467b4bab4e88fdb059b01ca8562"  # pragma: allowlist secret (a git commit id)
paths = []
```

`next/README.md`:

```markdown
# The new kernel

CoThinker is moving to a kernel that runs every plugin as its own process. This folder is that new side. It is its own
project, with its own tools, and it does not use the code around it. Once every plugin has moved, this folder becomes the
root of the repository.

## Rules

- Most files here are imported unchanged. `kernel-snapshot.toml` says from which snapshot, and which paths. Put our own
  files beside them instead of editing them, so that the next snapshot fits.
- `kernel/` and `protocol/` change only with the kernel maintainer's approval (`.github/CODEOWNERS`).
- `GLOSSARY.md` defines the terms. A new or changed term needs the maintainer's approval.
- `reference/cothinker` is a link to the repository root. The Old UI adapter finds the old pages through it.

## Run everything

You need Rust (the version is in `rust-toolchain.toml`), cargo-nextest, cargo-deny, uv, Node and pnpm. In this folder:

    scripts/check.sh

## Watch a played-back meeting

    uv sync --all-packages && pnpm install && cargo build
    target/debug/cothinker start setups/example.json
    uv run python -m old_ui_adapter adapter/settings.json

The second and third command each keep a terminal. The third one prints the addresses of the old pages.

## Take a newer snapshot

In the repository root, on a branch from `main`:

    git fetch origin kernel-fork
    python3 scripts/replay_snapshot.py replay origin/kernel-fork

Resolve what it reports as a conflict. For `uv.lock` and `pnpm-lock.yaml`, take the snapshot's file and run `uv lock` and
`pnpm install` in this folder. Then open one pull request.
```

In `README.md`, in the code block under "Repo map", add before the line that starts with `templates/`:

```
next/        the new kernel and the plugins that moved to it: its own project, see next/README.md
```

- [ ] **Step 4: Run the tests**

Run: `python3 -m pytest -q tests/test_replay_snapshot.py tests/test_repo_map.py`
Expected: all pass

Run: `git fetch origin kernel-fork` and then `python3 scripts/replay_snapshot.py check`
Expected: `snapshot record ok`

- [ ] **Step 5: Commit**

```bash
git add next/kernel-snapshot.toml next/README.md README.md scripts/replay_snapshot.py tests/test_replay_snapshot.py
git commit -s -m "feat: record the kernel snapshot and replay a later one" -m "Reason: the snapshot branch shares no history with main, so a merge conflicts on every path that is not imported yet."
```

### Task 4: Import the kernel and its protocol

**Files:**
- Create by import: `next/{Cargo.toml,Cargo.lock,rust-toolchain.toml,deny.toml,.gitignore}`, `next/kernel/`, `next/protocol/`
- Create: `.github/workflows/next.yml`
- Modify: `next/kernel-snapshot.toml`

**Interfaces:**
- Consumes: the record of Task 3.
- Produces: the program `next/target/debug/cothinker`; the CI job `new-kernel`.

**Meet Dev stays startable:** nothing outside `next/` uses it. **Must not touch:** any imported file's content.
**Waits on:** Tasks 2 and 3; the decision "Adopt the process-plugin kernel" is merged; the kernel maintainer approves the
pull request and has agreed to `CLA.md` for the imported work (`CONTRIBUTING.md`, section 1).

- [ ] **Step 1: Import**

`git checkout origin/kernel-fork -- <paths>` would write to the repository root. This writes to `next/`:

```bash
git fetch origin kernel-fork
git archive 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562 Cargo.toml Cargo.lock rust-toolchain.toml deny.toml .gitignore kernel protocol | tar -x -C next
```

In `next/kernel-snapshot.toml`:

```toml
paths = [
  "Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "deny.toml", ".gitignore",
  "kernel", "protocol",
]
```

- [ ] **Step 2: Prove that nothing was changed**

```bash
git add next
git rev-parse 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562:kernel
git write-tree --prefix=next/kernel/
git rev-parse 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562:protocol
git write-tree --prefix=next/protocol/
```

Expected: the first two lines are the same hash, and the last two are

- [ ] **Step 3: Build and test**

Run, in `next/`: `cargo build --locked`
Expected: `Finished`

Run, in `next/`: `cargo nextest run --workspace --locked`
Expected: `7 tests run: 7 passed, 0 skipped`

- [ ] **Step 4: Write the CI job**

`.github/workflows/next.yml`:

```yaml
name: next
on:
  pull_request:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: next-${{ github.ref }}
  cancel-in-progress: true

jobs:
  new-kernel:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    defaults:
      run:
        working-directory: next
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
      - name: the imported paths are complete
        working-directory: .
        run: |
          git fetch origin kernel-fork
          python3 scripts/replay_snapshot.py check
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2
        with:
          workspaces: next
      - uses: taiki-e/install-action@81b89d44df846439960c6ad4e5581e1a72ab5ba7 # v2
        with:
          tool: cargo-nextest@0.9.154,cargo-deny@0.22.3
      - run: cargo fmt --all --check
      - run: cargo clippy --workspace --all-targets --locked
        env:
          CARGO_BUILD_WARNINGS: deny
      - run: cargo deny --locked check -D warnings
      - run: cargo nextest run --workspace --locked
```

- [ ] **Step 5: Commit**

```bash
git add next .github/workflows/next.yml
git commit -s -m "feat: import the process-plugin kernel and its protocol" -m "Reason: first step of adopting the kernel; nothing uses it yet."
```

Run: `python3 tools/publish_check.py --repo .`
Expected: `CLEAN: 0 hits`

### Task 5: Import the adapter, the speech playback, the test plugins and the whole-meeting tests

**Files:**
- Create by import, all under `next/`: `.node-version .python-version biome.json package.json pnpm-lock.yaml
  pnpm-workspace.yaml pyproject.toml tsconfig.json uv.lock vitest.config.ts`, `adapter/`, `meetings-text/`, `plugins/`,
  `scripts/`, `setups/`, `speech/`, `tests/`
- Create: `next/reference/cothinker` (link to `../..`)
- Modify: `next/kernel-snapshot.toml`, `.github/workflows/next.yml`, `.secrets.baseline:131`

**Interfaces:**
- Consumes: `next/target/debug/cothinker`.
- Produces: `next/scripts/check.sh`, which runs every check of the new side; the test helpers later tasks use:
  `tests.conftest.{StartMeeting, Steer, OpenOldPages}`, `tests.invented_setup.{node, wire, setup, fields, input_, output,
  write_setup}`, `tests.steered.Steered`.

**Meet Dev stays startable:** nothing outside `next/` uses it. The adapter only reads the old pages. **Must not touch:** any
imported file's content; `surfaces/`.

- [ ] **Step 1: Import and link**

```bash
git fetch origin kernel-fork
git archive 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562 .node-version .python-version biome.json package.json pnpm-lock.yaml pnpm-workspace.yaml pyproject.toml tsconfig.json uv.lock vitest.config.ts adapter meetings-text plugins scripts setups speech tests | tar -x -C next
mkdir -p next/reference
ln -s ../.. next/reference/cothinker
```

In `next/kernel-snapshot.toml`:

```toml
paths = [
  "Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "deny.toml", ".gitignore",
  "kernel", "protocol",
  ".node-version", ".python-version", "biome.json", "package.json", "pnpm-lock.yaml",
  "pnpm-workspace.yaml", "pyproject.toml", "tsconfig.json", "uv.lock", "vitest.config.ts",
  "adapter", "meetings-text", "plugins", "scripts", "setups", "speech", "tests",
]
```

- [ ] **Step 2: Keep the secrets check useful**

The check takes the hashes in `next/pnpm-lock.yaml` for secrets (99 findings). In `.secrets.baseline`, change the one
pattern under `should_exclude_file`:

```json
        "^(publish/EXPORT|\\.secrets\\.baseline|next/pnpm-lock\\.yaml)$"
```

- [ ] **Step 3: Run every check of the new side**

Run, in `next/`: `scripts/check.sh`
Expected: `ok` in front of every part, and `All checks passed`; 354 Python tests, 49 TypeScript tests

If all tests with a TypeScript plugin wait and fail, `pnpm install` did not run: they need the package `zod`.

- [ ] **Step 4: Run what the old side could notice**

Run: `python3 -m pytest --collect-only -q`
Expected: the same number in the last line as on `main` (8,401 at the time of planning, plus the tests of Tasks 2 and 3)

Run: `python3 -m pytest -q tests/test_repo_map.py tests/test_publish_check.py`
Expected: all pass

- [ ] **Step 5: Let CI run the same script**

In `.github/workflows/next.yml`, replace the four steps that start with `- run: cargo` by:

```yaml
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: 0.11.32
      - uses: pnpm/action-setup@73e46992e05b19abd31f2f3c20e0e7370d762115 # v6
        with:
          package_json_file: next/package.json
      - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7
        with:
          node-version-file: next/.node-version
          cache: pnpm
          cache-dependency-path: next/pnpm-lock.yaml
      - run: scripts/check.sh
```

`check.sh` runs all four cargo steps itself.

- [ ] **Step 6: Commit**

```bash
git add next .github/workflows/next.yml .secrets.baseline
git commit -s -m "feat: import the adapter, the test plugins and the whole-meeting tests" -m "Reason: from here on a change to an old page that breaks the adapter shows in the same pull request."
```

ANNAHME: the `compose` workflow stays green with the link in the tree. This pull request shows it.

- [ ] **Step 7: Hand step of the maintainer**

Add `new-kernel` to the required checks of the ruleset.

### Task 6: Import the decision records

**Files:**
- Create by import: `next/wayfinder/new-kernel/assets/adrs/0001-*.md` to `0030-*.md`
- Modify: `next/kernel-snapshot.toml`, `docs/adr/README.md` (one sentence; this is the index, not a decision)

**Interfaces:**
- Produces: the records that the decision "Adopt the process-plugin kernel" refers to by title.

**Meet Dev stays startable:** text only. **Must not touch:** any file `docs/adr/NNNN-*.md`.

- [ ] **Step 1: Import the thirty records, without the folder's README and script**

```bash
git fetch origin kernel-fork
git ls-tree -r --name-only 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562 wayfinder/new-kernel/assets/adrs/ | grep -E '/00[0-3][0-9]-' > /tmp/records.txt
wc -l < /tmp/records.txt
xargs -a /tmp/records.txt git archive 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562 | tar -x -C next
sed 's/.*/  "&",/' /tmp/records.txt
```

Expected: `30`, then thirty lines; add them to `paths` in `next/kernel-snapshot.toml`. Each file is listed by itself
because the folder's README names an account and stays on the snapshot branch.

- [ ] **Step 2: Say where they are**

In `docs/adr/README.md`, below the paragraph "Accepted ADRs are immutable", add:

```markdown
The decision records of the process-plugin kernel are in `next/wayfinder/new-kernel/assets/adrs/`. They have their own
numbers, so refer to them by title. Where one contradicts an ADR in this folder, this folder wins.
```

- [ ] **Step 3: Check and commit**

Run: `python3 scripts/replay_snapshot.py check`
Expected: `snapshot record ok`

Run: `python3 tools/publish_check.py --repo .`
Expected: `CLEAN: 0 hits`

```bash
git add next docs/adr/README.md
git commit -s -m "docs: import the kernel's decision records" -m "Reason: our decision to adopt the kernel refers to them."
```

### Task 7: One source for the glossary

**Files:**
- Create by import: `next/GLOSSARY.md`
- Create: `docs/glossary-map.toml`, `tools/glossary_terms.py`
- Modify: `tools/glossary.py`, `next/kernel-snapshot.toml` (add `"GLOSSARY.md"`)
- Generated: `docs/glossary.md`, `.vale/styles/CoThinker/Deprecated.yml`
- Test: `tests/test_glossary_terms.py`

**Interfaces:**
- Consumes: `tools/glossary.py` as pull request #482 leaves it.
- Produces: `python3 tools/glossary.py generate | check | lint` as today; `tools.glossary_terms.render(glossary, map)`,
  `errors(glossary, map)`, `new_side_hits(root)`.

**Meet Dev stays startable:** no runtime file changes. **Must not touch:** `next/GLOSSARY.md` itself, `docs/adr/`.
**Waits on:** Task 5, pull request #482, the decision "Adopt the process-plugin kernel".

- [ ] **Step 1: Import the glossary**

```bash
git fetch origin kernel-fork
git archive 4cb8c369ad6cc467b4bab4e88fdb059b01ca8562 GLOSSARY.md | tar -x -C next
```

Add `"GLOSSARY.md"` to `paths` in `next/kernel-snapshot.toml`.

- [ ] **Step 2: Write the failing tests**

`tests/test_glossary_terms.py`:

```python
"""python3 -m pytest -q tests/test_glossary_terms.py"""
import json

from tools.glossary import parse
from tools.glossary_terms import errors, new_side_hits, render

GLOSSARY = """# CoThinker

### Wiring

**Setup**:
A graph of **plugin nodes**.
_Avoid_: Template, pipeline

**Wire**:
A one-way link.
"""
MAP = """
[terms.Setup]
old_words = ["template"]
enforced = ["method"]
code = ["shared/templates.py::Template"]
ui_labels = ["Template"]

[old_path."session host"]
definition = "The process that runs a meeting on the old path."
deleted_with = "the last old path"
enforced = ["consumer"]
code = ["gateway/consumer.py"]
"""


def test_every_column_survives_in_the_format_the_lint_parses():
    setup, wire, host = parse(render(GLOSSARY, MAP))
    assert (setup.section, setup.term) == ("user", "Setup")
    assert setup.definition == (
        "A graph of plugin nodes. Not: Template, pipeline. Formerly: template.")
    assert setup.deprecated == ("method",)
    assert setup.code == ("shared/templates.py::Template",)
    assert setup.extra == ("Template",)
    assert (wire.section, wire.deprecated, wire.code) == ("developer", (), ())
    assert host.deprecated == ("consumer",)
    assert host.definition.endswith("deleted with the last old path.")


def test_a_term_is_defined_in_one_place_only():
    assert errors(GLOSSARY, MAP) == []
    twice = '[old_path.wire]\ndefinition = "A link."\ndeleted_with = "x"\n'
    assert errors(GLOSSARY, twice) == [
        "glossary-map: 'wire' is defined twice, GLOSSARY.md has it"]
    assert errors(GLOSSARY, '[terms.Wire]\ndefinition = "A link."\n') == [
        "glossary-map: 'Wire' has the unknown key 'definition'"]


def test_a_renamed_term_is_noticed():
    assert errors(GLOSSARY, '[terms.Template]\nold_words = ["method"]\n') == [
        "glossary-map: 'Template' is not a term of GLOSSARY.md"]


def test_a_word_of_the_old_path_says_when_it_goes():
    assert errors(GLOSSARY, '[old_path.lane]\ndefinition = "A stream."\n') == [
        "glossary-map: 'lane' has no 'deleted_with'"]


def test_an_old_word_in_a_text_of_the_new_side_is_found(tmp_path):
    for file, text in (("next/GLOSSARY.md", GLOSSARY), ("docs/glossary-map.toml", MAP),
                       ("next/plugins/a/plugin.json", json.dumps({"display": {"en": {
                           "name": "Chooser", "description": "Picks a template."}}}))):
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / file).write_text(text, encoding="utf-8")
    assert new_side_hits(tmp_path) == [
        "next/plugins/a/plugin.json: 'template' -> use 'Setup'"]
```


Run: `python3 -m pytest -q tests/test_glossary_terms.py`
Expected: an error, `cannot import name 'glossary_terms' from 'tools'`

- [ ] **Step 3: Write the reader of both sources**

`tools/glossary_terms.py`:

```python
"""Terms are defined in `next/GLOSSARY.md` and nowhere else.

`docs/glossary-map.toml` adds what that file does not hold:
- `[terms.<Term>]`: our old words for a term, its code and its UI labels;
- `[old_path.<word>]`: words only the old path uses, until it is deleted.

`old_words` are checked in the texts of the new side only. `enforced` words are
checked everywhere. A pull request that deletes an old path moves its words
from the first list to the second.
"""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

GLOSSARY = Path("next/GLOSSARY.md")
MAP = Path("docs/glossary-map.toml")
TERM = re.compile(r"^\*\*(?P<term>.+?)\*\*:\n(?P<definition>.+?)(?:\n_Avoid_: (?P<avoid>.+?))?$", re.M)
LISTS = ("old_words", "enforced", "code", "ui_labels")
HEADER = """# Glossary

Generated by `python3 tools/glossary.py generate`; never edit it by hand.
Terms are defined in [`next/GLOSSARY.md`](../next/GLOSSARY.md), and a new or
changed term there needs human approval. Our old words, the code and the UI
labels come from [`glossary-map.toml`](glossary-map.toml), the plugin table
from the plugin manifests. `python3 tools/glossary.py lint` fails on the
words in "Deprecated synonyms".

It is **not** the meeting glossary, a feature that collects terms from the
content of a meeting.
"""


@dataclass(frozen=True)
class Term:
    name: str
    definition: str
    avoid: str = ""
    old_words: tuple[str, ...] = ()
    enforced: tuple[str, ...] = ()
    code: tuple[str, ...] = ()
    ui_labels: tuple[str, ...] = ()
    deleted_with: str = ""


def defined(glossary: str) -> list[Term]:
    return [Term(m["term"], re.sub(r"\*\*(.+?)\*\*", r"\1", m["definition"]), m["avoid"] or "")
            for m in TERM.finditer(glossary)]


def errors(glossary: str, mapping: str) -> list[str]:
    found = []
    terms = {term.name.lower() for term in defined(glossary)}
    if len(re.findall(r"(?m)^\*\*.+\*\*:$", glossary)) != len(terms):
        found.append("GLOSSARY.md: a term has no definition line or is defined twice")
    data = tomllib.loads(mapping)
    for name, row in data.get("terms", {}).items():
        if name.lower() not in terms:
            found.append(f"glossary-map: '{name}' is not a term of GLOSSARY.md")
        found += [f"glossary-map: '{name}' has the unknown key '{key}'"
                  for key in sorted(set(row) - set(LISTS))]
        found += [f"glossary-map: '{word}' is a term of GLOSSARY.md, not an old word"
                  for word in (*row.get("old_words", ()), *row.get("enforced", ()))
                  if word.lower() in terms]
    for name, row in data.get("old_path", {}).items():
        if name.lower() in terms:
            found.append(f"glossary-map: '{name}' is defined twice, GLOSSARY.md has it")
        found += [f"glossary-map: '{name}' has the unknown key '{key}'"
                  for key in sorted(set(row) - {*LISTS, "definition", "deleted_with"})]
        found += [f"glossary-map: '{name}' has no '{key}'"
                  for key in ("definition", "deleted_with") if not row.get(key)]
    return found


def merged(glossary: str, mapping: str) -> list[Term]:
    """The canonical terms first, then the words of the old path."""
    data = tomllib.loads(mapping)
    ours = {name.lower(): row for name, row in data.get("terms", {}).items()}

    def lists(row: dict) -> dict:
        return {key: tuple(row.get(key, ())) for key in LISTS}

    return [Term(t.name, t.definition, t.avoid, **lists(ours.get(t.name.lower(), {})))
            for t in defined(glossary)] + [
        Term(name, row["definition"], deleted_with=row["deleted_with"], **lists(row))
        for name, row in data.get("old_path", {}).items()]


def _row(term: Term, last: str) -> str:
    text = term.definition
    if term.avoid:
        text += f" Not: {term.avoid}."
    if term.old_words:
        text += f" Formerly: {', '.join(term.old_words)}."
    if term.deleted_with:
        text += f" Word of the old path, deleted with {term.deleted_with}."
    code = ", ".join(f"`{ref}`" for ref in term.code) or "—"
    return f"| {term.name} | {text} | {', '.join(term.enforced) or '—'} | {code} | {last} |"


def render(glossary: str, mapping: str) -> str:
    """The two term tables, in the format `tools/glossary.py` parses."""
    terms = merged(glossary, mapping)
    seen = [term for term in terms if term.ui_labels]
    rest = [term for term in terms if not term.ui_labels]
    return "\n".join([
        HEADER, "## Terms you will see (user)",
        "| Term | Definition | Deprecated synonyms | Code | UI labels |", "|---|---|---|---|---|",
        *(_row(term, ", ".join(term.ui_labels)) for term in seen),
        "", "## Terms for developers",
        "| Term | Definition | Deprecated synonyms | Code | Proposed canonical |",
        "|---|---|---|---|---|", *(_row(term, "—") for term in rest), ""])


def new_side_strings(root: Path) -> list[tuple[str, str]]:
    """(file, text) of every name and description a person reads on the new side."""
    found = []
    for file in sorted([*root.glob("next/plugins/*/plugin.json"),
                        *root.glob("next/speech/*/plugin.json")]):
        for language in json.loads(file.read_text(encoding="utf-8"))["display"].values():
            found += [(file.relative_to(root).as_posix(), text) for text in language.values()]
    for file in sorted(root.glob("next/setups/*.json")):
        setup = json.loads(file.read_text(encoding="utf-8"))
        found += [(file.relative_to(root).as_posix(), text)
                  for text in (setup["title"], *(node["name"] for node in setup["nodes"]))]
    return found


def new_side_hits(root: Path) -> list[str]:
    """Old words in texts of the new side.

    The `_Avoid_` lists are not enforced: they hold everyday words (line, call,
    stop) that are wrong only as a name for the term."""
    terms = merged((root / GLOSSARY).read_text(encoding="utf-8"),
                   (root / MAP).read_text(encoding="utf-8"))
    return [f"{file}: '{word}' -> use '{term.name}'"
            for file, text in new_side_strings(root)
            for term in terms for word in (*term.old_words, *term.enforced)
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.IGNORECASE)]
```


- [ ] **Step 4: Write the map**

`docs/glossary-map.toml`:

```toml
# What next/GLOSSARY.md does not hold. See tools/glossary_terms.py.
# A term is never defined here if GLOSSARY.md has it.

[terms.Kernel]
enforced = ["block host", "event bus"]
code = ["next/kernel/src/main.rs"]

[terms.Plugin]
enforced = ["block", "blocks"]
code = ["next/plugins", "shared/kernel.py::Plugin"]
ui_labels = ["Plugin"]

[terms."Plugin definition"]
code = ["next/kernel/src/plugin_definition.rs::PluginDefinition"]

[terms.Configuration]
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Configuration"]

[terms.UI]
old_words = ["surface"]
code = ["shared/surface.py::Surface"]

[terms.Utterance]
old_words = ["segment"]
code = ["gateway/segmenter.py::Segment"]

[terms.Setup]
old_words = ["template"]
enforced = ["method"]
code = ["next/setups", "shared/templates.py::Template"]
ui_labels = ["Template"]

[terms.Wire]
old_words = ["connection"]
code = ["next/kernel/src/wires.rs", "shared/kernel.py"]

[terms.Meeting]
old_words = ["session"]
code = ["next/kernel/src/meeting.rs", "surfaces/operator_console/texts.js"]
ui_labels = ["Session"]

[old_path."old kernel"]
definition = "The in-process router of the old path; never just \"kernel\"."
deleted_with = "the last old path"
code = ["shared/kernel.py::Kernel"]

[old_path."plugin contract"]
definition = "The Python interface a plugin of the old path implements."
deleted_with = "the last old path"
code = ["shared/kernel.py::Plugin"]

[old_path.module]
definition = "A packaging unit that adds tools and phases to an instance (ADR 0001)."
deleted_with = "the last old path"
code = ["shared/modules.py::Module"]
ui_labels = ["Module"]

[old_path."session host"]
definition = "The process that runs a meeting on the old path."
deleted_with = "the last old path"
enforced = ["consumer"]
code = ["shared/session_runtime.py", "gateway/consumer.py"]

[old_path.stage]
definition = "The meeting web view that shows what the room should read now."
deleted_with = "the stage page"
enforced = ["Bühne", "buehne"]
code = ["stage/stage.py::stage_parts"]
ui_labels = ["Stage"]

[old_path."pipeline stage"]
definition = "One step that processes a transcript event in the old speech pipeline."
deleted_with = "the old speech pipeline"
enforced = ["stage"]
code = ["shared/stt.py::TranscriptStage"]

[old_path."name list"]
definition = "The correction step's list of names; not the meeting glossary."
deleted_with = "the old speech pipeline"
code = ["gateway/correction.py::build_glossary"]

[old_path.lane]
definition = "A stream of agent turns, such as coach or call."
deleted_with = "the old agent path"
code = ["shared/lane_port.py::LanePort"]

[old_path."surface contract"]
definition = "The agreed interface between an old page and the core; never a bare \"contract\"."
deleted_with = "the last bridge UI"
code = ["surfaces/contract/models.py"]
ui_labels = ["Contract"]

[old_path.screens]
definition = "The pages on the room's screens that the agent fills on an order (ADR 0032)."
deleted_with = "the screens page"
code = ["surfaces/screens"]

[old_path."target directory"]
definition = "A directory the parity runner finds original targets in."
deleted_with = "the parity runner"
code = ["tools/parity/targets_dir.py::targets_dir"]

[old_path."meeting glossary"]
definition = "A planned plugin that collects meeting terms; capture terms and merge terms are today's plugins."
deleted_with = "the meeting glossary port, which proposes the term for GLOSSARY.md"
code = ["plugins/capture_terms/table.py"]

[old_path."meeting chat"]
definition = "The chat thread in which participants type tasks for the agent."
deleted_with = "the meeting chat page"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Meeting chat", "Chat"]

[old_path."operator console"]
definition = "The web page where the operator runs and watches a meeting."
deleted_with = "the operator console"
enforced = ["operator view", "operator desk"]
code = ["surfaces/operator_console/index.html", "surfaces/operator_console/views.js"]
ui_labels = ["Operator console"]

[old_path."control panel"]
definition = "The operator console panel for starting, stopping and switching a project."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Control", "Project", "Title"]

[old_path.services]
definition = "The background services of a meeting and whether each one is running."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Services"]

[old_path.participants]
definition = "The people currently in the meeting."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Participants"]

[old_path."speech recognition"]
definition = "The component that turns the room's speech into text."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Speech recognition"]

[old_path."last Robo call"]
definition = "The most recent time the room called the agent, and whether it answered."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Last Robo call"]

[old_path.Robo]
definition = "The name of the agent that answers the room."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Robo"]

[old_path.errors]
definition = "Problems a meeting reports, shown with a level of info, warning or error."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Errors"]

[old_path.disk]
definition = "The free disk space and how long recording will last on it."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Disk"]

[old_path.updates]
definition = "The state of the installed software and available updates."
deleted_with = "the operator console"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["Updates"]

[old_path.CoThinker]
definition = "The name of the product."
deleted_with = "the operator console; the name itself stays"
code = ["surfaces/operator_console/texts.js"]
ui_labels = ["CoThinker", "Operator"]

[old_path."speaker queue"]
definition = "The list of people who asked for the floor."
deleted_with = "the stage page"
code = ["stage/stage.py::PARTICIPATE_HTML"]
ui_labels = ["Wortmeldung", "Fertig"]

[old_path."agenda step"]
definition = "Moving the stage to the previous or next agenda item."
deleted_with = "the stage page"
code = ["stage/stage.py::PARTICIPATE_HTML"]
ui_labels = ["Vorheriger Punkt", "Nächster Punkt", "◀ Punkt", "Punkt ▶"]

[old_path."share link"]
definition = "A link that lets someone else open the stage."
deleted_with = "the stage page"
code = ["stage/stage.py::PARTICIPATE_HTML"]
ui_labels = ["Link teilen", "Schließen"]

[old_path.join]
definition = "Entering your name to take part in the meeting from your own device."
deleted_with = "the stage page"
code = ["stage/stage.py::PARTICIPATE_HTML"]
ui_labels = ["Wie heißt du?", "Los", "Später"]

[old_path."session graph"]
definition = "The picture of how the topics of a meeting connect, shown as a graph or as a Kanban board."
deleted_with = "the stage page"
code = ["stage/stage.py::graph_page"]
ui_labels = ["Graph", "Kanban"]

[old_path."listen toggle"]
definition = "The button that turns the stage's listening on and off."
deleted_with = "the stage page"
code = ["stage/stage.py::PARTICIPATE_HTML"]
ui_labels = ["⚪"]
```


- [ ] **Step 5: Connect it**

Save as `/tmp/glossary.patch` and run `git apply --3way /tmp/glossary.patch`:

```diff
diff --git a/tools/glossary.py b/tools/glossary.py
index 94c62b74a..314e14c8a 100644
--- a/tools/glossary.py
+++ b/tools/glossary.py
@@ -5,7 +5,7 @@
 # This program is free software: you can redistribute it and/or modify it
 # under the terms of the GNU Affero General Public License, version 3.
 # It is provided WITHOUT ANY WARRANTY. See LICENSE.
-"""Check `docs/glossary.md` and regenerate its plugin section.
+"""Generate `docs/glossary.md` and check it. Its sources: tools/glossary_terms.py.
 
 The glossary is the project's vocabulary (one word per concept). It is not
 the meeting glossary, which is a runtime feature.
@@ -31,6 +31,7 @@ if str(ROOT) not in sys.path:
     sys.path.insert(0, str(ROOT))
 
 from shared.manifest import Manifest, load_all, manifest_errors  # noqa: E402
+from tools import glossary_terms  # noqa: E402
 
 LINT_MODE = "fail"
 
@@ -131,6 +132,14 @@ def regenerate(text: str, manifests: list[Manifest]) -> str:
     return f"{head}\n{render_plugins(manifests)}\n{text[stop:]}"
 
 
+def document(root: Path) -> str:
+    """The whole of docs/glossary.md: terms from their one source, then the plugins."""
+    sources = [(root / file).read_text(encoding="utf-8")
+               for file in (glossary_terms.GLOSSARY, glossary_terms.MAP)]
+    empty = f"## Plugins (generated)\n{BEGIN}\n{END}\n"
+    return regenerate(f"{glossary_terms.render(*sources)}\n{empty}", load_all(root))
+
+
 def _tracked(root: Path) -> set[str]:
     out = subprocess.run(["git", "ls-files"], cwd=root, check=True,
                          capture_output=True, text=True).stdout
@@ -197,10 +206,19 @@ def check(root: Path) -> list[str]:
         return errors + [f"{GLOSSARY}: missing"]
     text = path.read_text(encoding="utf-8")
     errors += structure_errors(text)
+    sources = [root / file for file in (glossary_terms.GLOSSARY, glossary_terms.MAP)]
+    missing = [file for file in sources if not file.is_file()]
+    if missing:
+        return errors + [f"{file.relative_to(root)}: missing" for file in missing]
+    source_errors = glossary_terms.errors(
+        *(file.read_text(encoding="utf-8") for file in sources))
+    if source_errors:
+        return errors + source_errors
+    errors += glossary_terms.new_side_hits(root)
     errors += code_ref_errors(parse(text), root)
     try:
-        if regenerate(text, load_all(root)) != text:
-            errors.append(f"{GLOSSARY}: generated plugin section is stale; "
+        if document(root) != text:
+            errors.append(f"{GLOSSARY}: stale; "
                           "run python3 tools/glossary.py generate")
     except ValueError as exc:
         errors.append(f"{GLOSSARY}: {exc}")
@@ -365,8 +383,7 @@ def main(argv: list[str] | None = None) -> int:
     root = args.root
     if args.command == "generate":
         path = root / GLOSSARY
-        path.write_text(regenerate(path.read_text(encoding="utf-8"),
-                                   load_all(root)), encoding="utf-8")
+        path.write_text(document(root), encoding="utf-8")
         styles = root / STYLES_DIR
         styles.mkdir(parents=True, exist_ok=True)
         text = path.read_text(encoding="utf-8")
```


- [ ] **Step 6: Generate and check**

Run: `python3 tools/glossary.py generate` and then `python3 tools/glossary.py check`
Expected: `glossary ok`

Run: `python3 tools/glossary.py lint`
Expected: `vocabulary lint (fail): 0 findings`

Run: `python3 -m pytest -q tests/test_glossary.py tests/test_glossary_terms.py`
Expected: `18 passed`

If `check` reports an old word in `next/README.md`, change the README, not the map.

- [ ] **Step 7: Commit**

```bash
git add next docs/glossary-map.toml docs/glossary.md .vale tools/glossary.py tools/glossary_terms.py tests/test_glossary_terms.py
git commit -s -m "docs: take the glossary's terms from one source" -m "Reason: two hand-kept glossaries would drift; the imported terms are canonical and our old words become deprecated synonyms."
```

---

# Wave 1: Meet Dev

Order: 8; 9; then 10, 11, 12 in any order; 13. These need no kernel work. 14, 15 and 16 wait on gap approvals. Then 17, 18.

## How every port goes

1. Record what the old plugin does (Task 8 for Meet Dev).
2. Write `plugin.json`, a module with the rules (plain functions over state, no input or output), and `__main__.py`, which
   only reads and writes messages.
3. Copy `messages.py` from the repeater. A test of the new side checks it against the protocol samples.
4. Test the rules alone, then the plugin in a real meeting against the recording.
5. Add the test to `next/tests/meet_dev_gate.txt` if Meet Dev uses the plugin.
6. Switch a rule off once and see the comparison fail. Say so in the pull request.

### Task 8: Record what the old Meet Dev plugins do

**Files:**
- Create: `tools/port_baseline.py`, `tests/fixtures/meet_dev_meeting.jsonl`, `tests/port_baselines/meet-dev.json` (generated)
- Modify: `tests/meet_dev_gate.txt` (append `tests/test_port_baseline.py`)
- Test: `tests/test_port_baseline.py`

**Interfaces:**
- Produces: `python3 tools/port_baseline.py write|check <template>`; the JSON with `meeting` (path of the recording), `shown`
  (the last content per view intent ID: `transcript:recent`, `transcript:partial`, `voice:room`, `chat:room`, `status:line`)
  and `outputs`; `port_baseline.MEETINGS`, where later waves add their template.

**Meet Dev stays startable:** the tool only reads the old plugins, and the new test runs in the `meet-dev` job. **Must not
touch:** `gateway/`, `blocks/` or `plugins/`.

- [ ] **Step 1: Write the invented meeting**

It has neighbouring lines by one speaker with a short and with a long pause, a typed name, and an unfinished last line.

`tests/fixtures/meet_dev_meeting.jsonl`:

```json
{"t_start": 1.0, "t_end": 4.0, "speaker": "Mira", "text": "Good morning, today we plan the open day.", "actions": [{"intent_id": "participant:name", "kind": "edit", "person": "p-mira", "payload": {"name": "Mira"}}]}
{"t_start": 5.5, "t_end": 9.0, "speaker": "Mira", "text": "Last year about forty people came."}
{"t_start": 10.0, "t_end": 13.0, "speaker": "Jonas", "text": "We ran out of chairs after the first hour."}
{"t_start": 14.0, "t_end": 16.0, "speaker": "Alina", "text": "How many chairs can the library lend us?"}
{"t_start": 17.0, "t_end": 20.0, "speaker": "Alina", "text": "And do they bring them over?"}
{"t_start": 21.0, "t_end": 24.0, "speaker": "Jonas", "text": "About thirty, I will ask them on Monday."}
{"t_start": 50.0, "t_end": 53.0, "speaker": "Jonas", "text": "The sign outside has to be larger this time."}
{"t_start": 54.0, "t_end": 57.0, "speaker": "Mira", "text": "Half of the visitors went to the wrong building."}
{"t_start": 58.0, "t_end": 61.0, "speaker": "Alina", "text": "I can paint one this weekend."}
{"t_start": 79.9, "t_end": 82.0, "speaker": "Alina", "text": "There is still some paint in the cellar."}
{"t_start": 83.0, "t_end": 86.0, "speaker": "Jonas", "text": "Then only the coffee is missing."}
{"t_start": 87.0, "t_end": 90.0, "speaker": "Mira", "text": "The students will make it in two shifts."}
{"t_start": 91.0, "t_end": 94.0, "speaker": "Alina", "text": "Good, I will write the list."}
{"t_start": 95.0, "t_end": 97.0, "speaker": "Mira", "text": "And we meet again", "open": true}
```


- [ ] **Step 2: Write the failing tests**

`tests/test_port_baseline.py`:

```python
"""python3 -m pytest -q tests/test_port_baseline.py"""
import json

import pytest

from tools import port_baseline


@pytest.mark.parametrize("template", sorted(port_baseline.MEETINGS))
def test_the_baseline_is_what_the_old_plugins_show(template):
    assert port_baseline.main(["check", template]) == 0


def test_a_changed_old_plugin_makes_the_baseline_stale(tmp_path):
    changed = port_baseline.baseline("meet-dev")
    changed["shown"]["transcript:recent"][0]["text"] = "Something else."
    (tmp_path / "meet-dev.json").write_text(json.dumps(changed), encoding="utf-8")
    assert port_baseline.main(["check", "meet-dev", "--folder", str(tmp_path)]) == 1
```


Run: `python3 -m pytest -q tests/test_port_baseline.py`
Expected: an error, `cannot import name 'port_baseline' from 'tools'`

- [ ] **Step 3: Write the tool**

`tools/port_baseline.py`:

```python
#!/usr/bin/env python3
"""Write or check the replay baseline of one template.

The recorded meeting runs through the OLD plugins; the last payload of every
view intent and every plugin output are saved. A ported plugin is compared
with this file, so the new side never has to import the old code.

    python3 tools/port_baseline.py write meet-dev
    python3 tools/port_baseline.py check meet-dev    # exit 1 when the file is stale
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "gateway")]

from gateway import block_host_wiring as wiring  # noqa: E402
from gateway.raw_transcript import MinutesFile  # noqa: E402

MEETINGS = {"meet-dev": "tests/fixtures/meet_dev_meeting.jsonl"}
BASELINES = Path("tests/port_baselines")
# Typed tasks for the agent: (after which line, person, text).
TYPED = ((3, "p-mira", "Is the room free?"), (6, "p-jonas", "Who brings the tools?"))


def seconds(value: object) -> object:
    """Wall-clock labels become seconds of meeting time, so the file does not
    depend on the time zone of the computer that wrote it."""
    if isinstance(value, dict):
        return {key: seconds(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [seconds(inner) for inner in value]
    if isinstance(value, str) and len(value) > 18 and value[10:11] == "T":
        try:
            return datetime.fromisoformat(value).timestamp()
        except ValueError:
            return value
    return value


def baseline(template: str, root: Path = ROOT) -> dict:
    lines = [json.loads(line) for line in
             (root / MEETINGS[template]).read_text(encoding="utf-8").splitlines() if line.strip()]
    shown: dict[str, object] = {}
    outputs: list[dict] = []
    with tempfile.TemporaryDirectory() as folder:
        protocol = Path(folder) / "protokoll.md"
        protocol.write_text("# Meeting\n\n## Rohtranskript\n", encoding="utf-8")
        minutes = MinutesFile(protocol, threading.RLock())
        host = wiring.build_session_blocks(
            session_dir=Path(folder) / "session", log=lambda *_: None,
            sink=lambda intent: shown.__setitem__(intent.id, intent.payload),
            agent_for=lambda _: None, template_path=wiring.template_path_for(template))

        def answer(output: dict) -> None:
            outputs.append(output)
            request = output.get("chat_request")
            if request:
                host.dispatch("block_output", {"from": "host", "chat_answer": {
                    "ids": [request["id"]], "ok": True, "reason": "",
                    "text": f"Fixed answer to: {request['text']}"}})

        host.on_output(answer)
        for number, line in enumerate(lines, start=1):
            for action in line.get("actions", ()):
                host.dispatch("action", {**action, "at": line["t_start"]})
            if line.get("open"):
                host.dispatch("partial", {"turn_id": str(number), "at": line["t_start"],
                                          "speaker": line["speaker"], "text": line["text"]})
                continue
            wiring.feed_utterance(minutes, host, line["text"], line["speaker"],
                                  {"turn_id": number, "t_start": line["t_start"],
                                   "t_end": line["t_end"], "at": line["t_start"]})
            host.dispatch("tick", {"now": line["t_end"], "at": line["t_end"],
                                   "components": {"queue_backlog": 0}})
            for after, person, text in TYPED:
                if after == number:
                    host.dispatch("action", {
                        "intent_id": "chat:room", "kind": "message", "person": person,
                        "payload": {"text": text}, "at": line["t_end"]})
    for message in shown.get("chat:room", {}).get("messages", ()):
        if message["role"] == "agent":  # stamped from the computer's clock
            message["at"] = None
    return {"template": template, "meeting": MEETINGS[template],
            "typed": [list(entry) for entry in TYPED],
            "shown": seconds(shown), "outputs": seconds(outputs)}


def text(template: str) -> str:
    return json.dumps(baseline(template), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("write", "check"))
    parser.add_argument("template", choices=sorted(MEETINGS))
    parser.add_argument("--folder", type=Path, default=ROOT / BASELINES)
    args = parser.parse_args(argv)
    file = args.folder / f"{args.template}.json"
    fresh = text(args.template)
    if args.command == "write":
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(fresh, encoding="utf-8")
        print(f"wrote {file.name}")
        return 0
    if not file.is_file() or file.read_text(encoding="utf-8") != fresh:
        print(f"{file.name} is stale: the old plugins behave differently now. Run "
              f"python3 tools/port_baseline.py write {args.template} and port the change.")
        return 1
    print("baseline ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```


- [ ] **Step 4: Record and test**

Run: `python3 tools/port_baseline.py write meet-dev`
Expected: `wrote meet-dev.json`

Read the file once. `transcript:recent` has ten lines, and the one that starts at second 14 holds two sentences: that is the
merge rule.

Run: `python3 -m pytest -q tests/test_port_baseline.py`
Expected: `2 passed`

Run: `python3 -m pytest -q $(cat tests/meet_dev_gate.txt)`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add tools/port_baseline.py tests/fixtures/meet_dev_meeting.jsonl tests/port_baselines tests/test_port_baseline.py tests/meet_dev_gate.txt
git commit -s -m "test: record what the Meet Dev plugins show for one meeting" -m "Reason: the ports are compared with this recording, and the old plugins may not change unnoticed meanwhile."
```

### Task 9: Port the live transcript

**Files:**
- Create: `next/plugins/live-transcript-python/{plugin.json,pyproject.toml}`,
  `next/plugins/live-transcript-python/src/live_transcript_python/{__init__.py,__main__.py,lines.py,messages.py,py.typed}`,
  `next/tests/replayed.py`, `next/tests/meet_dev_gate.txt`
- Modify: `next/uv.lock` (by `uv lock`)
- Test: `next/plugins/live-transcript-python/tests/test_lines.py`, `next/tests/test_live_transcript_port.py`

**Interfaces:**
- Consumes: `tests/port_baselines/meet-dev.json`.
- Produces: input `utterance`; state `{lines: [{speaker, t_start, text}], live: [{item, speaker, t_start, text}], last_final?}`.
  For later ports: `tests.replayed.baseline(template)`, `spoken(template)`, and
  `replay_into(plugin, folder, template, steer, start, *, until, speed=600)`, which returns the plugin's state.

**Meet Dev stays startable:** it still uses the old plugin. **Must not touch:** anything outside `next/`.

- [ ] **Step 1: Write the definition and the project file**

`next/plugins/live-transcript-python/plugin.json`:

```json
{
  "id": "cothinker/live-transcript",
  "version": "0.1.0",
  "protocol": 1,
  "display": {
    "en": {
      "name": "Live transcript",
      "description": "Shows the last finished lines and the utterance in progress."
    }
  },
  "command": ["../../.venv/bin/python", "-m", "live_transcript_python"],
  "inputs": [
    {
      "name": "utterance",
      "mandatory": true,
      "type": {
        "type": "object",
        "description": "One stretch of speech by one voice.",
        "properties": {
          "text": { "type": "string", "description": "What was said." },
          "t_start": {
            "type": "number",
            "description": "Start in seconds of meeting time."
          },
          "speaker": {
            "type": "string",
            "description": "Opaque ID of the voice, never a name."
          }
        },
        "required": ["text", "t_start"]
      }
    }
  ],
  "outputs": [],
  "functions": [],
  "state": {
    "type": "object",
    "properties": {
      "lines": {
        "type": "array",
        "description": "The last ten finished lines, oldest first.",
        "items": {
          "type": "object",
          "properties": {
            "speaker": { "type": "string" },
            "t_start": { "type": "number" },
            "text": { "type": "string" }
          },
          "required": ["speaker", "t_start", "text"]
        }
      },
      "live": {
        "type": "array",
        "description": "Utterances still in progress, the newest last.",
        "items": {
          "type": "object",
          "properties": {
            "item": { "type": "string" },
            "speaker": { "type": "string" },
            "t_start": { "type": "number" },
            "text": { "type": "string" }
          },
          "required": ["item", "speaker", "t_start", "text"]
        }
      },
      "last_final": {
        "type": "number",
        "description": "Start of the last finished utterance in seconds."
      }
    },
    "required": ["lines", "live"]
  },
  "configuration": { "type": "object", "properties": {} },
  "needs_time": false,
  "permissions": []
}
```

`next/plugins/live-transcript-python/pyproject.toml`:

```toml
[project]
name = "live-transcript-python"
version = "0.1.0"
license = "AGPL-3.0-only"
requires-python = ">=3.13"
dependencies = ["pydantic>=2.14.4"]

[build-system]
requires = ["uv_build>=0.11.32,<0.12"]
build-backend = "uv_build"
```


```bash
mkdir -p next/plugins/live-transcript-python/src/live_transcript_python
touch next/plugins/live-transcript-python/src/live_transcript_python/__init__.py next/plugins/live-transcript-python/src/live_transcript_python/py.typed
cp next/plugins/repeater-python/src/repeater_python/messages.py next/plugins/live-transcript-python/src/live_transcript_python/messages.py
```

- [ ] **Step 2: Write the failing tests**

`next/plugins/live-transcript-python/tests/test_lines.py`:

```python
from live_transcript_python.lines import State, take

EMPTY: State = {"lines": [], "live": []}


def test_a_short_pause_extends_the_line_of_the_same_speaker() -> None:
    state = take(
        EMPTY, "u-1", "final", {"text": "One.", "t_start": 0, "speaker": "v-1"}
    )
    state = take(
        state, "u-2", "final", {"text": "Two.", "t_start": 21.9, "speaker": "v-1"}
    )
    assert state["lines"] == [{"speaker": "v-1", "t_start": 0, "text": "One. Two."}]


def test_a_long_pause_or_another_speaker_starts_a_new_line() -> None:
    state = take(
        EMPTY, "u-1", "final", {"text": "One.", "t_start": 0, "speaker": "v-1"}
    )
    state = take(
        state, "u-2", "final", {"text": "Two.", "t_start": 22, "speaker": "v-1"}
    )
    state = take(
        state, "u-3", "final", {"text": "Three.", "t_start": 23, "speaker": "v-2"}
    )
    assert [line["text"] for line in state["lines"]] == ["One.", "Two.", "Three."]


def test_an_open_utterance_is_live_until_it_is_finished_or_cut() -> None:
    state = take(EMPTY, "u-1", "open", {"text": "We", "t_start": 0})
    state = take(state, "u-2", "open", {"text": "The", "t_start": 1})
    state = take(state, "u-1", "open", {"text": "We could", "t_start": 0})
    assert [line["text"] for line in state["live"]] == ["The", "We could"]
    state = take(state, "u-1", "final", {"text": "We could.", "t_start": 0})
    state = take(state, "u-2", "cut", {"text": "The", "t_start": 1})
    assert state["live"] == []
    assert [line["text"] for line in state["lines"]] == ["We could."]


def test_ten_lines_are_kept() -> None:
    state = EMPTY
    for number in range(12):
        state = take(
            state,
            f"u-{number}",
            "final",
            {"text": str(number), "t_start": number, "speaker": str(number % 2)},
        )
    assert [line["text"] for line in state["lines"]] == [str(n) for n in range(2, 12)]
```

`next/tests/replayed.py`:

```python
"""The recorded meeting of a replay baseline, spoken to the kernel."""

import json
from collections.abc import Callable
from pathlib import Path

from tests.conftest import StartMeeting, Steer
from tests.invented_plugins import PLAYBACK, outputs_of
from tests.invented_setup import Json, node, setup, wire, write_setup
from tests.kernel import ROOT
from tests.steered import Steered

OLD_REPOSITORY = ROOT / "reference" / "cothinker"


def baseline(template: str) -> Json:
    file = OLD_REPOSITORY / "tests" / "port_baselines" / f"{template}.json"
    return json.loads(file.read_text(encoding="utf-8"))


def spoken(template: str) -> list[Json]:
    file = OLD_REPOSITORY / baseline(template)["meeting"]
    lines = file.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def replay_into(
    plugin: str,
    folder: Path,
    template: str,
    steer: Steer,
    start: StartMeeting,
    *,
    until: Callable[[Json], bool],
    speed: float = 600,
) -> Json:
    """The state of one plugin once the whole recorded meeting has reached it."""
    speech: Steered = steer(outputs=outputs_of(PLAYBACK))
    content = setup(
        nodes=[node("ported", plugin=str(ROOT / "plugins" / plugin))],
        wires=[wire(to=("ported", "utterance"))],
    )
    meeting = start(write_setup(folder, content, speech=speech.definition), speed=speed)
    client = meeting.watch("ported")
    for number, line in enumerate(spoken(template), start=1):
        said = {key: line[key] for key in ("text", "t_start", "t_end", "speaker")}
        status = "open" if line.get("open") else "final"
        speech.say(f"u-{number}", status, **said)
    client.wait_for(lambda: until(client.state("ported") or {}))
    state = client.state("ported")
    assert state is not None
    return state
```

`next/tests/test_live_transcript_port.py`:

```python
from pathlib import Path

from tests.conftest import StartMeeting, Steer
from tests.replayed import baseline, replay_into


def test_the_same_lines_as_the_old_plugin(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    state = replay_into(
        "live-transcript-python",
        tmp_path,
        "meet-dev",
        steer,
        start_meeting,
        until=lambda state: bool(state.get("live")),
    )
    old = baseline("meet-dev")["shown"]["transcript:recent"]
    shown = [{**line, "t_start": int(line["t_start"])} for line in state["lines"]]
    assert shown == [
        {
            "speaker": line["speaker"],
            "t_start": line["started_at"],
            "text": line["text"],
        }
        for line in old
    ]
    [live] = state["live"]
    in_progress = baseline("meet-dev")["shown"]["transcript:partial"]
    assert (live["speaker"], live["text"]) == (
        in_progress["speaker"],
        in_progress["text"],
    )
```


Run, in `next/`: `uv sync --all-packages` and then `uv run --no-sync pytest -q plugins/live-transcript-python tests/test_live_transcript_port.py`
Expected: errors, `No module named 'live_transcript_python.lines'`

- [ ] **Step 3: Write the rules and the program**

Neighbouring lines by one speaker become one when at most 21.9 seconds passed since the last finished line, as in
`live_transcript/__init__.py` on the old side.

`next/plugins/live-transcript-python/src/live_transcript_python/lines.py`:

```python
from typing import Literal, NotRequired, TypedDict

LINES_KEPT = 10
MERGE_PAUSE = 21.9


class Utterance(TypedDict):
    text: str
    t_start: float
    speaker: NotRequired[str]


class Line(TypedDict):
    speaker: str
    t_start: float
    text: str


class LiveLine(Line):
    item: str


class State(TypedDict):
    lines: list[Line]
    live: list[LiveLine]
    last_final: NotRequired[float]


def take(
    state: State, item: str, status: Literal["open", "final", "cut"], said: Utterance
) -> State:
    text = said["text"].strip()
    line: Line = {
        "speaker": said.get("speaker", ""),
        "t_start": said["t_start"],
        "text": text,
    }
    live = [other for other in state["live"] if other["item"] != item]
    if status == "open":
        return {**state, "live": [*live, {"item": item, **line}]}
    if status == "cut" or not text:
        return {**state, "live": live}
    return {
        "lines": with_line(state, line)[-LINES_KEPT:],
        "live": live,
        "last_final": line["t_start"],
    }


def with_line(state: State, line: Line) -> list[Line]:
    lines = state["lines"]
    if lines and "last_final" in state:
        newest = lines[-1]
        pause = line["t_start"] - state["last_final"]
        if newest["speaker"] == line["speaker"] and pause <= MERGE_PAUSE:
            merged: Line = {**newest, "text": f"{newest['text']} {line['text']}"}
            return [*lines[:-1], merged]
    return [*lines, line]
```

`next/plugins/live-transcript-python/src/live_transcript_python/__main__.py`:

```python
import json
import sys

from pydantic import TypeAdapter

from live_transcript_python.lines import State, Utterance, take
from live_transcript_python.messages import FromPlugin, to_plugin

utterance = TypeAdapter(Utterance)
saved_state = TypeAdapter(State)


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    state: State = {"lines": [], "live": []}
    if start["state"] is not None:
        state = saved_state.validate_python(start["state"])
    send(
        {
            "type": "ready",
            "plugin": "cothinker/live-transcript",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "input":
            said = utterance.validate_python(message["content"])
            state = take(state, message["item"], message["status"], said)
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": saved_state.dump_python(state),
                }
            )


if __name__ == "__main__":
    main()
```


- [ ] **Step 4: Run the tests**

Run, in `next/`: `uv run --no-sync pytest -q plugins/live-transcript-python tests/test_live_transcript_port.py`
Expected: all pass

- [ ] **Step 5: See the comparison fail once**

Set `MERGE_PAUSE = 0.0` in `lines.py`, run the test again.
Expected: `test_the_same_lines_as_the_old_plugin` fails. Put `21.9` back and run it again: it passes.

- [ ] **Step 6: Start the gate list of the new side**

`next/tests/meet_dev_gate.txt`:

```
tests/test_live_transcript_port.py
plugins/live-transcript-python
```

- [ ] **Step 7: Run everything and commit**

Run, in `next/`: `scripts/check.sh`
Expected: `All checks passed`

```bash
git add next
git commit -s -m "feat: port the live transcript to the new kernel" -m "Reason: first Meet Dev plugin; it shows the same lines as the old one for the recorded meeting."
```

Wanted differences, for the pull request text: times are kept exactly, not cut to seconds; the unfinished line is sent on
every change, not at most four times a second; speakers are opaque IDs.

### Task 10: Port the voice attribution

**Files:**
- Create: `next/plugins/voice-attribution-python/{plugin.json,pyproject.toml}`,
  `next/plugins/voice-attribution-python/src/voice_attribution_python/{__init__.py,__main__.py,voices.py,messages.py,py.typed}`
- Modify: `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/plugins/voice-attribution-python/tests/test_voices.py`, `next/tests/test_voice_attribution_port.py`

**Interfaces:**
- Consumes: `tests.replayed.{baseline, replay_into}` (Task 9).
- Produces: input `utterance` with `speaker`; the state below in `plugin.json`.

**Meet Dev stays startable:** it still uses the old plugin. **Must not touch:** anything outside `next/`.

- [ ] **Step 1: Write the definition and the project file**

`next/plugins/voice-attribution-python/plugin.json`:

```json
{
  "id": "cothinker/voice-attribution",
  "version": "0.1.0",
  "protocol": 1,
  "display": {
    "en": {
      "name": "Voice attribution",
      "description": "Shows who is talking right now."
    }
  },
  "command": ["../../.venv/bin/python", "-m", "voice_attribution_python"],
  "inputs": [
    {
      "name": "utterance",
      "mandatory": true,
      "type": {
        "type": "object",
        "properties": {
          "t_start": {
            "type": "number"
          },
          "speaker": {
            "type": "string",
            "description": "Opaque ID of the voice, never a name."
          }
        },
        "required": ["t_start"]
      }
    }
  ],
  "outputs": [],
  "functions": [],
  "state": {
    "type": "object",
    "properties": {
      "speaking": {
        "type": "string",
        "description": "Voice that talks now, empty in silence."
      },
      "since": {
        "type": "number"
      },
      "last_heard": {
        "type": "number"
      },
      "recent": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "speaker": {
              "type": "string"
            },
            "last_at": {
              "type": "number"
            }
          },
          "required": ["speaker", "last_at"]
        }
      }
    },
    "required": ["speaking", "recent"]
  },
  "configuration": {
    "type": "object",
    "properties": {
      "hold_s": {
        "type": "number",
        "description": "Seconds of silence before nobody is talking."
      }
    }
  },
  "needs_time": true,
  "permissions": []
}
```

`next/plugins/voice-attribution-python/pyproject.toml`:

```toml
[project]
name = "voice-attribution-python"
version = "0.1.0"
license = "AGPL-3.0-only"
requires-python = ">=3.13"
dependencies = ["pydantic>=2.14.4"]

[build-system]
requires = ["uv_build>=0.11.32,<0.12"]
build-backend = "uv_build"
```


```bash
mkdir -p next/plugins/voice-attribution-python/src/voice_attribution_python
touch next/plugins/voice-attribution-python/src/voice_attribution_python/__init__.py next/plugins/voice-attribution-python/src/voice_attribution_python/py.typed
cp next/plugins/repeater-python/src/repeater_python/messages.py next/plugins/voice-attribution-python/src/voice_attribution_python/messages.py
```

- [ ] **Step 2: Write the failing tests**

`next/plugins/voice-attribution-python/tests/test_voices.py`:

```python
from voice_attribution_python.voices import State, hear, wait

NOBODY: State = {"speaking": "", "recent": []}


def test_a_new_voice_takes_over_at_once() -> None:
    state = hear(hear(NOBODY, "v-1", 1), "v-2", 2)
    assert (state["speaking"], state.get("since")) == ("v-2", 2)
    assert state["recent"] == [{"speaker": "v-1", "last_at": 2}]


def test_two_seconds_of_silence_end_the_turn() -> None:
    state = hear(NOBODY, "v-1", 1)
    assert wait(state, 2.9, 2.0) == state
    assert wait(state, 3, 2.0) == {
        "speaking": "",
        "recent": [{"speaker": "v-1", "last_at": 1}],
    }


def test_speech_without_a_known_voice_changes_nothing() -> None:
    assert hear(NOBODY, "", 1) == NOBODY


def test_five_voices_are_kept_and_the_one_talking_is_not_among_them() -> None:
    state = NOBODY
    for number in (1, 2, 3, 4, 5, 6, 7, 6):
        state = hear(state, f"v-{number}", number)
    names = [voice["speaker"] for voice in state["recent"]]
    assert names == ["v-7", "v-5", "v-4", "v-3"]
```

`next/tests/test_voice_attribution_port.py`:

```python
from pathlib import Path

from tests.conftest import StartMeeting, Steer
from tests.replayed import baseline, replay_into


def test_the_same_recent_voices_as_the_old_plugin(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    def everybody_was_heard(state: dict[str, object]) -> bool:
        return state.get("speaking") == "" and "Alina" in str(state["recent"])

    state = replay_into(
        "voice-attribution-python",
        tmp_path,
        "meet-dev",
        steer,
        start_meeting,
        until=everybody_was_heard,
        speed=600,
    )
    old = baseline("meet-dev")["shown"]["voice:room"]
    assert state["speaking"] == (old["speaking"] or "")
    assert [
        {"name": voice["speaker"], "last_at": voice["last_at"]}
        for voice in state["recent"]
    ] == old["recent"]
```


Run, in `next/`: `uv sync --all-packages` and then `uv run --no-sync pytest -q plugins/voice-attribution-python tests/test_voice_attribution_port.py`
Expected: errors, `No module named 'voice_attribution_python.voices'`

- [ ] **Step 3: Write the rules and the program**

`next/plugins/voice-attribution-python/src/voice_attribution_python/voices.py`:

```python
from typing import NotRequired, TypedDict

VOICES_KEPT = 5


class Recent(TypedDict):
    speaker: str
    last_at: float


class State(TypedDict):
    speaking: str
    since: NotRequired[float]
    last_heard: NotRequired[float]
    recent: list[Recent]


def hear(state: State, speaker: str, at: float) -> State:
    if not speaker:
        return state
    if speaker == state["speaking"]:
        return {**state, "last_heard": at}
    recent = state["recent"]
    if state["speaking"]:
        recent = with_newest(recent, state["speaking"], at)
    return {
        "speaking": speaker,
        "since": at,
        "last_heard": at,
        "recent": [voice for voice in recent if voice["speaker"] != speaker],
    }


def wait(state: State, now: float, hold: float) -> State:
    last_heard = state.get("last_heard")
    if not state["speaking"] or last_heard is None or now - last_heard < hold:
        return state
    return {
        "speaking": "",
        "recent": with_newest(state["recent"], state["speaking"], last_heard),
    }


def with_newest(recent: list[Recent], speaker: str, at: float) -> list[Recent]:
    others = [voice for voice in recent if voice["speaker"] != speaker]
    newest: Recent = {"speaker": speaker, "last_at": at}
    return [newest, *others][:VOICES_KEPT]
```

`next/plugins/voice-attribution-python/src/voice_attribution_python/__main__.py`:

```python
import json
import sys
from typing import NotRequired, TypedDict

from pydantic import TypeAdapter

from voice_attribution_python.messages import FromPlugin, to_plugin
from voice_attribution_python.voices import State, hear, wait


class Utterance(TypedDict):
    t_start: float
    speaker: NotRequired[str]


class Configuration(TypedDict):
    hold_s: NotRequired[float]


utterance = TypeAdapter(Utterance)
configuration = TypeAdapter(Configuration)
saved_state = TypeAdapter(State)


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    hold = configuration.validate_python(start["configuration"]).get("hold_s", 2.0)
    state: State = {"speaking": "", "recent": []}
    if start["state"] is not None:
        state = saved_state.validate_python(start["state"])
    send(
        {
            "type": "ready",
            "plugin": "cothinker/voice-attribution",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "input":
            if message["status"] == "final":
                said = utterance.validate_python(message["content"])
                at = said["t_start"]
                state = hear(wait(state, at, hold), said.get("speaker", ""), at)
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": saved_state.dump_python(state),
                }
            )
        elif message["type"] == "time":
            silent = wait(state, message["time"], hold)
            if silent != state:
                state = silent
                send({"type": "state", "state": saved_state.dump_python(state)})


if __name__ == "__main__":
    main()
```


- [ ] **Step 4: Run the tests**

Run, in `next/`: `uv run --no-sync pytest -q plugins/voice-attribution-python tests/test_voice_attribution_port.py`
Expected: all pass

- [ ] **Step 5: Extend the gate list, run everything, commit**

Append to `next/tests/meet_dev_gate.txt`:

```
tests/test_voice_attribution_port.py
plugins/voice-attribution-python
```

Run, in `next/`: `scripts/check.sh`
Expected: `All checks passed`

```bash
git add next
git commit -s -m "feat: port the voice attribution to the new kernel" -m "Reason: second Meet Dev plugin; same voices and times as the old one."
```

### Task 11: Port the meeting chat

**Files:**
- Create: `next/plugins/meeting-chat-python/{plugin.json,pyproject.toml}`,
  `next/plugins/meeting-chat-python/src/meeting_chat_python/{__init__.py,__main__.py,thread.py,messages.py,py.typed}`
- Modify: `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/plugins/meeting-chat-python/tests/test_thread.py`, `next/tests/test_meeting_chat_port.py`

**Interfaces:**
- Consumes: `tests.replayed.baseline` (Task 9).
- Produces: function `ask{text, name, reference}`, the same the adapter already calls; output `question{text, name}`; input
  `answer{in_reply_to, text}`, where `in_reply_to` is the ID of the question's output; state `{messages, asked}`. The agent
  plugin (Task 15) is built against this.

**Meet Dev stays startable:** it still uses the old plugin. **Must not touch:** anything outside `next/`.

- [ ] **Step 1: Write the definition and the project file**

`asked` is a list of pairs because the kernel has no free-form map.

`next/plugins/meeting-chat-python/plugin.json`:

```json
{
  "id": "cothinker/meeting-chat",
  "version": "0.1.0",
  "protocol": 1,
  "display": {
    "en": {
      "name": "Meeting chat",
      "description": "Takes typed tasks for the agent and shows its answers."
    }
  },
  "command": ["../../.venv/bin/python", "-m", "meeting_chat_python"],
  "inputs": [
    {
      "name": "answer",
      "mandatory": true,
      "type": {
        "type": "object",
        "properties": {
          "in_reply_to": {
            "type": "string",
            "description": "ID of the question output."
          },
          "text": {
            "type": "string"
          }
        },
        "required": ["in_reply_to", "text"]
      }
    }
  ],
  "outputs": [
    {
      "name": "question",
      "type": {
        "type": "object",
        "properties": {
          "text": {
            "type": "string"
          },
          "name": {
            "type": "string",
            "description": "Name of the person who typed it."
          }
        },
        "required": ["text", "name"]
      }
    }
  ],
  "functions": [
    {
      "name": "ask",
      "argument": {
        "type": "object",
        "properties": {
          "text": {
            "type": "string"
          },
          "name": {
            "type": "string"
          },
          "reference": {
            "type": "string",
            "description": "The caller's own mark for this question."
          }
        },
        "required": ["text", "name", "reference"]
      }
    }
  ],
  "state": {
    "type": "object",
    "properties": {
      "messages": {
        "type": "array",
        "description": "The last fifty messages, oldest first.",
        "items": {
          "type": "object",
          "properties": {
            "id": {
              "type": "string"
            },
            "role": {
              "type": "string",
              "enum": ["participant", "agent"]
            },
            "name": {
              "type": "string"
            },
            "text": {
              "type": "string"
            },
            "time": {
              "type": "number"
            },
            "reply_to": {
              "type": "string"
            },
            "status": {
              "type": "string",
              "enum": ["pending", "answered", "failed"]
            }
          },
          "required": ["id", "role", "name", "text", "time", "status"]
        }
      },
      "asked": {
        "type": "array",
        "description": "Which output holds which question.",
        "items": {
          "type": "object",
          "properties": {
            "output": {
              "type": "string"
            },
            "reference": {
              "type": "string"
            }
          },
          "required": ["output", "reference"]
        }
      }
    },
    "required": ["messages", "asked"]
  },
  "configuration": {
    "type": "object",
    "properties": {}
  },
  "needs_time": false,
  "permissions": []
}
```

`next/plugins/meeting-chat-python/pyproject.toml`:

```toml
[project]
name = "meeting-chat-python"
version = "0.1.0"
license = "AGPL-3.0-only"
requires-python = ">=3.13"
dependencies = ["pydantic>=2.14.4"]

[build-system]
requires = ["uv_build>=0.11.32,<0.12"]
build-backend = "uv_build"
```


```bash
mkdir -p next/plugins/meeting-chat-python/src/meeting_chat_python
touch next/plugins/meeting-chat-python/src/meeting_chat_python/__init__.py next/plugins/meeting-chat-python/src/meeting_chat_python/py.typed
cp next/plugins/repeater-python/src/repeater_python/messages.py next/plugins/meeting-chat-python/src/meeting_chat_python/messages.py
```

- [ ] **Step 2: Write the failing tests**

`next/plugins/meeting-chat-python/tests/test_thread.py`:

```python
from meeting_chat_python.thread import Answer, Question, State, answer, ask

EMPTY: State = {"messages": [], "asked": []}
QUESTION: Question = {"text": " Is it late? ", "name": "Mira", "reference": "p-1"}


def asked() -> State:
    state = ask(EMPTY, "chat:1", QUESTION, 5)
    assert state is not None
    return state


def test_a_question_waits_until_its_answer_is_final() -> None:
    state = asked()
    reply: Answer = {"in_reply_to": "chat:1", "text": "No."}
    assert answer(state, reply, "open", 6) == state
    state = answer(state, reply, "final", 7)
    assert [(m["text"], m["status"], m.get("reply_to")) for m in state["messages"]] == [
        ("Is it late?", "answered", None),
        ("No.", "answered", "p-1"),
    ]


def test_an_answer_that_was_cut_marks_the_question_as_failed() -> None:
    state = answer(asked(), {"in_reply_to": "chat:1", "text": "N"}, "cut", 6)
    assert [message["status"] for message in state["messages"]] == ["failed"]


def test_the_same_question_is_asked_once() -> None:
    assert ask(asked(), "chat:2", QUESTION, 6) is None


def test_an_answer_to_a_spoken_question_stays_out_of_the_thread() -> None:
    state = asked()
    assert answer(state, {"in_reply_to": "x:9", "text": "Yes."}, "final", 6) == state


def test_a_long_answer_is_shortened() -> None:
    state = answer(asked(), {"in_reply_to": "chat:1", "text": "a" * 3000}, "final", 6)
    assert len(state["messages"][-1]["text"]) == 2000
```

`next/tests/test_meeting_chat_port.py`:

```python
from pathlib import Path

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.invented_setup import (
    Json,
    fields,
    input_,
    node,
    output,
    setup,
    wire,
    write_setup,
)
from tests.kernel import ROOT
from tests.replayed import baseline
from tests.steered import Steered

ANSWER = fields({"in_reply_to": {"type": "string"}, "text": {"type": "string"}})


def compared(message: Json) -> Json:
    fields = ("role", "name", "text", "status")
    return {field: message[field] for field in fields}


def test_the_same_thread_as_the_old_plugin(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    agent = steer(
        inputs=[input_(name="question")], outputs=[output(ANSWER, name="answer")]
    )
    content = setup(
        nodes=[
            node("chat", plugin=str(ROOT / "plugins" / "meeting-chat-python")),
            node("agent", plugin="agent"),
        ],
        wires=[
            wire(from_=("chat", "question"), to=("agent", "question")),
            wire(from_=("agent", "answer"), to=("chat", "answer")),
        ],
    )
    file = write_setup(
        tmp_path, content, speech=speech.definition, agent=agent.definition
    )
    client = start_meeting(file).watch("chat")
    client.wait_for(lambda: client.status("chat") == "running")
    old = baseline("meet-dev")["shown"]["chat:room"]["messages"]
    for question in old[::2]:
        ask_and_answer(client, agent, question)
    state = client.state("chat")
    assert state is not None
    assert [compared(message) for message in state["messages"]] == [
        compared(message) for message in old
    ]


def ask_and_answer(client: Client, agent: Steered, question: Json) -> None:
    reference = question["id"]
    argument = {
        "text": question["text"],
        "name": question["name"],
        "reference": reference,
    }
    client.send("call", call=reference, node="chat", function="ask", argument=argument)
    client.wait_for(lambda: reference in client.items("chat"))
    asked = client.entries("chat")[-1]
    reply = {
        "in_reply_to": asked["id"],
        "text": f"Fixed answer to: {asked['content']['text']}",
    }
    agent.send(
        "output", output="answer", item=f"a-{reference}", status="final", content=reply
    )
    client.wait_for(lambda: f"agent-{reference}" in str(client.state("chat")))
```


Run, in `next/`: `uv sync --all-packages` and then `uv run --no-sync pytest -q plugins/meeting-chat-python tests/test_meeting_chat_port.py`
Expected: errors, `No module named 'meeting_chat_python.thread'`

- [ ] **Step 3: Write the rules and the program**

`next/plugins/meeting-chat-python/src/meeting_chat_python/thread.py`:

```python
from typing import Literal, NotRequired, TypedDict

MESSAGES_KEPT = 50
ANSWER_LENGTH = 2000


class Question(TypedDict):
    text: str
    name: str
    reference: str


class Answer(TypedDict):
    in_reply_to: str
    text: str


class Message(TypedDict):
    id: str
    role: Literal["participant", "agent"]
    name: str
    text: str
    time: float
    reply_to: NotRequired[str]
    status: Literal["pending", "answered", "failed"]


class Asked(TypedDict):
    output: str
    reference: str


class State(TypedDict):
    messages: list[Message]
    asked: list[Asked]


def ask(state: State, output: str, question: Question, time: float) -> State | None:
    text = question["text"].strip()
    reference = question["reference"]
    if not text or any(asked["reference"] == reference for asked in state["asked"]):
        return None
    message: Message = {
        "id": reference,
        "role": "participant",
        "name": question["name"],
        "text": text,
        "time": time,
        "status": "pending",
    }
    return {
        "messages": [*state["messages"], message][-MESSAGES_KEPT:],
        "asked": [*state["asked"], {"output": output, "reference": reference}],
    }


def answer(
    state: State, answer: Answer, status: Literal["open", "final", "cut"], time: float
) -> State:
    reference = next(
        (
            asked["reference"]
            for asked in state["asked"]
            if asked["output"] == answer["in_reply_to"]
        ),
        None,
    )
    waiting = [
        message
        for message in state["messages"]
        if message["id"] == reference and message["status"] == "pending"
    ]
    if status == "open" or not waiting:
        return state
    text = answer["text"].strip()
    answered = status == "final" and bool(text)
    messages = [
        with_status(message, "answered" if answered else "failed")
        if message in waiting
        else message
        for message in state["messages"]
    ]
    if answered and reference:
        if len(text) > ANSWER_LENGTH:
            text = text[: ANSWER_LENGTH - 1] + "…"
        messages.append(
            {
                "id": f"agent-{reference}",
                "role": "agent",
                "name": "",
                "text": text,
                "time": time,
                "reply_to": reference,
                "status": "answered",
            }
        )
    return {"messages": messages[-MESSAGES_KEPT:], "asked": state["asked"]}


def with_status(message: Message, status: Literal["answered", "failed"]) -> Message:
    return {**message, "status": status}
```

`next/plugins/meeting-chat-python/src/meeting_chat_python/__main__.py`:

```python
import json
import sys

from pydantic import TypeAdapter

from meeting_chat_python.messages import FromPlugin, to_plugin
from meeting_chat_python.thread import Answer, Question, State, answer, ask

answer_of = TypeAdapter(Answer)
question_of = TypeAdapter(Question)
saved_state = TypeAdapter(State)


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    next_output = start["next_output"]
    state: State = {"messages": [], "asked": []}
    if start["state"] is not None:
        state = saved_state.validate_python(start["state"])
    send(
        {
            "type": "ready",
            "plugin": "cothinker/meeting-chat",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "call":
            question = question_of.validate_python(message["argument"])
            output = f"{start['node']}:{next_output}"
            asked = ask(state, output, question, message["time"])
            if asked is None:
                continue
            state = asked
            send(
                {
                    "type": "output",
                    "number": next_output,
                    "output": "question",
                    "item": question["reference"],
                    "status": "final",
                    "content": {"text": question["text"], "name": question["name"]},
                }
            )
            next_output += 1
            send({"type": "state", "state": saved_state.dump_python(state)})
        elif message["type"] == "input":
            reply = answer_of.validate_python(message["content"])
            state = answer(state, reply, message["status"], message["time"])
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": saved_state.dump_python(state),
                }
            )


if __name__ == "__main__":
    main()
```


- [ ] **Step 4: Run the tests**

Run, in `next/`: `uv run --no-sync pytest -q plugins/meeting-chat-python tests/test_meeting_chat_port.py`
Expected: all pass

- [ ] **Step 5: Extend the gate list, run everything, commit**

Append to `next/tests/meet_dev_gate.txt`:

```
tests/test_meeting_chat_port.py
plugins/meeting-chat-python
```

Run, in `next/`: `scripts/check.sh`
Expected: `All checks passed`

```bash
git add next
git commit -s -m "feat: port the meeting chat to the new kernel" -m "Reason: third Meet Dev plugin; same thread as the old one, with a stand-in for the agent."
```

### Task 12: Port the status line

**Files:**
- Create: `next/plugins/status-line-python/{plugin.json,pyproject.toml}`,
  `next/plugins/status-line-python/src/status_line_python/{__init__.py,__main__.py,status.py,messages.py,py.typed}`
- Modify: `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/plugins/status-line-python/tests/test_status.py`, `next/tests/test_status_line_port.py`

**Interfaces:**
- Consumes: `tests.replayed.baseline` (Task 9).
- Produces: input `activity{waiting, running, last_order}`, which the agent plugin sends (Task 15); state `{shown, waiting}`.

**Meet Dev stays startable:** it still uses the old plugin. **Must not touch:** anything outside `next/`.

Two wanted differences. A pause is not part of this plugin any more: the kernel tells only the speech layer about it, and
pages see it in the kernel's `meeting` message. The group mode for InScribe production comes with that wave.

- [ ] **Step 1: Write the definition and the project file**

`next/plugins/status-line-python/plugin.json`:

```json
{
  "id": "cothinker/status-line",
  "version": "0.1.0",
  "protocol": 1,
  "display": {
    "en": {
      "name": "Status line",
      "description": "Shows in one word what the agent is doing."
    }
  },
  "command": ["../../.venv/bin/python", "-m", "status_line_python"],
  "inputs": [
    {
      "name": "activity",
      "mandatory": true,
      "type": {
        "type": "object",
        "description": "What the agent is doing right now.",
        "properties": {
          "waiting": {
            "type": "integer",
            "description": "Number of orders that wait."
          },
          "running": { "type": "string", "enum": ["yes", "no"] },
          "last_order": {
            "type": "string",
            "enum": ["answered", "failed", "none"]
          }
        },
        "required": ["waiting", "running", "last_order"]
      }
    }
  ],
  "outputs": [],
  "functions": [],
  "state": {
    "type": "object",
    "properties": {
      "shown": {
        "type": "string",
        "enum": ["failed", "working", "backlog", "listening"],
        "description": "The most urgent status. Whether the meeting is paused comes from the kernel."
      },
      "waiting": { "type": "integer" }
    },
    "required": ["shown", "waiting"]
  },
  "configuration": { "type": "object", "properties": {} },
  "needs_time": false,
  "permissions": []
}
```

`next/plugins/status-line-python/pyproject.toml`:

```toml
[project]
name = "status-line-python"
version = "0.1.0"
license = "AGPL-3.0-only"
requires-python = ">=3.13"
dependencies = ["pydantic>=2.14.4"]

[build-system]
requires = ["uv_build>=0.11.32,<0.12"]
build-backend = "uv_build"
```


```bash
mkdir -p next/plugins/status-line-python/src/status_line_python
touch next/plugins/status-line-python/src/status_line_python/__init__.py next/plugins/status-line-python/src/status_line_python/py.typed
cp next/plugins/repeater-python/src/repeater_python/messages.py next/plugins/status-line-python/src/status_line_python/messages.py
```

- [ ] **Step 2: Write the failing tests**

`next/plugins/status-line-python/tests/test_status.py`:

```python
import pytest
from status_line_python.status import Activity, Shown, status


@pytest.mark.parametrize(
    ("activity", "shown"),
    [
        ({"waiting": 0, "running": "no", "last_order": "none"}, "listening"),
        ({"waiting": 1, "running": "no", "last_order": "none"}, "listening"),
        ({"waiting": 2, "running": "no", "last_order": "none"}, "backlog"),
        ({"waiting": 2, "running": "yes", "last_order": "none"}, "working"),
        ({"waiting": 2, "running": "yes", "last_order": "failed"}, "failed"),
    ],
)
def test_the_most_urgent_status_wins(activity: Activity, shown: Shown) -> None:
    assert status(activity)["shown"] == shown
```

`next/tests/test_status_line_port.py`:

```python
from pathlib import Path

from tests.conftest import StartMeeting, Steer
from tests.invented_setup import fields, node, output, setup, wire, write_setup
from tests.kernel import ROOT
from tests.replayed import baseline

ACTIVITY = fields(
    {
        "waiting": {"type": "integer"},
        "running": {"type": "string", "enum": ["yes", "no"]},
        "last_order": {"type": "string", "enum": ["answered", "failed", "none"]},
    }
)


def test_the_same_status_as_the_old_plugin(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    agent = steer(outputs=[output(ACTIVITY, name="activity")])
    content = setup(
        nodes=[
            node("status", plugin=str(ROOT / "plugins" / "status-line-python")),
            node("agent", plugin="agent"),
        ],
        wires=[wire(from_=("agent", "activity"), to=("status", "activity"))],
    )
    file = write_setup(
        tmp_path, content, speech=speech.definition, agent=agent.definition
    )
    client = start_meeting(file).watch("status")
    client.wait_for(lambda: client.state("status") is not None)
    old = baseline("meet-dev")["shown"]["status:line"]
    assert client.state("status") == {
        "shown": old["state"],
        "waiting": old["detail"]["count"],
    }
    busy = {"waiting": 3, "running": "yes", "last_order": "answered"}
    agent.send("output", output="activity", item="now", status="final", content=busy)
    client.wait_for(
        lambda: client.state("status") == {"shown": "working", "waiting": 3}
    )
```


Run, in `next/`: `uv sync --all-packages` and then `uv run --no-sync pytest -q plugins/status-line-python tests/test_status_line_port.py`
Expected: errors, `No module named 'status_line_python.status'`

- [ ] **Step 3: Write the rules and the program**

`next/plugins/status-line-python/src/status_line_python/status.py`:

```python
from typing import Literal, TypedDict

type Shown = Literal["failed", "working", "backlog", "listening"]


class Activity(TypedDict):
    waiting: int
    running: Literal["yes", "no"]
    last_order: Literal["answered", "failed", "none"]


class State(TypedDict):
    shown: Shown
    waiting: int


QUIET: State = {"shown": "listening", "waiting": 0}


def status(activity: Activity) -> State:
    shown: Shown = "listening"
    if activity["last_order"] == "failed":
        shown = "failed"
    elif activity["running"] == "yes":
        shown = "working"
    elif activity["waiting"] > 1:
        shown = "backlog"
    return {"shown": shown, "waiting": activity["waiting"]}
```

`next/plugins/status-line-python/src/status_line_python/__main__.py`:

```python
import json
import sys

from pydantic import TypeAdapter

from status_line_python.messages import FromPlugin, to_plugin
from status_line_python.status import QUIET, Activity, State, status

activity_of = TypeAdapter(Activity)
saved_state = TypeAdapter(State)


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    send(
        {
            "type": "ready",
            "plugin": "cothinker/status-line",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    if start["state"] is None:
        send({"type": "state", "state": saved_state.dump_python(QUIET)})
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "input":
            activity = activity_of.validate_python(message["content"])
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": saved_state.dump_python(status(activity)),
                }
            )


if __name__ == "__main__":
    main()
```


- [ ] **Step 4: Run the tests**

Run, in `next/`: `uv run --no-sync pytest -q plugins/status-line-python tests/test_status_line_port.py`
Expected: `6 passed`

- [ ] **Step 5: Extend the gate list, run everything, commit**

Append to `next/tests/meet_dev_gate.txt`:

```
tests/test_status_line_port.py
plugins/status-line-python
```

Run, in `next/`: `scripts/check.sh`
Expected: `All checks passed`

```bash
git add next
git commit -s -m "feat: port the status line to the new kernel" -m "Reason: fourth Meet Dev plugin; the page, not the plugin, shows a pause."
```

### Task 13: Show the ported plugins in the old pages

The adapter reads **outputs** of the test plugins today. Our plugins keep what a page shows in their **state**, as the
imported record "UIs are not plugins" wants it. This is the one task that edits imported files, so a later snapshot may
conflict here. The new setting keeps the old way as the default, and all imported tests stay as they are.

**Files:**
- Modify: `next/adapter/src/old_ui_adapter/{settings.py,transcript.py,chat.py,shown_meeting.py}`, `next/tests/meet_dev_gate.txt`
- Test: `next/tests/test_old_pages_from_state.py`

**Interfaces:**
- Consumes: the states of Tasks 9 and 11.
- Produces: the adapter setting `"shown_from": "outputs" | "state"`, default `"outputs"`.

**Meet Dev stays startable:** it does not use the adapter yet. **Must not touch:** `surfaces/`, the imported tests.

- [ ] **Step 1: Write the failing test**

`next/tests/test_old_pages_from_state.py`:

```python
from functools import partial
from pathlib import Path

import pytest

from tests import old_pages as pages
from tests.conftest import OpenOldPages, StartMeeting, Steer
from tests.invented_plugins import PLAYBACK, outputs_of
from tests.invented_setup import (
    Json,
    fields,
    input_,
    node,
    output,
    setup,
    wire,
    write_setup,
)
from tests.kernel import ROOT
from tests.old_chat import Person, messages, shown
from tests.old_pages import live
from tests.replayed import baseline, spoken

ANSWER = fields({"in_reply_to": {"type": "string"}, "text": {"type": "string"}})


def ported(name: str) -> str:
    return str(ROOT / "plugins" / name)


def lines(snapshot: Json) -> list[tuple[str, str]]:
    return [(line["speaker"], line["text"]) for line in snapshot["transcript_recent"]]


def test_the_old_pages_show_what_the_ported_plugins_hold(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from_state = partial(pages.write_settings, shown_from="state")
    monkeypatch.setattr(pages, "write_settings", from_state)
    speech = steer(outputs=outputs_of(PLAYBACK))
    agent = steer(
        inputs=[input_(name="question")], outputs=[output(ANSWER, name="answer")]
    )
    content = setup(
        nodes=[
            node("transcript", plugin=ported("live-transcript-python")),
            node("chat", plugin=ported("meeting-chat-python")),
            node("agent", plugin="agent"),
        ],
        wires=[
            wire(to=("transcript", "utterance")),
            wire(from_=("chat", "question"), to=("agent", "question")),
            wire(from_=("agent", "answer"), to=("chat", "answer")),
        ],
    )
    file = write_setup(
        tmp_path, content, speech=speech.definition, agent=agent.definition
    )
    meeting = start_meeting(file)
    client = meeting.watch("chat")
    old_pages = open_old_pages(meeting.address)
    for number, line in enumerate(spoken("meet-dev"), start=1):
        said = {key: line[key] for key in ("text", "t_start", "t_end", "speaker")}
        speech.say(f"u-{number}", "open" if line.get("open") else "final", **said)
    old = baseline("meet-dev")["shown"]
    in_progress = old["transcript:partial"]["text"]
    snapshot = old_pages.wait_for(lambda snapshot: live(snapshot) == in_progress)
    assert lines(snapshot) == [
        (line["speaker"], line["text"]) for line in old["transcript:recent"]
    ]

    Person().ask(old_pages.address, "Is the room free?")
    old_pages.wait_for(
        lambda snapshot: shown(snapshot) == [("Is the room free?", "pending")]
    )
    client.wait_for(lambda: client.entries("chat") != [])
    reply = {"in_reply_to": client.entries("chat")[0]["id"], "text": "Until noon."}
    agent.send("output", output="answer", item="a-1", status="final", content=reply)
    answered = [("Is the room free?", "answered"), ("Until noon.", "answered")]
    before = old_pages.wait_for(lambda snapshot: shown(snapshot) == answered)
    old_pages.kill_adapter()

    after = open_old_pages(meeting.address).snapshot()
    assert messages(after) == messages(before)
    assert lines(after) == lines(before)
```


Run, in `next/`: `uv run --no-sync pytest -q tests/test_old_pages_from_state.py`
Expected: FAIL; the adapter ends with `The settings are wrong`, because it does not know `shown_from`

- [ ] **Step 2: Change the adapter**

Save as `/tmp/adapter.patch` and run `git apply --3way /tmp/adapter.patch`:

```diff
diff --git a/next/adapter/src/old_ui_adapter/chat.py b/next/adapter/src/old_ui_adapter/chat.py
index 25bcc5f8d..f61336b32 100644
--- a/next/adapter/src/old_ui_adapter/chat.py
+++ b/next/adapter/src/old_ui_adapter/chat.py
@@ -1,7 +1,7 @@
 from datetime import datetime, timedelta
-from typing import Annotated, Literal, TypedDict
+from typing import Annotated, Literal, NotRequired, TypedDict
 
-from pydantic import Field, TypeAdapter
+from pydantic import Field, JsonValue, TypeAdapter
 
 from old_ui_adapter.messages import Entry, Question
 from old_ui_adapter.old_state import ChatMessage, ChatState, old_time
@@ -22,12 +22,27 @@ class Answer(TypedDict):
     text: str
 
 
+class ShownMessage(TypedDict):
+    id: str
+    role: Literal["participant", "agent"]
+    name: str
+    text: str
+    time: float
+    reply_to: NotRequired[str]
+    status: Literal["pending", "answered", "failed"]
+
+
+class ShownState(TypedDict):
+    messages: list[ShownMessage]
+
+
 type AskedQuestion = Annotated[
     SpokenQuestion | TypedQuestion, Field(discriminator="asked")
 ]
 
 question_of = TypeAdapter[AskedQuestion](AskedQuestion)
 answer_of = TypeAdapter(Answer)
+shown_state = TypeAdapter(ShownState)
 
 
 class Chat:
@@ -56,6 +71,19 @@ class Chat:
     def show_as_failed(self, question: str) -> None:
         self._messages[question]["status"] = "failed"
 
+    def take_state(self, state: JsonValue) -> None:
+        for message in shown_state.validate_python(state)["messages"]:
+            moment = self._started_at + timedelta(seconds=message["time"])
+            self._messages[message["id"]] = {
+                "id": message["id"],
+                "role": message["role"],
+                "name": message["name"],
+                "text": message["text"],
+                "at": old_time(moment),
+                "reply_to": message.get("reply_to"),
+                "status": message["status"],
+            }
+
     def add(self, entry: Entry) -> None:
         output, status = entry["from"]["output"], entry["status"]
         moment = self._started_at + timedelta(seconds=entry["time"])
diff --git a/next/adapter/src/old_ui_adapter/settings.py b/next/adapter/src/old_ui_adapter/settings.py
index d8a1b3cbf..ac37f5eed 100644
--- a/next/adapter/src/old_ui_adapter/settings.py
+++ b/next/adapter/src/old_ui_adapter/settings.py
@@ -1,5 +1,5 @@
 from pathlib import Path
-from typing import Annotated
+from typing import Annotated, Literal
 
 from pydantic import BaseModel, ConfigDict, Field, ValidationError
 
@@ -12,6 +12,7 @@ class Settings(BaseModel):
     kernel: Annotated[str, Field(pattern=r"^http://[^/]+$")]
     transcript_node: str
     chat_node: str
+    shown_from: Literal["outputs", "state"] = "outputs"
     port: int
     old_repository: Path
     data: Path
diff --git a/next/adapter/src/old_ui_adapter/shown_meeting.py b/next/adapter/src/old_ui_adapter/shown_meeting.py
index 7af900aeb..5360ea8f0 100644
--- a/next/adapter/src/old_ui_adapter/shown_meeting.py
+++ b/next/adapter/src/old_ui_adapter/shown_meeting.py
@@ -1,6 +1,8 @@
 from collections.abc import Iterable
 from datetime import datetime
 
+from pydantic import JsonValue
+
 from old_ui_adapter.actions import Actions
 from old_ui_adapter.chat import Chat
 from old_ui_adapter.messages import Entry, FromKernel, NodeStatus, Snapshot
@@ -20,6 +22,7 @@ class ShownMeeting:
         self.folder.mkdir(parents=True, exist_ok=True)
         self._transcript_node = settings.transcript_node
         self._chat_node = settings.chat_node
+        self._from_state = settings.shown_from == "state"
         self._started_at = started_at
         self._statuses: dict[str, NodeStatus] = {}
         self._transcript = Transcript(started_at)
@@ -41,11 +44,15 @@ class ShownMeeting:
         older_chat: Iterable[Entry],
     ) -> None:
         self._transcript = Transcript(self._started_at)
-        for entry in utterances["entries"]:
-            self._transcript.add(entry)
         self.actions.give_up_questions_without_receipt()
-        for entry in (*older_chat, *chat["entries"]):
-            self._chat.add(entry)
+        if self._from_state:
+            for snapshot in (utterances, chat):
+                self._take_state(snapshot["node"], snapshot["state"])
+        else:
+            for entry in utterances["entries"]:
+                self._transcript.add(entry)
+            for entry in (*older_chat, *chat["entries"]):
+                self._chat.add(entry)
         for snapshot in (speech, utterances, chat):
             self._statuses[snapshot["node"]] = snapshot["status"]
         self.show()
@@ -56,6 +63,10 @@ class ShownMeeting:
                 self.actions.take_receipt(message)
             case "status":
                 self._statuses[message["node"]] = message["status"]
+            case "state" if self._from_state:
+                self._take_state(message["node"], message["state"])
+            case "output" if self._from_state:
+                return
             case "output" if message["node"] == self._transcript_node:
                 self._transcript.add(message["entry"])
             case "output" if message["node"] == self._chat_node:
@@ -64,6 +75,14 @@ class ShownMeeting:
                 return
         self.show()
 
+    def _take_state(self, node: str, state: JsonValue) -> None:
+        if state is None:
+            return
+        if node == self._transcript_node:
+            self._transcript.take_state(state)
+        elif node == self._chat_node:
+            self._chat.take_state(state)
+
     def show(self) -> None:
         state: OldState = {
             **self._transcript.shown(
diff --git a/next/adapter/src/old_ui_adapter/transcript.py b/next/adapter/src/old_ui_adapter/transcript.py
index f8838d1db..c961b526b 100644
--- a/next/adapter/src/old_ui_adapter/transcript.py
+++ b/next/adapter/src/old_ui_adapter/transcript.py
@@ -2,7 +2,7 @@ from collections import deque
 from datetime import datetime, timedelta
 from typing import TypedDict
 
-from pydantic import TypeAdapter
+from pydantic import JsonValue, TypeAdapter
 
 from old_ui_adapter.messages import Entry
 from old_ui_adapter.old_state import Line, LiveLine, TranscriptState, old_time
@@ -16,7 +16,23 @@ class Utterance(TypedDict):
     t_start: float
 
 
+class ShownLine(TypedDict):
+    speaker: str
+    t_start: float
+    text: str
+
+
+class ShownLiveLine(ShownLine):
+    item: str
+
+
+class ShownState(TypedDict):
+    lines: list[ShownLine]
+    live: list[ShownLiveLine]
+
+
 utterance = TypeAdapter(Utterance)
+shown_state = TypeAdapter(ShownState)
 
 
 class Transcript:
@@ -24,6 +40,10 @@ class Transcript:
         self._started_at = started_at
         self._finished: deque[Entry] = deque(maxlen=LINES_SHOWN)
         self._open: dict[str, Entry] = {}
+        self._state: ShownState | None = None
+
+    def take_state(self, state: JsonValue) -> None:
+        self._state = shown_state.validate_python(state)
 
     def add(self, entry: Entry) -> None:
         if entry["from"]["output"] != "utterance":
@@ -35,16 +55,33 @@ class Transcript:
             self._open[entry["item"]] = entry
 
     def shown(self, *, broken: bool) -> TranscriptState:
-        lines = [self._line(entry) for entry in self._finished]
+        lines, newest = self._lines()
         if broken:
             return {
                 "transcript_recent": [*lines, NOT_WORKING][-LINES_SHOWN:],
                 "transcript_partial": None,
             }
-        newest = next(reversed(self._open.values()), None)
+        return {"transcript_recent": lines, "transcript_partial": newest}
+
+    def _lines(self) -> tuple[list[Line], LiveLine | None]:
+        if self._state is None:
+            newest = next(reversed(self._open.values()), None)
+            return (
+                [self._line(entry) for entry in self._finished],
+                newest and self._live_line(newest),
+            )
+        lines = [self._line_of(line) for line in self._state["lines"]]
+        live = self._state["live"]
+        if not live:
+            return lines, None
+        return lines, {"turn_id": live[-1]["item"], **self._line_of(live[-1])}
+
+    def _line_of(self, line: ShownLine) -> Line:
+        moment = self._started_at + timedelta(seconds=line["t_start"])
         return {
-            "transcript_recent": lines,
-            "transcript_partial": newest and self._live_line(newest),
+            "speaker": line["speaker"],
+            "started_at": old_time(moment),
+            "text": line["text"],
         }
 
     def _live_line(self, entry: Entry) -> LiveLine:
```


- [ ] **Step 3: Run the new test and the adapter's own tests**

Run, in `next/`: `uv run --no-sync pytest -q -n auto tests/test_old_pages_from_state.py tests/test_old_chat.py tests/test_old_transcript.py tests/test_old_pages.py tests/test_old_failures.py tests/test_old_same_result.py`
Expected: `47 passed`

- [ ] **Step 4: Extend the gate list, run everything, commit**

Append to `next/tests/meet_dev_gate.txt`:

```
tests/test_old_pages_from_state.py
```

Run, in `next/`: `scripts/check.sh`
Expected: `All checks passed`

```bash
git add next
git commit -s -m "feat: show the state of ported plugins in the old pages" -m "Reason: our plugins keep what a page shows in their state; the pages stay unchanged until they are rebuilt."
```

### Task 14: Live speech as a speech layer

**Waits on:** the gap "Live speech with speakers as a speech layer".

**Files:**
- Create: `next/speech/live/{plugin.json,pyproject.toml}`, `next/speech/live/src/live/{__init__.py,__main__.py,server.py,utterances.py,messages.py,py.typed}`
- Modify: `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/speech/live/tests/test_utterances.py`, `next/tests/test_live_speech.py`

**Interfaces:**
- Consumes: the HTTP interface of `stt/` as the old side uses it through `shared/stt.py`.
- Produces: output `utterance`, the same type as in `next/speech/playback/plugin.json`, with `speaker` when the engine gives
  one. Configuration: `{address: string}`, the address of the speech server.

**Meet Dev stays startable:** the speech server is only read; the old path keeps its own connection. **Must not touch:**
`stt/`, `gateway/`, `shared/`.

- [ ] **Step 1:** Record the server's answers for one invented sound file with the fake engine into
  `next/speech/live/tests/answers.jsonl`.
- [ ] **Step 2:** Write `test_utterances.py`: an unfinished line becomes an `open` output, its end becomes `final` with the same
  item, a dropped one becomes `cut`; `speaker` is the engine's label and never a name.
- [ ] **Step 3:** Write `test_live_speech.py` with a small HTTP server that gives the recorded answers: the meeting shows the
  same lines as `tests/port_baselines/meet-dev.json`; when the server goes away the node fails visibly and no other engine is
  used.
- [ ] **Step 4:** Write `utterances.py` (answers to outputs, plain functions) and `server.py` (the connection).
- [ ] **Step 5:** Append both tests to `next/tests/meet_dev_gate.txt`.

Run, in `next/`: `uv run --no-sync pytest -q speech/live tests/test_live_speech.py`
Expected: all pass

### Task 15: The agent plugin answers

**Waits on:** the gaps "An agent plugin that answers typed and spoken questions", "Model access for plugins through a
gateway", "Grant permissions to a plugin and enforce them", "Plugin tools for actions outside the system"; Tasks 11 and 12.

**Files:**
- Create: `next/plugins/hermes-python/{plugin.json,pyproject.toml}`,
  `next/plugins/hermes-python/src/hermes_python/{__init__.py,__main__.py,calls.py,orders.py,messages.py,py.typed}`
- Modify: `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/plugins/hermes-python/tests/{test_calls.py,test_orders.py}`, `next/tests/test_agent_port.py`

**Interfaces:**
- Consumes: `question{text, name}` from the chat, `utterance` from the speech layer.
- Produces: `answer{in_reply_to, text}`, `activity{waiting, running, last_order}`, `screen_order{target, asset}`. One model slot
  `answer`.

**Meet Dev stays startable:** it still uses the old agent path. **Must not touch:** `gateway/`.

The behaviour to keep is in `gateway/call_lane.py` and `gateway/agent_lane.py`: one agent conversation for the whole meeting;
each order carries the lines since the last one; orders run one after the other; the wake word starts an order and the window
stays open for its continuation.

- [ ] **Step 1:** Extend `tools/port_baseline.py` by the spoken order: the recording gets one line with the wake word; the old
  path's prompt and answer, with a fake model, go into the baseline.
- [ ] **Step 2:** Write `test_orders.py`: order of work, lines since the last order, `activity` before and after each order.
- [ ] **Step 3:** Write `test_calls.py`: wake word, continuation over two utterances, no order without the wake word.
- [ ] **Step 4:** Write `test_agent_port.py` with the chat, the status line and a fake model behind the gateway: each typed
  question gets one answer; killing the plugin during an order loses none and answers none twice; the number of model calls is
  the baseline's.
- [ ] **Step 5:** Write the plugin and append the tests to `next/tests/meet_dev_gate.txt`.

Run, in `next/`: `uv run --no-sync pytest -q plugins/hermes-python tests/test_agent_port.py`
Expected: all pass

The room display shows the answer to a spoken order. The adapter takes that from the chat plugin's outputs today; with
`"shown_from": "state"` it stays empty. This task gives the agent's state a field `last_spoken_answer` and lets the adapter
read it.

### Task 16: Port the screens

**Waits on:** the gap "An asset store for images and large files"; Task 15.

**Files:**
- Create: `next/plugins/screens-python/{plugin.json,pyproject.toml}`,
  `next/plugins/screens-python/src/screens_python/{__init__.py,__main__.py,registry.py,messages.py,py.typed}`
- Modify: `next/adapter/src/old_ui_adapter/{actions.py,pages.py,shown_meeting.py}`, `next/uv.lock`, `next/tests/meet_dev_gate.txt`
- Test: `next/plugins/screens-python/tests/test_registry.py`, `next/tests/test_screens_port.py`

**Interfaces:**
- Consumes: `screen_order{target, asset}`.
- Produces: output `played{screens, refused}`; function `register{name, width, height, orientation}`; state
  `{screens: [{name, width, height, orientation, last_seen, asset?, revision, start_at}]}`.

**Meet Dev stays startable:** it still uses the old plugin. **Must not touch:** `surfaces/screens/`.

- [ ] **Step 1:** Extend the recording by two registrations and three orders: one screen, all screens, an unknown screen.
- [ ] **Step 2:** Write `test_registry.py`: registration, order, refusal, revision counts up, start time for several screens.
- [ ] **Step 3:** Write `test_screens_port.py` against the baseline, through the kernel.
- [ ] **Step 4:** Write the plugin; let the adapter pass `screens:register` on instead of ignoring it, and serve the content.
- [ ] **Step 5:** Append the tests to `next/tests/meet_dev_gate.txt`. The imported test
  `test_taps_for_the_queue_listening_and_screens_are_logged_as_ignored` needs its third line removed: an edit to an imported
  test, so name it in the pull request.

Run, in `next/`: `uv run --no-sync pytest -q plugins/screens-python tests/test_screens_port.py`
Expected: all pass

### Task 17: Switch Meet Dev to the new kernel

**Waits on:** Tasks 9 to 16; every line of `next/tests/meet_dev_gate.txt` is green on `main`; one played meeting with live speech,
watched by the maintainer.

**Files:**
- Create: `next/setups/meet-dev.json`, `next/adapter/meet-dev.json`,
  `demo/profiles/meet-dev-kernel/cothinker-demo-kernel.service`, `demo/profiles/meet-dev-kernel/cothinker-demo-adapter.service`
- Modify: `.github/workflows/tests.yml` (job `meet-dev`), `tests/meet_dev_gate.txt`, `demo/README.md:78`,
  `surfaces/meet_dev/README.md`
- Test: `next/tests/test_meet_dev.py`, `tests/test_demo_meet_dev_kernel_profile.py`

**Interfaces:**
- Consumes: all Meet Dev plugins, `next/speech/live`, the adapter setting `shown_from`.
- Produces: the start profile `meet-dev-kernel`. The profile `meet-dev` stays and keeps working until Task 18.

**Meet Dev stays startable:** both profiles work, and the job `meet-dev` tests both. Going back is installing the old profile.
**Must not touch:** `demo/profiles/meet-dev/`, `templates/`, `gateway/`.

- [ ] **Step 1: Write the setup**

`next/setups/meet-dev.json` (the configuration of `speech` and `agent` follows Tasks 14 and 15):

```json
{
  "format": "cothinker-setup",
  "version": 1,
  "title": "Meet Dev",
  "speech": {
    "plugin": "../speech/live",
    "configuration": { "address": "http://127.0.0.1:5051" }
  },
  "nodes": [
    {
      "id": "transcript",
      "name": "Live transcript",
      "plugin": "../plugins/live-transcript-python",
      "configuration": {}
    },
    {
      "id": "voices",
      "name": "Voice attribution",
      "plugin": "../plugins/voice-attribution-python",
      "configuration": {}
    },
    {
      "id": "chat",
      "name": "Meeting chat",
      "plugin": "../plugins/meeting-chat-python",
      "configuration": {}
    },
    {
      "id": "agent",
      "name": "Hermes",
      "plugin": "../plugins/hermes-python",
      "configuration": {}
    },
    {
      "id": "status",
      "name": "Status line",
      "plugin": "../plugins/status-line-python",
      "configuration": {}
    },
    {
      "id": "screens",
      "name": "Screens",
      "plugin": "../plugins/screens-python",
      "configuration": {}
    }
  ],
  "wires": [
    {
      "from": { "node": "speech", "output": "utterance" },
      "to": { "node": "transcript", "input": "utterance" }
    },
    {
      "from": { "node": "speech", "output": "utterance" },
      "to": { "node": "voices", "input": "utterance" }
    },
    {
      "from": { "node": "speech", "output": "utterance" },
      "to": { "node": "agent", "input": "utterance" }
    },
    {
      "from": { "node": "chat", "output": "question" },
      "to": { "node": "agent", "input": "question" }
    },
    {
      "from": { "node": "agent", "output": "answer" },
      "to": { "node": "chat", "input": "answer" }
    },
    {
      "from": { "node": "agent", "output": "activity" },
      "to": { "node": "status", "input": "activity" }
    },
    {
      "from": { "node": "agent", "output": "screen_order" },
      "to": { "node": "screens", "input": "screen_order" }
    }
  ]
}
```

`next/adapter/meet-dev.json`. The port is the one the old contract server has, so links stay valid:

```json
{
  "kernel": "http://127.0.0.1:4700",
  "transcript_node": "transcript",
  "chat_node": "chat",
  "shown_from": "state",
  "port": 8092,
  "old_repository": "../reference/cothinker",
  "data": "data"
}
```

- [ ] **Step 2: Write the whole-meeting test**

`next/tests/test_meet_dev.py` starts `setups/meet-dev.json` with the speech server and the model replaced by the fakes of Tasks
14 and 15, plays the recording, and asserts that the old pages' snapshot has the baseline's transcript, chat, status and
screens. It reads the setup file itself, so a wrong wire fails here.

Run, in `next/`: `uv run --no-sync pytest -q tests/test_meet_dev.py`
Expected: all pass

- [ ] **Step 3: Write the start profile and its test**

`demo/profiles/meet-dev-kernel/cothinker-demo-kernel.service`:

```ini
# Meet Dev on the new kernel. Install this and cothinker-demo-adapter.service
# instead of the consumer and the contract unit.
[Unit]
Description=CoThinker demo: kernel, Meet Dev setup

[Service]
Type=simple
EnvironmentFile=%h/.config/cothinker-demo/secrets.env
EnvironmentFile=-%h/.config/cothinker-demo/demo.env
WorkingDirectory=@REPO@/next
ExecStart=@REPO@/next/target/debug/cothinker start setups/meet-dev.json --data @DEMO_HOME@/meetings
StandardOutput=append:@DEMO_HOME@/logs/kernel.log
StandardError=inherit
Restart=no
KillMode=control-group
TimeoutStopSec=90

[Install]
WantedBy=default.target
```

`Restart=no` on purpose: `start` would begin a new meeting. After a crash the operator runs `cothinker return <meeting ID>`.

`demo/profiles/meet-dev-kernel/cothinker-demo-adapter.service`:

```ini
# Shows the meeting of cothinker-demo-kernel.service in the old pages.
[Unit]
Description=CoThinker demo: Old UI adapter, Meet Dev
After=cothinker-demo-kernel.service

[Service]
Type=simple
WorkingDirectory=@REPO@/next
ExecStart=@REPO@/next/.venv/bin/python -m old_ui_adapter adapter/meet-dev.json
StandardOutput=append:@DEMO_HOME@/logs/adapter.log
StandardError=inherit
Restart=on-failure
RestartSec=3
KillMode=control-group

[Install]
WantedBy=default.target
```

`tests/test_demo_meet_dev_kernel_profile.py`:

```python
"""python3 -m pytest -q tests/test_demo_meet_dev_kernel_profile.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "demo" / "profiles" / "meet-dev-kernel"
NEXT = ROOT / "next"


def command(unit: str) -> list[str]:
    text = (PROFILE / unit).read_text(encoding="utf-8")
    [line] = [line for line in text.splitlines() if line.startswith("ExecStart=")]
    return line.removeprefix("ExecStart=").split()


def test_the_kernel_starts_the_meet_dev_setup():
    words = command("cothinker-demo-kernel.service")
    assert words[1:3] == ["start", "setups/meet-dev.json"]
    setup = json.loads((NEXT / words[2]).read_text(encoding="utf-8"))
    nodes = [setup["speech"], *setup["nodes"]]
    missing = [node["plugin"] for node in nodes
               if not (NEXT / "setups" / node["plugin"] / "plugin.json").is_file()]
    assert missing == []


def test_the_adapter_shows_the_nodes_of_that_setup():
    settings = json.loads((NEXT / command("cothinker-demo-adapter.service")[-1]).read_text("utf-8"))
    setup = json.loads((NEXT / "setups" / "meet-dev.json").read_text("utf-8"))
    ids = {node["id"] for node in setup["nodes"]}
    assert {settings["transcript_node"], settings["chat_node"]} <= ids
    assert settings["shown_from"] == "state"


def test_the_old_profile_is_still_there():
    assert (ROOT / "demo/profiles/meet-dev/cothinker-demo-consumer.service").is_file()
```

Run: `python3 -m pytest -q tests/test_demo_meet_dev_kernel_profile.py`
Expected: `3 passed`

- [ ] **Step 4: Let the `meet-dev` job test both paths**

Append `tests/test_demo_meet_dev_kernel_profile.py` to `tests/meet_dev_gate.txt`. Append to the job `meet-dev` in
`.github/workflows/tests.yml`:

```yaml
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2
        with:
          workspaces: next
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: 0.11.32
      - name: Meet Dev runs on the new kernel
        working-directory: next
        run: |
          cargo build --locked
          uv sync --locked --all-packages
          uv run --no-sync pytest -q -n auto $(cat tests/meet_dev_gate.txt)
```

Append `tests/test_meet_dev.py` to `next/tests/meet_dev_gate.txt`.

- [ ] **Step 5: Describe the switch**

In `demo/README.md`, name `meet-dev-kernel` as the Meet Dev profile, and the old one as the way back. Give both unit lists.
ANNAHME: `demo/demo.sh` starts units by the names in `DEMO_UNITS`, so
`DEMO_UNITS="session stage stt chrome tap kernel adapter"` is enough; try it on a demo machine before the merge.

- [ ] **Step 6: Commit**

```bash
git add next demo .github/workflows/tests.yml tests/meet_dev_gate.txt tests/test_demo_meet_dev_kernel_profile.py surfaces/meet_dev/README.md
git commit -s -m "feat: start Meet Dev on the new kernel" -m "Reason: every Meet Dev plugin shows the same as its old one for the recorded meeting; the old profile stays as the way back."
```

### Task 18: Remove the old Meet Dev path

**Waits on:** Task 17; one tagged release with both profiles; the maintainer's yes; the baseline task of wave 2, which keeps
`tools/port_baseline.py` in use.

**Files:**
- Delete: `templates/meet-dev/`, `demo/profiles/meet-dev/`, `plugins/screens/`, `tests/test_meet_dev_run.py`,
  `tests/test_meet_dev_template.py`, `tests/test_consumer_meet_dev_wiring.py`, `tests/test_demo_meet_dev_profile.py`
- Modify: `tests/meet_dev_gate.txt`, `tools/port_baseline.py`, `tests/test_port_baseline.py`, `demo/README.md`,
  `tests/test_template_selection.py`, `tests/test_stage_file_single_writer.py`, `tests/test_components_have_tests.py`,
  `tests/test_demo_meet_dev_kernel_profile.py` (its last test goes), `docs/glossary-map.toml`

**Interfaces:**
- Produces: nothing. After this, `main` has one way to start Meet Dev.

**Meet Dev stays startable:** the kernel's profile is the tested one since Task 17. **Must not touch:** the plugins live
transcript, voice attribution, meeting chat and status line on the old side, because Reflect still uses them; `surfaces/`,
because the adapter serves those pages.

- [ ] **Step 1:** Show that the last commit on `main` was green in `meet-dev` and `new-kernel`; link both runs in the pull
  request.
- [ ] **Step 2:** Run `git grep -n "meet-dev\|meet_dev" -- ':!docs' ':!next' ':!surfaces/meet_dev'` and go through every hit.
- [ ] **Step 3:** Delete the files. In `tools/port_baseline.py` remove the entry `"meet-dev"` from `MEETINGS`. The file
  `tests/port_baselines/meet-dev.json` stays: from now on it is a fixed recording for the new side's tests. In
  `tests/test_port_baseline.py` use `"quote-wall"` instead of `"meet-dev"`.
- [ ] **Step 4:** Take the four deleted tests out of `tests/meet_dev_gate.txt`.

Run: `python3 -m pytest -q $(cat tests/meet_dev_gate.txt)`
Expected: all pass

Run: `python3 -m pytest --collect-only -q`
Expected: no errors

Run: `python3 tools/glossary.py check`
Expected: `glossary ok`

- [ ] **Step 5:** Commit.

```bash
git add -A
git commit -s -m "refactor: remove the old Meet Dev path" -m "Reason: Meet Dev runs on the new kernel since the last release."
```

---

# Later waves

Every task here is one pull request and follows "How every port goes". The [inventory](../specs/2027-01-02-process-plugin-kernel-inventory.md)
has state, configuration, permissions and pages of each plugin. The old plugin's own tests are its specification: each one is
either carried over or listed in the pull request with the reason why not.

For every port:

- **Files:** `next/plugins/<name>-python/` (`plugin.json`, `pyproject.toml`, `src/`, `tests/`), `next/tests/test_<name>_port.py`,
  `next/uv.lock`.
- **Run, in `next/`:** `uv run --no-sync pytest -q plugins/<name>-python tests/test_<name>_port.py` **Expected:** all pass. Then
  `scripts/check.sh` **Expected:** `All checks passed`.
- **Meet Dev stays startable:** the job `meet-dev` runs, and a port adds a folder without changing one.
- **Must not touch:** the old plugin. When a port finds a bug in it, the recording keeps the bug, and the pull request says
  which behaviour the new plugin has.

## Wave 2: quote wall

Smallest template after Meet Dev, and the first one with published results.

### W2.0 Record what the old quote wall plugins do

- **Files:** `tools/port_baseline.py` (an entry in `MEETINGS`), `tests/port_baselines/quote-wall.json` (generated), a recording in `tests/fixtures/`.
- **Recording:** a new invented recording of three contributions; `tests/fixtures/` has none. It must reach every rule that the ports below keep; where it does not, extend it first.
- **Run:** `python3 -m pytest -q tests/test_port_baseline.py` **Expected:** all pass.

### W2.1 Add phase guide

- **Inputs:** —
- **Outputs:** `phase`{id, title}
- **Notes:** new plugin; functions `go_to`, `next`; replaces `shared/phases.py` for the new side
- **Waits on:** W2.0

### W2.2 Port quote station

- **Old code:** `plugins/quote_station/`, 228 lines
- **Inputs:** `quote`{text} or `no_quote`{reason}; `contribution_closed`{id}
- **Outputs:** `recording`{op, contribution}; `phase`
- **Functions:** choose{option}, name_crew{name}, tap{op}
- **Waits on:** W2.0; phase-guide (W2.1); live speech (Task 14)

### W2.3 Port quote pick

- **Old code:** `plugins/quote_pick/`, 257 lines
- **Inputs:** `contribution`{id, text, question}
- **Outputs:** `quote`{contribution, text, start, end}; `no_quote`{contribution, reason}
- **Waits on:** W2.0; quote-station (W2.2); model gateway

### W2.4 Port release

- **Old code:** `plugins/release/`, 312 lines
- **Inputs:** `quote`; workshop: `graph`, `poster`, `prologue`, `themes`
- **Outputs:** `released`{id, version}
- **Functions:** publish{id}, withdraw{id}, activate{id, on yes/no}
- **Waits on:** W2.0; quote-pick (W2.3); permissions; data across meetings

### W2.5 Switch quote wall

- **Files:** `next/setups/quote-wall.json`, `next/tests/test_quote_wall.py`, the start files of the template.
- **Pages:** `surfaces/quote_wall/` keeps station, feed and curation; the adapter serves them.
- **Waits on:** W2.1 to W2.4; Tasks 13 and 14; the whole recording gives the same result through the setup; one watched meeting.
- **Run, in `next/`:** `uv run --no-sync pytest -q tests/test_quote_wall.py` **Expected:** all pass.
- The old start path stays one release.

### W2.6 Remove the old quote wall path

- **Deletes:** `templates/quote-wall/`, `gateway/quote_wall_host.py`, `plugins/{quote_station,quote_pick}/`; `plugins/release/` stays for InScribe.
- **Waits on:** W2.5, one release, the maintainer's yes, and both CI jobs green on the commit before.
- **Run:** `python3 -m pytest --collect-only -q` **Expected:** no errors. `python3 tools/glossary.py check` **Expected:** `glossary ok`.
- In the same pull request: the words that only this path used move from `old_words` to `enforced` in `docs/glossary-map.toml`.

## Wave 3: Reflect

The largest group of users, and the template of `compose.yaml`. The status line, live transcript, voice attribution and meeting chat are ported already.

### W3.0 Record what the old Reflect plugins do

- **Files:** `tools/port_baseline.py` (an entry in `MEETINGS`), `tests/port_baselines/reflect.json` (generated), a recording in `tests/fixtures/`.
- **Recording:** `tests/fixtures/reflect_meeting.jsonl` and `reflect_two_speakers.jsonl`, plus neighbouring lines by one speaker. It must reach every rule that the ports below keep; where it does not, extend it first.
- **Run:** `python3 -m pytest -q tests/test_port_baseline.py` **Expected:** all pass.

### W3.1 Port timer

- **Old code:** `plugins/timer/`, 308 lines
- **Inputs:** `phase`; `agenda_start`
- **Outputs:** —
- **Functions:** step{op}, set_items{items[]}
- **Waits on:** W3.0; phase-guide (W2.1)

### W3.2 Port speaker queue

- **Old code:** `plugins/speaker_queue/`, 291 lines
- **Inputs:** —
- **Outputs:** `floor`{holder?, round}
- **Functions:** ask_for_floor{name}, done{}, move{index}
- **Waits on:** W3.0

### W3.3 Port speaking share

- **Old code:** `plugins/speaking_share/`, 373 lines
- **Inputs:** `utterance`; `floor`; `phase`
- **Outputs:** —
- **Waits on:** W3.0; speaker-queue (W3.2); live speech (Task 14)

### W3.4 Port call window

- **Old code:** `plugins/call_window/`, 112 lines
- **Inputs:** `call_state`{open yes/no, until} from the agent
- **Outputs:** `call`{op}
- **Functions:** tap{op}
- **Waits on:** W3.0; agent plugin (Task 15)

### W3.5 Port capture bullets

- **Old code:** `plugins/capture_bullets/`, 819 lines
- **Inputs:** `agent_reply`{text, turn}; table mode: `utterance`, `phase`, `pairs`
- **Outputs:** `bullet`{section, text, topic?, evidence?}
- **Waits on:** W3.0; agent plugin (Task 15)

### W3.6 Port topics

- **Old code:** `plugins/topics/`, 1136 lines
- **Inputs:** `decision`{topic_change yes/no, title?, confidence}
- **Outputs:** `topic`{id, title, started_at}
- **Waits on:** W3.0; model gateway

### W3.7 Add meeting glossary

- **Inputs:** `utterance`
- **Outputs:** `meeting_glossary`{entries[]}
- **Notes:** new plugin; functions `confirm`, `edit`; built from today's capture terms and merge terms
- **Waits on:** W3.0; model gateway; data across meetings

### W3.8 Port decisions tasks questions

- **Old code:** `plugins/decisions_tasks_questions/`, 3044 lines
- **Inputs:** `utterance`; `meeting_glossary`
- **Outputs:** `decision`; `todo`{kind enum(decision, task, question), text, who?, due?}
- **Functions:** answer{id, choice}
- **Waits on:** W3.0; meeting-glossary (W3.7); model gateway

### W3.9 Add task distributor

- **Inputs:** `todo`
- **Outputs:** `task`{text, who, state}
- **Notes:** new plugin; the default tool records and sends nothing
- **Waits on:** W3.0; decisions-tasks-questions (W3.8); plugin tools; permissions

### W3.10 Port condense

- **Old code:** `plugins/condense/`, 1339 lines
- **Inputs:** `topic`; `utterance`; `meeting_glossary`; interview modes: `interview_ended`, `phase`
- **Outputs:** `summary`{topic, text, quotes[]}
- **Functions:** redo{topic}, edit{topic, text}
- **Waits on:** W3.0; topics (W3.6); model gateway; asset store

### W3.11 Port minutes document

- **Old code:** `plugins/minutes_document/`, 405 lines
- **Inputs:** `bullet`; `summary`; `topic`
- **Outputs:** `minutes`{asset, revision}
- **Waits on:** W3.0; capture-bullets (W3.5); condense (W3.10); topics (W3.6); permissions; asset store

### W3.12 Port mirroring coach

- **Old code:** `plugins/mirroring_coach/`, 731 lines
- **Inputs:** `utterance`; `topic`; `agent_reply`
- **Outputs:** `coach_order`{prompt}; `mirror`{text}
- **Waits on:** W3.0; topics (W3.6); model gateway; agent plugin (Task 15)

### W3.13 Port knowledge link

- **Old code:** `plugins/knowledge_link/`, 552 lines
- **Inputs:** `topic`; `minutes`
- **Outputs:** `notes`{topic, notes[{title, path, excerpt}]}
- **Waits on:** W3.0; topics (W3.6); permissions

### W3.14 Port graph

- **Old code:** `plugins/graph/`, 652 lines
- **Inputs:** `topic`; `minutes`; `summary`; results mode: `terms`
- **Outputs:** `graph`{nodes[], edges[]}
- **Waits on:** W3.0; topics (W3.6); condense (W3.10); minutes-document (W3.11); permissions

### W3.15 Switch Reflect

- **Files:** `next/setups/reflect.json`, `next/tests/test_reflect.py`, the start files of the template.
- **Pages:** `stage/` and `surfaces/{room_display,operator_console}/` stay as bridge UIs; `compose.yaml` and `deploy/launch.py` start the kernel.
- **Waits on:** W3.1 to W3.14; Tasks 9 to 15; the whole recording gives the same result through the setup; one watched meeting.
- **Run, in `next/`:** `uv run --no-sync pytest -q tests/test_reflect.py` **Expected:** all pass.
- The old start path stays one release.

### W3.16 Remove the old Reflect path

- **Deletes:** `templates/reflect/`, its plugins that InScribe does not use, and the fan-out in the old session host for this template.
- **Waits on:** W3.15, one release, the maintainer's yes, and both CI jobs green on the commit before.
- **Run:** `python3 -m pytest --collect-only -q` **Expected:** no errors. `python3 tools/glossary.py check` **Expected:** `glossary ok`.
- In the same pull request: the words that only this path used move from `old_words` to `enforced` in `docs/glossary-map.toml`.

## Wave 4: InScribe workshop

Needs the decision about several tables first. Before the first port: the decision about several tables, and the two imports from write text are gone (issue #451).

### W4.0 Record what the old InScribe workshop plugins do

- **Files:** `tools/port_baseline.py` (an entry in `MEETINGS`), `tests/port_baselines/inscribe-workshop.json` (generated), a recording in `tests/fixtures/`.
- **Recording:** the recorded transcript in `tools/parity/`; `python3 -m tools.parity check inscribe workshop` is the second comparison. It must reach every rule that the ports below keep; where it does not, extend it first.
- **Run:** `python3 -m pytest -q tests/test_port_baseline.py` **Expected:** all pass.

### W4.a Decide how several tables run in one event

- **Does:** a trial with two tables in both ways of the gap issue: one meeting per table, or several speech layers in one meeting.
  Two played-back recordings run at once; the live transcript of one table must not show a line of the other.
- **Result:** a decision record of its own, and, if the kernel changes, its pull request.
- **Waits on:** the gap "Several tables in one event" approved. **Every port of this wave that works per table waits on it.**

### W4.b Free dramaturgy checks and piece model from write text

- **Files:** `plugins/dramaturgy_checks/prologue.py:18` and `plugins/piece_model/tools_final.py:15` import from `plugins/write_text/`.
- **Does:** the shared functions (`prologue_check.check`, `finalize.finalize_text`, `finalize.text_counters`) move to a module
  outside the plugin folders that all three import. On the new side each port carries its own copy of what it needs.
- **Waits on:** pull request #482. This is what is left of issue #451.
- **Run:** `python3 -m pytest -q plugins/dramaturgy_checks plugins/piece_model plugins/write_text` **Expected:** all pass.

### W4.1 Port intro round

- **Old code:** `plugins/intro_round/`, 607 lines
- **Inputs:** `phase`; `utterance`
- **Outputs:** `intro`{seat, text}; `speaks`{seat?}
- **Functions:** take_role{seat, role}, start{}, skip{}
- **Waits on:** W4.0; phase-guide (W2.1); model gateway; W4.a

### W4.2 Port interview round

- **Old code:** `plugins/interview_round/`, 1642 lines
- **Inputs:** `phase`; `utterance`
- **Outputs:** `turn`{asks, answers}; `interview_ended`{id, title, lines[]}
- **Functions:** start{}, done{}, pass{}, back{}, name{title}
- **Waits on:** W4.0; phase-guide (W2.1); W4.a

### W4.3 Port interview questions

- **Old code:** `plugins/interview_questions/`, 1143 lines
- **Inputs:** `utterance`; `turn`; `terms`; `phase`
- **Outputs:** `offer`{list, items[]}; `questions`{items[]}
- **Functions:** swap{seat}, take{seat, id}
- **Waits on:** W4.0; interview-round (W4.2); model gateway; W4.a

### W4.4 Port capture terms

- **Old code:** `plugins/capture_terms/`, 709 lines
- **Inputs:** `utterance`; `evaluation`; agent order `set_terms`
- **Outputs:** `terms`{items[{form, mentions}]}
- **Functions:** confirm{form}, drop{form}, add{form}
- **Waits on:** W4.0; model gateway; W4.a

### W4.5 Port merge terms

- **Old code:** `plugins/merge_terms/`, 391 lines
- **Inputs:** `terms`
- **Outputs:** `merged_terms`{items[{form, mentions, aliases[]}]}
- **Waits on:** W4.0; capture-terms (W4.4); model gateway

### W4.6 Port setting round

- **Old code:** `plugins/setting_round/`, 1052 lines
- **Inputs:** `phase`; `utterance`
- **Outputs:** `setting`{answers[{question, text}]}
- **Functions:** next{}, redo{question}
- **Waits on:** W4.0; phase-guide (W2.1); model gateway; W4.a

### W4.7 Port contrast pairs

- **Old code:** `plugins/contrast_pairs/`, 941 lines
- **Inputs:** `bullet`; `merged_terms`
- **Outputs:** `pairs`{pairs[]}; `themes`{themes[]}
- **Waits on:** W4.0; capture-bullets (W3.5); merge-terms (W4.5); W4.a

### W4.8 Port write text

- **Old code:** `plugins/write_text/`, 8273 lines
- **Inputs:** `phase`; `setting`; `pairs`; `bullet`; `scene_card`; agent orders: 9 tools
- **Outputs:** `scene_text`{scene, version, text}; `prologue`{text}
- **Functions:** revise{wish}, accept{scene}
- **Notes:** by far the largest port. If one review cannot cover it, cut it by mode, first the prologue, then the scenes; the plugin is one folder either way
- **Waits on:** W4.0; setting-round (W4.6); contrast-pairs (W4.7); model gateway; agent plugin (Task 15); asset store; W4.a

### W4.9 Port dramaturgy checks

- **Old code:** `plugins/dramaturgy_checks/`, 1589 lines
- **Inputs:** `scene_text`; `scene_card`; agent orders: 5 tools
- **Outputs:** `finding`{scene, rule, text}
- **Notes:** the scene cards come from the piece model of wave 5; until then the input is optional
- **Waits on:** W4.0; write-text (W4.8); model gateway; W4.b

### W4.10 Port image generation

- **Old code:** `plugins/image_generation/`, 97 lines
- **Inputs:** `image_order`
- **Outputs:** `image`{asset, ref}
- **Waits on:** W4.0; model gateway; asset store

### W4.11 Port poster

- **Old code:** `plugins/poster/`, 473 lines
- **Inputs:** `prologue`; `image`; `phase`
- **Outputs:** `image_order`{prompt, width, height, ref}; `poster`{asset}
- **Waits on:** W4.0; write-text (W4.8); image-generation (W4.10); model gateway; asset store; W4.a

### W4.12 Port feedback round

- **Old code:** `plugins/feedback_round/`, 188 lines
- **Inputs:** `phase`; `utterance`
- **Outputs:** `feedback`{seat, text}
- **Functions:** start{}, done{}
- **Notes:** the recording uses invented feedback only
- **Waits on:** W4.0; phase-guide (W2.1); W4.a

### W4.13 Switch InScribe workshop

- **Files:** `next/setups/inscribe-workshop.json`, `next/tests/test_inscribe_workshop.py`, the start files of the template.
- **Pages:** `surfaces/{external_display,inscribe_workshop,guest_view}/` stay as bridge UIs.
- **Waits on:** W4.1 to W4.12; Tasks 13 to 15; the whole recording gives the same result through the setup; one watched meeting.
- **Run, in `next/`:** `uv run --no-sync pytest -q tests/test_inscribe_workshop.py` **Expected:** all pass.
- The old start path stays one release.

### W4.14 Remove the old InScribe workshop path

- **Deletes:** the workshop part of `templates/inscribe/` and the plugins only it uses.
- **Waits on:** W4.13, one release, the maintainer's yes, and both CI jobs green on the commit before.
- **Run:** `python3 -m pytest --collect-only -q` **Expected:** no errors. `python3 tools/glossary.py check` **Expected:** `glossary ok`.
- In the same pull request: the words that only this path used move from `old_words` to `enforced` in `docs/glossary-map.toml`.

## Wave 5: InScribe production

Long work of a group; one meeting continued by its ID.

### W5.0 Record what the old InScribe production plugins do

- **Files:** `tools/port_baseline.py` (an entry in `MEETINGS`), `tests/port_baselines/inscribe-production.json` (generated), a recording in `tests/fixtures/`.
- **Recording:** `tests/fixtures/inscribe_production/group.json`; `python3 -m tools.parity check inscribe production` is the second comparison. It must reach every rule that the ports below keep; where it does not, extend it first.
- **Run:** `python3 -m pytest -q tests/test_port_baseline.py` **Expected:** all pass.

### W5.1 Port piece model

- **Old code:** `plugins/piece_model/`, 2104 lines
- **Inputs:** agent orders: 25 tools
- **Outputs:** `scene_card`; `piece_progress`{rev, scenes, done}; `text_refused`{scene, reason}
- **Functions:** edit{path, text}, undo{}
- **Waits on:** W5.0; agent plugin (Task 15); W4.b

### W5.2 Port quote anchoring

- **Old code:** `plugins/quote_anchoring/`, 603 lines
- **Inputs:** `interview_ended`; agent orders: 7 tools
- **Outputs:** `passage`{scene, text, source, t_start}
- **Waits on:** W5.0; interview-round (W4.2); model gateway; agent plugin (Task 15)

### W5.3 Port characters

- **Old code:** `plugins/characters/`, 408 lines
- **Inputs:** `scene_text`; agent orders: 3 tools
- **Outputs:** `character_sheet`{figure, language, manner}
- **Waits on:** W5.0; write-text (W4.8); agent plugin (Task 15)

### W5.4 Port forms styles

- **Old code:** `plugins/forms_styles/`, 344 lines
- **Inputs:** agent orders: 4 tools
- **Outputs:** `scene_form`{scene, form, style}
- **Waits on:** W5.0; agent plugin (Task 15)

### W5.5 Port translation

- **Old code:** `plugins/translation/`, 289 lines
- **Inputs:** agent order `translate_scene`{scene, to}
- **Outputs:** `scene_text`
- **Waits on:** W5.0; write-text (W4.8); model gateway; agent plugin (Task 15)

### W5.6 Port research

- **Old code:** `plugins/research/`, 432 lines
- **Inputs:** agent orders: 2 tools
- **Outputs:** `claim`{text, source, evidence}
- **Waits on:** W5.0; model gateway; permissions; agent plugin (Task 15); plugin tools

### W5.7 Port choice list

- **Old code:** `plugins/choice_list/`, 233 lines
- **Inputs:** `offer`; agent orders: 2 tools
- **Outputs:** `choices_done`{list, items[]}
- **Functions:** choose{item, answer}, edit{item, text}, done{}
- **Waits on:** W5.0; agent plugin (Task 15)

### W5.8 Port conversation agent

- **Old code:** `plugins/conversation_agent/`, 385 lines
- **Inputs:** `utterance`; `phase`; `question`
- **Outputs:** `answer`; one output per tool it may use
- **Functions:** say{text}
- **Waits on:** W5.0; model gateway; agent plugin (Task 15)

### W5.9 Port export

- **Old code:** `plugins/export/`, 608 lines
- **Inputs:** `scene_text`; `interview_ended`; `passage`; agent orders: 5 tools
- **Outputs:** `exported`{asset, kind}
- **Functions:** export{kind, language}, tick_need{id}
- **Waits on:** W5.0; write-text (W4.8); quote-anchoring (W5.2); interview-round (W4.2); permissions; agent plugin (Task 15); asset store

### W5.10 Switch InScribe production

- **Files:** `next/setups/inscribe-production.json`, `next/tests/test_inscribe_production.py`, the start files of the template.
- **Pages:** `surfaces/inscribe_production/` stays as a bridge UI.
- **Waits on:** W5.1 to W5.9; Tasks 12 to 15; the whole recording gives the same result through the setup; one watched meeting.
- **Run, in `next/`:** `uv run --no-sync pytest -q tests/test_inscribe_production.py` **Expected:** all pass.
- The old start path stays one release.

### W5.11 Remove the old InScribe production path

- **Deletes:** the rest of `templates/inscribe/` and its plugins.
- **Waits on:** W5.10, one release, the maintainer's yes, and both CI jobs green on the commit before.
- **Run:** `python3 -m pytest --collect-only -q` **Expected:** no errors. `python3 tools/glossary.py check` **Expected:** `glossary ok`.
- In the same pull request: the words that only this path used move from `old_words` to `enforced` in `docs/glossary-map.toml`.

## Wave 6: one side

### W6.1 Delete what is left of the old side

- **Deletes:** `gateway/`, `shared/`, `modules/`, what is left of `plugins/` and `templates/`, the alias `blocks/`, and every test
  that only they used. `surfaces/contract/` goes when no bridge UI needs it. `stt/` stays: the live speech layer uses it.
- **Waits on:** every removal above.
- **Run:** `python3 -m pytest -q` **Expected:** all pass, with a smaller number of tests that the pull request explains.

### W6.2 Move the new side to the root

- **Does:** `git mv` of everything in `next/` to the root, the link `next/reference` deleted, `.github/CODEOWNERS`, the workflows,
  the two gate lists (now one) and `scripts/replay_snapshot.py` (deleted; no snapshot can come after this).
- **Waits on:** W6.1; the kernel maintainer's approval; the contributor works in this repository only.
- **ANNAHME:** one pull request is enough. Check with a trial branch first; nobody has simulated this move.
- **Run:** `scripts/check.sh` **Expected:** `All checks passed`.

---

# Meet Dev runnable

| Wave | Start path on `main` before | Start path after | Proved by | Added to the gate lists |
|---|---|---|---|---|
| 0 | `demo/profiles/meet-dev` (old side) | the same | job `meet-dev` | nothing; no runtime file changes |
| 1, Tasks 8 to 16 | old side | the same | job `meet-dev`; the ports in `new-kernel` | `tests/meet_dev_gate.txt`: `tests/test_port_baseline.py`. `next/tests/meet_dev_gate.txt`: one or two lines per task |
| 1, Task 17 | old side | `demo/profiles/meet-dev-kernel` (kernel); the old profile still works | job `meet-dev`, both paths | `tests/test_demo_meet_dev_kernel_profile.py`; `tests/test_meet_dev.py` |
| 1, Task 18 | kernel, old profile as way back | kernel only | job `meet-dev` | four old tests leave the list |
| 2 to 5 | kernel | the same | job `meet-dev` | a line for each change to a plugin that Meet Dev uses |
| 6 | kernel, in `next/` | kernel, at the root | job `meet-dev` | both lists become one |

`compose.yaml` and `deploy/launch.py` start Reflect, not Meet Dev. They change in wave 3.

# Chain table

One row per pull request. Size: S up to about 250 changed lines of our own, M up to about 700, L more. Hotspot files are
changed by several rows; merge those rows one after the other. Every port also changes `next/uv.lock`: on a conflict take
`main`'s file and run `uv lock`.

| Row | Public title | Size | Test command | Waits on | Hotspot files |
|---|---|---|---|---|---|
| 1 | Install the new side's tools on the development machine (no pull request) | S | build in Task 1, Step 6 | — | — |
| 2 | Refuse a kernel change without its owner's approval | S | `python3 -m pytest -q tests/test_owner_approval.py` | the decision on kernel approval merged | — |
| 3 | Record the kernel snapshot and replay a later one | S | `python3 -m pytest -q tests/test_replay_snapshot.py tests/test_repo_map.py` | — | `README.md` |
| 4 | Import the process-plugin kernel and its protocol | S (import) | in `next/`: `cargo nextest run --workspace --locked` | 1, 2, 3; "Adopt the process-plugin kernel" merged; kernel maintainer's approval and CLA | `next/kernel-snapshot.toml`, `next.yml` |
| 5 | Import the adapter, the test plugins and the whole-meeting tests | S (import) | in `next/`: `scripts/check.sh` | 4 | `next/kernel-snapshot.toml`, `next.yml`, `.secrets.baseline` |
| 6 | Import the kernel's decision records | S (import) | `python3 scripts/replay_snapshot.py check` | 5 | `next/kernel-snapshot.toml`, `docs/adr/README.md` |
| 7 | Take the glossary's terms from one source | M | `python3 -m pytest -q tests/test_glossary.py tests/test_glossary_terms.py` | 5; pull request #482 | `tools/glossary.py`, `docs/glossary.md`, `next/kernel-snapshot.toml` |
| 8 | Record what the Meet Dev plugins show for one meeting | M | `python3 -m pytest -q tests/test_port_baseline.py` | pull request #487 (was #484) | `tests/meet_dev_gate.txt` |
| 9 | Port the live transcript | M | in `next/`: `uv run --no-sync pytest -q plugins/live-transcript-python tests/test_live_transcript_port.py` | 5, 8 | `next/tests/meet_dev_gate.txt` |
| 10 | Port the voice attribution | M | in `next/`: `uv run --no-sync pytest -q plugins/voice-attribution-python tests/test_voice_attribution_port.py` | 9 | `next/tests/meet_dev_gate.txt` |
| 11 | Port the meeting chat | M | in `next/`: `uv run --no-sync pytest -q plugins/meeting-chat-python tests/test_meeting_chat_port.py` | 9 | `next/tests/meet_dev_gate.txt` |
| 12 | Port the status line | S | in `next/`: `uv run --no-sync pytest -q plugins/status-line-python tests/test_status_line_port.py` | 9 | `next/tests/meet_dev_gate.txt` |
| 13 | Show the state of ported plugins in the old pages | S | in `next/`: `uv run --no-sync pytest -q -n auto tests/test_old_pages_from_state.py tests/test_old_chat.py` | 9, 11 | `next/adapter/` |
| 14 | Add live speech as a speech layer | M | in `next/`: `uv run --no-sync pytest -q speech/live tests/test_live_speech.py` | 9; gap live speech approved | `next/tests/meet_dev_gate.txt` |
| 15 | Let the agent plugin answer typed and spoken questions | L | in `next/`: `uv run --no-sync pytest -q plugins/hermes-python tests/test_agent_port.py` | 11, 12, 13; gaps model gateway, permissions, plugin tools, agent plugin approved and built | `tools/port_baseline.py`, `next/adapter/` |
| 16 | Port the screens | M | in `next/`: `uv run --no-sync pytest -q plugins/screens-python tests/test_screens_port.py` | 15; gap asset store approved and built | `tools/port_baseline.py`, `next/adapter/` |
| 17 | Start Meet Dev on the new kernel | M | `python3 -m pytest -q $(cat tests/meet_dev_gate.txt)` and, in `next/`, `uv run --no-sync pytest -q tests/test_meet_dev.py` | 9 to 16; one watched meeting | `tests.yml`, both gate lists |
| 18 | Remove the old Meet Dev path | M | `python3 -m pytest -q $(cat tests/meet_dev_gate.txt)` | 17; one release; the maintainer's yes; W2.0 | `tests/meet_dev_gate.txt`, `tools/port_baseline.py` |
| W2.0 | Record what the old quote wall plugins do | M | `python3 -m pytest -q tests/test_port_baseline.py` | 8 | `tools/port_baseline.py` |
| W2.1 | Add the phase guide plugin | S | in `next/`: `uv run --no-sync pytest -q plugins/phase-guide-python tests/test_phase_guide_port.py` | W2.0 | `next/setups/quote-wall.json` |
| W2.2 | Port quote station to the new kernel | S | in `next/`: `uv run --no-sync pytest -q plugins/quote-station-python tests/test_quote_station_port.py` | W2.0, W2.1, 14 | `next/setups/quote-wall.json` |
| W2.3 | Port quote pick to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/quote-pick-python tests/test_quote_pick_port.py` | W2.0, W2.2, gap model gateway | `next/setups/quote-wall.json` |
| W2.4 | Port release to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/release-python tests/test_release_port.py` | W2.0, W2.3, gap permissions, gap data across meetings | `next/setups/quote-wall.json` |
| W2.5 | Start quote wall on the new kernel | M | in `next/`: `uv run --no-sync pytest -q tests/test_quote_wall.py` | W2.1 to W2.4; 13 and 14; one watched meeting | `next/adapter/` |
| W2.6 | Remove the old quote wall path | L | the full suite | W2.5; one release; the maintainer's yes | `docs/glossary-map.toml`, `tools/port_baseline.py` |
| W3.0 | Record what the old Reflect plugins do | M | `python3 -m pytest -q tests/test_port_baseline.py` | W2.0 | `tools/port_baseline.py` |
| W3.1 | Port timer to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/timer-python tests/test_timer_port.py` | W3.0, W2.1 | `next/setups/reflect.json` |
| W3.2 | Port speaker queue to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/speaker-queue-python tests/test_speaker_queue_port.py` | W3.0 | `next/setups/reflect.json` |
| W3.3 | Port speaking share to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/speaking-share-python tests/test_speaking_share_port.py` | W3.0, W3.2, 14 | `next/setups/reflect.json` |
| W3.4 | Port call window to the new kernel | S | in `next/`: `uv run --no-sync pytest -q plugins/call-window-python tests/test_call_window_port.py` | W3.0, 15 | `next/setups/reflect.json` |
| W3.5 | Port capture bullets to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/capture-bullets-python tests/test_capture_bullets_port.py` | W3.0, 15 | `next/setups/reflect.json` |
| W3.6 | Port topics to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/topics-python tests/test_topics_port.py` | W3.0, gap model gateway | `next/setups/reflect.json` |
| W3.7 | Add the meeting glossary plugin | M | in `next/`: `uv run --no-sync pytest -q plugins/meeting-glossary-python tests/test_meeting_glossary_port.py` | W3.0, gap model gateway, gap data across meetings | `next/setups/reflect.json` |
| W3.8 | Port decisions tasks questions to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/decisions-tasks-questions-python tests/test_decisions_tasks_questions_port.py` | W3.0, W3.7, gap model gateway | `next/setups/reflect.json` |
| W3.9 | Add the task distributor plugin | S | in `next/`: `uv run --no-sync pytest -q plugins/task-distributor-python tests/test_task_distributor_port.py` | W3.0, W3.8, gap plugin tools, gap permissions | `next/setups/reflect.json` |
| W3.10 | Port condense to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/condense-python tests/test_condense_port.py` | W3.0, W3.6, gap model gateway, gap asset store | `next/setups/reflect.json` |
| W3.11 | Port minutes document to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/minutes-document-python tests/test_minutes_document_port.py` | W3.0, W3.5, W3.10, W3.6, gap permissions, gap asset store | `next/setups/reflect.json` |
| W3.12 | Port mirroring coach to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/mirroring-coach-python tests/test_mirroring_coach_port.py` | W3.0, W3.6, gap model gateway, 15 | `next/setups/reflect.json` |
| W3.13 | Port knowledge link to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/knowledge-link-python tests/test_knowledge_link_port.py` | W3.0, W3.6, gap permissions | `next/setups/reflect.json` |
| W3.14 | Port graph to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/graph-python tests/test_graph_port.py` | W3.0, W3.6, W3.10, W3.11, gap permissions | `next/setups/reflect.json` |
| W3.15 | Start Reflect on the new kernel | M | in `next/`: `uv run --no-sync pytest -q tests/test_reflect.py` | W3.1 to W3.14; 9 to 15; one watched meeting | `next/adapter/`, `compose.yaml`, `deploy/launch.py` |
| W3.16 | Remove the old Reflect path | L | the full suite | W3.15; one release; the maintainer's yes | `docs/glossary-map.toml`, `tools/port_baseline.py` |
| W4.0 | Record what the old InScribe workshop plugins do | M | `python3 -m pytest -q tests/test_port_baseline.py` | W3.0 | `tools/port_baseline.py` |
| W4.a | Decide how several tables run in one event (trial with two tables) | M | the trial's own replay | gap several tables approved | `next/kernel/` |
| W4.b | Free dramaturgy checks and piece model from write text (issue #451) | S | the two plugins' own tests | pull request #482 | `plugins/write_text/` |
| W4.1 | Port intro round to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/intro-round-python tests/test_intro_round_port.py` | W4.0, W2.1, gap model gateway, W4.a | `next/setups/inscribe-workshop.json` |
| W4.2 | Port interview round to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/interview-round-python tests/test_interview_round_port.py` | W4.0, W2.1, W4.a | `next/setups/inscribe-workshop.json` |
| W4.3 | Port interview questions to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/interview-questions-python tests/test_interview_questions_port.py` | W4.0, W4.2, gap model gateway, W4.a | `next/setups/inscribe-workshop.json` |
| W4.4 | Port capture terms to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/capture-terms-python tests/test_capture_terms_port.py` | W4.0, gap model gateway, W4.a | `next/setups/inscribe-workshop.json` |
| W4.5 | Port merge terms to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/merge-terms-python tests/test_merge_terms_port.py` | W4.0, W4.4, gap model gateway | `next/setups/inscribe-workshop.json` |
| W4.6 | Port setting round to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/setting-round-python tests/test_setting_round_port.py` | W4.0, W2.1, gap model gateway, W4.a | `next/setups/inscribe-workshop.json` |
| W4.7 | Port contrast pairs to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/contrast-pairs-python tests/test_contrast_pairs_port.py` | W4.0, W3.5, W4.5, W4.a | `next/setups/inscribe-workshop.json` |
| W4.8 | Port write text to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/write-text-python tests/test_write_text_port.py` | W4.0, W4.6, W4.7, gap model gateway, 15, gap asset store, W4.a | `next/setups/inscribe-workshop.json` |
| W4.9 | Port dramaturgy checks to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/dramaturgy-checks-python tests/test_dramaturgy_checks_port.py` | W4.0, W4.8, gap model gateway, W4.b | `next/setups/inscribe-workshop.json` |
| W4.10 | Port image generation to the new kernel | S | in `next/`: `uv run --no-sync pytest -q plugins/image-generation-python tests/test_image_generation_port.py` | W4.0, gap model gateway, gap asset store | `next/setups/inscribe-workshop.json` |
| W4.11 | Port poster to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/poster-python tests/test_poster_port.py` | W4.0, W4.8, W4.10, gap model gateway, gap asset store, W4.a | `next/setups/inscribe-workshop.json` |
| W4.12 | Port feedback round to the new kernel | S | in `next/`: `uv run --no-sync pytest -q plugins/feedback-round-python tests/test_feedback_round_port.py` | W4.0, W2.1, W4.a | `next/setups/inscribe-workshop.json` |
| W4.13 | Start InScribe workshop on the new kernel | M | in `next/`: `uv run --no-sync pytest -q tests/test_inscribe_workshop.py` | W4.1 to W4.12; 13 to 15; one watched meeting | `next/adapter/` |
| W4.14 | Remove the old InScribe workshop path | L | the full suite | W4.13; one release; the maintainer's yes | `docs/glossary-map.toml`, `tools/port_baseline.py` |
| W5.0 | Record what the old InScribe production plugins do | M | `python3 -m pytest -q tests/test_port_baseline.py` | W4.0 | `tools/port_baseline.py` |
| W5.1 | Port piece model to the new kernel | L | in `next/`: `uv run --no-sync pytest -q plugins/piece-model-python tests/test_piece_model_port.py` | W5.0, 15, W4.b | `next/setups/inscribe-production.json` |
| W5.2 | Port quote anchoring to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/quote-anchoring-python tests/test_quote_anchoring_port.py` | W5.0, W4.2, gap model gateway, 15 | `next/setups/inscribe-production.json` |
| W5.3 | Port characters to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/characters-python tests/test_characters_port.py` | W5.0, W4.8, 15 | `next/setups/inscribe-production.json` |
| W5.4 | Port forms styles to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/forms-styles-python tests/test_forms_styles_port.py` | W5.0, 15 | `next/setups/inscribe-production.json` |
| W5.5 | Port translation to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/translation-python tests/test_translation_port.py` | W5.0, W4.8, gap model gateway, 15 | `next/setups/inscribe-production.json` |
| W5.6 | Port research to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/research-python tests/test_research_port.py` | W5.0, gap model gateway, gap permissions, 15, gap plugin tools | `next/setups/inscribe-production.json` |
| W5.7 | Port choice list to the new kernel | S | in `next/`: `uv run --no-sync pytest -q plugins/choice-list-python tests/test_choice_list_port.py` | W5.0, 15 | `next/setups/inscribe-production.json` |
| W5.8 | Port conversation agent to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/conversation-agent-python tests/test_conversation_agent_port.py` | W5.0, gap model gateway, 15 | `next/setups/inscribe-production.json` |
| W5.9 | Port export to the new kernel | M | in `next/`: `uv run --no-sync pytest -q plugins/export-python tests/test_export_port.py` | W5.0, W4.8, W5.2, W4.2, gap permissions, 15, gap asset store | `next/setups/inscribe-production.json` |
| W5.10 | Start InScribe production on the new kernel | M | in `next/`: `uv run --no-sync pytest -q tests/test_inscribe_production.py` | W5.1 to W5.9; 12 to 15; one watched meeting | `next/adapter/` |
| W5.11 | Remove the old InScribe production path | L | the full suite | W5.10; one release; the maintainer's yes | `docs/glossary-map.toml`, `tools/port_baseline.py` |
| W6.1 | Delete what is left of the old side | L | `python3 -m pytest -q` | every removal above | everything |
| W6.2 | Move the new side to the root | M | `scripts/check.sh` | W6.1; kernel maintainer's approval | everything |

# Self-review

- **Spec coverage.** Import: Tasks 3 to 6. Later snapshots: Task 3. Approval: Task 2. CI: Tasks 4, 5, 17. Glossary: Task 7.
  Toolchain: Task 1. Strangler rule: Tasks 8 to 18 and "Later waves". Gaps: named as parents. Old chains: rows for the meeting
  glossary, summary, to-do, task distributor and removal per template; the public comments are in the spec, section 15.
- **Gaps in this plan.** Tasks 14 to 18 and the later waves have no finished code, for the reason given at the top.
- **Names.** `shown_from`, `activity`, `answer`, `question`, `screen_order`, `replay_into` and `baseline` are spelled the same in
  every task that uses them.
