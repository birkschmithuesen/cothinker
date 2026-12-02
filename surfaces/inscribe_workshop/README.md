# inscribe-workshop

## What it does

The InScribe workshop surface for the one-day format: phones with per-seat links, a room and its tables, and the wire map that turns block intents into the messages the phone page understands.

## API / entry points

`python -m surfaces.inscribe_workshop` (server), `app.py`, `seats.py`, `room.py`, `links.py`, `wire.py` (intent-to-message map), `strings.py`, `states.toml`, `static/`.

## Governing ADR

[0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams fastapi blocks in process), [0018](../../docs/adr/0018-product-names-interaction-migration-rules.md) (product names interaction migration rules)

## Run its tests

```bash
python3 -m pytest -q surfaces/inscribe_workshop/tests
```

## Start here

`surfaces/inscribe_workshop/wire.py`
