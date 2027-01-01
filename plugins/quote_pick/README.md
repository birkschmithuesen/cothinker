# quote_pick

## What it does

Proposes one verbatim quote (one sentence or two adjacent sentences, 5-25 words) per spoken contribution, for a poster. A model proposes candidates; code keeps only verbatim whole units (`shared.text_match.is_verbatim`) and ranks them by relevance, then length. Without a model, or without a usable candidate: the longest unit within the bounds.

## API / entry points

Plugin `quote-pick` (`make_plugin()` in `__init__.py`). Consumes `block_output.contribution_ready`; answers `block_output.quote_picked` or `block_output.quote_none` (shapes: `docs/superpowers/specs/2026-12-09-quote-wall-design.md` §4.1). Config: `criteria` (required list of plain-language strings), `min_words` (5), `max_words` (25), `max_sentences` (2), `model_timeout_s` (60; positive seconds, passed as `llm.complete(..., timeout_s=...)`). A self-hosted reasoning model with thinking on can need 40-120 s per pick: raise `model_timeout_s` and the model's `max_tokens` for it. When the timeout passes the deterministic fallback quote is used and the station keeps showing "poster in progress" (`pending`) until then. Traces: `quote_pick_dropped` (`reason`), `quote_pick_model_failed`, `quote_pick_fallback`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q plugins/quote_pick/tests
```

## Start here

`plugins/quote_pick/pick.py`
