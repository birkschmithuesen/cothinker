# image-generation

## What it does

Turns an image request from another plugin into an image artefact through whatever image provider the instance configures.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events carrying an `image_request` (prompt, size, ref); provider and model come from the plugin's own configuration.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q plugins/image_generation/tests
```

## Start here

`plugins/image_generation/__init__.py`
