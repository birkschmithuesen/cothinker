# feedback-round

## What it does

Records the one-day format's Feedback cue per seat: every final utterance while feedback mode is open becomes one feedback entry, handed to condensation through a `block_output` event. It does not extract feedback points (that is condense) and does not render anything.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`. Consumes `phase`, `utterance` and `action` events; emits `block_output` (`feedback` with `text_ref` and `seat`) and a `status` view intent.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q tests/test_feedback_round.py
```

## Start here

`plugins/feedback_round/__init__.py`
