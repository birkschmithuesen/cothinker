# graph

## What it does

Builds the session graph the stage tab draws, from the block host's own `block_output` events, and hands it to the stage as one view intent only when the graph actually changed.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; emits the view intent `graph:session` (kind `graph`); builder in `session_graph.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/graph/tests
```

## Start here

`plugins/graph/session_graph.py`
