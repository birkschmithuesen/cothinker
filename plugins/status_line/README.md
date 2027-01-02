# status-line

## What it does

Picks the winning operating state (listening, backlog, working, failed, paused) from the tick's component states and emits the status view intent only when the state or its detail changes; a second mode serves the InScribe group status.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `line.py` (meeting mode) and `group.py` (group mode); emits the view intent `status:line`.

Group mode (`mode = "group"`) reads the phase from the `to` key of the runtime's `phase` event payload (`{from, to, cause}`) and emits `status:group` and `status:operator`. It is currently unused by shipped templates: inscribe, reflect and meet-dev run the default meeting mode.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0018](../../docs/adr/0018-product-names-interaction-migration-rules.md) (product names interaction migration rules)

## Run its tests

```bash
python3 -m pytest -q plugins/status_line/tests
```

## Start here

`plugins/status_line/line.py`
