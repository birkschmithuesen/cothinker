# Plugin code is fixed during a meeting

A plugin's code and scripts are read-only while it runs. Its scratch space is writable but never executable, and an agent inside it gets only the tools the plugin's code hands it. So tool calls stay deterministic, and an agent can't rewrite what it calls. Editing a plugin always produces a new version, which enters a meeting only as a new plugin node that is wired in, never as a swap for a running one. A code change without a new version is refused at the handshake.

## Consequences

Coding by voice, a future use, must work through new versions and new plugin nodes. An outside agent a plugin talks to, such as the user's own agent behind the Hermes plugin, is not plugin code and may still change between meetings.
