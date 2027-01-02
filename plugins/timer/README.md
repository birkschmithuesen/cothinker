# timer

## What it does

Planned items with minutes, the current item, drift against the plan and the projected end.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; config `items`, `deadline`, `start_at`; clock arithmetic in `clock.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/timer/tests
```

## Start here

`plugins/timer/clock.py`
