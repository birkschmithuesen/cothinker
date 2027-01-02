# setting-round

## What it does

Runs the setting round of the one-day format: a free discussion of a fixed set of questions (where, when, who), followed by one timed slot per still-open question. It reads no raw transcript and renders nothing itself; it only emits view intents and one final `block_output`.

## API / entry points

Plugin class and `make_plugin()` exported from `__init__.py`, following the plugin contract in `shared/kernel.py`. Consumes `phase`, `utterance`, `action` (`setting:next`), `block_output` and `tick` events. Emits the view intents `setting:round`, `setting:hint` and `setting:check`, and, once every question is `logged` or `open`, a `block_output` tagged `from: setting-round` with the final answers. The state machine lives in `round.py`, the slot answer in `answer.py`, the background check in `check.py`; model calls go through `ctx.agent`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0005](../../docs/adr/0005-agent-api-hermes-api-server.md) (agent api hermes api server), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/setting_round/tests
```

## Start here

`plugins/setting_round/round.py`
