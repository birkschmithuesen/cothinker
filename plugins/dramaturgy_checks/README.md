# dramaturgy_checks

## What it does

Deterministic checks of a piece's scene texts and cards: mechanics (name
stability, ghost figures, cast versus speakers, first appearance, Chekhov
candidates, form distribution, speaking share, focus), card fidelity
(contradictions and missing keywords against a scene's own card) and quote
evidence (is a quote verbatim in the material). It never calls a model and
never writes to the piece; it only reports findings.

## API / entry points

- `__init__.py`: `make_plugin()` returns the `DramaturgyChecksPlugin`;
  `make_tools(reader)` builds the read-only tools; `check_mechanics`,
  `check_card_fidelity` and `check_quote` take a `PieceReader`.
- `mechanics.py`: `from_piece(piece)` builds a `SceneView`; one function per
  mechanics check plus `all_findings(view)`; the `Finding` dataclass.
- `card_fidelity.py`: `card_fidelity_findings(points, text, scene_id)`.
- `evidence.py`: `check_quote(quote, material, scene_id)`.

## Governing ADR

- [0008](../../docs/adr/0008-everything-that-works-is-a-block.md): everything
  that works is a plugin.
- [0022](../../docs/adr/0022-four-test-levels-tests-live-with-the-code.md):
  tests live with the code.

## Run its tests

`python3 -m pytest -q plugins/dramaturgy_checks/tests`

## Start here

`mechanics.py`: it holds the scene model and most of the checks; the other two
modules follow the same finding shape.
