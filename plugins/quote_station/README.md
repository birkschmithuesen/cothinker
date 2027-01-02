# quote_station

## What it does

Runs one group at a time through the station: choose one of the configured questions, type a crew name (1-24 characters, one line), speak for up to `speak_s` seconds, see the poster, done. It never handles audio; it tells the host when a recording starts and stops, and shows its state on the `station:state` status intent.

## API / entry points

Plugin `quote-station` (`make_plugin()` in `__init__.py`). Actions: `station:question` choose `{option}`, `station:crew` edit `{text}`, `station:record` tap `{op: start|stop}`, `station:next` tap. Consumes host events `quota`, `contribution_closed`, `closed` and `quote-pick`'s `quote_picked` / `quote_none` for its own contribution; `tick` drives the timers. Answers `{"advance": <phase>}` and `{"recording": {...}}` (shapes: `docs/superpowers/specs/2026-12-09-quote-wall-design.md` §4.1). Config: `questions` (required, `[{id, text}]`), `crew_max_chars` (24), `speak_s` (180), `poster_s` (20), `done_s` (8). Trace: `station_crew_rejected` (`reason`).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (view intents and user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/quote_station/tests
```

## Start here

`plugins/quote_station/__init__.py`
