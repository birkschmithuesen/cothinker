# graph

## What it does

Builds a note graph from a project's markdown notes: seed note, neighbours, ring selection. The result is one payload the stage draws.

## API / entry points

`graph_build.py` (the payload), `vault_notes.py` (reads notes), `neighbours.py`, `ring_select.py`, `seed_note.py`.

## Governing ADR

[0010](../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q tests/test_graph_edges.py tests/test_graph_select.py tests/test_graph_vault.py
```

## Start here

`graph/graph_build.py`
