# Operator console

## What it does

Page for the person running a session, against the operator contract. Plain HTML, CSS and JS with no build step.

## API / entry points

`index.html` (page), `app.js`, `api.js` (operator API client), `views.js`, `texts.js` (strings), `tokens.css` (generated).

## Governing ADR

[0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers), [0023](../../docs/adr/0023-design-tokens.md) (design tokens)

## Run its tests

```bash
python3 -m pytest -q surfaces/operator_console/tests
```

## Start here

`surfaces/operator_console/index.html`

## Details

Page for the person running a session, against the operator contract (issue #159).
Open `index.html?api=<base>/operator/&token=<operator token>`. Everything is reachable by Tab/Enter; Esc closes the stop dialog.

    python -m surfaces.operator.check --surface surfaces/operator_console/index.html --out pr-shots/operator_console/conformance
    python -m pytest -q surfaces/operator_console/tests
