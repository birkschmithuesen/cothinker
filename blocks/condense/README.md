# condense

## What it does

Writes one short text per topic with quotes anchored in the transcript. Checks run in code, not in the prompt: a quote that is not a verbatim substring is dropped, a topic without a usable text is retried once and then listed as not condensed.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; quote checks in `quotes.py`, topic coverage in `coverage.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q blocks/condense/tests
```

## Start here

`blocks/condense/quotes.py`
