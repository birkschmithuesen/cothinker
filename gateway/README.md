# gateway

## What it does

Turns the STT event stream into minutes and proposals: writes every line to the minutes at once, cuts speech into blocks, hands each block to the agent worker, and checks every proposal against fixed rules before it can reach the stage.

## API / entry points

`consumer.py` (the consumer of the STT event stream), `segmenter.py` (block building), `worker.py` and `agent_lane.py`/`call_lane.py` (agent lanes), `proposals.py`, `stage_state.py` (the stage's state rules, one writer), `correction.py`.

## Governing ADR

[0002](../docs/adr/0002-five-core-apis.md) (five core apis), [0005](../docs/adr/0005-agent-api-hermes-api-server.md) (agent api hermes api server), [0026](../docs/adr/0026-level-2-orders-under-lanes.md) (level 2 orders under lanes)

## Run its tests

```bash
python3 -m pytest -q tests/test_consumer.py tests/test_segmenter.py tests/test_stage_state.py tests/test_proposals.py
```

## Start here

`gateway/consumer.py`
