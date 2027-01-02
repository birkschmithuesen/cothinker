# quote-anchoring

## What it does

Indexes the group's recorded interviews, lets the agent search them, anchors quotes to scenes only when they are verbatim, and runs the interview-selection step (propose, adopt and reject passages per scene).

## API / entry points

The plugin class in `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events carrying `interview_ended`. Tools: `search_material`, `assign_material`, `set_verbatim`, `propose_passages`. Index in `index.py`, passage selection in `passages.py`, verbatim core quotes in `core_quotes.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q tests/test_quote_anchoring.py
```

## Start here

`plugins/quote_anchoring/passages.py`
