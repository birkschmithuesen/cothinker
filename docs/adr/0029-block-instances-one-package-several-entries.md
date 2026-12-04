# ADR 0029: Block instances: one package, several template entries

- **Status:** proposed
- **Date:** 2026-12-04

## Context

A template names a block by `id`, and `shared/block_registry.py` finds the package from that id (`condense` lives
in `blocks.condense`). Block ids are unique per format and key the host, the block's state directory, its
configuration and its events. The condense block has several modes (`interview`, `phase-summary`, ...), and the
long format needs two of them in one session. With one id per package that is impossible, and the only other
route is a duplicate package per mode (`condense_interview`, `condense_phase_summary`), which ADR 0018 rules out
(no dual structure).

## Decision

A `[[blocks]]` entry may carry `block = "<package id>"`. The runtime loads that package and gives the instance
the entry's `id`. Host, context, state directory, configuration, tool owner and the `from` of its events all use
the instance id, except `llm_for`, which the runtime calls with the package id because an LLM belongs to the
package. Without `block`, the entry's `id` is the package id, as before. The registry stays unchanged: it
still resolves a package id, and the instance id is set by `shared/session_runtime.py` after loading.

Example: `id = "condense-phase-summary"`, `block = "condense"`, `mode = "phase-summary"`.

## Consequences

- One package serves any number of template entries, each with its own configuration and state.
- Surface rules that match on a block's `id` see the instance id; rules that match on an intent id prefix
  (`condense:`) are unaffected.
- A block that hard-codes its own `id` in output (`self.id`) works, because the runtime sets the attribute on the
  instance. A block that writes a literal id into its events would not; blocks must use `self.id`.

## Rejected options

- A duplicate package per mode: breaks ADR 0018 and doubles the code to maintain.
- Several modes in one `condense` instance: the mode is fixed at start and the modes buffer different input.
