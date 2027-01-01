# Module README template

Every module folder carries a `README.md` with the five headings below, in
this order. Keep it short: the README is the map, the code and the ADRs are
the territory. `tests/test_module_readmes.py` fails when a module folder has
no README or a README misses one of these headings.

Module folders are every directory under `plugins/`, `surfaces/`,
`templates/` and `modules/`, plus `stt/`, `gateway/`, `stage/`, `graph/`,
`shared/`, `tools/` and `scripts/`.

Copy this template into a new module's `README.md` and fill it in:

```markdown
# <module name>

## What it does

Two or three sentences: the job of this module, and what it deliberately
does not do.

## API / entry points

The public surface, with file names: the class or function other code calls,
the events it consumes and emits, the HTTP routes or CLI commands it serves.

## Governing ADR

The accepted ADR(s) that decide its shape, as links into `docs/adr/`
(for example `[0008](../../docs/adr/0008-everything-that-works-is-a-block.md)`).

## Run its tests

The exact command, for example `python3 -m pytest -q plugins/<name>/tests`.

## Start here

One file to open first, and why.
```

Rules for the content:

- English only; technical terms stay as they are in the code.
- Invented example names only. No content from real meetings or from a
  private instance (`AGENTS.md`, rules 5 and 7).
- State facts the tree shows today; mark anything not built as *target*.
