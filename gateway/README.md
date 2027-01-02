# gateway

## What it does

Turns the STT event stream into minutes and proposals: writes every line to the minutes at once, cuts speech into segments, hands each segment to the agent worker, and checks every proposal against fixed rules before it can reach the stage.

## API / entry points

`consumer.py` (the session host for the STT event stream), `segmenter.py` (segment building), `worker.py` and `agent_lane.py`/`call_lane.py` (agent lanes), `proposals.py`, `stage_state.py` (the stage's state rules, one writer), `correction.py`.

## Governing ADR

[0002](../docs/adr/0002-five-core-apis.md) (five core apis), [0005](../docs/adr/0005-agent-api-hermes-api-server.md) (agent api hermes api server), [0026](../docs/adr/0026-level-2-orders-under-lanes.md) (level 2 orders under lanes)

## Run its tests

```bash
python3 -m pytest -q tests/test_consumer.py tests/test_segmenter.py tests/test_stage_state.py tests/test_proposals.py
```

## Start here

`gateway/consumer.py`

## Details

Call lane modes (`call_lane.py`, issue #312). Default: a rolling window, a fresh agent session whenever the window rolls. With `COTHINKER_CALL_LANE_CONTINUOUS=1` (`1`/`true`/`yes`/`on`) the lane keeps one agent session for the whole meeting: the first turn carries the stable prefix once, every later turn only the `## Rohtranskript` lines after the last one already sent (including `(Chat)` lines) followed by the order; a window roll resets nothing and the lane does not trim history (the agent framework's own context compression does). Spoken wake orders and chat messages share the existing queue and the merge of concurrent orders. A failed or timed-out turn drops the session, so the next turn (including an order that was already queued behind it, because the prompt is built when a job runs) starts over with the prefix and the whole transcript. The stable prefix is sent once per session: the enrolled speaker names that `update_stable_prefix()` installs after the intro round reach the continuous session only if the first order comes after that round (or after a reset); an already running session keeps the prefix it started with.
