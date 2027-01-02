# The meeting log is append-only

The kernel only appends to the meeting log. Replay and undo add new entries and never delete or rewrite old ones. This keeps the lineage of every output intact and lets a recorded meeting run again.

## Considered Options

- **Delete or rewrite entries on undo.** Rejected. Source IDs would then point at messages that no longer exist.
