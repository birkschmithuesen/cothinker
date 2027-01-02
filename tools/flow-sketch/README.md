# Flow sketch

Small browser tool for sketching data flow between plugins. Open `index.html`
directly from disk in Chrome or Edge; no build step, no network.

- Document format: `SCHEMA.md`
- Example: `examples/meeting.json` (copied into `example.js` for the Example menu item)

## Third-party files

| file | what | version | source | license |
|------|------|---------|--------|---------|
| `vendor/daisyui.css` | daisyUI component CSS (menus, buttons, tooltips, collapse, badges, modal, inputs) used for the tool's chrome only; the diagram has its own styles in `style.css` | 5.8.3 | https://cdn.jsdelivr.net/npm/daisyui@5.8.3/daisyui.css (npm package `daisyui`) | MIT, see `vendor/LICENSE-daisyui` |

daisyUI 5's standalone CSS contains the component classes without a Tailwind
build. Tailwind utility classes are not available; layout lives in `style.css`.
