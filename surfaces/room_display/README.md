# Room display

## What it does

Generic 16:9 room surface against the surface contract: shows what the room needs to see, on a projector or a wall screen.

## API / entry points

`index.html` (page), `app.js`, `views.js`, `switcher.js` (view menu), `texts.js` (strings), `tokens.css` (generated).

## Governing ADR

[0012](../../docs/adr/0012-external-display-surface.md) (external display surface), [0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers), [0023](../../docs/adr/0023-design-tokens.md) (design tokens)

## Run its tests

```bash
python3 -m pytest -q surfaces/room_display/tests
```

## Start here

`surfaces/room_display/index.html`

## Details

Generic 16:9 room surface against the surface contract (ADR 0012, ADR 0019).
Open `index.html?api=<contract base>/`. Keys: `M` menu, `1`-`6` choose a view, `Esc` close,
`P` toggle the live partial (provisional) transcript line, off by default.

    python -m surfaces.contract.check --surface surfaces/room_display/index.html --out pr-shots/room_display/conformance
    python -m pytest -q surfaces/room_display/tests

Layout `quote-wall` (issue #380): `index.html?api=<base>/&layout=quote-wall[&rotate_s=10]` shows only the
quote wall from the snapshot's `quote_wall` field: the active posters as a carousel (newest first, a new
poster jumps to the front, a deactivated one leaves at once) and a ticker of the current contribution.
Try it without a host: `python -m surfaces.contract --fixtures quote_wall`. Code: `quote-wall.js`.
