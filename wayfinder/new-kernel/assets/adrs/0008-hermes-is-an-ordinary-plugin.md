# Hermes is an ordinary plugin

Hermes, the conversational AI, is one plugin among others. Like every plugin it takes inputs and produces outputs, here text with an optional structured part. It can be replaced, run twice or left out.

## Considered Options

- **An Agent API in the core, served by the Hermes API server.** We did this in the old core, and dropped it. It made one plugin special and tied the kernel to one agent runtime.
