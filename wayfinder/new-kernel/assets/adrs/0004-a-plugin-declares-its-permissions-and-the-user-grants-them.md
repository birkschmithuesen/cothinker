# A plugin declares its permissions and the user grants them

Every plugin must be sandboxable. The plugin's creator declares the permissions it asks for (network, files, secrets, model access). The user grants those permissions at setup, and the kernel's launcher enforces them. A plugin gets nothing it did not declare and was not granted.

## Considered Options

- **Hand every unit state, agent, language, clock and writers through a context.** We did this with the old blocks, and dropped it. Every block got everything, so nothing could be sandboxed.
