# inscribe-workshop

## What it does

The InScribe workshop surface for the one-day format: phones with per-seat links, a room and its tables, and the wire map that turns plugin intents into the messages the phone page understands.

## API / entry points

`python -m surfaces.inscribe_workshop` (server), `app.py`, `seats.py`, `room.py`, `links.py`, `wire.py` (intent-to-message map), `strings.py`, `states.toml`, `static/`.

## Governing ADR

[0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams fastapi plugins in process), [0018](../../docs/adr/0018-product-names-interaction-migration-rules.md) (product names interaction migration rules)

## Run its tests

```bash
python3 -m pytest -q surfaces/inscribe_workshop/tests
```

## Sign-off renders

The phone states of `states.toml` are rendered at 390x844 against the example instance, plus a
contact sheet (reviewer-only, needs Playwright Chromium):

```bash
python3 -m tools.design_gate.render_inscribe_workshop [OUT_DIR] [--state phone-5 ...]
```

With the example instance, the states of cues 5-9 play its fixture scenario
(`instances/example-workshop/fixtures/one-day.json`): theme clusters, posters (served at
`/wall/poster/<nn>`) and the feedback graph.

## Start here

`surfaces/inscribe_workshop/wire.py`
