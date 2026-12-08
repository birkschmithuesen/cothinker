# meet-dev

## What it does

The manual first step of Meet Dev: the transcript runs, and the agent acts only when someone writes in the chat or calls it by its wake word. It is TOML only (blocks, phases, rules), no code of its own, and lists only blocks that never act unasked: `live-transcript`, `voice-attribution`, `meeting-chat`, `status-line`, `screens`.

## API / entry points

`template.toml` (blocks, phases, rules, loaded by `shared/templates.py`). Selected with `--template meet-dev` or `COTHINKER_TEMPLATE=meet-dev` on the session host; the default stays Reflect. The demo start profile is `demo/profiles/meet-dev/cothinker-demo-consumer.service`.

## Governing ADR

[0031](../../docs/adr/0031-continuous-call-lane-and-meet-dev.md) (continuous call lane and Meet Dev), [0009](../../docs/adr/0009-methods-are-templates.md) (methods are templates)

## Run its tests

```bash
python3 -m pytest -q templates/meet-dev/tests tests/test_meet_dev_template.py tests/test_meet_dev_run.py
```

## Start here

`templates/meet-dev/template.toml`
