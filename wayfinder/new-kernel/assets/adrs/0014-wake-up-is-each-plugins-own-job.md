# Wake-up is each plugin's own job

Each plugin decides which speech addresses it. No wake phrase lives in the speech layer or the kernel. An optional voice switch plugin can make one cheap model call per line and feed many plugins, so not every plugin runs its own model.

## Considered Options

- **One wake phrase in the shared segmenter opens a call window for the one agent.** We did this in the old repository, and dropped it. Only one agent could be addressed, and the window lived in the speech layer, outside any plugin.
