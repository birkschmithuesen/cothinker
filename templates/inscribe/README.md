# inscribe

## What it does

The InScribe template as a template: interviews, condense, write text, in a long format (6-7 phases) or a one-day format. It is TOML only, no code of its own.

## API / entry points

`template.toml` (plugins, phases, rules, loaded by `shared/templates.py`), `prompts/` (prompt files), `PROVENANCE.toml` (origin of the prompt text).

## Governing ADR

[0009](../../docs/adr/0009-methods-are-templates.md) (methods are templates), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q tests/test_template_formats.py tests/test_template_block_registry.py
```

## Start here

`templates/inscribe/template.toml`
