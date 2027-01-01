# decisions-tasks-questions

## What it does

The level-1 question set, the decider and the level-2 policy that decide what the agent's proposals turn into: decisions, tasks, open questions.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `decide.py` and `decider.py` (the decider), `policy.py` and `policy_runner.py` (level-2 policy), `questions.py` (question set), `openrouter_jev.py` (judge client).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0010](../../docs/adr/0010-reflect-first-template.md) (reflect first template), [0026](../../docs/adr/0026-level-2-orders-under-lanes.md) (level 2 orders under lanes)

## Run its tests

```bash
python3 -m pytest -q plugins/decisions_tasks_questions/tests
```

## Start here

`plugins/decisions_tasks_questions/decide.py`
