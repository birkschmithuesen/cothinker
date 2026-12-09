# guest-view

## What it does

The read-only public results pages, served from what the operator has released through the `release` block (release record v2). Four pages: the overview carousel (`/results/`), the per-table prologue page (`/results/tisch/NN/`), the per-table thought map with pan and zoom (`/results/tisch/NN/graph/`), and the plain-text prologue download (`/results/tisch/NN.txt`), plus the released posters (`/results/plakat/`). The landing page at `/` switches on the phase bar: before the results phase (default `8`) it shows the instance landing page; once that phase is reached and at least one table is released it redirects to `/results/`. Nothing released renders nothing; there is no write verb and nothing for a guest to act on. Look comes from the design tokens only, words from `strings.json`.

Instance content (private repository): `content/guest-view/strings.json` (venue wording per language), `content/guest-view/landing.json` (landing words and the photo entry) and the photo file next to it, and the seat icons `icon-object-N.svg` in `content/external-display/icons/`. The `example-workshop` instance holds invented examples.

## API / entry points

- `create_router(source, *, instance_root, language, poster_source, icon_dir, results_from_phase, frame_ancestors)` in `app.py`: the FastAPI router.
- `room_intents(room)` in `room_source.py`: the intents source over a live room.
- Standalone, from a fixture: `python -m surfaces.guest_view --fixture surfaces/guest_view/fixtures/example.json --phase 8` (options `--language`, `--instance`, `--icons`, `--host`, `--port`, default port 8790).
- Design gate pages: `python -m surfaces.guest_view.build_states`, listed in `states.toml`.
- `static/` (CSS and the carousel and pan/zoom scripts), `tokens.css` (generated).

## Governing ADRs

[0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface API), [0023](../../docs/adr/0023-design-tokens.md) (design tokens), [0033](../../docs/adr/0033-dark-default-look-light-theme.md) (dark default look, light theme), 0034 (release record v2) and 0035 (guest view and feedback paths).

## Run its tests

```bash
python3 -m pytest -q surfaces/guest_view
```

## Start here

`surfaces/guest_view/app.py`
