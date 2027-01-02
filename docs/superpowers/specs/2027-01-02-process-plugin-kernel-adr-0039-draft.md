# Draft of ADR 0040: Adopt the process-plugin kernel

Notes for whoever turns this into a pull request; they are not part of the ADR:

- **Number.** 0039 is taken by the open pull request #483 (now #488), "The kernel lives in this repository and changes only with the
  kernel maintainer's approval". This ADR is 0040. File: `docs/adr/0040-adopt-the-process-plugin-kernel.md`.
- **Order.** #488 (was #483) first, then this one. #483 names the owned folders `kernel/` and `protocol/`. They are
  `next/kernel/` and `next/protocol/` until the last step; #488 should say so before it is accepted.
- **Status lines.** They change only when this ADR is accepted, in the same pull request. The list is at the end.
- The text between the two lines is the ADR.

---

# ADR 0040: Adopt the process-plugin kernel

- **Status:** proposed
- **Date:** 2027-01-02

## Context

Source: decision by the maintainer, 2027-01-02, and the measurements in
`docs/superpowers/specs/2027-01-02-process-plugin-kernel-measurements.md` and
`docs/superpowers/specs/2027-01-02-process-plugin-kernel-design.md`.

ADR 0038 decided that plugins are connected by declared inputs and outputs, and planned to build that into the
existing Python host. Meanwhile a second kernel was built in a separate migration repository, with the same aim and a
stronger base: a small Rust program that starts every plugin as its own process and talks to it in lines of JSON. It
checks a setup before the meeting, keeps a log of the meeting, restarts a crashed plugin, and already feeds our existing
pages through an adapter. Its 354 whole-meeting tests pass inside this repository against our current pages.

Two kernels with one aim would mean building the same rules twice. And some rules of ADR 0038 cannot be enforced while all
plugins share one Python process: nothing stops a plugin from importing another one or from writing a file.

## Decision

1. **The process-plugin kernel is CoThinker's kernel.** Every plugin moves onto it. The in-process host gets no new
   features and is deleted when the last template has moved.
2. **One repository.** Kernel, protocol, adapter, test plugins and their tests live here. There is no submodule and no
   pinned copy. Issues and pull requests live here. What the kernel lacks is built here, under ADR 0039 ("The kernel lives
   in this repository and changes only with the kernel maintainer's approval").
3. **The plugin contract is the imported one.** A plugin is its own process, in any language. Its `plugin.json` declares
   inputs, outputs, functions, state, configuration and permissions with types. A **setup** wires outputs to inputs and
   replaces the template. Pages read a plugin's state and call its functions; they are not plugins.
4. **The imported decision records apply** where they describe the kernel, its plugins and its pages. They are in
   `next/wayfinder/new-kernel/assets/adrs/` and are referred to by title. Where one contradicts an ADR in `docs/adr/`,
   the ADR here wins. The record "The new system is built here and moves to the main repository" is fulfilled by this ADR;
   "here" in it means the migration repository.
5. **The new side lives in `next/` until the old side is gone.** It is imported without edits, so that later snapshots
   can be replayed. It has its own environment (Python 3.13) and its own required CI job. The last step moves it to the
   root.
6. **Later work from the migration repository arrives as snapshots:** one commit without history on the branch
   `kernel-fork`, replayed onto `main` as one pull request.
7. **Migration rule.** Old and new may run side by side, per template, under these conditions:
   - `main` can always run Meet Dev, and the CI job `meet-dev` is green before every merge;
   - each plugin moves in one pull request, and a test compares it with a recording of the old plugin's behaviour;
   - a template switches only when all its plugins pass;
   - the switch is followed by a named pull request that removes the old path of that template.

   The old code is the specification of a feature until its template has switched.
8. **The imported glossary is the one source of terms.** It defines them; our old words become deprecated synonyms; the
   overview in `docs/glossary.md` is generated. A new or changed term needs the maintainer's approval.

### What stays from ADR 0038

| Section of ADR 0038 | Now |
|---|---|
| 1 Plugin contract, `plugin.toml` | replaced by `plugin.json` when a plugin is ported |
| 2 The kernel is the only router | kept as a rule, done by the new kernel |
| 3 One model call per segment per need | replaced: model access runs through the gateway, and a port may not raise the number of calls |
| 4 No shared writable state | kept; separate processes enforce it |
| 5 Results are saved for the next session | kept as a goal; needs storage that outlives a meeting |
| 6 The meeting glossary is the first plugin | kept as a plugin, no longer the first; Meet Dev goes first |
| 7 Side effects only through declared tools | kept; the default records and sends nothing |
| Naming | "plugin" and "kernel" stay; the other terms follow the imported glossary |
| The rename and its shim | kept |
| Migration, the chains | replaced by decision 7 |

## Consequences

- **ADR 0038** is superseded in sections 1 to 3 and in "Migration"; sections 4 to 7 and the rename stay. Its chains for
  ports in the Python kernel and for the stage state are closed.
- **ADR 0017** is superseded for plugins: they no longer run in the host's process. FastAPI stays for the network seams of
  the old side and for the contract server behind the adapter.
- **ADR 0008** is superseded in its contract (`start`, `on_event`, `stop`). Its idea stays: everything that does work is a
  plugin with a small fixed contract and no generalisation ahead of need.
- **ADR 0018** is amended in its migration rule only, by decision 7.
- **ADR 0035** is amended: a ported plugin's manifest is `plugin.json`. That file has no place for declared states and
  variants; they stay with the plugin's tests until a later ADR. Its rule 7, a port starts from recorded behaviour, is
  what decision 7 uses.
- **ADR 0002** is amended: on the new side the plugin protocol, the kernel's WebSocket and the setup file do the work of the
  Surface, Module and Instance APIs. The STT and Agent APIs stay as the way to those services.
- **ADR 0006** is superseded for new pages: a page reads state and calls functions instead of receiving view intents. It
  stays valid for the existing pages as long as they run behind the adapter.
- **ADR 0007** stays in its principle: a plugin does not know who shows it. Its means, the Surface API, changes with 0006.
- **ADR 0009** is amended: a setup replaces the template, and still has no code. Phases are no longer part of the core; an
  ordinary plugin guides them.
- **ADR 0022** is amended for the new side: tests run whole meetings through the kernel (imported record "New tests run at
  one seam"), and a plugin has tests next to its code only where logic is worth testing alone. Level 4 stays.
- **Not touched:** 0001, whose module layer ends with the old side and needs its own ADR then; 0003 and 0028, because the
  speech engine stays chosen by configuration and never falls back; 0005, because the agent is still reached over HTTP,
  now from a plugin; 0023, because the design tokens also serve new pages; 0029 and 0031, still proposed, whose cases are
  several nodes of one plugin and the agent plugin.
- Contributors need Rust only for work on the kernel. CI needs it always.
- For a while the repository has two environments, two test runs and two words for some things.
- Meet Dev cannot switch before the kernel has model access, permissions, live speech and an agent plugin. Until then it
  runs on the old side.

## Rejected options

- **Go on with ADR 0038 in the Python host:** builds the same rules a second time, in a place that cannot enforce them.
- **Keep the kernel in its own repository, as a submodule or a pinned copy:** every change to a plugin that needs the kernel
  would be two pull requests in two places.
- **Merge the migration repository's history:** every later snapshot would conflict on each path that is not imported yet
  (measured).
- **Put the new side at the root at once:** needs edits in 36 imported test files, and each edit is a likely conflict in
  the next snapshot (measured).
- **Port everything, then switch once:** `main` would carry an unproven path for months, and the comparison with the old
  behaviour would come last.

---

## Row for `docs/adr/README.md`

```
| [0040](0040-adopt-the-process-plugin-kernel.md) | Adopt the process-plugin kernel | proposed |
```

## Status lines to change when it is accepted

Only the status line of each file, and the same words in the README table:

| ADR | New status line |
|---|---|
| 0002 | `accepted, amended by ADR 0040` |
| 0006 | `accepted, amended by ADR 0040` |
| 0007 | `accepted, amended by ADR 0038, ADR 0040` |
| 0008 | `accepted, amended by ADR 0038, ADR 0040` |
| 0009 | `accepted, amended by ADR 0040` |
| 0017 | `accepted (confirmed 2026-11-23), amended by ADR 0038, ADR 0040` |
| 0018 | `accepted, amended by ADR 0038, ADR 0040` |
| 0022 | `accepted, amended by ADR 0025, ADR 0038, ADR 0040` |
| 0035 | `accepted, amended by ADR 0038, ADR 0040` |
| 0038 | `accepted, amended by ADR 0040` |

"Amended" is used throughout, also where a part is superseded, because no ADR on the list is replaced as a whole and the old
side still follows them until it is deleted.
