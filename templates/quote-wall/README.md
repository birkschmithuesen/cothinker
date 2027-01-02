# quote-wall

## What it does

A kiosk station: a group picks one of three questions, types a crew name, speaks for up to three minutes, and one verbatim quote of their own words goes on the wall and into the public feed at once (post-moderation; staff can deactivate it). Plugins: `quote-station` (the flow), `quote-pick` (the quote), `release` in items mode (publishing).

## API / entry points

`template.toml`. Run by `python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR`; the instance sets `[quote_wall]`, `[secrets] curation_password` and may override `[plugins.quote-station] questions` and `[plugins.quote-pick] criteria`; `[plugins.quote-pick] model_timeout_s` (default 60) sets how long the model may take per pick before the fallback quote is used — reasoning models need a larger value and a larger `max_tokens` (see `instances/example-quote-wall/instance.toml`).

## Governing ADR

[0009](../../docs/adr/0009-methods-are-templates.md) (methods are templates), ADR 0034 (proposed: published items, post-moderation)

## Run its tests

```bash
python3 -m pytest -q tests/test_quote_wall_template.py
```

## Start here

`templates/quote-wall/template.toml`

States, variants and level 3: `surfaces/quote_wall/surface.toml` declares them, `level3.toml` generates the scenarios; see `docs/testing.md` ("The quote wall").
