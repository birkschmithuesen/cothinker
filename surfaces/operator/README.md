# operator

## What it does

The operator console contract: a second audience of the same schema-first, fixture-first approach as `surfaces/contract`, under its own `/operator/` prefix and its own token, never the participant token.

## API / entry points

`python -m surfaces.operator` (server), `app.py`, `models.py`, `auth.py`, `backend.py` (backend protocol), `demo_backend.py`, `openapi.json` and `asyncapi.yaml` (generated, committed), `generate_spec.py`, `check.py`, `fixtures.py`, `examples/`.

## Governing ADR

[0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers)

## Run its tests

```bash
python3 -m pytest -q tests/test_operator_spec.py tests/test_operator_app.py tests/test_operator_models.py
```

## Start here

`surfaces/operator/models.py`
