# New ADR set (draft)

Draft for the ADR rewrite ticket. The human accepts each ADR. Terms the ADRs use are in `GLOSSARY.md` at the repository root.

An ADR is a decision title and a few sentences: the context, the decision and why. `## Considered Options` and `## Consequences` appear only when they add something. Write an ADR only when all three are true: the decision is hard to reverse, it is surprising without context, and it came from a real trade-off. Anything else goes to the glossary, a ticket or nowhere.

A reversed decision gets a new ADR. Its Considered Options record the dropped choice ("We did this, and dropped it"), and the old file is deleted. Git history keeps it.

Old ADRs live in the old repository, `docs/adr/` at `origin/main` f1f270cad3f82416e61594b08abe66788103f167. They stay untouched there.

## Index

- [Build a small kernel of our own](0001-build-a-small-kernel-of-our-own.md)
- [The meeting log is append-only](0002-the-meeting-log-is-append-only.md)
- [Each plugin is its own process behind a language-neutral protocol](0003-each-plugin-is-its-own-process.md)
- [A plugin declares its permissions and the user grants them](0004-a-plugin-declares-its-permissions-and-the-user-grants-them.md)
- [One kind of wire: a typed output wired to an input](0005-one-kind-of-wire.md)
- [A setup is a graph the user wires](0006-a-setup-is-a-graph-the-user-wires.md)
- [A plugin's output is the only way to its result](0007-a-plugins-output-is-the-only-way-to-its-result.md)
- [Hermes is an ordinary plugin](0008-hermes-is-an-ordinary-plugin.md)
- [Model access runs through a gateway beside the kernel](0009-model-access-runs-through-a-gateway.md)
- [UIs are not plugins](0010-uis-are-not-plugins.md)
- [The meeting is the kernel's unit](0011-the-meeting-is-the-kernels-unit.md)
- [The graph can change during a meeting](0012-the-graph-can-change-during-a-meeting.md)
- [The kernel has no plugin switch and no approval gate](0013-the-kernel-has-no-plugin-switch-and-no-approval-gate.md)
- [Wake-up is each plugin's own job](0014-wake-up-is-each-plugins-own-job.md)
- [Port feature by feature, with old and new side by side, compared by replay](0015-port-feature-by-feature-old-and-new-side-by-side.md)
- [New tests run at one seam: the kernel's graph run](0016-new-tests-run-at-one-seam.md)
- [Errors at build time, not run time](0017-errors-at-build-time-not-run-time.md)
- [Ports are the only connection between plugins](0018-ports-are-the-only-connection-between-plugins.md)
- [Plugin code is fixed during a meeting](0019-plugin-code-is-fixed-during-a-meeting.md)
- [New UIs are React and TypeScript on Vite, shipped as static bundles](0020-new-uis-are-react-on-vite-shipped-as-static-bundles.md)
- [Every UI runs sandboxed without network access](0021-every-ui-runs-sandboxed-without-network-access.md)
- [Private views let one person browse alone](0022-private-views-let-one-person-browse-alone.md)
- [The speech layer only turns sound into utterances](0023-the-speech-layer-only-turns-sound-into-utterances.md)
- [Speech recognition never falls back silently](0024-speech-recognition-never-falls-back-silently.md)
- [A finished utterance is continued, not changed](0025-a-finished-utterance-is-continued-not-changed.md)
- [A meeting can be continued by its ID](0026-a-meeting-can-be-continued-by-its-id.md)
- [The kernel provides the time](0027-the-kernel-provides-the-time.md)
- [The new system is built here and moves to the main repository](0028-the-new-system-is-built-here-and-moves-to-the-main-repository.md)
- [The AGPL stays, and plugins choose their own licence](0029-the-agpl-stays-and-plugins-choose-their-own-licence.md)
- [Anyone can ship a plugin from their own repository](0030-anyone-can-ship-a-plugin-from-their-own-repository.md)

## Moved out of the ADRs

The first draft carried these points. They fail the ADR test or are planning state. Each one goes where it belongs.

- **Glossary.** Feature versus plugin. No plugin is called "agent", because any plugin may have AI inside. Side effect. Lineage. The layers: inputs (the speech layer's transcript, persistent data), plugins inside the kernel, the outside world (people). There is no results layer.
- **Standing preference.** German and English are prioritised languages.
- **Kernel v1 scope.** Scope creep is the first risk. Ideas the kernel borrows: typed ports checked at wiring time, a priority lane for commands, the graph saved as JSON. Future uses are not built, and the design must not block them: voice that changes the UI, coding by voice with an agent, a third-party chat, several people on one agent session, UIs across repositories. A third-party chat such as Telegram comes back as a UI or plugin and needs no ADR.
- **Kernel and plugin protocol.** Transport, handshake, versioning and restart. The first slice ships a plain-process launcher only. Sandboxed launchers come later. A WebAssembly launcher can come for small untrusted plugins. "The kernel as security layer" stays open.
- **Kernel language and stack.** The kernel's language and stack. The old choice of FastAPI for network seams no longer applies at this level.
- **Message envelope and first content types.** Lineage fan-in for batch and timer outputs with many parents.
- **Tools and side effects.** Rules for side effects (logging, labels, repeat protection). The MCP tool transport from the old product rules.
- **Setup file format.** File format, configuration per plugin, versioning. Module and instance APIs.
- **Map open item "Template rules reach every AI plugin".** How the template rules `grounding` and `add-dont-restructure` reach every AI plugin. Whether phase history with cause and undo comes back as a plugin.
- **Map open item "Visual graph editor".** The Setup sketch tool is its prototype.
- **Map open item "Instance data migration".** Where instance material lives.
- **Map open item "Language parity".** English wake phrases.
- **People and access.** Who may read which output, or wire it into a plugin.
- **Persistent data.** Who writes persistent data.
- **Model gateway.** How the gateway works: tool, named slots, measurements.
- **Owner talk.** What Hermes loses as one plugin, its self-improvement included.
- **Frontend and kernel contract.** How data reaches a UI, how a plugin ships its UI, the old intent kinds.
- **Canvas and voice screen control.** Screen layout.
- **Fast command router.** Requirement: a voice command gets visible feedback in under a second. Pipecat may run inside one plugin as a voice-command router.
- **Fast command router and Plugin library.** Where multi-sentence call windows live. They stay behaviour spec until then.
- **Porting order.** Order of the port. Keep the speech-to-text service and the deploy pieces. Keep the design tokens (dark default look, display face for headings) for the bridge UIs only; new UIs get a freshly designed token set.
- **Porting loop.** Flows stay as they are unless the new design clearly makes more sense. Old tests stay behaviour spec until their feature is ported. Coverage of states and special cases, live acceptance, and whether the no-network, no-cost test rule carries over.
- **Porting loop, Model gateway.** Tests need a fake model.
- **Behaviour spec for the port.** The old code at the pinned commit, with its 53 user-visible features. From the old product rules: product names, 1:1 phase scope, joining the speaker queue by tap, one shared link with a meeting-scoped participant id. From the old meeting chat: path, rate limit, minutes line. From the old level-2 orders: decisions and tasks reach the screen while the call answers.

## Pending

Old ADRs that touch a question still open on the map. Each waits for its ticket. The ticket's answer writes the new ADR or drops the old one.

- **Canvas and voice screen control** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/14)): old 0012.
- **Tools and side effects** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/25)): old 0032 (agent-written HTML, acting only on an order, sandbox).
- **Persistent data** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/26)): old 0034 (retention and store).
- **Setup file format** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/30)): old 0029.
- **First slice** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/15)): old 0010 (the first slice candidate is Meet Dev, not Reflect), old 0031.
- **Porting order** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/16)): old 0011.
- **Porting loop** ([ticket](https://github.com/rynzaro/cothinker-migration/issues/17)): old 0025, old 0035.
- **Deploy of the new repository** (map, not yet specified, no ticket yet): old 0020, old 0021.

## Old ADRs in one line each

- 0001 Three layers: core (five APIs, phase engine, block host), modules, private instances.
- 0002 The core exposes exactly five APIs: speech-to-text, agent, surface, module, instance.
- 0003 Only Speechmatics EU and local Whisper; no automatic fallback (superseded by 0028).
- 0004 Thought end, speaker labels, correction run inside the speech module; correction is display-only.
- 0005 Every agent call goes through an Agent API, first adapter the Hermes API server; no in-process agent.
- 0006 Blocks emit view intents, surfaces send user actions; voice is a user action like a tap.
- 0007 Blocks reach surfaces only through the Surface API; templates may ship one-intent renderers.
- 0008 Everything that works is a block with a small fixed in-process API.
- 0009 A method is a template of blocks and phases; the core phase engine runs phases with history and undo.
- 0010 The meeting method is Reflect, the first template, with 12 blocks.
- 0011 InScribe is one template with a long and a one-day format.
- 0012 Wall, floor and projection output form one surface, External Display.
- 0013 Telegram is parked.
- 0014 Core under AGPL-3.0-only with CLA and DCO; modules may carry their own licence.
- 0015 Public repository from a fresh export; instances in private repositories on an EU forge.
- 0016 Public work through issues, pull requests and immutable ADRs.
- 0017 FastAPI for network seams; blocks stay plain in-process calls.
- 0018 InScribe product names, 1:1 phase scope, tap-only speaker queue, one shared link, no dual structure in migration, MCP stdio for tools.
- 0019 A machine-readable surface contract (schemas, fixtures, conformance test) is the only meeting point with surfaces.
- 0020 One host per deployment with fixed paths per surface and token access.
- 0021 `/meeting/` is the call only; the split view moves to `/meeting-split/`.
- 0022 Four test levels; tests live next to the code they test.
- 0023 One design-token file generates CSS and JSON; instances override tokens.
- 0024 The wake phrase opens a call window that closes on end phrase, tap, silence or a maximum.
- 0025 Level-4 acceptance uses real request classes, degraded audio, preflight and human-only acceptance of failures.
- 0026 Level-2 orders under lanes run as order turns on the serial worker.
- 0027 Meeting chat: typed orders on the call lane, answers in a chat thread and the minutes.
- 0028 Any engine serving the speech API can be chosen by configuration; never a fallback.
- 0029 One block package can back several template entries with their own ids.
- 0031 Optional continuous call-lane session for the whole meeting, plus the `meet_dev` developer page.
- 0032 Agent HTML reaches room screens only on an order, inside a two-wall sandbox.
- 0033 The dark look is the default theme; the light look becomes a theme.
- 0034 Published items with an active flag in a per-instance SQLite store (post-moderation).
- 0035 Blocks and surfaces declare states and variants; level 3 generates pairwise scenarios.
- 0036 Headings use the display face on every surface.

## Coverage

Every old ADR appears exactly once. Old ADR 0030 never existed at the pinned commit (an unmerged pull request held the number). 0000 is the template. Check with `python3 check_coverage.py <old repo>/docs/adr`. It exits non-zero on a gap, a duplicate, a broken link or a Pending row that the Pending section does not name.

| Old ADR | Title | Goes to | Verdict |
|---|---|---|---|
| 0001 | Instance, core and module layering | [Build a small kernel of our own](0001-build-a-small-kernel-of-our-own.md) | changed |
| 0002 | Five core APIs | [One kind of wire: a typed output wired to an input](0005-one-kind-of-wire.md) | changed |
| 0003 | STT module with Speechmatics EU and optional local Whisper only | [Speech recognition never falls back silently](0024-speech-recognition-never-falls-back-silently.md) | changed |
| 0004 | Transcript processing inside the STT module | [The speech layer only turns sound into utterances](0023-the-speech-layer-only-turns-sound-into-utterances.md) | changed |
| 0005 | Agent API via the Hermes API server | [Hermes is an ordinary plugin](0008-hermes-is-an-ordinary-plugin.md) | changed |
| 0006 | Surface API: view intents out, user actions in | [UIs are not plugins](0010-uis-are-not-plugins.md) | changed |
| 0007 | Coupling rule between blocks and surfaces | [UIs are not plugins](0010-uis-are-not-plugins.md) | changed |
| 0008 | Building blocks with a small fixed API | [Each plugin is its own process behind a language-neutral protocol](0003-each-plugin-is-its-own-process.md) | changed |
| 0009 | Methods are templates; the core runs phases | [A setup is a graph the user wires](0006-a-setup-is-a-graph-the-user-wires.md) | changed |
| 0010 | Reflect: name and first template, 12 blocks | Pending: First slice | pending |
| 0011 | InScribe: one template, long and one-day format | Pending: Porting order | pending |
| 0012 | External Display as its own surface | Pending: Canvas and voice screen control | pending |
| 0013 | Telegram parked | Dropped | a third-party chat comes back as a UI or plugin; see Kernel v1 scope above |
| 0014 | Licence: AGPL core, CLA and DCO | [The AGPL stays, and plugins choose their own licence](0029-the-agpl-stays-and-plugins-choose-their-own-licence.md) | kept; CLA and DCO start with the first outside contributor |
| 0015 | Public repository from a fresh export | [The new system is built here and moves to the main repository](0028-the-new-system-is-built-here-and-moves-to-the-main-repository.md) | changed; where instances live waits for Instance data migration |
| 0016 | Work in the public repository through issues and PRs | Dropped | carries over as working practice; fails the ADR test |
| 0017 | Network seams on FastAPI, blocks stay in-process | [Each plugin is its own process behind a language-neutral protocol](0003-each-plugin-is-its-own-process.md) | changed |
| 0018 | Product names, interaction and migration rules | [Port feature by feature, with old and new side by side, compared by replay](0015-port-feature-by-feature-old-and-new-side-by-side.md) | changed; other points are behaviour spec |
| 0019 | Surface contract for external designers | [UIs are not plugins](0010-uis-are-not-plugins.md) | changed |
| 0020 | Host names and paths of a deployment | Pending: Deploy of the new repository | pending |
| 0021 | Meeting page without the stage | Pending: Deploy of the new repository | pending |
| 0022 | Four test levels, tests live with the code | [New tests run at one seam: the kernel's graph run](0016-new-tests-run-at-one-seam.md) | changed |
| 0023 | Design tokens | Dropped | carries over as code for bridge UIs only; fails the ADR test; see Porting order above |
| 0024 | Call window replaces the instant wake-word cut | [Wake-up is each plugin's own job](0014-wake-up-is-each-plugins-own-job.md) | changed |
| 0025 | Level-4 acceptance tests what a real participant hits | Pending: Porting loop | pending |
| 0026 | Level-2 orders under `--lanes` on the serial worker | Dropped | serial worker, lanes and turns do not exist; behaviour spec above |
| 0027 | Meeting chat | [One kind of wire: a typed output wired to an input](0005-one-kind-of-wire.md) | changed; path, rate limit, minutes line are behaviour spec |
| 0028 | Open STT engine seam, never by fallback | [Speech recognition never falls back silently](0024-speech-recognition-never-falls-back-silently.md) | changed |
| 0029 | Block instances: one package, several template entries | Pending: Setup file format | pending |
| 0031 | Continuous call-lane mode, and the `meet_dev` surface | Pending: First slice | pending |
| 0032 | Screens, a free output channel into the room | Pending: Tools and side effects | pending |
| 0033 | The dark look is the default, the light look is a theme | Dropped | carries over as token values for bridge UIs only; fails the ADR test |
| 0034 | Published items with an active flag (post-moderation) | Pending: Persistent data | pending |
| 0035 | Declared states and variants; generated scenario tests | Pending: Porting loop | pending |
| 0036 | Headings use the display face on every surface | Dropped | carries over as part of the look for bridge UIs only; fails the ADR test |
