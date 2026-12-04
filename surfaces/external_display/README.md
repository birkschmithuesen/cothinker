# external-display

## What it does

The External Display surface: view intents from the room runtime rendered as a wall, a floor and a room projection for any template, with a layout taken from instance content and a generic default.

## API / entry points

`python -m surfaces.external_display` (server), `app.py`, `display.py`, `layout.py` (layout loading and default), `render.py` (wall state, cue state, floor seats, room mode), `room_source.py`, `strings.py`, `states.toml`, `static/`.

## Governing ADR

[0012](../../docs/adr/0012-external-display-surface.md) (external display surface), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface API view intents user actions), [0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers)

## Run its tests

```bash
python3 -m pytest -q surfaces/external_display/tests tests/test_external_display.py
```

## Start here

`surfaces/external_display/render.py`
