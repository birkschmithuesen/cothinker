# ADR 0031: Continuous call-lane mode, and the `meet_dev` surface

- **Status:** proposed
- **Date:** 2026-12-05

Source: issue #312.

## Context

The call lane (ADR 0024, ADR 0027) answers spoken wake orders and meeting-chat messages. Its default mode is a
rolling window: the lane sends a window of the raw transcript with every order, and whenever the window rolls the
agent session is replaced by a fresh one. Between rolls the agent knows the meeting only through the window, and
after a roll it knows nothing it was told before.

Developers and operators also had no single page that shows what the system heard (the transcript with a speaker
on every line) next to the meeting chat that talks to the agent.

## Decision

1. **A continuous mode of the call lane, off by default.** The environment setting `COTHINKER_CALL_LANE_CONTINUOUS`
   (`1`, `true`, `yes` or `on`) turns it on; unset or anything else keeps the rolling window, so existing
   deployments do not change. The setting is read in `gateway/consumer.py` and handled by `gateway/call_lane.py`.
2. **One agent session for the whole meeting.** The first turn carries the stable prefix (the project agenda)
   once. Every later turn carries only the raw-transcript lines after the last one already sent, including
   `(Chat)` lines, followed by the order. A turn without new lines says so instead of sending nothing. A window
   roll resets nothing.
3. **No trimming by the lane; the agent framework compresses.** The lane never cuts the history. A long session
   stays inside the model's window through the agent framework's own context compression.
4. **The prompt is built when the job runs, not when it is queued.** A merge of concurrent orders needs no delta
   bookkeeping, and a reset is always seen by an order that was already waiting.
5. **A failed or timed-out turn drops the session.** The next turn starts over with the prefix and the whole
   transcript, so the new session is not blind. The `--no-history` flag is removed from the worker command in
   this mode, because the worker must read its own session history back.
6. **Known limit:** the stable prefix is sent once per session. Enrolled speaker names that
   `update_stable_prefix()` installs after the intro round reach a running continuous session only if the first
   order comes after that round, or after a reset.
7. **Spoken orders and chat messages share the existing queue** and the merge of concurrent orders (ADR 0027).
   Continuous mode adds no second path.
8. **A surface `meet_dev`** (`surfaces/meet_dev/`) shows the live transcript with a speaker on every line on the
   left and the meeting chat on the right; below 48 rem wide the two stack in one column. It uses the
   participant contract only (`GET /snapshot`, `GET /events`, `POST /actions`, ADR 0019), takes its look from the
   design tokens (ADR 0023), and reuses the chat logic of `surfaces/meeting_chat/` as a byte copy of `chat.js`
   (a test pins that they are identical, because a surface is served from its own folder). It works against
   either lane mode; continuous mode is the intended companion.
9. **Amendment to ADR 0020's path table: one new row.** This amends ADR 0020 by one row and changes nothing
   else in it; ADR 0020 itself is not edited.

| Path | What |
|---|---|
| `/meet-dev/` | developer and operator page: live transcript beside the meeting chat (`surfaces/meet_dev/`) |

   The token rule (ADR 0020 point 4) applies to the new path like to every other.

## Consequences

- With the setting on, the agent keeps the whole meeting in one session and a turn costs only the new lines, not
  the whole window.
- Memory of the session is the agent framework's: how well old material survives compression is not under the
  lane's control.
- A deployment that enables the mode must expect the speaker-name limit in point 6.
- The front proxy of a deployment (private repository) must route `/meet-dev/` like the other surface paths;
  the acceptance run lists it among the public routes.
- Two copies of `chat.js` exist; the test keeps them equal, and the edit goes to `meeting_chat` first.

## Rejected options

- **Make continuous the only mode:** changes every existing deployment at once and gives up the bounded window
  that a fresh session guarantees.
- **The lane trims the history itself:** duplicates the framework's compression and risks cutting what the agent
  still needs.
- **A second, parallel queue for the continuous session:** orders could overtake or double each other; one queue
  already merges concurrent orders.
- **Extend `meeting_chat` with a transcript pane instead of a new surface:** the participant chat is a separate
  surface at `/chat/` for participants (ADR 0027); the developer view is a different audience.
