# capture-bullets

## What it does

Parses the main agent turn's raw reply into bullets (course, decisions, tasks, open questions). It writes no file; it only emits `block_output` events.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `agent_reply` events, emits `block_output` events tagged `from: capture-bullets`; parsing in `parse.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template), [0005](../../docs/adr/0005-agent-api-hermes-api-server.md) (agent api hermes api server), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/capture_bullets/tests
```

## Start here

`plugins/capture_bullets/parse.py`
