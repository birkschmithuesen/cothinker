# meeting-chat

## What it does

The meeting chat thread: participants type a task for the agent and the agent's answer comes back into the same thread.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `action` events `chat:room` (message) and `participant:name` (edit).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0027](../../docs/adr/0027-meeting-chat.md) (meeting chat), [0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract for external designers)

## Run its tests

```bash
python3 -m pytest -q plugins/meeting_chat/tests
```

## Start here

`plugins/meeting_chat/__init__.py`
