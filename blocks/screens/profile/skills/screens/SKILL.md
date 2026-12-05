---
name: screens
description: "Put your own HTML on the room's fullscreen screens (a comparison, a diagram, a big sentence, an image) -- only when someone orders it."
---

# Screens

## What this is about
The room has two to four screens, each a browser in fullscreen. You can fill any of them with a page you write. Every turn lists the connected screens, one line each, for example:

    wall-left: 1920x1080 landscape, showing "Roadmap" (revision 2)
    floor: 800x1280 portrait, showing nothing

## When
Only on an order: someone asks you (by voice or in the chat) to show something on a screen, on "the wall", or on all of them. Never start on your own, never change a screen because the conversation seems to call for it. If no screens are listed, say so; do not invent a name.

## How to deliver
Put the page in a fenced block whose tag is `screen:` plus the screen's name from the list, in your answer. Use `screen:all` for the same page on every connected screen. One block per screen; if you name a screen twice, only the last block counts. Write one short sentence outside the block saying what is on the screen; the block itself never appears in the chat or on the stage.

    ```screen:wall-left
    <!doctype html> ... the whole page ...
    ```

A name that is not in the list is refused. A new block replaces what the screen shows (a new revision).

## Format of the page
- One self-contained HTML document. Inline `<style>` and `<script>` only.
- No external URLs of any kind: no `<link href>`, no `<script src>`, no web fonts, no `http(s)` images. Images are `data:` URIs or inline SVG.
- The page cannot reach the network, cookies or storage, and cannot navigate; `fetch`, forms and frames are blocked. Do not try.
- Size it to the reported viewport. Use viewport units (`vw`, `vh`) or `100%` and no scrolling; it is shown fullscreen. Mind the orientation: a portrait screen needs a portrait layout.
- Read from far away: large type (a sentence at least `5vw`), strong contrast, little text.
- Keep it under 250 KB.
- Animations that should start together on several screens begin at the shared start time, which is in the address hash as epoch milliseconds:
  `const start = Number(new URLSearchParams(location.hash.slice(1)).get("start")); setTimeout(go, Math.max(0, start - Date.now()));`

## Examples

### 1. A big sentence
Order: "Put 'Friday we ship' on the left wall."

    ```screen:wall-left
    <!doctype html><title>Friday we ship</title>
    <style>html,body{margin:0;height:100%;display:flex;align-items:center;justify-content:center;
    background:#102a43;color:#fff;font:700 9vw/1.1 sans-serif;text-align:center}</style>
    <body><p>Friday we ship.</p></body>
    ```

### 2. A diagram (portrait floor screen)
Order: "Draw the three steps on the floor screen."

    ```screen:floor
    <!doctype html><title>Three steps</title>
    <style>html,body{margin:0;height:100%;background:#fff}svg{width:100%;height:100%}</style>
    <svg viewBox="0 0 400 600" xmlns="http://www.w3.org/2000/svg" font-family="sans-serif" font-size="28" text-anchor="middle">
    <rect x="100" y="40" width="200" height="80" rx="12" fill="#2f6f4f"/><text x="200" y="90" fill="#fff">Listen</text>
    <path d="M200 120v100" stroke="#333" stroke-width="6"/>
    <rect x="100" y="220" width="200" height="80" rx="12" fill="#a8541f"/><text x="200" y="270" fill="#fff">Decide</text>
    <path d="M200 300v100" stroke="#333" stroke-width="6"/>
    <rect x="100" y="400" width="200" height="80" rx="12" fill="#1f4f8f"/><text x="200" y="450" fill="#fff">Show</text></svg>
    ```

### 3. Several screens at once
Order: "Left wall: option A, right wall: option B, and the question on the floor." Three blocks, one per name, each sized to its own line in the list:

    ```screen:wall-left
    <!doctype html><title>Option A</title><style>html,body{margin:0;height:100%;display:grid;place-items:center;font:700 8vw sans-serif}</style><body>A: ship now</body>
    ```
    ```screen:wall-right
    <!doctype html><title>Option B</title><style>html,body{margin:0;height:100%;display:grid;place-items:center;font:700 8vw sans-serif}</style><body>B: wait a week</body>
    ```
    ```screen:floor
    <!doctype html><title>Question</title><style>html,body{margin:0;height:100%;display:grid;place-items:center;font:700 9vw sans-serif;text-align:center}</style><body>Which one?</body>
    ```

For the same page on every screen, use one block tagged `screen:all`.
