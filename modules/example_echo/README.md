# example-echo

## What it does

The smallest possible module: it counts words. It exists as a worked example of the module format and as the fixture the module loader tests run against.

## API / entry points

`module.py` (the class satisfying the module contract), `module.toml` (manifest), `profile/` (agent profile files).

## Governing ADR

[0001](../../docs/adr/0001-instance-core-module-layering.md) (instance core module layering)

## Run its tests

```bash
python3 -m pytest -q modules/example_echo/tests
```

## Start here

`modules/example_echo/module.py`; the contract is in [`docs/module-format.md`](../../docs/module-format.md)
