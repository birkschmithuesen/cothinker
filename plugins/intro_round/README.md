# intro-round

## What it does

The first cues of the one-day format: role finding by seat, the fixed seat-order introduction round, and a per-seat mic check. It consumes `phase`, `action` (`intent_id` `vorstellen:room`) and `utterance` events and emits view intents (`vorstellen:room`, `vorstellen_points`, `role_names`, `role_finding_card:<person>`, `role_prompt`).

The operator console's `desk:vorstellen_skip` action ("Next person") is handled like `vorstellen:room` with `op: "skip"`. The desk's `desk:skip_roles` is deliberately ignored: role finding here only emits the role cards once on entering phase `1`; there is no running role-finding state to skip, and the cue moves on through the room's own phase advance.

## API / entry points

`make_plugin` in `__init__.py`, following the plugin contract in `shared/kernel.py`. The introduction round is in `intro.py`, role cards and points in `roles.py`, the mic check in `mic_check.py`. The plugin runs once per table (`runs_in = "table"`), so a phone's Speak/Done tap reaches it through the table's own runtime.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/intro_round/tests
```

The golden fixtures live in `tests/golden/intro_round/`.

## Start here

`plugins/intro_round/__init__.py`
