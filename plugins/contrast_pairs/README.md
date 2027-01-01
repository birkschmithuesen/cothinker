# contrast-pairs

## What it does

The sort step of a table's one-day format: from a table's finished bullets and ranked shared terms it builds the contrast dossier and the wall themes.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events with persons, shared terms and terms; sorting in `sort.py` and `sort_themes.py`, output in `dossier.py` and `wall_themes.py`; prompts in `prompts/`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/contrast_pairs/tests
```

## Start here

`plugins/contrast_pairs/sort.py`
