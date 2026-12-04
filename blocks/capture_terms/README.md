# capture-terms

## What it does

Captures words from a table's speech and from the discussion evaluation, keeps their history and confirmations, and announces every change as view intents and one `block_output`. Table mode only; merging terms and the long format's term board are separate blocks.

## API / entry points

`CaptureTermsBlock` in `__init__.py`, following the block contract in `shared/blocks.py`; consumes `utterance`, `segment` and `block_output` events (with `eval_terms`); emits the view intents `words`, `words_history` and `words_confirmed`. Word store and rule-based extraction in `table.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block)

## Run its tests

```bash
python3 -m pytest -q tests/test_capture_terms_table.py
```

## Start here

`blocks/capture_terms/table.py`
