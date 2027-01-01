# speaker-queue

## What it does

Participants tap to request the floor and tap when done; the block keeps the order and tells the stage who speaks and who waits.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; consumes `action` events `participant:name` and `queue:room`; order in `queue.py`, rounds in `round.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/speaker_queue/tests
```

## Start here

`plugins/speaker_queue/queue.py`
