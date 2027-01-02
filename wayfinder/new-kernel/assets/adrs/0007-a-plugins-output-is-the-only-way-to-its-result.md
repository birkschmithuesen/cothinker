# A plugin's output is the only way to its result

A consumer uses a plugin's result through its outputs alone and never needs to know how the plugin works. Each kind of data has one source. For example, the glossary plugin reads the glossary file and the transcript and outputs one merged glossary, and no other plugin reads that file. In the old repository several blocks read the same files and session state, and the glossary existed in three places.

## Consequences

A plugin can be rewritten or replaced without changes to its consumers, as long as its output types stay the same. A plugin must put everything a consumer needs into its outputs, not into side files.
