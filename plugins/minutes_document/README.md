# minutes-document

## What it does

Renders the sections of the minutes document and hands them to the host as an artefact; the session host splices them into the file and stays its only writer.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events (for example `minutes_open`); rendering in `minutes.py`; emits the artefact `protokoll.md`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/minutes_document/tests
```

## Start here

`plugins/minutes_document/minutes.py`
