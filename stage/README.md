# stage

## What it does

The meeting website: a small web server that reads the session state file (`buehne.json`), serves HTML, CSS and JS, and accepts participant actions (queue taps, names, join) via `POST /api/actions`. The browser polls every few seconds and swaps only what changed.

## API / entry points

`stage.py` (the server), `static/` (page, styles, scripts), `setup-nginx.sh` (reverse-proxy helper).

## Governing ADR

[0006](../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions), [0021](../docs/adr/0021-meeting-page-without-the-stage.md) (meeting page without the stage)

## Run its tests

```bash
python3 -m pytest -q tests/test_stage.py tests/test_stage_surface.py tests/test_stage_js.py
```

## Start here

`stage/stage.py`
