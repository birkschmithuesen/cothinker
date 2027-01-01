# mirroring-coach

## What it does

The mirroring coach of the reflect template: listens to the room and, at most once per topic, offers a mirror, a structure or a question, or stays silent.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `coach.py` (the coach) and `context.py` (context assembly).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/mirroring_coach/tests
```

## Start here

`plugins/mirroring_coach/coach.py`
