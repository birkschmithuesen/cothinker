# choice-list

## What it does

A generic tap list that lets people accept, reject or edit each item of an offered list, counts them, and reports the result when the list is done.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; lists are offered through `block_output.offer_choices` or the agent's `offer_choices` tool; view intents are built in `views.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/choice_list/tests
```

## Start here

`plugins/choice_list/views.py`
