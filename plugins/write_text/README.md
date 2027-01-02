# write-text

## What it does

The prologue of the one-day format: from the table's setting, terms and condensed bullets it has the writer agent write one short scene, runs the editor round, and keeps the phones informed while it waits.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `tools.py` (agent tools) and `prologue/` (prompts and the prologue flow); consumes `phase` events.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q tests/test_write_text_prologue.py
```

## Start here

`plugins/write_text/__init__.py`
