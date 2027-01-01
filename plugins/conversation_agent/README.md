# conversation-agent

## What it does

Runs a group's conversation with the agent over the shared Agent API seam. One agent session per group, briefed with the current phase's prompt; typed turns go to the agent one at a time, spoken discussion is buffered until a threshold is reached.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; turn handling in `turn.py`, buffering threshold in `threshold.py`; talks to the agent only through `shared/agent.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0005](../../docs/adr/0005-agent-api-hermes-api-server.md) (agent api hermes api server), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q plugins/conversation_agent/tests
```

## Start here

`plugins/conversation_agent/turn.py`
