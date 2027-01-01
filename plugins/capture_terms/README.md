# capture-terms

## What it does

Captures words from a table's speech and from the discussion evaluation, keeps their history and confirmations, and announces every change as view intents and one `block_output`. Two modes: `table` (the one-day format) and `board` (the long format's term board, fed by the group's discussion and merged only on real meaning equivalence). Merging terms is a separate plugin.

## API / entry points

`CaptureTermsPlugin` in `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `utterance`, `segment` and `block_output` events (with `eval_terms`); emits the view intents `words`, `words_history` and `words_confirmed` (table mode), or the `terms:board` choice list plus the `set_terms` tool (board mode). Word store and rule-based extraction in `table.py`; term board, validation and autosave in `board.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q tests/test_capture_terms_table.py tests/test_capture_terms_board.py
```

## Start here

`plugins/capture_terms/table.py`
