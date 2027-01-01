# characters

## What it does

Long-format character sheets: a language profile and speaking style per figure, plus speaker detection in scene texts. It attaches sheet data to a figure the group already uses in the piece model and never writes the piece itself.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; sheet storage in `store.py`, analysis in `profile.py`, `manner.py` and `speakers.py`, figure handling in `figures.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/characters/tests
```

## Start here

`plugins/characters/__init__.py`
