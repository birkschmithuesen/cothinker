# Private views let one person browse alone

A plugin may declare private views, each with typed parameters and typed data. An open UI asks for a view, such as page 3 of a search, the plugin answers, and the kernel passes the answer to that UI only. State stays shared and is still sent whole. Without this, one person paging through a large knowledge base would move everyone's screen, because a plugin node has one state. The kernel tracks which connection asked and never looks inside the data.

## Considered Options

- **Every person's page inside shared state.** Rejected. Everyone would receive everyone's pages, and state would grow with each person towards its size limit.
- **The kernel trims state per person.** Rejected. The kernel would have to understand state, which it otherwise only checks and passes on.
- **The plugin writes all its data as an asset and each browser searches it.** Rejected as the general answer. Every viewer would download everything again after each change.

## Consequences

The browser keeps the parameters and asks again after a dropped connection or a plugin restart. Scroll position and selection stay in the browser and need no private view. A plugin that offers private views must handle several at once. They are part of the contract now and are built when the first plugin needs them.
