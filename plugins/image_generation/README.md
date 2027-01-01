# image-generation

## What it does

Turns an image request from another block into an image artefact through whatever image provider the instance configures.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; consumes `block_output` events carrying an `image_request` (prompt, size, ref); provider and model come from the block's own configuration.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block)

## Run its tests

```bash
python3 -m pytest -q plugins/image_generation/tests
```

## Start here

`plugins/image_generation/__init__.py`
