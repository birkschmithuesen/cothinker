# ADR 0036: Headings use the display face on every surface

- **Status:** accepted
- **Date:** 2026-12-12
- **Amends:** ADR 0023, ADR 0033

## Context

Source: decision by Birk, 2026-12-12, after the design sign-off of the ported guest view.

ADR 0023 made one token file the single source for type, and ADR 0033 made the dark look the default, set in
Archivo. The token file had one face for everything, so the ports of the workshop surfaces set their headings in
Archivo. The original build set its headings in Unbounded 800 (`--heading-font`) and its body text in Archivo
(`--body-font`). The heavy, extended headings are a large part of how the original looked.

The external display's sign-off already brought Unbounded back for the transition headings, as the token
`font-display`. Every other heading still uses the body face.

## Decision

Headings on every surface use the display face, and the body text stays on the sans face.

1. The token `font-display` (Unbounded 800, SIL OFL 1.1, shipped in `surfaces/design/fonts/`) is the heading face
   of the default look, for every surface. A heading is a page or section title, a poster or card title, a phase or
   cue title, a theme name on the wall, or a large figure such as a timer. Body text, labels, buttons, inputs,
   chat bubbles and lists stay on `font-sans` (Archivo).
2. Each surface reads the face through `--ct-font-display` and never names it (ADR 0023, unchanged).
3. The light theme (ADR 0033) keeps its own faces. An instance changes the heading face by overriding
   `font-display` in its `look/tokens.yaml`, like any other token.
4. Unbounded ships only in weight 800. A surface does not synthesise other weights of it; where a smaller,
   lighter heading is needed, it uses `font-sans`.

## Consequences

- Every surface's heading rules switch to `--ct-font-display`. The surfaces are the guest view, the external
  display, the InScribe workshop and production surfaces, the meeting chat, Meet Dev, the operator console, the
  feedback recorder, the quote wall and the screens.
- The tokens CSS emits the Unbounded `@font-face` rules for the default look.
- Approved reference images that show a heading change. They are re-rendered and replaced in the same pull
  request under the existing design sign-offs (#82, #83, #84). The change is the typeface only and needs no new
  review of layout or content.
- A wide display face takes more space. Headings that wrap or overflow at 390 px are fixed in the same pull
  request, by size tokens and never by switching the face back.

## Rejected options

- **The display face only in the instance that used it** (an instance token override): it keeps the public look
  plain. The maintainer chose one look for every surface instead.
- **The display face for transition headings only** (state before this ADR): headings would differ in typeface
  from surface to surface.
