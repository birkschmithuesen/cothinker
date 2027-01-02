# live-transcript

## What it does

Feeds the stage's live transcript side panel: the last finished lines plus the one utterance currently in progress, built up live from STT partials.

Consecutive finals of the same speaker extend one line; a speaker change, or a gap above `MERGE_PAUSE_S` (`plugins/live_transcript/transcript.py`) between finals, starts a new line (issue #375). So does a final whose `speaker_source` differs from the open line's: a line's attribution covers all its text (ADR 0030), and a merged measured line keeps the lowest cosine of its parts.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `utterance` events and partial events; transcript state in `transcript.py`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (surface api view intents user actions)

## Run its tests

```bash
python3 -m pytest -q plugins/live_transcript/tests
```

## Start here

`plugins/live_transcript/transcript.py`
