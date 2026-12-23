# ADR 0038: Kernel wires plugins by declared inputs and outputs

- **Status:** proposed
- **Date:** 2026-12-20

## Context

Source: decision by Birk, 2026-12-20 (architecture draft_v2), and the measurements in
`docs/superpowers/specs/2026-12-20-architecture-draft-v2-measurements.md`.

ADR 0008 made every working unit a block that talks to other blocks only through events the host routes. That
holds today (`shared/blocks.py` `BlockHost`), but three things are missing:

- **Nothing is declared.** `BlockHost.dispatch` sends every event to every active block, and each block filters
  inside `on_event`. 32 of 41 blocks react to the catch-all `block_output`; 13 of them select it by the producing
  block's id, a dependency by name that no file records.
- **Nothing deduplicates model calls.** Under the code defaults one segment causes 1 model request (one agent turn,
  0 decider calls), and that turn replays the whole session history. In the deployed demo profile (`--lanes
  --policy` with a decider) an ordinary segment causes 1 decider call plus the agent turn(s), 1 extra decide call
  per result in the first 300 s, and 2 condense requests per closed topic. In the worst case it reaches about 5–6
  requests (decider, policy runner, orders turn, coach, condense), sending overlapping transcript text to up to 5
  destinations.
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
