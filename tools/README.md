# tools

## What it does

Repository maintenance tooling: the publish gate that scans history and tree for forbidden patterns, the merge-time gate, the inventory classifier, and the design-reference guard.

## API / entry points

`publish_check.py` (publish gate, run in CI), `drift_audit.py` (extracts the checkable claims of the docs and verifies them against the code; `extract`, `verify`, `report`), `merge_guard.py`, `inventory/` (classifier and history scans), `design_gate/` (design-reference checks; `render_external_display` renders the External Display states against the example instance), `pegeltest/` (level-test page).

## Governing ADR

[0015](../docs/adr/0015-public-repo-fresh-export-private-instances.md) (public repo fresh export private instances), [0016](../docs/adr/0016-public-repo-issues-and-prs.md) (public repo issues and prs), [0023](../docs/adr/0023-design-tokens.md) (design tokens)

## Run its tests

```bash
python3 -m pytest -q tests/test_publish_check.py tests/test_merge_guard.py tests/test_reference_diff.py tests/test_drift_audit.py
```

## Start here

`tools/publish_check.py`
