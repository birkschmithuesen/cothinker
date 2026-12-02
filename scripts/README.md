# scripts

## What it does

One-off and operator scripts: the pre-commit leak guard, ADR and DCO checks used by CI, acceptance runners, measurement probes and demo builders. Nothing here is imported by the running system.

## API / entry points

`build-api-docs.sh` (renders the committed OpenAPI/AsyncAPI files as static pages; used by the Pages workflow), `check_adr_immutable.py`, `check_dco.py`, `pre-commit-leak-guard.sh`, `acceptance-run.py`, `demo-stage.py`, `extract-session-fixture.py`, `measure-*.py` probes.

## Governing ADR

[0016](../docs/adr/0016-public-repo-issues-and-prs.md) (public repo issues and prs), [0022](../docs/adr/0022-four-test-levels-tests-live-with-the-code.md) (four test levels tests live with the code)

## Run its tests

```bash
python3 -m pytest -q tests/test_adr_immutable.py tests/test_dco.py
```

## Start here

`scripts/check_adr_immutable.py` for the CI checks; the others are self-describing by name
