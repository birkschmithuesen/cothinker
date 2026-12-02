# knowledge-link

## What it does

Finds which project notes a topic belongs to, from the notes themselves. It owns the wiki layer over the wiki root and answers topic changes with the matching notes.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; `wiki.py` (`WikiLayer`); consumes `block_output` events `topic` and `minutes_changed`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q blocks/knowledge_link/tests
```

## Start here

`blocks/knowledge_link/wiki.py`
