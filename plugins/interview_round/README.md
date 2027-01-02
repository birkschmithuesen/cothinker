# interview-round

## What it does

The interview cue of the one-day format, in seats mode: who asks and who answers at one table, turn start and end, passing a turn, rewinding and resetting the round, the question deck and the start lock. Recording mode and audio are not part of this plugin.

## API / entry points

`InterviewRoundPlugin` and `make_plugin` in `__init__.py`, following the plugin contract in `shared/kernel.py`. Consumes `phase`, `action` (`seat:presence`, `turn:control`, `questions:round`), `utterance` and `block_output` (`intro_done`) events; emits the view intents `turn`, `questions`, `start_lock`, `seats` and `picked`, and `block_output` events tagged `from: interview-round`. Seat logic in `seats.py`, turn state in `turns.py`, question deck and answer flow in `flow.py`.

## Configuration

`mode`, `ring_size`, `start_seat`, `laps`, `max_s`, `start_from_desk`, `roles`, `icons`, `language` and `questions`.

`questions` is optional. Without it the plugin still starts: turns and seats work, but there is no question round. The deck is empty and the plugin never emits a `questions` intent (an absent `questions` key is the choice; an empty round is not emitted).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/interview_round/tests
```

## Start here

`plugins/interview_round/turns.py`
