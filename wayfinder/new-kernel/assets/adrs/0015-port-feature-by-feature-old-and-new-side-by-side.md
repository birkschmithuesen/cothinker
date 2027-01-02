# Port feature by feature, with old and new side by side, compared by replay

The new kernel comes first. Then features move over as plugins one at a time, and each template cuts over on its own. Old and new run in parallel, and the same recorded transcript goes into both to compare them. A replay feeder and an Old UI adapter outside the kernel do the translation, so the kernel knows nothing about the old system.

A feature wins when its new plugin passes the replay comparison. When it changed on purpose or replay can't compare it, it wins by the human's "done" verdict, with a reason. Only a feature that has won may switch off its old view. A feature no longer wanted is dropped with a reason, and its old view may switch off without a replacement.

## Considered Options

- **One replacement pull request per path, never old and new side by side.** This was the old migration rule, and we dropped it. It gave the only tester no way to compare.

## Consequences

The old repository runs until its last template cuts over, so two systems stay alive until then. Replay needs recorded meetings. Real ones stay private and never enter the new repository. Invented ones live in it.
