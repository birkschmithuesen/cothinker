# external-display

## What it does

The External Display surface: view intents from the room runtime rendered as a wall, a floor and a room projection for any template, with a layout taken from instance content and a generic default.

## API / entry points

`python -m surfaces.external_display` (server), `app.py`, `display.py`, `layout.py` (layout loading and default), `render.py` (wall state, cue state, floor seats, room mode), `room_source.py`, `scenario.py` (fixture scenario of an instance), `strings.py`, `states.toml`, `static/`.

## Fonts

`static/tokens.css` names `fonts/archivo-{400,500,600}-{latin,latin-ext}.woff2`, `fonts/fira-sans-{400,500,600,700}.woff2` and `fonts/fira-mono-400.woff2`;
the server answers them at `/wall|floor|room/static/fonts/<name>.woff2` from its `font_dir`,
which is `surfaces/design/fonts/` by default (the shipped Archivo and Fira files, ADR 0023, ADR 0033).
`scripts/build-floor-demo.py` copies them into the demo bundle.

## Object symbols (instance option)

Seat markers are plain coloured circles with the seat number by default. An instance opts in
to a symbol per seat by shipping, under its `content/`:

- `external-display/icons/icon-object-<n>.svg` — one SVG per seat, `<n>` = 0 to 4 for seats 1
  to 5. Draw strokes and fills in `#000000`; the surface recolours them to the seat's role colour.
- `object_icons.json` — the object mapping, `{"<object name>": "object-<n>"}`; an object is
  the `object` of a role in `roles.<language>.json`.

An instance without these files renders plain markers. When a mapping names an icon file the
icons folder lacks, the server logs it once at start and that marker stays plain. The folder is
served at `/floor/static/icons/`. The test fixture instance
`tests/fixtures/external_display_symbols/` ships two symbols (`tests/test_external_display_symbols.py`).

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
python3 -m tools.design_gate.render_external_display [OUT_DIR]   # default: --instance instances/example-workshop
```

With the example instance, the states of cues 5-9 play its fixture scenario
(`instances/example-workshop/fixtures/one-day.json`): theme clusters, posters (served at
`/wall/poster/<nn>`) and the feedback graph.

## Start here

`surfaces/external_display/render.py`
