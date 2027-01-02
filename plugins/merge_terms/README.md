# merge-terms

## What it does

Merges near-identical terms by embedding similarity and announces the merged list. A cheap alias-key match merges plural and spelling variants first; only the rest costs an embedding call.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events carrying `terms`; merge logic in `term_merge.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q plugins/merge_terms/tests
```

## Start here

`plugins/merge_terms/term_merge.py`
