# inscribe-production

## What it does

The InScribe production surface: the combined group page (chat plus the co-thinker view) with its tap-to-change phase bar, served for one group per session.

## API / entry points

`app.py` (server), `page.py` and `group_view.py` (page and view), `session_host.py` (session wiring), `extensions.py`, `limits.py`, `states.toml`, `page-text.toml`, `static/`, `look-dark.css` (authored dark-look rules on the page tokens), `listen_offer.py` (which listen buttons a phase offers), `design_gate.py` (design-gate launcher).

## Rendering a design state

```bash
python3 -m surfaces.inscribe_production.design_gate group-cards-listening out.png --viewport mobile
```

Serves a fixture group (fake microphone, fixture speech engine, listening offered in every phase), brings the page to the declared state and writes a screenshot. Needs playwright and Chromium.

## Governing ADR

[0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams fastapi plugins in process)

## Run its tests

```bash
python3 -m pytest -q surfaces/inscribe_production/tests
```

## Start here

`surfaces/inscribe_production/app.py`
