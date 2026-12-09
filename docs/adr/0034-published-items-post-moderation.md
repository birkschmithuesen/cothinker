# ADR 0034: Published items with an active flag in a per-instance store (post-moderation)

- **Status:** proposed
- **Date:** 2026-12-09

## Context

Source: issue #380 (quote wall), building blocks 2 and 3.

The `release` block publishes a result per table as an in-memory record with
`released_at`/`withdrawn_at` and the fields `quote`/`prologue`
(`blocks/release/logic.py`). Nothing survives a restart, and the shape only
fits one workshop format. Issue #380 needs quotes that go live at once, stay
live across restarts, appear in a public feed, and can be deactivated and
re-activated one by one by staff.

## Decision

A published result is a **published item** `{id, kind, active, published_at,
changed_at, payload}`. The `release` block gains a mode `items` in which it
publishes every picked quote at once (post-moderation, no pre-approval queue),
keeps the items in one SQLite file per instance data directory
(`shared/results_store.py`), and toggles `active` on a `release:item` user
action. The existing per-table mode stays the default and keeps its shape. A
read-only public feed lists only active items, with a `schema_version`, and
answers cross-origin requests only for origins the instance lists.

## Consequences

- Published items survive restarts; deactivation reaches every reader of the
  store (wall, feed) without a second copy of the state.
- The instance data directory now holds personal data (transcripts, crew
  names); its deletion date is instance configuration (`delete_after`).
- The feed schema is a public API: an incompatible change raises
  `schema_version`.

## Rejected options

- A pre-approval queue: the issue asks for post-moderation; quotes go live at once.
- A second, parallel "publish" block next to `release`: two notions of "published".
- JSON state files per item (`StateStore`): no query for "active, newest
  first" and no safe concurrent reader for the feed.
- Rewriting the per-table shape into items: breaks InScribe and the guest view
  for no gain.
