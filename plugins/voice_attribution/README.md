# voice-attribution

## What it does

Tells the stage who is talking right now, from the `speaker` label every `utterance` event already carries. Separate from the speaker queue, which tracks who tapped to hold the floor.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `voice.py`; consumes `utterance` events.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/voice_attribution/tests
```

## Start here

`plugins/voice_attribution/voice.py`
