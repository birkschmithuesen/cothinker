# export

## What it does

Lets a group take its results out of the tool: the stage script per language (Markdown, plain text, optional PDF), the needs list the group keeps (set, props, technology, costume), and one transcript per ended interview. Every export is written as an artefact and announced as a download link intent.

## API / entry points

The block class in `__init__.py`, following the block contract in `shared/blocks.py`; consumes `block_output` events from `piece-model` (`scene_cards`) and `interview-round` (`interview_ended`). Script rendering in `script.py`, PDF in `pdf.py`, needs list in `needs.py`, transcripts in `transcripts.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block)

## Run its tests

```bash
python3 -m pytest -q tests/test_export.py
```

## Start here

`blocks/export/script.py`
