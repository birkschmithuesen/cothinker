# design

## What it does

The design tokens: one token file, `tokens.yaml`, and a generator that turns it into `tokens.css` and `tokens.json`. A surface reads a token through the generated custom property or JSON value and never writes a colour, font or size literal of its own.

## API / entry points

`tokens.yaml` (single source), `python -m surfaces.design.build` (generator, `build.py`), `tokens.css`, `tokens.json` (generated).

## Governing ADR

[0023](../../docs/adr/0023-design-tokens.md) (design tokens)

## Run its tests

```bash
python3 -m pytest -q surfaces/design/tests
```

## Start here

`surfaces/design/tokens.yaml`
