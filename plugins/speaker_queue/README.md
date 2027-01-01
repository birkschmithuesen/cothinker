# speaker-queue

## What it does

Participants tap to request the floor and tap when done; the plugin keeps the order and tells the stage who speaks and who waits.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `action` events `participant:name` and `queue:room`; order in `queue.py`, rounds in `round.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/speaker_queue/tests
```

## Start here

`plugins/speaker_queue/queue.py`
