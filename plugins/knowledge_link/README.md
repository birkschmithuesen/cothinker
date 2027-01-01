# knowledge-link

## What it does

Finds which project notes a topic belongs to, from the notes themselves. It owns the wiki layer over the wiki root and answers topic changes with the matching notes.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `wiki.py` (`WikiLayer`); consumes `block_output` events `topic` and `minutes_changed`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/knowledge_link/tests
```

## Start here

`plugins/knowledge_link/wiki.py`
