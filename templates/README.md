# Templates

A template is TOML: plugins, phases, and rules, with no code of its own.
Loaded by `shared/templates.py`; see ADR 0009 and ADR 0010.

| Template | Plugins | Selected by |
|---|---|---|
| `reflect` (default) | every plugin of the Reflect template | nothing; the default |
| `meet-dev` | only plugins that never act unasked: `live-transcript`, `voice-attribution`, `meeting-chat`, `status-line`, `screens` (ADR 0031) | `--template meet-dev` or `COTHINKER_TEMPLATE=meet-dev` on the session host |
| `quote-wall` | kiosk station: question, crew name, speak, verbatim quote on wall and feed (issue #380): `quote-station`, `quote-pick`, `release` (items mode); tests `tests/test_quote_wall_template.py` | `python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR` |
