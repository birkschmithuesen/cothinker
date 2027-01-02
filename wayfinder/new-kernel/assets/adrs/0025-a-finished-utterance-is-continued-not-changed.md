# A finished utterance is continued, not changed

An utterance is about one sentence by one voice. It is `final` once its sentence has clearly ended, or after 3 seconds of silence when it has not. A `final` utterance never changes. When the same voice goes on with an unfinished sentence, the new utterance names the earlier one in `continues`, and readers show both as one. No pause length can tell thinking from stopping, so an ending must be repairable afterwards.

## Considered Options

- **End after a short pause or a fixed length.** We did this in the old repository, with 0.5 and 20 seconds, and dropped it. It cuts people off while they think.
- **Wait until the sentence is surely over.** Rejected. Plugins that need finished text would wait too long.
- **Reopen or rewrite a `final` utterance.** Rejected. The meeting log is append-only, and plugins may have acted on the text.
- **A model that hears whether someone is done.** Not now. Published results for German disagree, and such models are built for one person talking to a bot. It can be added later without changing this decision.

## Consequences

A plugin that used the first half may have to redo that work when the second half arrives. A sentence nobody continues counts as broken off. A wrong full stop from the engine hides an unfinished sentence, so it is not joined. Without separate tracks or speaker IDs, joining is a guess.
