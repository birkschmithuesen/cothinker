# research

## What it does

Proposes research questions from the piece's frame and interview topics, runs a bounded web search per question through an instance-configured search service, and keeps a claim only when its evidence is verified verbatim on the fetched page. Claims without verified evidence are dropped.

## API / entry points

The plugin class in `__init__.py`, following the plugin contract in `shared/kernel.py`; it consumes and emits no event. Tools: `propose_research_questions`, `run_research`. Question building in `questions.py`, search and fetch in `broker.py`, claim collection in `collect.py`, verbatim core claims in `core_claims.py`, state in `index.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q tests/test_research.py
```

## Start here

`plugins/research/__init__.py`
