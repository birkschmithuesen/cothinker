# ADR 0032: Screens — a free output channel into the room

- **Status:** proposed
- **Date:** 2026-12-05

Source: issue #314.

## Context

The stage has fixed panels. A meeting sometimes needs something they cannot show: a comparison, a diagram, one
big sentence, an image. The room has one to four browsers on walls and floor that can show it, and the agent can
write HTML. Two things have to be decided together: how the agent's HTML gets to a screen, and how a screen that
runs agent-written code is kept from doing harm.

## Decision

1. **A block `screens` and a surface `screens`.** The block (`blocks/screens/`) keeps the state; the surface
   (`surfaces/screens/`) is one fullscreen page per screen. The block is not in the `reflect` template; an
   instance adds `[[blocks]] id = "screens"` to its template.
2. **A screen registers itself.** The page sends the action `screens:register` (kind `tap`, payload `op`
   `register`, `name`, `width`, `height`, `orientation`) when it opens and as a heartbeat about every 15 s. A
   screen is connected while its last report is under 45 s old. Names match `^[a-z0-9][a-z0-9-]{0,31}$`; the
   name `all` is reserved for "every connected screen".
3. **The agent's HTML reaches a screen through the call-lane answer.** The answer carries a fenced block tagged
   `screen:<name>` (or `screen:all`), like the `BILD:` line. `gateway/screen_marker.py` only parses it; the call
   lane cuts the blocks out of the text the room reads and hands them to the block as a `screen_order` output
   of the host. The call lane gets no file-write tool. A target named twice in one answer keeps its last block,
   and an unterminated fence is no block: it and the text after it are cut and never shown or played.
4. **Only on an order.** The lane extracts markers only from the answer to a call (a spoken wake order or a
   chat message); a job without a call behind it drops its blocks. The block changes a screen only on the host's
   `screen_order`. A tick, an utterance or another block never does, and there is no self-started playback.
5. **A name that is not connected is refused;** an order never creates a screen. HTML larger than 256 KiB is
   refused. The agent is told in its answer which screens played and which were refused, from what the block
   reported, never from the parse. A one-line overview of every connected screen (name, size, what it shows)
   goes into each call-lane turn.
6. **The block stores and announces.** It writes `screens/<name>/index.html` in the session folder, bumps that
   screen's revision (counted per session) and emits one view intent `screen:<name>` (kind `screen`, audience
   `room`) carrying `revision`, `label`, `session` and `start_at`. `start_at` (epoch seconds, a few seconds
   ahead) is the same on every screen of one order, so animations can begin together. The participant contract
   exposes the entries as `screens` in the snapshot.
7. **The content is delivered by a separate route.** `GET /screens/<name>/content` on the participant contract
   (live mode only, plain screen names only) serves the stored HTML. It is not part of the OpenAPI document,
   because it serves HTML, not data. The page loads it with the revision in the URL and navigates when a newer
   revision (or another session) appears.
8. **Sandbox: two walls, both required.** (a) The page loads the content into an iframe whose `sandbox` is
   exactly `allow-scripts`; `allow-same-origin` is never present, so the content cannot read the page's origin
   or call the API as the page. (b) The content route answers with a `Content-Security-Policy` without any
   network access (`default-src 'none'`, `connect-src 'none'`, `frame-src 'none'`, `form-action 'none'`,
   `base-uri 'none'`; inline script and style, and `data:` or `blob:` images, fonts and media allowed) and its
   own `sandbox allow-scripts`, plus `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and
   `Cache-Control: no-store`. Opening the content URL directly is as locked as the iframe. Tests pin both walls.
9. **Amendment to ADR 0020's path table: one new row.** This amends ADR 0020 by one row and changes nothing
   else in it; ADR 0020 itself is not edited.

| Path | What |
|---|---|
| `/screens/<name>/` | one fullscreen screen of the room, e.g. `wall-left`, `wall-right`, `floor` (`surfaces/screens/`) |

   The page takes its name from the path (`?name=` on a plain static server). The token rule (ADR 0020
   point 4) applies; `/screens/<name>/content` is reached through the contract's API path.
10. **The look comes from the design tokens only** (ADR 0023), as for every surface.

## Consequences

- The agent can put any HTML on the room's screens, and the room only sees it after someone asked.
- Agent HTML is untrusted; the safety rests on the two walls in point 8. Removing either one is a change to
  this ADR, not a refactoring.
- The content cannot load anything from the network, so an agent must inline what it needs or use `data:` and
  `blob:` sources.
- A screen that stops reporting for 45 s is no longer a valid target until it reports again.
- The front proxy of a deployment (private repository) routes `/screens/<name>/` like the other surface paths.

## Rejected options

- **Give the call lane a file-write tool for screen HTML:** widens the lane's reach for one feature; a marker the
  lane only parses keeps it read-only.
- **`allow-same-origin` on the iframe:** the content would run with the page's origin and could read it and call
  the API as the page.
- **Rely on the iframe sandbox alone:** the content URL, opened directly, would run unconstrained; the CSP and
  the route's own `sandbox` close that.
- **Let the block change a screen on its own (a tick, an utterance, another block):** the room's screens would
  change without anyone having asked.
- **Create a screen on the first order that names it:** a typo would create a screen nobody looks at, and the
  agent would believe it played.
