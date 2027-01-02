# call-window

## What it does

The stage-facing side of the call window that the wake word opens. It turns a tap into a call to the real segmenter and the segmenter's state into a view intent; the window's state and timers stay in `gateway/segmenter.py`.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `action` events with `intent_id == "listen:room"` and emits the view intent for the window.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0024](../../docs/adr/0024-call-window.md) (call window)

## Run its tests

```bash
python3 -m pytest -q plugins/call_window/tests
```

## Start here

`plugins/call_window/__init__.py` (the module docstring is the full contract)
