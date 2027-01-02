# translation

## What it does

Lets the agent produce another language's version of a scene. It exposes one tool, `translate_scene(scene, to)`, and always stores the result as a new version, never over a version the group wrote.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; tool in `__init__.py`, version recording in `scene.py`, UI strings in `ui.py`; prompts in `prompts/`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/translation/tests
```

## Start here

`plugins/translation/scene.py`
