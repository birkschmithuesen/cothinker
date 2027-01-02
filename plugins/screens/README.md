# Screens

## What it does

A free output channel into the room: one to four screens, each a browser in fullscreen on `/screens/<name>/`, which the agent fills with any HTML on request (a comparison, a diagram, a big sentence, an image). The stage keeps its fixed panels and is not touched.

## API / entry points

`plugins/screens/__init__.py` (`ScreensPlugin`, `make_plugin()`). Consumes the `screens:register` action and the host's `screen_order` output; emits the view intent `screen:<name>` (kind `screen`). `screen_lines()` is the per-turn overview the call lane carries. The fenced marker is parsed by `gateway/screen_marker.py`; the page and the sandboxed content route are `surfaces/screens/`.

## Governing ADR

[0032](../../docs/adr/0032-screens-block-and-surface.md) (the plugin, the surface, the sandbox) and ADR 0037 (screens is a standard module). The decisions in short:

- **Delivery route:** a fenced snippet tagged `screen:<name>` (or `screen:all`) in the call-lane answer, like the `BILD:` line. The lane extracts it, the plugin stores it as `screens/<name>/index.html` in the session folder with a revision number. The call lane stays free of file-write tools.
- **Only on an order:** the lane extracts markers only from the answer to a call (spoken wake order or chat message). The plugin changes a screen only on the host's `screen_order`; nothing else (a tick, an utterance, another plugin) does.
- **Sandbox:** the page shows the content in an iframe with `sandbox="allow-scripts"` (never `allow-same-origin`), loaded from a route that answers with a `Content-Security-Policy` without any network access.
- **A name that is not connected is refused**; an order never creates a screen. `all` is every connected screen.
- **Sync:** the intent carries `start_at` (epoch seconds, shared by all screens of one order).
- **Enabling:** screens is a standard module (ADR 0037). A template enables it with `[[plugins]] id = "screens"` (and the id in a phase's `blocks`); nothing else is needed. Which templates do is decided per template. The deployment kit's `demo.sh start` then copies the plugin's call-profile skill into the call lane's profile.

## Run its tests

```bash
python3 -m pytest -q plugins/screens/tests surfaces/screens/tests tests/test_screen_marker.py
```

## Start here

`plugins/screens/__init__.py`

## Details

Screens report name, viewport size and orientation (and a heartbeat every ~15 s) as a `tap` user action on `screens:register`; a screen is connected while its last report is under 45 s old. HTML larger than 256 KiB is refused. The agent skill that tells the agent how to write the HTML is `plugins/screens/profile/skills/screens/SKILL.md` (`demo/install_block_skills.py`, run by `demo.sh start`, copies it into the call lane's profile for every template that enables the plugin; nobody copies it by hand).

## Standard module

Screens ships with the core and is maintained and tested like the core modules (ADR 0037). It works as soon as a template enables it. With no screen connected, the call-lane overview says "no screens connected", so the agent answers an order with "no screen is open" instead of writing HTML that is refused. A page re-registers on its own after a stack restart or a network gap, and `demo.sh status` lists the connected screens (`screens:` line, read from `screens/connected.json` in the session folder, which the plugin writes there itself rather than into its `.blocks/screens/` state folder).

## States and variants (ADR 0035)

States (what a participant or operator can see):

| State | Trigger |
|---|---|
| `no-screen-connected` | the plugin is on and no page has reported within 45 s; the call-lane overview says so |
| `waiting` | a screen is connected and nothing has been played on it; the page shows its waiting text |
| `showing` | an order played HTML on the screen; the page shows it full screen |
| `reconnecting` | the contract was away; the open page registers again by itself when its stream reopens |

Variants (dimensions a session differs in):

- screens: `1 | 2 | 4`
- orientation: `landscape | portrait`
- connection: `stable | reconnect`
- order target: `one name | all | not connected (refused)`
