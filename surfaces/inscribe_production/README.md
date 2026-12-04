# inscribe-production

## What it does

The InScribe production surface: the combined group page (chat plus the co-thinker view) with its tap-to-change phase bar, served for one group per session.

## API / entry points

`app.py` (server), `page.py` and `group_view.py` (page and view), `session_host.py` (session wiring), `extensions.py`, `limits.py`, `states.toml`, `page-text.toml`, `static/`.

## Governing ADR

[0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams fastapi blocks in process)

## Run its tests

```bash
python3 -m pytest -q surfaces/inscribe_production/tests
```

## Start here

`surfaces/inscribe_production/app.py`
