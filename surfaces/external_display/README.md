# external-display

## What it does

The External Display surface: view intents from the room runtime rendered as a wall, a floor and a room projection for any template, with a layout taken from instance content and a generic default.

## API / entry points

`python -m surfaces.external_display` (server), `app.py`, `display.py`, `layout.py` (layout loading and default), `render.py` (wall state, cue state, floor seats, room mode), `room_source.py`, `strings.py`, `states.toml`, `static/`.

## Fonts

`static/tokens.css` names `fonts/fira-sans-400.woff2` and `fonts/fira-mono-400.woff2`; the
server answers them at `/wall|floor|room/static/fonts/<name>.woff2`. The font binaries are
not in the repository (ADR 0023). A deployment puts both files in the server's `font_dir`
(`stage/static/workshop` by default); without them the pages fall back to the generic font
stack. `scripts/build-floor-demo.py` copies them into the demo bundle only if they exist.

## Governing ADR

[0012](../../docs/adr/0012-external-display-surface.md) (external display surface), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface API view intents user actions), [0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers)

## Run its tests

```bash
python3 -m pytest -q surfaces/external_display/tests tests/test_external_display.py
```

## Sign-off renders

The 26 states of `states.toml` are rendered for a Design-Signoff against the example instance
(its layout gives every table a fixed spot with a clean 5-seat ring), each page in a viewport of
its own canvas size, plus a contact sheet:

```bash
python3 -m tools.design_gate.render_external_display OUT_DIR   # default: --instance instances/example-workshop
```

## Start here

`surfaces/external_display/render.py`
