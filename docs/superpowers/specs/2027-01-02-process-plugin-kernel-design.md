# Adopting the process-plugin kernel: design

Date: 2027-01-02. Base: `main` at `c7b5dd27b`, the snapshot branch `kernel-fork` at `4cb8c369a`, the rename
branch of pull request #482. K-numbers refer to
[`2027-01-02-process-plugin-kernel-measurements.md`](2027-01-02-process-plugin-kernel-measurements.md).

Companion files:

- [inventory](2027-01-02-process-plugin-kernel-inventory.md): every plugin, template and page on the new model;
- [gaps](2027-01-02-process-plugin-kernel-gaps.md): what the new kernel lacks, as draft issues;
- [ADR draft](2027-01-02-process-plugin-kernel-adr-0039-draft.md);
- [plan](../plans/2027-01-02-process-plugin-kernel.md): one task per pull request;
- `2027-01-02-process-plugin-kernel-design-probe-*.txt`: the scripts behind the measurements below.

"The old side" is today's code (Python 3.11, plugins in the host process). "The new side" is the imported kernel
and everything that runs on it. A fact nobody could check yet is marked `ANNAHME:` with the check.

**Pull request numbers (after the plan was written):** #484 (the `meet-dev` job) was replaced by **#487**, and #483 (ADR
0039, kernel approval) by **#488**, with the same content. Read #484 as #487 and #483 as #488 everywhere below and in the
plan.

## 1. Result in short

1. The whole new side goes into **one folder, `next/`, without a single edit to an imported file**. A link
   `next/reference/cothinker -> ../..` lets it find "the old repository", which is this repository.
2. In that layout the kernel builds offline, and all 354 whole-meeting tests pass against the **current** old pages.
   The root test run still collects the same 8,401 tests.
3. Meet Dev keeps running on the old side until the new path passes the same replay. Four of its five plugins were
   already ported as a trial and match the old plugins' recorded behaviour on the real kernel.
4. The switch of Meet Dev waits on four things the new kernel does not have: permissions, model access, live speech
   with speakers, and an agent plugin. Everything before the switch can be built without them.

## 2. Given decisions

- **B1 One repository.** This repository becomes the only one. The snapshot lives on branch `kernel-fork`. Kernel,
  protocol, adapter, test plugins and tests move to `main` step by step, one pull request per step, until all our
  plugins run on the new kernel. No submodule, no pinned vendor copy, no issues or pull requests in the migration
  repository. What the kernel lacks is built here, in the kernel, with the kernel maintainer's approval.
- **B2 Kernel approval.** A separate ADR says that the kernel changes only with the kernel maintainer's approval. It
  is written elsewhere. This design names its enforcement: a `CODEOWNERS` entry plus a CI check. The account is
  written as `@<kernel-maintainer>`.
- **B3 Later snapshots.** Each take-over is one new history-free snapshot commit on `kernel-fork`.
- **B4 Glossary.** The imported glossary's terms become canonical, ours become deprecated synonyms, the lint follows,
  and there is one source for the term list.
- **B5 `main` always runs Meet Dev.** The CI job `meet-dev` (#484) is green before every merge. The new kernel runs
  beside the old path; Meet Dev switches only when the new path passes the same replay; the old path goes after that.
- **B6** Each ported plugin is one pull request, compared by replay against the old one. The rename #482 stays.
- **B7** This replaces the remaining refactor chains of ADR 0038.

## 3. Premises that turned out wrong

| Premise | What was found | Consequence |
|---|---|---|
| The adoption ADR is 0039, the approval ADR is 0040 | `gh pr list` shows pull request #483 open with "ADR 0039: The kernel lives in this repository and changes only with the kernel maintainer's approval". 0030 (#320) and 0037 (#423) are taken too | The adoption ADR is **0040**. The draft file keeps its agreed name; its text says 0040 |
| Whether `protocol/` belongs to the owned paths is an open question | #483 already answers it: `kernel/` **and** `protocol/` | Both are owned. Because the new side lives in `next/`, the owned paths are `next/kernel/` and `next/protocol/`; #483 needs that wording before it is accepted |
| One list file, `tests/meet_dev_gate.txt`, can hold every new Meet Dev test | The `meet-dev` job runs Python 3.11; tests of the new side need 3.13 and a built kernel | The list gets the tests that run on 3.11. The new side's Meet Dev tests run in the job `new-kernel`, also required. The switch adds them to `meet-dev` (section 9) |
| The recorded Reflect meeting can serve as the Meet Dev replay | It has 40 lines and **no two neighbouring lines by the same speaker**, so it cannot see that the old transcript merges them. A port without that rule would have passed | Meet Dev gets its own short recording that covers the rule (section 10) |
| `tools/parity/` is the replay side | It has no Meet Dev target or profile (`tools/parity/plugins.py:14`: port, port-production, port-quote-wall), and it compares pages and wire messages | It stays for InScribe and the quote wall. Plugin ports compare with a baseline at the plugin's edge |

## 4. R1 Import mechanics: confirmed

Import by path into `next/`, a record file, and a diff replay for later snapshots.

- Record: `next/kernel-snapshot.toml`, two keys: `commit` (the snapshot) and `paths` (what was imported).
- Script: `scripts/replay_snapshot.py`, with `check` and `replay <commit>`. Six tests, all green. Code in the plan.

Measured with `...-design-probe-snapshot-replay.sh.txt`; snapshot 2 changes one imported file, one imported file with
our own edit, adds a file, and changes a path that is not imported:

```
== replay
Applied patch to 'next/adapter/settings.json' with conflicts.
Applied patch to 'next/kernel/src/meeting.rs' cleanly.
rc=1
// our approved change        <- first line of meeting.rs, ours
// snapshot 2                 <- last line of meeting.rs, theirs
== negative control: our edit on the line the snapshot changes
... with conflicts.   rc=1
```

- Our approved kernel change survives, the new file arrives, the path that is not imported stays away.
- The conflict in `settings.json` came from a **one-line edit next to** a changed line. That is the reason for zero
  edits in section 5.
- The overturning fact (a merge path without modify/delete conflicts) does not exist: K6.

Snapshot update path, always the same four steps:

1. The new snapshot arrives as one commit on `kernel-fork` whose parent is the previous snapshot.
2. Branch from `main`; `python3 scripts/replay_snapshot.py replay origin/kernel-fork`.
3. Resolve reported conflicts. For `next/uv.lock` and `next/pnpm-lock.yaml`: take the snapshot's file, then run
   `uv lock` and `pnpm install`, because every ported plugin adds its own lines there (12 lines for one plugin).
4. One pull request. If it touches the kernel or the protocol, it needs the kernel maintainer's approval.

The script refuses a snapshot that does not descend from the recorded one, and refuses to run over uncommitted work.

## 5. R2 Target layout: both proposals overturned

Measured with `...-design-probe-layouts.sh.txt` and `...-design-probe-zero-edit.sh.txt`.

| | A: everything at the root | B: new project beside root folders | C: one folder, two edits | **Chosen: one folder, no edit** |
|---|---|---|---|---|
| Edits to imported files | imports in 36 test files, plus `pyproject.toml` | not reached | 2 lines in 2 files | **0 of 216 files** |
| `uv sync` | not reached | **impossible**: uv finds no members outside the workspace root ("Distribution not found") | ok | `uv sync --locked` rc 0 |
| New side collects | 1 error if unedited (`No module named 'tests.fake_plugins'`) | not reached | 354 | **354** |
| Root run collects (8,401 on `main`) | breaks if unedited | not reached | 8,401 | **8,401** |
| Same commands as in the migration repository | no | no | yes, inside the folder | **yes, inside `next/`** |
| End state | none needed | one move | one move | one move |

Criteria: (1) fewest edits: 0. (2) Root collection unchanged: yes. (3) End state in at most one pull request: one
`git mv` of `next/*` to the root once the old side is gone. This was **not simulated**, and it needs the kernel
maintainer's approval because it moves the kernel. (4) Same commands: `scripts/check.sh` runs unchanged from `next/`.

Checks in the chosen layout, with the kernel built there:

| Check | Result |
|---|---|
| `cargo build --locked --offline` | ok, 51 s |
| Whole-meeting and plugin tests | 354 passed (46 + 201 + 107, three parallel parts, longest 83 s) |
| `cargo nextest run` / `clippy` with warnings as errors / `cargo fmt --check` | 7 passed / clean / clean |
| `cargo deny check bans licenses sources` | ok. ANNAHME: `advisories` is green too; it needs the advisory database from the network, CI runs it |
| ruff, pyright, biome, tsc, vitest | clean; 49 TypeScript tests passed |
| Publish check on the tree | `CLEAN: 0 hits` |

The whole-meeting tests only pass after `pnpm install`: the TypeScript plugins need `zod`. Without it, every test with
a TypeScript plugin waits for its timeout.

Two repository checks need a change in the first import pull requests:

- `tests/test_repo_map.py` wants a line for `next/` in the README's repo map.
- The secrets check reports 99 findings, all hashes in `next/pnpm-lock.yaml`. Its lock-file filter does not know pnpm.
  Excluding exactly that path in `.secrets.baseline` gives 0 findings; every other file stays scanned.

### Target tree

```
.github/CODEOWNERS               owned paths (single source for the approval check)
.github/workflows/next.yml       job new-kernel
.github/workflows/owner-approval.yml
next/                            the new side; imported unchanged unless marked "ours"
  README.md                      ours: what this folder is, how to run it
  kernel-snapshot.toml           ours: which snapshot, which paths
  Cargo.toml Cargo.lock rust-toolchain.toml deny.toml
  kernel/  protocol/             owned by the kernel maintainer
  pyproject.toml uv.lock package.json pnpm-*.yaml biome.json tsconfig.json vitest.config.ts
  .python-version .node-version .gitignore
  adapter/ speech/ setups/ meetings-text/ scripts/ tests/
  plugins/<name>-python/         imported test plugins, and our ported plugins (ours)
  reference/cothinker -> ../..   ours: "the old repository" is this repository
  GLOSSARY.md                    the one place where terms are defined
  wayfinder/new-kernel/assets/adrs/0001..0030   imported decision records
scripts/replay_snapshot.py  scripts/check_owner_approval.py
tools/port_baseline.py  tests/port_baselines/  tests/fixtures/meet_dev_meeting.jsonl
docs/glossary-map.toml  docs/glossary.md (generated)
... everything else: the old side, untouched
```

Why not `plugins/` at the root: after #482 the manifest check reports every folder there without a `plugin.toml` (K2).

### What is imported, and what stays on `kernel-fork`

| Item | Decision | Reason |
|---|---|---|
| `GLOSSARY.md` | import | canonical terms (B4) |
| `wayfinder/new-kernel/assets/adrs/0001-0030` | import, same path | the new ADR refers to them; keeping the path keeps the replay working. Without their `README.md`: it links to an account and maps old records |
| other `wayfinder/` research and rigs | stays | working notes; one file names an account; the plan quotes what it needs |
| `tools/flow-sketch/` | stays | a sketching aid; its ticket is still open; nothing here uses it |
| `docs/agents/`, `CLAUDE.md`, `AGENTS.md`, `README.md` | stays | they describe the other repository, its tickets and an account. Useful parts go into `next/README.md` |
| `.claude/` (79 files) | stays | third-party agent skills, not needed to build or test |
| `.gitmodules` | stays | no submodule (B1) |
| `.github/` | stays | workflows only run from the root; the steps are taken over into `next.yml` |
| `LICENSE` | stays | identical file at the root |
| `.python-version`, `.node-version` | import | uv and the CI action read them in `next/` |

Preferences from the other repository's working rules that the maintainer may want in `AGENTS.md`. **Proposal only;
nothing is applied:** name tickets and decisions by title, not by number; write rules as things to do; the code is the
source of truth; a new convention, tool or term needs human approval; code without comments (this contradicts today's
practice here, so it would apply to `next/` only).

## 6. R3 Python 3.13 for the new side only: kept, but it is a choice

The overturning fact is partly true. The old side also passes on 3.13 in every part that was tried
(`...-design-probe-python313.sh.txt`, CPython 3.13.14):

| Part | Result on 3.13 |
|---|---|
| The Meet Dev list of #484 | 34 passed |
| Glossary, manifests, meeting chat | 50 passed |
| Contract server | 70 passed |
| Agent contract | 65 passed |

So 3.11 is not a technical limit of the old side. The split stays anyway: moving the old side buys nothing during the
migration and would put a second change into every red run. The new side needs 3.13 (K3: 10 files do not parse on
3.11) and gets its own job. The old contract server runs on 3.13 in every one of the 46 adapter tests, so that
combination is covered without an extra job.

ANNAHME: the full root suite passes on 3.13. Check before anyone wants to merge the two environments:
`python3.13 -m pytest -q` in an environment made like the probe.

## 7. R4 The adapter points at this repository: confirmed

`...-design-probe-contract-server.py.txt`, run with the new side's interpreter and the repository root:

```
python 3.13.14
snapshot transcript: ['hello']
action: 202
files written: ['session/buehne.json', 'spool/.../actions.jsonl']
repository unchanged: True
```

The adapter and the old contract server write only into the adapter's data folder. No pinned old copy is needed. Because
of the link, `next/adapter/settings.json` needs no edit either. From now on a change to an old page that breaks the
adapter turns `new-kernel` red in the same pull request, which is the effect we want.

One of the imported tests compares `git status --ignored` of "the old repository" before and after. That is this
repository now, so a program that writes into the tree at the same time could disturb it. It passed with two parallel
workers.

## 8. R5 Enforcement: confirmed, with a script

`.github/CODEOWNERS`, the single source for who owns what:

```
/next/kernel/    @<kernel-maintainer>
/next/protocol/  @<kernel-maintainer>
```

- `scripts/check_owner_approval.py` reads that file, never an account name of its own. It fails when a pull request
  touches an owned path and the owner has not approved the **newest** commit. Moves out of an owned folder count. The
  owner's own pull request counts as approved. Eleven tests.
- The workflow runs the script and `CODEOWNERS` **from the base branch**, so a pull request cannot loosen its own rule.
- No maintained action because: GitHub's own rule ignores an owner without write access (K5, `static:`), and the
  maintained alternatives we know read their own file format, which would be a second list of owners.
  ANNAHME: that is still true; check the README of `multimediallc/codeowners-plus`.

Could GitHub enforce it without the account being a collaborator? Not with its own code-owner rule. But anyone may
review a public pull request, so our job can see the approval. ANNAHME: the review API reports an approval by an
account without write access as `APPROVED`. Check: the drill in the plan's first task.

**Hand steps for the maintainer**, in this order:

0. Before the kernel is imported: the contributor agrees to `CLA.md`. ADR 0014 asks for it, and the project can only offer
   its second licence if it holds for the kernel too. An import commit carries the sign-off of whoever imports, which does
   not replace that agreement.
1. Replace `@<kernel-maintainer>` in `.github/CODEOWNERS` with the account.
2. Invite that account with write access (recommended; then GitHub also requests the review by itself).
3. Add a ruleset for `main` that requires a pull request and the checks `meet-dev`, `new-kernel` and `owner-approval`,
   and, after step 2, code-owner review.

Until step 3 nothing is binding in GitHub's sense; the merge rule in `AGENTS.md` applies by hand.

## 9. CI shape

| Job | Workflow | Python | Runs | Required |
|---|---|---|---|---|
| `suite` | `tests.yml` | 3.11 | unchanged | by rule 4, as today |
| `meet-dev` | `tests.yml` (#484) | 3.11; after the switch also the new path | the gate list | yes |
| `new-kernel` | `next.yml` (new) | 3.13 | first the Rust steps, then `next/scripts/check.sh` | yes |
| `owner-approval` | `owner-approval.yml` (new) | the runner's | the approval check | yes |

Toolchain pins, each in one place that the imported files already define: Rust 1.100.1 (`next/rust-toolchain.toml`),
Python 3.13 (`next/.python-version`), Node 22.24.0 (`next/.node-version`), pnpm 10.28.0 (`next/package.json`). Pinned
in the workflow: uv 0.11.32, cargo-nextest 0.9.154, cargo-deny 0.22.3.

Actions, pinned by commit:

| Action | Commit |
|---|---|
| `actions/checkout` v4.2.2 | `11bd71901bbe5b1630ceea73d27597364c9af683` |
| `Swatinem/rust-cache` v2 | `d1527c8f67ef9af357290475d4af4b0fab8f12e0` |
| `taiki-e/install-action` v2 | `81b89d44df846439960c6ad4e5581e1a72ab5ba7` |
| `astral-sh/setup-uv` v10.4.2 | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| `pnpm/action-setup` v6 | `73e46992e05b19abd31f2f3c20e0e7370d762115` |
| `actions/setup-node` v7 | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |

ANNAHME: the runner image has `rustup`, which reads `rust-toolchain.toml` and installs 1.100.1 by itself, as it does for
the migration repository's own workflow. The first run shows it.

## 10. Strangler rule per wave

For every plugin, in this order:

1. **Baseline.** `tools/port_baseline.py` runs a recorded meeting through the *old* plugins and saves what each one shows
   and sends (`tests/port_baselines/<template>.json`). A root test fails when the old plugins change without a new
   baseline, so the behaviour spec cannot drift.
2. **Port.** The new plugin gets the same meeting through the real kernel; a test compares its state and outputs with the
   baseline. Differences that are wanted are written into the test with a reason.
3. **Switch** the template's start path when all its plugins pass.
4. **Remove** the old plugins that no other template uses.

The baseline is the same, byte for byte, on `main` and on the rename branch, so #482 may land before or after it.

Trial of steps 1 and 2 with four Meet Dev plugins:

| Ported plugin | Compared | Result |
|---|---|---|
| live transcript | the last ten lines, merged per speaker, and the line in progress | equal. Negative control: with the merge rule off the test **fails** |
| voice attribution | who talks, recent voices with times | equal |
| meeting chat | the whole thread with an agent stand-in on two wires | equal |
| status line | the quiet status, then a busy one | equal; the pause moved to the page |

The old pages then showed the same transcript and a typed question with its answer, read from the state of the ported
plugins through a small adapter change, also after the adapter restarted. 69 tests passed, 46 of them the imported
adapter tests.

Listed differences: the old side cuts times to whole seconds (the test does too); speakers are opaque IDs on the new
side, never names; the old partial line is sent at most four times a second, the new state is sent on every change.

What the kernel's types allow shapes every port: objects with fixed fields, lists, strings with or without a fixed set,
numbers and integers. There is **no boolean, no null and no free-form map** (`kernel/src/types.rs`, enum `Shape`).
Optional fields replace null, lists of pairs replace maps, and two-word enums replace booleans until the gap is closed.

| Wave | Content | Meet Dev on `main` |
|---|---|---|
| 0 | approval check, record, kernel, new side, decision records, glossary | old path, untouched |
| 1 | the five Meet Dev plugins, speech, agent, switch, removal | old path until the switch, then the kernel; the old start file stays one release |
| 2 | quote wall: 3 plugins | the kernel |
| 3 | Reflect: 12 more plugins, meeting glossary, task distributor | the kernel |
| 4 | InScribe workshop: 12 more plugins | the kernel |
| 5 | InScribe production: 9 more plugins | the kernel |
| 6 | delete the rest of the old side, move `next/*` to the root | the kernel |

3 + 12 + 12 + 9 + 5 = 41 plugins. Order: Meet Dev first as proposed; no measurement speaks against it. Then by number of
plugins that are still missing, so the quote wall comes before Reflect.

## 11. R6 Glossary: confirmed, one source

- **Terms are defined in `next/GLOSSARY.md` and nowhere else.**
- `docs/glossary-map.toml`, kept by hand, holds what that file lacks: our old words for a term, code references, UI
  labels, and the words that only the old path uses, each with the step that deletes it.
- `docs/glossary.md` becomes generated as a whole. It keeps today's table format, so the existing check and lint work
  without change.
- `check` fails when the map defines a term that `GLOSSARY.md` has, names a term it does not have, or leaves out when an
  old word goes.

Measured on the rename branch with the real map:

```
terms lost: []   code lost: []   labels lost: []   enforced words lost: []
rows 43 -> 77
python3 tools/glossary.py check   -> glossary ok
python3 tools/glossary.py lint    -> vocabulary lint (fail): 0 findings   (Vale runs in CI only)
tests/test_glossary.py + tests/test_glossary_terms.py -> 18 passed
```

So no column is lost and the proposal is not overturned. How the lint follows:

- If every word on the `_Avoid_` lists were enforced at once, our prose would show 7,906 findings and our UI texts 20.
  Accepted ADRs are among them and may not be edited.
- The lists also hold everyday words (line, call, stop, tool). The new side's **own** 33 rule and decision texts use
  avoided words 336 times. So the lists are guidance, not a word search.
- Therefore: the map names which old words are enforced. `enforced` words fail everywhere, as today. `old_words`
  (template, session, surface, segment, connection) fail in the texts of the new side now, and move to `enforced` in the
  pull request that deletes the old path that uses them.

"A new or changed term needs human approval" stays in force and now applies here: a pull request that changes
`next/GLOSSARY.md` needs the maintainer's explicit yes. An agent proposes the term in the pull request text.

One clash to know: `shared/kernel.py` on the rename branch calls the **old** router `Kernel`. The glossary lists it as "old
kernel" until it is deleted.

## 12. Toolchain

**Choice: the download broker with publisher checksums, plus vendored crates.** Reasons: it is proven here end to end
without any admin step; the proxy route needs three host approvals first; and a build that only sees checksummed files
cannot fetch anything new on its own. The price: a changed `Cargo.lock` needs the crates fetched again.

Measured (`...-design-probe-fetch-crates.py.txt`, `...-design-probe-offline-build.sh.txt`):

```
100 of 100 crates fetched and verified      (against the checksums in Cargo.lock)
cargo 1.100.1                               (from the verified archive)
cargo build --locked --offline              ok, 51 s, git status clean
```

Checksums:

| File | sha256 |
|---|---|
| `rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz` | `cf0d1dc00dbccc0bc63ec0bdb3da8bafe3e969cb3fbfa36dc5e6205467a50fea` |
| `cargo-nextest-0.9.154-x86_64-unknown-linux-gnu.tar.gz` | `4168dffaa1d41dd9490c7027e4f59fe654d0a139cebcc96bf418d42c7c4b0e31` |
| `cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz` | `f035cdae94653ba549241b4ef9e442b35649e9f7f5c1ee462381571763a9ff8c` |

The install commands are the plan's first task, an operations task of its own. `rustup` is not installed: with one pinned
version it adds a second downloader and nothing else. No other task needs cargo on the host; CI has it.

A trap: `uv python install` also puts a `python3.13` link into the user's `~/.local/bin`, even when the interpreter is
installed elsewhere. The install task uses `--no-bin` (uv 0.11.25 has it).

## 13. R7 Inventory and waves: confirmed

See the [inventory](2027-01-02-process-plugin-kernel-inventory.md). What came out of it beyond the list:

- **Phases are not a kernel gap.** Fourteen plugins react to phases. On the new side a small ordinary plugin ("phase
  guide") sends the current phase as an output; a page moves it with a function.
- **Agent tools are ports.** The 67 tools that the agent can call today (`ToolSpec(` in `blocks/`) become inputs of the plugin that offers them,
  wired from the agent plugin (imported record "Ports are the only connection between plugins").
- **InScribe production needs no new storage.** A group keeps its piece across sessions; that is one meeting that is
  continued by its ID, which the kernel can do already.
- **InScribe workshop needs one thing nobody has planned:** several tables in one event, each with its own sound. The
  kernel has exactly one speech layer per meeting. That is a gap of its own.

## 14. R8 Gaps: confirmed, with changes

See the [gaps](2027-01-02-process-plugin-kernel-gaps.md). Dropped, because the kernel has it or nothing needs it: loops
between plugins (the setup check allows them), telling plugins about a pause, continuing a meeting, restart after a
crash, private views, the read mode "latest only". On the pause: the kernel tells only the speech layer
(`tests/test_pause.py`, `test_only_the_speech_layer_is_told`). Pages learn it from the kernel's `meeting` message, so the
status line plugin does not show it; the page does. Added by measurement: a boolean type, the asset store, several
tables in one event.

One risk stands out. The kernel refuses a plugin that **declares** permissions, but it does not stop one that declares
none and opens a network connection anyway; there is no sandbox. No port may use that as a way around the gap.

## 15. R9 The old chains

| Item | Verdict | Reason | Text for its issue |
|---|---|---|---|
| #434 Kernel routes plugin outputs to declared inputs | archive | The new kernel does this, checked before the meeting | "Closed: the process-plugin kernel wires plugins by declared, typed inputs and outputs and refuses a setup that does not fit. Building the same into the old in-process kernel would be work on code that is going to be deleted." |
| #435 Meeting glossary plugin | re-cut, wave 3 | The plugin is still wanted; it needs data that outlives a meeting | "Kept, on a new base: the meeting glossary becomes a plugin of the process-plugin kernel, in the Reflect wave. It waits for storage across meetings. Acceptance stays: replaying the recorded meeting gives the glossary, and the next meeting starts with it." |
| #436 Summary and to-do plugins | re-cut, wave 3 | Declared inputs come with the port. One call per need is the model gateway's or the plugin's job, not the kernel's | "Kept, on a new base: summary and to-do are ported in the Reflect wave and compared with today's behaviour by replay. The number of model calls per segment stays a test, and may not rise." |
| #437 Task distributor | re-cut, wave 3 | Needs plugin tools; the default still only records | "Kept, on a new base: a plugin that turns to-dos into tasks and hands them to a granted plugin tool. It waits for plugin tools and permissions. The default tool records the call and sends nothing." |
| #438 Only the stage surface changes the stage state | archive | On the new side pages read plugin state, and the adapter is the only writer of the old stage file | "Closed: on the process-plugin kernel a page only reads plugin state, and one program, the adapter, writes the old stage file. The four writers in the old session host go away with it." |
| #439 Delete the old fan-out | re-cut, one removal per template | There is no single moment; each template has its own switch | "Re-cut: every template gets its own removal step after its own switch. The last one deletes the old router and the fan-out. The rule stays: the replay was green on the commit before the deletion." |
| #451 Plugins break the plugin rules | keep, smaller | Measured: two plugins import `write_text`; ten direct file writes sit in three plugins. The imports must go before the InScribe ports. The writes become declared permissions or assets in the port, so repairing them in the old code is wasted | "Kept, smaller: the two imports from write-text are solved before those plugins are ported, because a plugin in its own process cannot import another. The direct file writes are solved by the port itself and not repaired in the old code." |
| #452 Tests next to the code | keep, per port | Thirteen components have no tests of their own. A port needs them as its spec; moving tests of code that is going away is wasted | "Kept: a component gets its tests next to the code when it is ported, and the allow-list shrinks with each port. Tests of code that is about to be deleted are not moved." |
| Plan "plugins in any language, permissions per plugin" | absorbed | One process per plugin gives any language; permissions are a gap issue | No issue exists; nothing to post |

The proposal for #451 and #452 was "as they are". The code says otherwise, see the reasons.

## 16. Single sources of truth

| Concern | The one source | Everything else |
|---|---|---|
| Kernel code | `next/kernel/` on `main` | `kernel-fork` is the intake, never edited here |
| Which snapshot is in | `next/kernel-snapshot.toml` | — |
| Protocol | `next/kernel/src/*_messages.rs`; `next/protocol/samples/` shows each message | each plugin's `messages` file is a checked copy |
| Who owns the kernel | `.github/CODEOWNERS` | the approval check reads it |
| Glossary | `next/GLOSSARY.md` | `docs/glossary-map.toml` adds; `docs/glossary.md` is generated |
| Plugin definition | `plugin.json` of the plugin; before its port `plugin.toml` | the inventory is a plan, not a source |
| Setup | `next/setups/*.json`; before the switch `templates/*/template.toml` | — |
| Behaviour of a feature | the old code, until the feature's switch; then the new plugin and its tests | — |
| Replay baseline | generated from the old code into `tests/port_baselines/` | never edited by hand |
| Design tokens | `surfaces/design/tokens.yaml` (ADR 0023) | new pages use it too |
| Decisions | `docs/adr/`; the imported records where our ADR adopts them | on a conflict, `docs/adr/` wins |

## 17. Dry run of the plan, and open points

Tasks 2 to 13 of the plan were applied to a fresh copy of `main`, and the glossary task to the rename branch, with the code
taken from the plan's text by a script:

```
imported trees equal to the snapshot        kernel/ and protocol/: same hashes
root run collects                           8,420 = 8,401 + 19 new tests
Meet Dev list of #484 plus the new test     36 passed
glossary check, lint and tests              ok, 0 findings, 18 passed
format, lint, types, imports, biome, tsc    clean
```

Not run: the workflow files on GitHub, the full root suite, and anything in Tasks 14 to 18.


- `ANNAHME:` the re-run of the approval check after a review works for branches of this repository, and a pull request
  from a fork needs a re-run by hand. Checked by the drill in the plan.
- `ANNAHME:` the image build of `compose.yaml` is not disturbed by `next/` and its link. The `compose` workflow of the
  import pull request shows it.
- `ANNAHME:` no tool follows `next/reference/cothinker` in circles. The repository's own scanning tests pass with it
  (45 passed; the 46th only asks for the README line).
- If #482 lands after the first ports: nothing on the new side changes. The glossary task needs #482 first, because it
  builds on its version of `tools/glossary.py`.
