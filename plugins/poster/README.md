# poster

## What it does

Builds the one-day format's poster: asks the agent for a title and a motif from a table's narration and lines, takes the generated image from the table's `artefacts/` directory, and composes the finished poster plus a strip. It generates no image itself; that stays with `plugins/image_generation`.

## API / entry points

`PosterPlugin` and `make_plugin` exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; layout, motif and strip rendering in `poster.py` (`compose_poster`, `render_strip`, `build_image_prompt`); the agent turns in `agent.py`. Registered in `templates/inscribe/template.toml`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe: one template, two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/poster/tests
```

## Start here

`plugins/poster/poster.py`: its module docstring states the plugin's contract.
