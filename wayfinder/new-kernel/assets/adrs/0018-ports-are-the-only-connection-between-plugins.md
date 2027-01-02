# Ports are the only connection between plugins

Plugins connect only through ports, as [One kind of wire: a typed output wired to an input](0005-one-kind-of-wire.md) sets out. There are no plugin-to-plugin functions or tools. A plugin's tools are the input ports of other plugin nodes its outputs are wired to: Hermes uses a tool by writing to such an output, the answer comes back over a wire, and Hermes holds the waiting and its own timeout. Functions are for UIs only and are not inputs, as [UIs are not plugins](0010-uis-are-not-plugins.md) sets out. One mechanism keeps every connection visible in the graph and checkable before the meeting.

## Considered Options

- **Agent tools that other blocks declared and the agent called directly.** We did this in the old system, and dropped it. The calls bypassed the graph, so nobody could see or check who talked to whom.
