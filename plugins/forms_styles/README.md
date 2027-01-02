# forms-styles

## What it does

The catalogue of theatre forms, scene forms (dialogue, monologue, chorus, song, rap) and writing styles as read tools for the agent, plus one write tool that records a scene's form and style choice in the plugin's own session state.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; read tools `find_forms`, `form_info`, `style_info` and write tool `set_scene_form`; read-only content in `catalogue/`, prompts in `prompts/`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/forms_styles/tests
```

## Start here

`plugins/forms_styles/catalogue.py`
