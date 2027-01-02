# Build a small kernel of our own

No existing framework covers more than about 30% of what the design needs: typed ports checked at setup, lineage, parallel plugins, a fast voice path, a UI per plugin, a meeting log and access control. So the new repository builds its own kernel, which runs the graph, checks wires at setup, stores the meeting log, enforces access and provides the clock. The kernel holds no feature logic and no model logic, so every feature becomes one or more plugins.

## Considered Options

- **Adopt Pipecat, LiveKit Agents, Node-RED, ComfyUI, Haystack, dora-rs, n8n or Langflow.** Rejected. Each covers at most about 30% of the needs. The kernel borrows their ideas, not their code, and Pipecat may still run inside one plugin.
- **Keep the old core, which owns a phase engine and a block host.** We did this, and dropped it. Every feature depended on the core's runtime. A graph of independent plugins removes that dependency.
