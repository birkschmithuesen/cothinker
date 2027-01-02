# Speech recognition never falls back silently

A meeting uses exactly one speech engine, chosen before it starts. If the engine can't start, the user sees an error and no other engine is tried. If the connection drops, the speech layer keeps retrying the same engine and the screen shows that it is not listening. Speech from that gap is lost as text. A switch could send sound to a service nobody chose, so a visible gap is better than a silent change.

## Considered Options

- **Switch to the next engine on failure.** Rejected. A meeting set up for a local engine could send its sound to a cloud service.
- **Only two engines allowed.** We did this in the old repository, and dropped it. The rule against silent switching holds for any number of engines.
