# Templates

A template is TOML: blocks, phases, and rules, with no code of its own.
Loaded by `shared/templates.py`; see ADR 0009 and ADR 0010.

| Template | Blocks | Selected by |
|---|---|---|
| `reflect` (default) | every block of the Reflect method | nothing; the default |
| `meet-dev` | only blocks that never act unasked: `live-transcript`, `voice-attribution`, `meeting-chat`, `status-line`, `screens` (ADR 0031) | `--template meet-dev` or `COTHINKER_TEMPLATE=meet-dev` on the session host |
