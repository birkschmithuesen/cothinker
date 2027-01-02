# Each plugin is its own process behind a language-neutral protocol

Each plugin runs as its own program and talks to the kernel through a language-neutral protocol. A plugin can be written in any language, a plugin crash does not stop the kernel, and the kernel's own language stays swappable. The price is protocol overhead on every message.

## Considered Options

- **Plugins as classes loaded into the kernel, with a small fixed API.** We did this with the old blocks, and only network seams used FastAPI. Dropped, because one crashing block stopped the session host and every block had to be Python.
- **WebAssembly as the only boundary.** Rejected. Python support is weak today. WebAssembly can still come later as one more launcher for small untrusted plugins.
