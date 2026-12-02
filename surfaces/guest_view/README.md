# guest-view

## What it does

The read-only guest view: renders only what the operator has released through the `release` block; a withdrawn or not-yet-released artefact renders the same empty placeholder, and there is nothing for a guest to act on.

## API / entry points

`app.py` (read-only render logic and routes), `static/` (page), `states.toml` (view states), `tokens.css` (generated).

## Governing ADR

[0021](../../docs/adr/0021-meeting-page-without-the-stage.md) (meeting page without the stage), [0023](../../docs/adr/0023-design-tokens.md) (design tokens)

## Run its tests

```bash
python3 -m pytest -q surfaces/guest_view/tests
```

## Start here

`surfaces/guest_view/app.py`
