# speaking-share

## What it does

Tracks each speaker's share of the talking time and how long each person held the floor, and emits the share as a view intent on ticks.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `talk_share.py` (`TalkShareTracker`) and `room_talk_time.py` (`RoomTalkTime`); consumes `utterance`, `tick` and speaker-queue `block_output` events.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/speaking_share/tests
```

## Start here

`plugins/speaking_share/talk_share.py`
