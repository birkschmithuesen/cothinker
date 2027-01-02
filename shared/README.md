# shared

## What it does

Shared, instance-agnostic building parts of the core: the plugin, module, template, surface and instance seams, the event and phase types, and the runtime that ties one session together.

## API / entry points

`kernel.py` (the kernel and the plugin contract), `plugin_registry.py`, `blocks.py` and `block_registry.py` (the old names, kept as aliases that warn), `modules.py`, `templates.py`, `instance.py`, `surface.py`, `agent.py` (Agent API seam), `stt.py` (STT API seam), `events.py`, `phases.py`, `session_runtime.py`.

## Governing ADR

[0001](../docs/adr/0001-instance-core-module-layering.md) (instance core module layering), [0002](../docs/adr/0002-five-core-apis.md) (five core apis), [0007](../docs/adr/0007-coupling-rule-blocks-surfaces.md) (coupling rule plugins surfaces), [0008](../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q tests/test_shared_blocks.py tests/test_shared_instance.py tests/test_shared_modules.py tests/test_shared_templates.py tests/test_session_runtime.py
```

## Start here

`shared/kernel.py` (what a plugin is), then `shared/session_runtime.py`
