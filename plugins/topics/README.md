# topics

## What it does

Topic-change detection, the confirmation hysteresis that keeps the topic from flapping, the laya worker subprocess and the asynchronous titler.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; `detect.py`, `hysteresis.py`, `laya_worker.py`, `title.py`; consumes `block_output` events carrying a `decider_result`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/topics/tests
```

## Start here

`plugins/topics/detect.py`
