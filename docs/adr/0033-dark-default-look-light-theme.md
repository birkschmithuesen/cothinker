# ADR 0033: The dark look is the default, the light look is a theme

- **Status:** proposed
- **Date:** 2026-12-06
- **Amends:** ADR 0023

Source: issue #336.

## Context

ADR 0023 made the project website's light look the default theme and added a dark `display` theme for the room
display. The two share the accent family and the structure and differ only in light versus dark. Carrying a light
default plus a dark variant means every surface that wants the dark look has to opt in, and the two looks drift.

## Decision

1. **The default theme (`:root`) is the dark look**: surface `#12101A`, sheet `#1A1726`, ink `#F1EEFA`,
   muted `#A39CBB`, rule `#3A3350`, accent `#A99BF5`, danger and signal `#FF6B7A`, with matching `grid`,
   `accent-tint`, `ok` and `warn`. Every surface renders dark unless an element selects another theme.
2. **The former light look becomes the `light` theme**, selector `[data-theme="light"]`, with exactly the values
   ADR 0023 gave the default. An instance selects it in its own `look/tokens.yaml`; an element selects it with
   `data-theme="light"`.
3. **Type**: the default family is Archivo (SIL OFL 1.1), the type steps are 14/18/20/26/30/40 px
   (`size-xs` ... `size-xxl`), and the radius scale gains 6 px. Fira Sans stays shipped and is the `light`
   theme's face; Fira Mono stays the monospace face of every theme, because Archivo has no monospace cut.
   Archivo ships in `surfaces/design/fonts/` with its licence and a `PROVENANCE.json` entry.
4. **The `display` theme stays** so the display surfaces and instance overrides keep working; it carries the same
   values as the default now.
5. ADR 0023's token file, generator, naming scheme and instance-override mechanism are unchanged.

## Consequences

- Every surface's generated `tokens.css`/`tokens.json` is regenerated; type steps change, so text on every surface
  is slightly larger.
- The contrast tests hold for the dark default (ink >= 7:1, muted/status/accent >= 4.5:1 on surface and sheet)
  and, separately, for the `light` theme.
- The project website keeps its own look; only the product default changes.
- An instance that wants the old look sets the `light` theme in its `look/`.
