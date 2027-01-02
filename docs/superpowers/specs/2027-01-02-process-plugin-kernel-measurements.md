# Process-plugin kernel adoption: measurements

Measured on 2027-01-02 against `origin/main` at `c7b5dd27b` and
`origin/kernel-fork` at `4cb8c369a`. Run each command from the repository
root after `git fetch origin`. A fact that was read but not executed is marked
`static:`. A fact that could not be verified is marked `ANNAHME:`, together
with what to check.

"The migration repository" is the private repository in which the
process-plugin kernel was built (reviewed at its commit `05d24b1`).
`kernel-fork` is its snapshot inside this repository.

## K1: what `kernel-fork` is

```
git log --oneline -3 origin/kernel-fork
git merge-base origin/main origin/kernel-fork || echo "no common ancestor"
gh api repos/birkschmithuesen/cothinker/compare/main...kernel-fork
```

- One commit, `4cb8c369a` "import: snapshot of the process-plugin kernel
  repository at 05d24b1", tree `b5a0f11ba`. No parent: an orphan commit.
- `git merge-base` prints nothing. GitHub answers the compare with HTTP 404
  "No common ancestor between main and kernel-fork". **A pull request
  `kernel-fork` -> `main` cannot be opened.** Every import step is a branch
  cut from `main` that takes paths out of `origin/kernel-fork` (for example
  `git checkout origin/kernel-fork -- kernel protocol`).
- File list against the migration repository at `05d24b1`: 355 vs. 356
  files. The only difference is the submodule entry `reference/cothinker`,
  which the snapshot drops; `.gitmodules` is still in the snapshot.
- Publish check on the snapshot tree:
  `git archive origin/kernel-fork | tar -x -C <dir>` then
  `python3 tools/publish_check.py --tree <dir> --skip-detect-secrets`
  -> `CLEAN: 0 hits, 2 lists`.

Top-level entries of the snapshot, with file counts
(`git ls-tree -r --name-only origin/kernel-fork | cut -d/ -f1 | sort | uniq -c`):

| entry | files | entry | files |
|---|---|---|---|
| `.claude/` (agent skills, MIT, third party) | 79 | `plugins/` (4 test plugins) | 24 |
| `kernel/` (Rust) | 51 | `protocol/` (message samples) | 40 |
| `tests/` (whole-meeting tests, pytest) | 51 | `adapter/` (Old UI adapter) | 23 |
| `wayfinder/` (30 decision records, research) | 42 | `tools/flow-sketch/` | 9 |
| `speech/playback/` | 7 | `docs/agents/` | 3 |
| `scripts/` (`check.sh`, `check_imports.py`) | 2 | `setups/`, `meetings-text/` | 1 + 1 |
| root files: `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `deny.toml`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `biome.json`, `tsconfig.json`, `vitest.config.ts`, `uv.lock`, `pyproject.toml`, `.python-version`, `.node-version`, `.gitignore`, `.gitmodules`, `AGENTS.md`, `CLAUDE.md`, `GLOSSARY.md`, `README.md`, `LICENSE` | | | |

Size: `kernel/` 3,813 lines of Rust in 51 files; `adapter/` 969 lines of
Python; `tests/` 5,257 lines of Python.

## K2: path collisions with `main`

```
git ls-tree -r --name-only origin/kernel-fork | sort > kf.txt
git ls-tree -r --name-only origin/main | sort > main.txt
comm -12 kf.txt main.txt
```

Same path on both sides: `AGENTS.md`, `.gitignore`, `LICENSE` (byte-identical:
`git diff --quiet origin/main:LICENSE origin/kernel-fork:LICENSE`),
`pyproject.toml`, `README.md`, `tests/conftest.py`. The same result holds
against the rename branch `origin/433-rename-blocks-to-plugins-adr-0038-with-a`
(pull request #482).

Shared top-level folders: `docs/`, `.github/`, `scripts/`, `tests/`, `tools/`,
and after #482 also `plugins/`. No file collides inside `docs/`, `.github/`,
`scripts/`, `tools/`.

- `plugins/`: the snapshot has `repeater-python`, `repeater-typescript`,
  `fake-answerer-python`, `fake-answerer-typescript` (dash names, each with
  `plugin.json`). #482 puts 41 Python packages there (underscore names, each
  with `plugin.toml`/`block.toml`). No name collides.
  `static:` on #482, `shared/manifest.py` `_block_folders` lists every folder
  under `plugins/` whose name does not start with `_`, and `manifest_errors`
  reports a folder without `plugin.toml`/`block.toml` as an error
  (`no plugin.toml`). A snapshot plugin folder dropped into `plugins/` as it
  is would therefore turn that check red. ANNAHME: which tests call
  `manifest_errors`/`load_all` on the real tree; check with
  `git grep -n "manifest_errors\|load_all(" -- tests tools docs`.
- `tests/conftest.py`: ours 19 lines, the snapshot's 83 lines (fixtures
  `start_meeting`, `return_to`, `open_old_pages`). The snapshot's tests import
  `tests.<module>` (36 of its files), with `pythonpath = ["."]` and
  `--import-mode=importlib`. The snapshot has a module `tests/kernel.py`.
- `pyproject.toml`: ours holds only `[tool.pytest.ini_options]`
  (`testpaths = ["tests", "blocks", "modules", "templates", "surfaces"]`, on
  #482 `plugins` instead of `blocks`, plus a `filterwarnings` entry). The
  snapshot's holds `[dependency-groups]`, `[tool.uv.workspace]`
  (`members = ["adapter", "plugins/*-python", "speech/*"]`), a pytest section
  with `filterwarnings = ["error"]`, `--strict-config`, `--strict-markers`,
  `xfail_strict = true`, `testpaths = ["adapter", "plugins", "speech", "tests"]`,
  and ruff/pyright sections.
- Precedent for a second pytest configuration: `stt/` has its own
  `stt/pytest.ini`, is not collected by the root run, and CI runs it as its own
  step (AGENTS.md rule 12).

## K3: Python versions

```
git show origin/kernel-fork:.python-version          # 3.13
grep -rn requires-python --include=pyproject.toml <snapshot dir>   # >=3.13 (4 projects)
grep -n python-version .github/workflows/tests.yml   # "3.11"
python3.11 docs/superpowers/specs/2027-01-02-process-plugin-kernel-probe-py311.py.txt <snapshot dir>
```

- `main` CI runs Python 3.11. The snapshot requires 3.13.
- Under Python 3.11.15, 10 of 80 Python files of the snapshot do not parse
  (PEP 695 `type` aliases and generic functions): `adapter/.../chat.py:25`,
  `messages.py:7`, `spool.py:37`, both test plugins' `messages.py:7`,
  `speech/playback/.../messages.py:59`, `tests/invented_setup.py:5`,
  `tests/patience.py:7`, `tests/relay.py:9`, `tests/same_result.py:8`.
  So the new side cannot run on the old side's interpreter.
- `static:` the Old UI adapter starts the old contract server with its own
  interpreter (`adapter/src/old_ui_adapter/old_server.py`:
  `create_subprocess_exec(sys.executable, "-m", ...old_server_program, cwd=old_repository)`),
  so the old server code runs on 3.13 there. The migration repository's CI
  ("Check") runs that path green on 3.13 (5 latest runs: success, 3-5 min).
- Host: `python3` = 3.11.15; uv-managed 3.11.15, 3.14.7, 3.14.9 installed; no
  3.13 (`uv python list --only-installed`).

## K4: toolchain on this host and behind the egress wall

```
for t in cargo rustup rustc uv node pnpm; do which $t || echo MISSING; done
curl -s -o /dev/null -w "%{http_connect}\n" -x http://127.0.0.1:8794 https://<host>/
<download broker> https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init.sha256
```

- Missing: `cargo`, `rustup`, `rustc`. Present: `uv` 0.11.25 (snapshot CI pins
  0.11.32), `node` v22.23.1 (snapshot `.node-version` 22.24.0,
  `engines.node >= 22.18`), `pnpm` 12.15.0 (snapshot `packageManager`
  `pnpm@10.28.0`).
- Rust channel pinned by the snapshot: `rust-toolchain.toml` `channel = "1.100.1"`,
  components `clippy`, `rustfmt`, profile minimal.
- Egress proxy (hostname allowlist): `static.rust-lang.org`, `index.crates.io`,
  `static.crates.io` answer `CONNECT 403` (not on the list); `github.com`,
  `registry.npmjs.org`, `pypi.org`, `objects.githubusercontent.com`,
  `release-assets.githubusercontent.com` pass.
- Download broker: reaches `static.rust-lang.org`. Publisher checksums fetched:
  `rustup-init` sha256 `dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13`;
  `rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz` sha256
  `cf0d1dc00dbccc0bc63ec0bdb3da8bafe3e969cb3fbfa36dc5e6205467a50fea`.
- `rustup` and `cargo` download by themselves (toolchain components, crate
  index, crates): they need the proxy, so `static.rust-lang.org`,
  `index.crates.io` and `static.crates.io` must be added to the proxy list
  (one admin job per host), or the toolchain comes as one checksummed tarball
  through the broker and the crates as a vendored set (`cargo vendor`).
  ANNAHME: `cargo-nextest` and `cargo-deny` ship prebuilt release binaries on
  GitHub with digests; check the release JSON before planning the broker route.
- Host resources: 8 cores, 15.6 GB RAM, about 5.3 GB available, 92 GB free on
  the project volume (`nproc; free -m; df -h`).

## K5: CI, review and branch rules today

```
ls .github/workflows
gh run list -R birkschmithuesen/cothinker --workflow tests.yml --limit 3
gh pr view 484 -R birkschmithuesen/cothinker --json files,body
gh api repos/birkschmithuesen/cothinker/branches/main/protection
gh api repos/birkschmithuesen/cothinker/rulesets
gh api repos/birkschmithuesen/cothinker/collaborators --jq '.[].role_name'
```

- Workflows: `adr-immutable`, `api-docs-pages`, `compose`, `dco`,
  `publish-check`, `tests`. Job `suite` of `tests` runs about 70-76 minutes
  (runs of 2027-01-02: 09:42-10:58, 06:59-08:10).
- Pull request #484 (open) adds job `meet-dev` to `tests.yml`: Python 3.11,
  `python -m pytest -q -rf $(cat tests/meet_dev_gate.txt)`. The list holds
  `tests/test_meet_dev_run.py`, `tests/test_meet_dev_template.py`,
  `tests/test_consumer_meet_dev_wiring.py`, `tests/test_demo_meet_dev_profile.py`,
  `surfaces/meet_dev/tests`: 34 tests collected
  (`python3 -m pytest --collect-only -q $(cat <list>)` -> `34 tests collected`).
- No `CODEOWNERS` file. `main` has no branch protection (HTTP 404 "Branch not
  protected") and no rulesets (`[]`). So no check is "required" in GitHub's
  sense today; repo rules 4 and 6 are enforced by the merging people.
- Collaborators: the maintainer (admin) and two more accounts (write). The
  kernel maintainer's account is not a collaborator (HTTP 404) and has no
  pending invitation. `static:` a CODEOWNERS entry only requests a review
  from an account with write access, and only blocks a merge when branch
  protection or a ruleset requires code-owner review.
- The migration repository's own CI (`.github/workflows/check.yml`) runs
  `scripts/check.sh` with `actions/checkout` `submodules: true`,
  `Swatinem/rust-cache`, `taiki-e/install-action` (`cargo-nextest@0.9.154`,
  `cargo-deny@0.22.3`), `astral-sh/setup-uv` (0.11.32), `pnpm/action-setup`,
  `actions/setup-node` (`.node-version`).
- Root pytest on `main` collects 8,401 tests (`python3 -m pytest --collect-only -q`).

## K6: carrying later snapshots to `main`

Two probes in a throwaway clone (next to this file:
`2027-01-02-process-plugin-kernel-probe-import-merge.sh.txt` and
`...-probe-snapshot-update.sh.txt`; run with `SCRATCH=<empty dir> REPO=<clone> bash <file>`).
A fake "snapshot 2"
changes one line each in `kernel/src/main.rs`, `kernel/src/meeting.rs` and a
`wayfinder/` file on top of `kernel-fork`.

1. **Merge-based** (`git merge -s ours --allow-unrelated-histories origin/kernel-fork`
   on `main`, import paths, later `git merge <snapshot 2>`): the imported
   paths merge cleanly, but every changed path that is not yet imported
   (here the `wayfinder/` file) comes back as a modify/delete conflict, on
   every later snapshot. With a `next/` prefix and `-Xsubtree=next` the same
   conflict appears.
2. **Diff replay, no shared history** (import paths by `git checkout`, later
   `git diff <snapshot 1> <snapshot 2> -- <imported paths> > update.patch`,
   then `git apply --3way --index update.patch` on `main`): 18-line patch;
   applies cleanly on top of our own change to `kernel/src/meeting.rs`
   (`Applied patch ... cleanly`, both changes present). Negative control: our
   own edit on the same line -> `Applied patch to 'kernel/src/meeting.rs' with conflicts`,
   `UU kernel/src/meeting.rs`, rc 1. So the replay reports real conflicts and
   only those.

Merges on `main` are merge commits (`Merge #478: ...`); the repository allows
merge, squash and rebase merges (`gh api repos/birkschmithuesen/cothinker`).

## K7: the Old UI adapter and the old repository

```
git show origin/kernel-fork:adapter/settings.json
git show origin/kernel-fork:tests/old_pages.py | grep OLD_REPOSITORY
git show origin/kernel-fork:adapter/src/old_ui_adapter/pages.py | grep surfaces
```

- `adapter/settings.json`: `"old_repository": "../reference/cothinker"`;
  `tests/old_pages.py`: `OLD_REPOSITORY = ROOT / "reference" / "cothinker"`.
- The adapter serves the old pages from `<old repository>/surfaces/<folder>`
  and runs the old contract server with `cwd=<old repository>`.
- The submodule in the migration repository pins this repository at
  `f1f270cad`. Inside this repository the old repository is the repository
  root itself, so the pin disappears and the adapter always serves the
  current old pages.
- Old pages the adapter covers (decided in the migration repository): Meet
  Dev, meeting chat, room display; transcript and chat only, the rest shows
  "Not built yet".

## K8: the two glossaries

```
git show origin/kernel-fork:GLOSSARY.md | grep -c '^\*\*'
git show origin/kernel-fork:GLOSSARY.md | grep '^### '
grep -c '^| ' docs/glossary.md; grep -n '^## ' docs/glossary.md
```

- Snapshot `GLOSSARY.md`: 192 lines, 47 terms in four sections (The system,
  Wiring, Meetings, Porting). Each term is a bold head, a definition and an
  `_Avoid_:` line. Its header says: "A new or changed term needs human
  approval." Terms: Kernel, Plugin, Plugin definition, Plugin node, Function,
  State, Private view, Receipt, Configuration, Plugin tool, Agent, Feature,
  Hermes, Model gateway, Model slot, Model role, UI, UI definition, Kernel
  command, Speech layer, Meeting audio, Utterance, Setup, Wire, Port, Input,
  Output, Item, Status, Drop notice, Permission, Meeting, Meeting ID, Meeting
  end, Finished, Meeting time, Meeting log, Bookmark, Read mode, Retry limit,
  Log store, Asset store, Lineage, Wake-up, Bridge UI, Win, Placeholder tokens.
- Among its avoided words: Block, module, Manifest, Surface, Template, method,
  pipeline, Session, Session ID, segment, STT module, Core, runtime, host.
- Ours, `docs/glossary.md`: 114 lines, 88 table rows in "Terms you will see
  (user)" and "Terms for developers" with columns Term, Definition,
  Deprecated synonyms, Code, UI labels, plus "Plugins (generated)" from the
  plugin manifests. `tools/glossary.py` has `generate`, `check` and a
  warn-only `lint` (`LINT_MODE = "warn"`, comment: switches to "fail" after the
  ADR 0038 rename).
- Conflicts: ours defines `template`, `block`, `module`, `session`,
  `surface`-related terms as canonical; his file lists them as words to avoid.

## K9: what runs today (inventory input)

```
ls blocks/*/block.toml | wc -l
for t in templates/*/template.toml; do echo "$t $(grep -c '^\[\[blocks\]\]' $t)"; done
ls surfaces; ls modules
```

- 41 block folders, each with `block.toml` (on #482: `plugins/<name>/` with
  `plugin.toml`).
- Templates: `inscribe` 36 entries, `meet-dev` 5, `quote-wall` 3, `reflect` 16.
- Meet Dev lists `live-transcript`, `voice-attribution`, `meeting-chat`,
  `status-line`, `screens`; surfaces `stage`, optional `external-display`;
  rules `grounding`, `add-dont-restructure`
  (`templates/meet-dev/template.toml`). Its page is `surfaces/meet_dev/`.
- Surfaces: `contract`, `design`, `external_display`, `feedback_recorder`,
  `guest_view`, `inscribe_production`, `inscribe_workshop`, `meet_dev`,
  `meeting_chat`, `operator`, `operator_console`, `quote_wall`,
  `room_display`, `screens`. Modules: `example_echo`.
- Hand inventory: `docs/architecture/blocks-inventory.md`.

## K10: state of the kernel in the snapshot

```
git show origin/kernel-fork:kernel/src/plugin_definition.rs | sed -n 88,120p
git show origin/kernel-fork:plugins/repeater-python/plugin.json
```

- `plugin_definition.rs:91-92` error `AsksForPermissions` ("the plugin asks
  for permissions, and the kernel can't grant any yet"); `:115-116` refuses
  every definition with a non-empty `permissions` list.
- A plugin definition has: `id`, `version`, `protocol`, `display`, `command`,
  `inputs` (name, `mandatory`, JSON Schema type), `outputs`, `functions`,
  `state` (JSON Schema), `configuration` (JSON Schema), `needs_time`,
  `permissions`.
- Protocol samples: 40 files under `protocol/samples/{plugin,websocket}/`.
- Decided in the migration repository but not built (its planning map):
  model gateway (decided; build ticket open), Hermes plugin design, tools and
  side effects, persistent data, people and access, setup file format,
  plugin sandbox mechanism, replay feeder and comparison, porting order,
  porting loop, adding a plugin during a meeting. 71 tickets, 33 open.

## K11: decision records

```
git ls-tree --name-only origin/main docs/adr/ | tail -3
gh pr list -R birkschmithuesen/cothinker --state open
```

- Highest ADR on `main`: 0038. Open pull requests hold 0030 (#320) and 0037
  (#423). Reserved: **0039** for "adopt the process-plugin kernel" (this plan),
  **0040** for "the kernel is changed only with the kernel maintainer's
  approval" (written separately). Superseded during planning: the approval
  ADR took 0039 (pull request #483, replaced by #488), so the adoption ADR is
  **0040**; see the design, section 3.
- Accepted ADRs the adoption touches (titles from `docs/adr/README.md`): 0002
  Five core APIs, 0006 Surface API, 0007 Coupling rule, 0008 Building blocks
  with a small fixed API, 0009 Methods are templates, 0017 Network seams on
  FastAPI, blocks stay in-process, 0018 Product names, interaction and
  migration rules, 0022 Four test levels, 0035 Declared states and variants
  (manifest name), 0038 Kernel wires plugins by declared inputs and outputs.
- The snapshot's 30 decision records live under
  `wayfinder/new-kernel/assets/adrs/` (own numbering 0001-0030).
