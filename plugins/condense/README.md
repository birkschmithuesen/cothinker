# condense

## What it does

Writes one short text per topic with quotes anchored in the transcript. Checks run in code, not in the prompt: a quote that is not a verbatim substring is dropped, a topic without a usable text is retried once and then listed as not condensed.

## Long format

The production format lists two entries of this package (ADR 0029): `condense` (mode `interview`) and the alias `condense-phase-summary` (mode `phase-summary`, `block = "condense"`). The alias gets the package's LLM. With `summary_of = "<phase id>"` the phase summary buffers turns only while the group is in that phase and is written when the group leaves it.

Known limit: in the production format the condense modes get no `segment` or `tick` events yet, because `SessionHost` dispatches only `utterance`. A later card must feed them (pinned by `tests/test_condense_production_limit.py`).

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; quote checks in `quotes.py`, topic coverage in `coverage.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q plugins/condense/tests
```

## Start here

`plugins/condense/quotes.py`
