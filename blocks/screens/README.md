# Screens

## What it does

A free output channel into the room: two to four screens, each a browser in fullscreen on `/screens/<name>/`, which the agent fills with any HTML on request (a comparison, a diagram, a big sentence, an image). The stage keeps its fixed panels and is not touched.

## API / entry points

`blocks/screens/__init__.py` (`ScreensBlock`, `make_block()`). Consumes the `screens:register` action and the host's `screen_order` output; emits the view intent `screen:<name>` (kind `screen`). `screen_lines()` is the per-turn overview the call lane carries. The fenced-block marker is parsed by `gateway/screen_marker.py`; the page and the sandboxed content route are `surfaces/screens/`.

## Governing ADR

None yet: the ADR (block, intent kind, action, path row in the ADR 0020 table, sandbox rules, delivery route) is its own pull request, issue #314. Decisions taken here, to be recorded there:

- **Delivery route:** a fenced block tagged `screen:<name>` (or `screen:all`) in the call-lane answer, like the `BILD:` line. The lane extracts it, the block stores it as `screens/<name>/index.html` in the session folder with a revision number. The call lane stays free of file-write tools.
- **Only on an order:** the lane extracts markers only from the answer to a call (spoken wake order or chat message). The block changes a screen only on the host's `screen_order`; nothing else (a tick, an utterance, another block) does.
- **Sandbox:** the page shows the content in an iframe with `sandbox="allow-scripts"` (never `allow-same-origin`), loaded from a route that answers with a `Content-Security-Policy` without any network access.
- **A name that is not connected is refused**; an order never creates a screen. `all` is every connected screen.
- **Sync:** the intent carries `start_at` (epoch seconds, shared by all screens of one order).
- **Enabling:** the block is not in the `reflect` template; an instance adds `[[blocks]] id = "screens"` to its template.

## Run its tests

```bash
python3 -m pytest -q blocks/screens/tests surfaces/screens/tests tests/test_screen_marker.py
```

## Start here

`blocks/screens/__init__.py`

## Details

Screens report name, viewport size and orientation (and a heartbeat every ~15 s) as a `tap` user action on `screens:register`; a screen is connected while its last report is under 45 s old. HTML larger than 256 KiB is refused. The agent skill that tells the agent how to write the HTML is `blocks/screens/profile/skills/screens/SKILL.md` (an instance copies it into its agent profile).
