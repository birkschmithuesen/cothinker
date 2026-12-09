# feedback_recorder

## What it does

The page the seat phone's "record your feedback" link opens: Speak, Done, Saved (n), Retry. Audio is stored under `<run>/feedback/tisch-NN/` with one line per upload in `<run>/feedback/index.jsonl`. Nothing is transcribed. The front proxy routes `/feedback/` to this process. Words come from `strings.json`, the look from `static/feedback.css` over the design tokens.

## API / entry points

- `create_router(run, *, token, secret)` in `app.py`: the FastAPI router.
- `python -m surfaces.feedback_recorder --run DIR [--port 8791] [--host 127.0.0.1]`.
- `COTHINKER_FEEDBACK_TOKEN`: the room token (`?t=`); random and printed when unset.
- `COTHINKER_WORKSHOP_SECRET`: also accepts each table's own phone token for that table.
- A wrong token answers the same 404 as an unknown path.
- `tokens.css` is generated: `python3 -m surfaces.design.build --out-dir surfaces/feedback_recorder`.
- Design gate page: `python -m surfaces.feedback_recorder.build_states`, listed in `states.toml`.

## Governing ADRs

[0023](../../docs/adr/0023-design-tokens.md) (design tokens), [0033](../../docs/adr/0033-dark-default-look-light-theme.md) (dark default look, light theme) and 0035 (guest view and feedback paths).

## Run its tests

```bash
python3 -m pytest -q surfaces/feedback_recorder
```

## Start here

`surfaces/feedback_recorder/app.py`
