# release

## What it does

Publishes the chosen results (posters, texts, graph) to the guest view when the operator releases them. Reaching the goodbye cue never releases anything by itself.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; consumes the operator's `action` event for the release intent; logic in `logic.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q blocks/release/tests
```

## Start here

`blocks/release/logic.py`
