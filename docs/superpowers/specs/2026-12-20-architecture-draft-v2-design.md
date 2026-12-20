# Architecture draft_v2: design spec

- **Date:** 2026-12-20
- **Base:** `f1f270cad` (origin/main)
- **Status:** design for planning. Production code, tests, the glossary,
  the audit and the ADR file are written by the work packages in
  [the plan](../plans/2026-12-20-architecture-draft-v2.md), not here.
- **Numbers:** every figure below comes from
  [the measurements file](2026-12-20-architecture-draft-v2-measurements.md)
  (M1–M5). Each figure there has the command that produced it.

## 0. What this spec decides

The repository moves from today's shape (picture A) towards
"architecture draft_v2" (picture B):

- one kernel carries every connection;
- every plugin declares its inputs and outputs;
- plugins never call each other;
- the meeting glossary is the first plugin, and its output feeds the others.

Around that move, five pieces of work are planned as separate work
packages, each one GitHub issue and one pull request:

1. a doc/code drift audit;
2. a development glossary with a vocabulary lint;
3. one ADR proposal (0038);
4. a safety net of characterization tests;
5. parked refactor chains.

### Brainstorming record

This run had no live dialogue. The maintainer's brief fixed the open
choices (D1–D6, and the scope update on two glossaries). Brainstorming
would normally ask the questions below. Here each one is answered from the
brief or from the code, with the source given.

| Question | Answer | Source |
|---|---|---|
| Is draft_v2 a new architecture, or `target.md` in other words? | Mostly the latter. §2 lists the real delta (Δ1–Δ8). | `docs/architecture/target.md` §2.3, §5 vs. picture B |
| Is picture A right? | Partly. Of its 12 claims, 7 are wrong or misleading (§1). | M1, M2 |
| How many glossaries? | Two: the meeting glossary (a runtime plugin) and the development glossary (`docs/glossary.md`). They are never one file. The correction stage's "glossary" is a third thing, renamed "name list". | D6; M3 |
| Plugin manifest: extend `PROVENANCE.toml` or add a new file? | A new file, `block.toml`, which becomes `plugin.toml` with the rename (§5.2). | ADR 0035; M4 |
| Vocabulary lint: a maintained tool or a custom script? | Vale (substitution style) for prose. A custom check only for UI string literals, because Vale reads only comments in source files (§5.4). | brief §B.4 |
| Strangler fig against ADR 0018's "no dual structure"? | A conflict. ADR 0038 amends 0018's migration rule for the chains it lists (§3). | D4, ADR 0018 |
| Which WPs may merge before the ADR? | Audit (+ doc-fix PRs), glossary B (lint warn-only), safety net, #94. Nothing that touches `docs/adr/`, the refactors, or the rename. | D3 |

## 1. Picture A checked against the code

| Picture A says | Verdict | Evidence |
|---|---|---|
| STT → utterance → session host | TRUE | SSE loop `gateway/consumer.py:4315-4491` → `feed_utterance` (`gateway/block_host_wiring.py:183-210`) |
| session host holds transcript and segments | TRUE, with a naming catch | the code calls a segment a `Block` (`gateway/segmenter.py:75`). One segment is several utterances, cut by pause, length or wake word. |
| segment → **event bus** | FALSE | There is no bus or queue. `BlockHost.dispatch` (`shared/blocks.py:171-202`) is a synchronous, breadth-first loop on the caller's thread, depth ≤ 8. It sends every event to every active block. |
| event bus → condense◆ on every segment | FALSE | condense only buffers segments and makes one model call per confirmed **topic**. Under code defaults it never fires (no topic without `--lanes` and a decider). M1a. |
| event bus → terms◆ | FALSE for the meeting | `capture_terms`/`merge_terms` are used only by `templates/inscribe/template.toml`, not by Reflect. M4. |
| event bus → coach◆ calls the AI | FALSE as drawn | at most once per confirmed topic, ≥ 45 s in, and only with `--lanes` (`blocks/mirroring_coach/coach.py:242-275`) |
| timer, no AI | TRUE | `blocks/timer` makes no model call. M1a. |
| Agent◆ on every segment | TRUE for the defaults, FALSE under `--lanes` | serial `RunQueue` turn per segment (`consumer.py:4140`); under `--lanes` `block_done` returns before it (`consumer.py:4085-4110`) |
| coach writes `buehne.json` | FALSE | the coach emits `ViewIntent("mirror:n")`. The only disk writer is `StageWriter.write()` (`consumer.py:2913`). M2. |
| one shared file written by several modules | MISLEADING | one disk writer. But the in-memory `StageState` behind it is changed by 4 modules at 24 sites, 2 of them without the writer lock. M2. |
| "the same text goes to the AI from 4–6 places" | FALSE for the defaults, PARTLY TRUE for the demo profile | defaults: 1 request per segment, but it replays the whole session history. Demo profile: 1–2 per ordinary segment, up to ~5–6 worst case, overlapping text to up to 5 destinations. M1. |
| (missing) | — | decider and policy runner (per segment in the demo profile); correction and speaker labels (per utterance, opt-in) |

The reviewer's criticism points at a real problem, but not at the drawn
one. In the code as deployed, the same transcript is sent several times:
the decider (per segment, with 5 earlier segments), the policy runner, the
coach window and condense, and in the default profile the full-history
replay of one agent turn. Nothing deduplicates these calls, and nothing
declares which plugin needs which text. That is Δ2 below.

## 2. Picture B against `target.md`: what is already there, what is new

### Already decided or built

| draft_v2 says | Already in |
|---|---|
| plugins never call each other | ADR 0008 consequence 1. `target.md` §5: "Blocks talk to each other only through `CoreEvent`s the host routes (`block_output`), never by import." Enforced by `tests/test_import_boundaries.py`. |
| the kernel carries every connection | `shared/blocks.py` `BlockHost` (built), `shared/session_runtime.py` |
| results persisted, owned by the core | `target.md` §5: "A block writes only through `ctx.artefact` and `ctx.state`; the host owns the session folder." State that spans sessions belongs to the instance's project (`target.md` §1). |
| the stage reads, one writer | `target.md` §2.3, §9; M2 confirms a single disk writer |
| side effects through tools | block tools (`target.md` §5, `BlockHost.call_tool`), with an MCP bridge to the agent (ADR 0018) |
| speech layer writes the transcript | STT API (ADR 0028, 0004); the session host writes the raw transcript (`target.md` §9) |

So the premise is **partly refuted**: draft_v2 does not replace
`target.md`. It sharpens it. The plan only covers the delta.

### The real delta

| # | Delta | Today (measured) | draft_v2 |
|---|---|---|---|
| Δ1 | **Declared inputs and outputs** | no declaration anywhere. Each block filters `ev.kind` inside `on_event`. 32 of 41 block folders react to the catch-all `block_output`, and 13 of them select it by the *producing block's id* (e.g. timer on `from == "speaker-queue"`, `blocks/timer/__init__.py:125`; graph on `!= "capture-terms"`, `blocks/graph/__init__.py:149`). That is a dependency by name, which picture B forbids. Measurements, section "Other facts". | each plugin lists its input and output ports in its manifest. The kernel routes by declaration and refuses to start on an input with no producer. |
| Δ2 | **One AI call per segment per need** | M1: 1 (defaults) to 5–6 (demo profile, worst case) requests touch one segment, with no dedup. The default turn replays the full history. | a plugin declares its *AI needs*. The kernel runs one call per (segment or topic, need) and hands the result to every plugin that declared it. |
| Δ3 | **No shared writable state between plugins** | one disk writer of `buehne.json`, but a shared in-memory `StageState` that 4 modules change (M2). `results.sqlite3` has 2 writers. | plugins emit results. The kernel owns them (one producer per output port), and the stage surface adapter is the only code that turns results into the stage file. |
| Δ4 | **Meeting glossary as the first plugin** | the meeting has none. Terms exist only in InScribe (`capture_terms` table/board mode, `merge_terms`). The correction stage builds an unrelated name list (`gateway/correction.py:141`). | a `glossary` plugin in the meeting: in = segment + glossary file, out = glossary. summary and to-do take the glossary as input. |
| Δ5 | **Results saved back to persistent data** | session artefacts only. The glossary file does not exist. | the glossary file lives in the instance's project folder (spans sessions). The kernel saves output ports marked `persist = "project"` back to it. |
| Δ6 | **Side effects only through declared tools** (task distributor → messenger → persons) | no task distributor and no messenger. Telegram is parked (ADR 0013). | a plugin declares the side-effect tools it may call. The kernel binds them to the instance's configured implementation. First implementation: a log-only messenger. |
| Δ7 | **One vocabulary** | "block" means both the working unit and a transcript segment. "stage" means both the web view and an STT pipeline stage. "glossary" already names the correction name list. M3. | plugin, segment, kernel, …: see the rename table §6 |
| Δ8 | **Strangler-fig migration** | ADR 0018: "no dual structure, each new path replaces the old one in the same PR" | old and new paths coexist until a recorded-session equivalence test is green, then the old path is deleted in its own PR (D4) |

## 3. Conflicts with accepted ADRs (named, not hidden)

| ADR | Conflict | Resolution in ADR 0038 |
|---|---|---|
| 0018 (accepted), migration rule | "No dual structure … no fallback paths and no switch-over gates" against D4 (strangler fig) and the rename shim | **amends** 0018. A dual structure is allowed only for a chain listed in ADR 0038, with a named equivalence test and a named removal PR. The old path never gets new features. |
| 0008 (accepted) | "everything that works is a **block**", contract = `start/on_event/stop` | **amends** 0008. Canonical term "plugin". The contract gains declared ports, AI needs and side-effect tools. The fixed small API stays. |
| 0035 (accepted) | names the manifest `block.toml` | aligned now (glossary WP creates `block.toml`). **Amended** by 0038 for the file name `plugin.toml` once the rename lands. |
| 0001, 0007, 0017, 0022 (accepted) | use "block(s)" and `blocks/` in their decisions | **amended** by 0038, naming only. The decisions stay. |
| 0013 (accepted), Telegram parked | draft_v2's "messenger" side effect | no conflict as long as 0038 decides only the tool seam. A concrete messenger needs its own ADR. If it is Telegram, that ADR supersedes 0013. |
| 0010 (accepted), "12 blocks" | Reflect lists 16 today (already named in `blocks-inventory.md`) | out of scope. Adding `glossary` to Reflect makes it 17; ADR 0038 names it and leaves the count to the maintainer. |
| 0029 (proposed) | "block instances" | no immutability issue (not accepted). The rename codemod renames the term in it if it is still proposed then. |

Status-line changes only, enforced by `scripts/check_adr_immutable.py`.
They land in the ADR 0038 pull request, which the maintainer merges.

## 4. Target design (the delta only)

### 4.1 Plugin contract

The contract stays the existing `Block` protocol (`shared/blocks.py:67-75`),
plus a **manifest** in the plugin's folder. Code does not change shape; the
declarations move into data:

```toml
# blocks/<name>/block.toml      (plugins/<name>/plugin.toml after the rename)
[block]                          # [plugin] after the rename; the loader reads both during the shim
name = "condense"                # == template id; must match the folder (dashes for underscores)
title = "Condense"               # the human term, used by the generated glossary section
description = "Turns the segments of one topic into a short text with verbatim quotes."
audience = "developer"           # "user" when the term is shown in a UI

# Added by refactor chain (a); optional until a plugin is moved onto the kernel.
[io]
inputs  = ["transcript.segment", "topic", "glossary"]
outputs = ["summary"]

[ai]                             # named needs; the kernel deduplicates per (key, need)
needs = ["topic-summary"]

[tools]                          # side-effect tools the plugin may call through the kernel
side_effects = []                # e.g. ["messenger.send"]

# ADR 0035 sections, decided separately: [states], [variants]
```

**Ports.** A port name is a data kind, not a plugin id. Core ports (always
produced by the kernel itself): `transcript.utterance`,
`transcript.segment`, `transcript.partial`, `phase`, `tick`, `action`,
`agent.reply`. All other ports are plugin outputs, with **one producer per
port**. Two plugins that both want to write `summary` is a start error.
This is how Δ3 becomes a rule instead of a convention.

### 4.2 Kernel

There is one class, not two. The rename chain (g) moves `BlockHost` to
`shared/kernel.py` as `Kernel`, with its behaviour unchanged (`BlockHost`
stays an alias). Chain (a) then adds declared-port routing **inside**
`Kernel`, so the strangler fig works per plugin, not per class.

- `Kernel(plugins, *, ctx_for, log, clock, observe=None, manifests=None)`.
  At start it builds `routes: dict[port, list[plugin_id]]` from the
  manifests that have an `[io]` section. It refuses to start on: an input
  with no producer, a port with two producers, or a manifest whose `name`
  does not match the plugin.
- `Kernel.publish(port, payload, *, source)` delivers
  `CoreEvent(kind="port", payload={"port": port, "from": source, "data": payload})`
  only to the subscribers of `port` (`"port"` joins `EVENT_KINDS`).
- A plugin **without** an `[io]` section is a *legacy plugin*. It keeps
  today's broadcast (`dispatch`, every event to every active plugin). That
  is the old path, and it stays reachable until chain (f) removes the
  broadcast for the last plugin.
- **AI needs (Δ2):** `ctx.ai(need, key, build) -> str`. The first call for
  `(need, key)` runs `build()` (one model request). Later calls for the same
  pair get the cached reply. The key is the segment id or the topic id.
  Every request is counted in `trace("ai_request", need=…, key=…)`, so the
  M1 number becomes a test assertion.
- **Results (Δ3/Δ5):** the kernel writes the latest value of every output
  port to `results/<port>.json` in the session folder, and is the only
  writer there. A port declared `persist = "project"` is also written to
  the instance project folder (the glossary file).
- **Side-effect tools (Δ6):** `ctx.tool(name)` returns only the tools the
  manifest declared. Implementations come from instance configuration. The
  default `messenger.send` implementation appends to
  `side-effects.jsonl` in the session folder and sends nothing.

### 4.3 The meeting glossary plugin (glossary A)

| | |
|---|---|
| inputs | `transcript.segment`, `glossary.file` (core-provided: the persisted file, read once at start) |
| outputs | `glossary` (persist = "project") |
| AI need | `term-extraction` (one per segment) |
| built from | `blocks/capture_terms/table.py` (extraction: words, confirmations) + `blocks/merge_terms/term_merge.py` (merging) |
| first consumers | `summary` (condense, meeting mode) and `todos` (decisions-tasks-questions) take `glossary` as an input |

The development glossary (B) never stores meeting terms. The correction
stage's name list (`build_glossary`) stays separate. It *may* later take
the `glossary` port as an input; that direction is safe, because the
correction output never flows back into model input (`target.md` §3).

### 4.4 What does not change

STT API, Agent API, Surface API (view intents/user actions), Module API,
Instance API (ADR 0002). Plugins stay in-process (ADR 0017). The surface
contract (ADR 0019). The `RunQueue` (AGENTS.md: not touched) keeps running
until chain (f) proves equivalence.

## 5. Development glossary (glossary B), closes #365

### 5.1 File and entry format

`docs/glossary.md`, in English, two audience sections plus one generated
section:

```markdown
## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| stage | The meeting web view that shows what the room should read now. | Bühne, buehne | `stage/stage.py::stage_parts` | Stage |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| block | Today's name for a plugin (a working unit with a manifest). | — | `shared/blocks.py::Block` | plugin |

<!-- BEGIN GENERATED: plugins (tools/glossary.py generate; do not edit) -->
| Plugin | Description | Folder |
|---|---|---|
| Condense | Turns the segments of one topic into a short text with verbatim quotes. | `blocks/condense/` |
<!-- END GENERATED: plugins -->
```

- One row per concept. "Code" is `path` or `path::Symbol`.
- **Ordering (brief §B.5):** the glossary is written with **today's** terms.
  The canonical term goes into the "Proposed canonical" column, so it may
  merge before the ADR. After ADR 0038 merges, the rename chain swaps the
  columns (canonical term in "Term", today's term into "Deprecated
  synonyms").
- The user section covers #365's list: stage, operator console, consumer
  (marked developer-only), contract, template, block, module, plus every
  UI term (§5.5).

### 5.2 Manifest decision: a new `block.toml`, not `PROVENANCE.toml`

**Decision:** every plugin folder gets `block.toml`. Its `[block]` section
holds `name`, `title`, `description` and `audience`. The generated
glossary section, the ADR 0038 contract (`[io]`, `[ai]`, `[tools]`) and
ADR 0035 (`[states]`, `[variants]`) all use this same file. The rename
chain renames it `plugin.toml`.

Reasons:

1. ADR 0035 (accepted) already names `block.toml` as the block manifest,
   and nothing implements it yet (`git ls-files "*block.toml"` → empty).
   Using it honours an accepted decision instead of opening a new one.
2. `PROVENANCE.toml` answers a different question: which imported prompt
   files exist, with their sha256 and review flag. It is enforced by
   `tests/test_public_text_hygiene.py`, and only 12 of 41 folders need it
   (M4). Putting identity and contract into it would force 29 folders to
   grow a provenance file they have no use for, and would mix a hygiene
   record with an interface.
3. Surfaces already follow this pattern: `surfaces/<name>/surface.toml`
   (6 tracked).

Rejected: extending `PROVENANCE.toml` (reasons 2 and 3); docstrings or
module constants (not machine-readable without importing code, and an
instance's private plugin would have to be importable in CI).

### 5.3 Generator and up-to-date check

`tools/glossary.py`, stdlib only:

```
python3 tools/glossary.py generate   # rewrites the generated plugin section of docs/glossary.md
                                      # and .vale/styles/CoThinker/*.yml from the glossary rows
python3 tools/glossary.py check      # exit 1 on: generated parts stale, a manifest without
                                      # name/title/description, a code reference that does not resolve
python3 tools/glossary.py lint       # vocabulary lint, warn-only until the rename merges (§5.4)
```

Checks (a) and (b) run as level-1 tests (ADR 0022) in
`tests/test_glossary.py`, by calling the same functions:

- **(a)** every `blocks/*/` folder has a `block.toml` with non-empty
  `name`, `title` and a one-sentence `description` (one sentence end, at
  most 200 characters), and `name` matches the folder.
- **(b)** every "Code" cell resolves: the file is tracked, and for
  `path::Symbol` the symbol exists in that file. For `.py` that means a
  top-level `def`/`class`/assignment or a class attribute (`ast`). For
  other files it means a whole-word match.

"No maintained tool because …" (for (a)/(b)): link checkers (lychee,
markdown-link-check) verify URLs and paths, but not that a Python symbol
exists inside a file or that a TOML manifest has given keys. One custom
`ast`/`tomllib` check is smaller than adapting either.

### 5.4 Vocabulary lint (c)

- **Prose (docs/, README.md, AGENTS.md, every `*/README.md`): Vale**, a
  maintained prose linter, with a *substitution* style generated from the
  glossary's "Deprecated synonyms" column (`.vale/styles/CoThinker/Deprecated.yml`)
  and an *existence* rule for words with two meanings (`block`: "plugin
  (working unit) or segment (transcript piece)"). Vale skips code spans and
  fenced code by default, so `blocks/` paths and identifiers are not
  flagged.
- **Allow-list** (`.vale.ini` sections with an empty `BasedOnStyles`):
  `docs/adr/**` (immutable), `CHANGELOG*`, `docs/superpowers/**` (plan
  history), `stage/static/vendor/**`.
- **UI strings: a custom check** inside `tools/glossary.py lint`, reading
  the string values of `surfaces/*/texts.js` (`export const TEXT`) and
  `gateway/stage_texts.py` (`STATES`, `WARNINGS`). "No maintained tool
  because …": Vale and codespell lint prose and comments; neither reads the
  values of JavaScript object literals or Python dicts against a
  project-specific vocabulary.
- **Warn-only:** one switch, `LINT_MODE = "warn"` in `tools/glossary.py`.
  In warn mode, `lint` prints every hit and exits 0 (it runs Vale with
  `--no-exit`). The rename chain (g) flips it to `"fail"` in the same PR
  that removes the last deprecated use.
- **CI:** a step in `.github/workflows/tests.yml` installs a pinned Vale
  release (version and sha256 written in the workflow) and runs
  `python3 tools/glossary.py lint`. Without Vale (a developer laptop), the
  prose part prints "vale not installed, prose lint skipped" and the UI
  part still runs.

### 5.5 UI label coverage (#365 acceptance)

"Every term shown in the stage and operator console UI appears in the
glossary." A *UI term* is:

- **operator console:** every value of `TEXT.panels`, plus `TEXT.chatFrame`,
  `TEXT.brand` and `TEXT.label` in `surfaces/operator_console/texts.js`
  (panel titles and field labels; status words like "connected" are not
  terms);
- **stage:** the text of every `<h2>`, `<h3>` and `aria-label` in the HTML
  that `stage/stage.py` renders. The test renders `stage_parts()` and
  `page()` from the fixture `tests/fixtures/live_session/step-2.json`
  (ANNAHME: `stage_parts()` reads the stage file through `read_stage()`. If
  so, the test points `stage_file()` at a temporary copy of the fixture.
  Check at execution: `stage/stage.py:547-600`.)

Test `tests/test_glossary_ui_terms.py`: every UI term is a glossary user
term or appears in a user row's "UI labels" cell (German and English labels
both listed). It fails on a missing term (this check is not warn-only,
because it is #365's acceptance).

## 6. Rename table

The counts come from M3 (the command is in the measurements file).
"Decided" means decided by the maintainer. "Proposed" means proposed for
ADR 0038, and the maintainer decides in the ADR review.

| Term today | Canonical | Sense | Occurs (M3, total; top dirs) | Status |
|---|---|---|---|---|
| block, `blocks/`, `Block*` | **plugin**, `plugins/`, `Plugin*` | working unit | word 8123 (blocks 2647, tests 1886, docs 744+153+912); identifiers 2430; path 1170 | **decided** (Block → Plugin) |
| plugin (parity harness: `tools/parity/plugins.py`, `--plugin`, `PARITY_PLUGIN_PATH`) | **target directory** (`--targets`, `PARITY_TARGETS_PATH`; old flag/env kept as aliases) | where the parity runner finds original targets | 135 total, of which tools 16 + tests 19; docs/superpowers 96 is plan history | proposed. Must be freed before "plugin" becomes canonical, otherwise the word collides. |
| block (`Block`, `BlockBuilder`, `block_done`, "cuts speech into blocks") | **segment** | transcript piece | inside the 8123 above; `gateway/segmenter.py:75,95`, `consumer.py:4060` | proposed |
| block host, `BlockHost` | **kernel**, `Kernel` | the router | 143 (tests 75, blocks 23, gateway 20) | proposed |
| event bus (meeting path) | kernel (routing) | — | 205, of which 194 in `stt/` (STT-internal, unchanged) | proposed: deprecated outside `stt/` |
| consumer (as a name for the process) | **session host** | the process that runs a session (`gateway/consumer.py`) | 975 (tests 503, gateway 108) | proposed. The file name changes in chain (f) at the earliest. |
| session host | session host | unchanged | 165 | keep |
| module | module | packaging unit (ADR 0001) | 1895 | keep |
| Bühne, buehne (in English text) | **stage** | meeting web view | 763 (surfaces 259, tests 233) | proposed. The file `buehne.json` keeps its name until chain (e). |
| stage (STT pipeline) | **pipeline stage** (always qualified) | transcript processing step | inside 1823 | proposed |
| surface | surface | any UI output channel (ADR 0006) | 6689 | keep |
| screens | screens | the screens surface and plugin (ADR 0032) | 839 | keep |
| operator view, operator desk | **operator console** | `surfaces/operator_console/` | 9 / — (desk = InScribe Workshop only) | proposed |
| contract (bare) | **surface contract** / **plugin contract** | — | 1313 | proposed: always qualified |
| lane | lane | an agent turn stream (coach, call) | 1116 | keep until chain (c); then "AI need" where it means that |
| hook (draft_v2 legend: output → input) | **connection** | kernel wiring of an output to an input | 183 ("hook" already means git hooks and callbacks) | proposed |
| glossary (correction) | **name list** | the correction stage's names (`build_glossary`) | 17 (gateway) | proposed |
| terms, capture terms + merge terms (meeting) | **glossary** (plugin), **glossary entry** | meeting content terms | 3396 / 220 Begriff* | proposed |

## 7. Rename shim (for chain (g), parked behind ADR 0038, first chain after it)

Goal: an instance repository that imports `blocks.condense`, lists
`[[blocks]]` in a template or `[blocks.timer]` in `instance.toml`, or ships
`block.toml` keeps working for one deprecation period, and sees a warning.

| Seam | Shim | Warning |
|---|---|---|
| Python imports `blocks.X[.Y]` | `blocks/__init__.py` installs a `sys.meta_path` finder that resolves `blocks.<rest>` to `plugins.<rest>` and registers the **same module object** under both names (no double import, shared state) | `CoThinkerRenameWarning(DeprecationWarning)`, once per module: "`blocks.condense` is now `plugins.condense`; the alias goes away per ADR 0038 §Naming" |
| class/function names | `shared/blocks.py` keeps `Block = Plugin`, `BlockHost = Kernel` (wrapper), `BlockContext = PluginContext`; `shared/block_registry.py` re-exports `shared/plugin_registry.py` | warning on first use |
| template key | `shared/templates.py` reads `[[plugins]]`. `[[blocks]]` is accepted with a warning. Both in one file is an error. | yes |
| instance key | `shared/instance.py` `plugin_config(id)`; `block_config` stays as an alias; `[blocks.<id>]` is accepted with a warning | yes |
| manifest file | the loader reads `plugin.toml`. `block.toml` is accepted with a warning; both is an error. | yes |
| tests in this repo | `pyproject.toml` `filterwarnings = ["error::shared.blocks.CoThinkerRenameWarning"]`, so this repository itself can never use an old name after the codemod | — |

**Removal condition.** The shim is removed by its own PR, which needs all
of:

1. the vocabulary lint is in fail mode and green;
2. at least one tagged release carried the shim, with a changelog note;
3. the maintainer confirms in the removal issue that every instance
   repository they know of runs its CI without `CoThinkerRenameWarning`.

## 8. Drift audit design (WP1)

- **Script:** `tools/drift_audit.py` (not a probe; it stays). Interface:

  ```
  python3 tools/drift_audit.py extract [--sources GLOB ...] > claims.jsonl
  python3 tools/drift_audit.py verify claims.jsonl > verdicts.jsonl
  python3 tools/drift_audit.py report verdicts.jsonl judged.md > docs/architecture/drift-audit-2026-12.md
  ```

  - Claim record:
    `{"id", "source", "line", "kind", "text", "value"}`, with kind in
    `path | module | command | port | env | block | symbol | prose`.
  - `verify` adds `"verdict": TRUE | FALSE | STALE | UNVERIFIABLE` and
    `"evidence"` for the mechanical kinds:
    - path: tracked, or resolvable from the source directory or the row's
      first full path;
    - module: importable spec without importing (`importlib.util.find_spec`
      on a path basis);
    - env: grep for `os.environ`/`getenv` of that name;
    - port: grep in `compose.yaml`, `deploy/`, code;
    - block: a folder or template id;
    - symbol: `ast` lookup;
    - command: dry parse only (`shlex` + script exists), never executed.
  - `prose` claims get `UNVERIFIABLE` and go to the human table.
- **STALE vs FALSE:** STALE = it was true at some commit (`git log -S` finds
  the value removed). FALSE = never true, or contradicted by code.
- **Human table** in the report:
  `claim | source file:line | code evidence | verdict`. The counts line
  reads "claims checked / false / stale / fixed".
- **Size (M5):** 112 sources, about 2,800 candidates, 31 strong path-drift
  candidates. `blocks-inventory.md` (888) and `gap-analysis.md` (213) are
  the two hot spots. `gap-analysis.md` still describes the pre-port tree, so
  it becomes one STALE cluster with one issue, not 49 issues.
- **Follow-ups:** one GitHub issue per FALSE/STALE cluster (label
  `from:robo`, assignee birkschmithuesen). Pure doc errors are fixed in small
  follow-up PRs (allowed before the ADR, D3). Code-side discrepancies become
  issues only.

## 9. Safety net design (WP S)

Characterization tests pin today's behaviour before any chain moves code
(D5). They use the existing harnesses: `tests/consumer_harness.py`,
`tests/fake_worker.py`, `tests/fake_openai.py`, `tests/fixtures/reflect*`,
`tests/golden/`.

| Path the refactor moves | What is pinned | Harness |
|---|---|---|
| segment fan-out (`consumer.py:4060-4140`) | for each fixture: number of `segment` dispatches, agent turns, decider calls and lane turns per profile (default / demo). This is the M1 number as an assertion. | consumer_harness + fake_worker + scripted decider |
| model requests per need | Infomaniak calls (condense) counted by `tests/fake_openai.py` `/requests`; policy runner extra decides counted by a counting fake `decide_fn` | consumer_harness `env_extra`, `COTHINKER_INFOMANIAK_BASE` |
| stage state writes | for a recorded sequence of proposals, intents and ticks: the `StageState.content()` snapshot after each step, plus the final `buehne.json` | in-process: `StageState`, `StageWriter`, `StageSurface` (`gateway/stage_surface.py` `render`) |
| every writer/feeder of the stage file | each of the 4 feeder modules (consumer, call_lane, policy_runner, stage_surface) has one test that drives it and asserts the published file changed through `StageWriter.write()` only. A guard test fails if a new non-test module calls `write_stage` or writes `buehne.json`. | M2 probe logic, turned into a test |
| block → plugin mapping | `blocks-inventory.md` gains a machine-checked table (§9.1) | `inventory_check.py --plugins` |

### 9.1 Block → plugin slot table (in `blocks-inventory.md`)

A fenced block that `inventory_check.py` parses, one row per block folder.
The rows below are examples; S3 derives all 41 rows from the code.

```plugins
# folder               inputs (event kinds today)                 outputs                  ai    side_effects  draft_v2 slot
capture_terms          utterance,segment,block_output             block_output:terms       yes   -             glossary
merge_terms            block_output                               block_output:terms       yes   -             glossary
condense               segment,block_output:topic,tick,action     block_output:condense    yes   -             summary
decisions_tasks_questions segment,block_output                    block_output:decisions   yes   -             to-do
timer                  phase,action,block_output:speaker-queue    intent:timer             no    -             -
```

The checks are:

- every block folder has exactly one row;
- every row names a folder;
- `inputs` matches the `ev.kind` literals found in the folder's `on_event`
  code, by the same regex the measurements use;
- `ai = yes` exactly when the folder reaches `ctx.llm`/`ctx.agent`.

The `draft_v2 slot` column maps capture_terms and merge_terms onto the
glossary plugin (brief: scope update A).

## 10. Work package overview

The plan holds files, interfaces, Run/Expected and issue drafts.

| WP | Title | Before ADR? | Depends on | Size |
|---|---|---|---|---|
| W1 | Drift audit report | yes | — | L |
| W1f | Doc-fix PRs per FALSE/STALE cluster | yes | W1 | S each |
| W2 | Diagram names and stale PNG (#94) | yes | — | S |
| G1 | `block.toml` manifests for all plugins + check (a) | yes | — | M |
| G2 | `docs/glossary.md` + generator + check (b) | yes | G1 | M |
| G3 | Vocabulary lint (c), warn-only, CI step | yes | G2 | S |
| G4 | UI term coverage + README quickstart link (closes #365) | yes | G2 | S |
| S1 | Characterization: segment fan-out + model requests per segment | yes | — | M |
| S2 | Characterization: stage state writes and stage-file writer guard | yes | — | M |
| S3 | Block → plugin slot table + `inventory_check.py --plugins` | yes | G1 | S |
| A1 | ADR 0038 proposal (own PR, never merged by an agent) | — | S1 (numbers), M3 table | S |
| R-g | Rename codemod blocks → plugins with shim, lint → fail | no | A1 merged, G3, no other R-chain open | L |
| R-a | Declared-port routing inside `Kernel`; legacy plugins keep the broadcast | no | R-g, S1, S2, S3 | L |
| R-b | Meeting glossary plugin | no | R-a | M |
| R-c | Summary and to-do onto the contract, AI-need dedup | no | R-b | L |
| R-d | Task distributor + side-effect tool seam (log messenger) | no | R-c | M |
| R-e | Remove the `StageState` multi-writer | no | R-c, S2 | L |
| R-f | Delete the old fan-out path after equivalence | no | R-c, R-e | M |

**Reordered against the brief's list: the rename (g) runs first after the
ADR, not last.** The codemod touches almost every file (M3: 1170 `blocks/`
paths, 2430 identifiers), so it can only run while no other chain is open.
If it runs first, the kernel, the glossary plugin and the new contract code
are written with the canonical names from the start, and nothing new is
renamed twice. The lint also switches to fail early, which stops new
deprecated uses while chains a–f run. The shim keeps instance repositories
working either way.

The serialisation hot spots are `gateway/consumer.py` (S1, R-a, R-c, R-e,
R-f), `gateway/stage_surface.py` / `gateway/stage_state.py` (S2, R-e) and
`shared/blocks.py` (R-a, R-g). Chains that touch the same hot spot never
run in parallel.

## 11. Risks and assumptions

- ANNAHME: Vale skips fenced code and inline code in Markdown by default
  (Vale "scopes"). Check with a two-line fixture in G3 before relying on it.
- ANNAHME: a pinned Vale release can be downloaded in CI (network in CI is
  allowed; level-1 tests stay offline because the lint is a CI step, not a
  pytest).
- ANNAHME: the policy runner's extra decide calls per segment (M1, static
  only) are as read. S1 measures them with a counting fake.
- Risk: the replay harness merges finals into few segments (50 ms spacing).
  The equivalence test of chain (f) needs a fixture with real `t_start`
  gaps. S1 adds a harness option that keeps the fixture's timing (scaled).
- Risk: a declared-ports kernel next to `BlockHost` doubles routing logic
  for a while. That is accepted under D4 and bounded by R-f's removal
  condition.
