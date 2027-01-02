# UIs are not plugins

Anyone can build a UI for any plugin. A UI shows the plugin's state, nothing else, and calls only functions the plugin declares. Whatever a screen needs, its plugin keeps in state; a UI asks for more by calling a function. Outputs are for other plugins. A UI talks to a plugin over its own pathway, not through inputs: functions are not ports and can't be wired. A plugin with no declared function gets no button. A UI is its own package with its own definition file. A plugin may include default UIs, which get no special rights. Programs outside the browser use the same pathway.

## Considered Options

- **Blocks emit view intents, surfaces send user actions back, and templates ship renderers as surface extensions.** We did this in the old core, and dropped it. One shared view vocabulary limited which UIs could exist.
- **Keep the old surface contract (snapshot, event stream, actions).** We did this in the old core, and dropped it. It could not resume after a dropped connection, and its types served that shared vocabulary. Its automatic check of a UI against sample data stays as an idea.
- **A UI reads state and past outputs.** We planned this, and dropped it. The kernel saves state, so a reloaded UI is not empty without the outputs, and two sources left open which one a screen should show.

## Consequences

Plugins know nothing about view intents, so an adapter outside the kernel feeds the old UI. UIs are not covered by the rule that plugin code is fixed during a meeting: a UI can be added or replaced while a meeting runs. A voice command is no longer a UI action. It is speech that a plugin reacts to. State is sent whole on every change, so a plugin keeps long lists short. Everyone sees the same state; private views cover browsing alone. Tools that are not UIs, such as the Old UI adapter and the data flow view, can still read outputs through the kernel.
