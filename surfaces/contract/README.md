# contract

## What it does

The surface contract for external designers: a machine-readable schema, generated OpenAPI and AsyncAPI documents, and a fixture-mode server to build a surface against the real stage-state and view-intent shapes before every field in the core is wired up.

## API / entry points

`python -m surfaces.contract --fixtures meeting` (interactive `/docs`), `app.py` (FastAPI app), `models.py` (schema), `openapi.json` and `asyncapi.yaml` (generated, committed), `generate_spec.py`, `check.py` (surface conformance), `fixtures/`, `examples/`.

Quote wall (issue #380): `python -m surfaces.contract --fixtures quote_wall` replays station, ticker and posters for page authors, with no key and no microphone; `quote-wall.openapi.json` (generated) documents the station, upload, curation and feed routes and the live-audio frame format; the models are in `quote_wall.py`, `station_upload.py`, `quote_curation.py`, `quote_feed.py`.

## Governing ADR

[0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q tests/test_surface_contract_spec.py tests/test_surface_contract_models.py tests/test_surface_contract_fixture_mode.py
```

## Start here

`surfaces/contract/models.py`, then [`docs/surface-contract.md`](../../docs/surface-contract.md)
