# reflect

## What it does

The meeting-assistant template as a template: capture bullets, condense, mirror. It is TOML only (plugins, phases, rules), no code of its own.

## API / entry points

`template.toml` (plugins, phases, rules, loaded by `shared/templates.py`), `prompts/` (prompt files), `PROVENANCE.toml` (origin of the prompt text).

## Governing ADR

[0009](../../docs/adr/0009-methods-are-templates.md) (methods are templates), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template)

## Run its tests

```bash
python3 -m pytest -q tests/test_template_formats.py tests/test_template_block_registry.py
```

## Start here

`templates/reflect/template.toml`
