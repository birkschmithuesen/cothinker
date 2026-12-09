# feedback_recorder

The page the seat phone's "record your feedback" link opens: Speak, Done, Saved (n), Retry.
Audio is stored under `<run>/feedback/tisch-NN/` with one line per upload in
`<run>/feedback/index.jsonl`. Nothing is transcribed.

    python3 -m surfaces.feedback_recorder --run DIR [--port 8791] [--host 127.0.0.1]

- `COTHINKER_FEEDBACK_TOKEN`: the room token (`?t=`); random and printed when unset.
- `COTHINKER_WORKSHOP_SECRET`: also accepts each table's own phone token for that table.
- A wrong token answers the same 404 as an unknown path.
- Words: `strings.json`. Look: `static/feedback.css` over `tokens.css` (generated with
  `python3 -m surfaces.design.build --out-dir surfaces/feedback_recorder`).
- Design gate page: `python3 -m surfaces.feedback_recorder.build_states`, listed in `states.toml`.
