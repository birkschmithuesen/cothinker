# forms-styles

## What it does

The catalogue of theatre forms, scene forms (dialogue, monologue, chorus, song, rap) and writing styles as read tools for the agent, plus one write tool that records a scene's form and style choice in the block's own session state.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; read tools `find_forms`, `form_info`, `style_info` and write tool `set_scene_form`; read-only content in `catalogue/`, prompts in `prompts/`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/forms_styles/tests
```

## Start here

`plugins/forms_styles/catalogue.py`
