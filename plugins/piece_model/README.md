# piece-model

## What it does

The long format's piece: one JSON piece per group (structure, scenes, decisions, open questions, scene cards, scene texts per language), written only through `PieceStore` with lock, revision counter, history snapshots and undo as a new revision.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; store in `store.py`; read and write tools in `tools_read.py`, `tools_structure.py`, `tools_decisions.py`, `tools_questions.py`, `tools_pending.py`; cards in `cards.py`, scene texts in `texts.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/piece_model/tests
```

## Start here

`plugins/piece_model/store.py`
