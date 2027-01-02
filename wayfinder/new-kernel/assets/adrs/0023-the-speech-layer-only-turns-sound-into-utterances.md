# The speech layer only turns sound into utterances

The speech layer is its own process. The kernel starts it and speaks the plugin protocol with it, plus pause and resume. It has no inputs, and it alone touches sound. It joins recognised words into utterances and later tells voices apart, because both need sound. Everything that works on text is a plugin's job. This keeps a failure easy to spot, lets the engine change without touching anything else, and leaves each plugin free to group speech its own way.

## Considered Options

- **Thought end, speaker labels and correction all run inside the speech module.** We did this in the old repository, and dropped it. Every consumer was bound to the same choices. Thought end was only ever measured, never used.
- **The speech layer built into the kernel.** Rejected. One process less to watch, but a crash in speech code would take the meeting down.
- **A plugin tells voices apart.** Rejected. Plugins only get text.

## Consequences

Several plugins may group utterances in their own way. A correction plugin publishes its own output and never changes the original text. The speech layer reads the glossary and a word list once at meeting start. This is the one exception to the rule that only the glossary plugin reads the glossary file, because the speech layer has no inputs to wire.
