# release

## What it does

Publishes results. Mode `tables` (default): the operator releases or withdraws one table's result; reaching the goodbye cue never releases anything by itself. Mode `items` (ADR 0034, post-moderation): every picked quote is published at once as a published item with an active flag, kept in the per-instance results store; staff deactivate or re-activate items one at a time.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; logic in `logic.py`. Tables mode consumes the `release:control` action. Items mode: config `mode = "items"`, `store` (path, injected by the host), `publish_from` (default `quote-pick`); consumes `block_output.quote_picked` and the `release:item` action (`accept`/`reject`, `payload.item`); emits `release:item:<id>` artefact intents and returns `published` / `active_changed`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats), ADR 0034 (proposed, published items, post-moderation)

## Run its tests

```bash
python3 -m pytest -q plugins/release/tests
```

## Start here

`plugins/release/logic.py`
