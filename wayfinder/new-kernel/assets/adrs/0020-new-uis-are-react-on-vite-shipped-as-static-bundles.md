# New UIs are React and TypeScript on Vite, shipped as static bundles

New UIs are built with React and TypeScript on Vite and shipped as static bundles. A UI per plugin needs no Node server and no server rendering. The kernel's web server serves the bundles, so there is one address and no second host. Each UI ships its own copy of the design tokens, so a token change means rebuilding the UIs.

## Considered Options

- **Next.js.** Rejected for now. It wants to own the whole app, which fights a canvas that loads plugin UIs. It stays an option for a later app shell, such as a setup editor with sign-in.
