# Flow sketch document format

One sketch is one JSON file. The browser tool (`index.html`) reads and writes it;
anyone else (a person in an editor, an AI assistant) can write it too. When the
file is open in the tool, it reloads within 2 s after the file changes on disk.

Example: `examples/meeting.json`.

## Top level

```json
{
  "format": "flow-sketch",
  "version": 1,
  "title": "One meeting",
  "nodes": [ ... ],
  "arrows": [ ... ]
}
```

| key       | type   | required | meaning                                   |
|-----------|--------|----------|-------------------------------------------|
| `format`  | string | no       | always `"flow-sketch"`                    |
| `version` | number | no       | always `1`                                |
| `title`   | string | no       | shown in the title field                  |
| `nodes`   | array  | yes      | components, drawn in list order (see "Drawing order") |
| `arrows`  | array  | no       | links between components                  |

Old spellings still load: `edges` is read as `arrows`, kind `"hook"` as `"wire"`; saving always writes the new ones.

Unknown keys are kept as they are on nodes; unknown node types are dropped on load.

## Coordinates

- Pixels, origin top left, x to the right, y downwards.
- `x`, `y` are the **top-left corner** of the component. Exception: a `rail` has
  `x` = left end and `y` = the line itself.
- The tool snaps to a 10 px grid; use multiples of 10.
- Negative coordinates are allowed; the canvas grows to fit.

## Nodes

Every node has:

| key     | type   | required | meaning                                              |
|---------|--------|----------|------------------------------------------------------|
| `id`    | string | yes      | unique among all nodes and arrows; arrows refer to it |
| `type`  | string | yes      | one of the types below                               |
| `x`,`y` | number | yes      | position (see above)                                 |
| `label` | string | no       | the visible text                                     |

Type-specific keys:

| type     | looks like                               | keys                                                                 | size |
|----------|------------------------------------------|----------------------------------------------------------------------|------|
| `plugin` | card; input ovals on top, output ovals below | `w`, `inputs` (array of strings), `outputs` (array of strings), `icon` | height fixed 64; `w` grows to fit title and ovals |
| `data`   | document with folded corner              | `w`, `h`, `icon`                                                     | default 180 × 60 |
| `store`  | cylinder holding a list of files         | `w`, `files` (array of strings; `""` = empty placeholder file)       | height follows the file count |
| `person` | oval with a person icon                  | –                                                                    | auto |
| `block`  | grey card, internals hidden (e.g. "speech layer") | `w`, `h`, `icon`                                            | default 200 × 60 |
| `band`   | layer: dashed outline, label on the left | `w`, `h`, `tint`: `"system"` or `"world"` (outside world)            | required `w`,`h` |
| `group`  | white rounded box with a title           | `w`, `h`. A label `"A — B"` shows A as title and "— B" lighter       | required `w`,`h` |
| `rail`   | horizontal shared-input bus              | `w`                                                                  | the drawn line also stretches to reach every arrow on it |
| `note`   | free text, no frame                      | `label` may contain `\n`                                             | auto |

`icon` (optional): `mic`, `lines`, `book`, `sum`, `todo`, `send`, `chat`, `person`, `db`, `gear`.

### Contracts (plugin inputs and outputs)

- `inputs` are the plugin's input contracts, drawn as white ovals on the top edge.
- `outputs` are the output contracts, drawn as blue ovals on the bottom edge.
- Each is a plain string: the contract name. Names must be unique within one
  side of one plugin. Order = left-to-right order of the ovals.
- Arrows refer to a contract by its name (see below). When renaming a contract,
  rename it in every arrow too (the tool does this automatically).

### Drawing order

Bands are drawn first, then groups, rails, arrows, and all other nodes on top.
Within one kind, earlier in `nodes` = further back. Put bands at the start.

### Moving containers

In the tool, dragging a band or group also moves every component lying fully
inside it. In JSON, move the contents yourself.

## Arrows

```json
{ "id": "e-1",
  "from": { "node": "gloss", "out": "glossary" },
  "to":   { "node": "sum", "in": "glossary" },
  "kind": "wire",
  "label": "reads" }
```

| key     | type   | required | meaning |
|---------|--------|----------|---------|
| `id`    | string | no       | unique; generated if missing |
| `from`  | object | yes      | `{ "node": id }`, plus `"out": name` to start at an output oval |
| `to`    | object | yes      | `{ "node": id }`, plus `"in": name` to end at an input oval |
| `kind`  | string | no       | `"wire"` (default), `"side-effect"`, `"save"` |
| `label` | string | no       | short verb or tool name, drawn beside the line |

Endpoint rules:

- Plugin to plugin data flow: `from.out` → `to.in` (output oval to input oval).
- Without `in`/`out` the line attaches to the component's side that faces the other end.
- `from` a `rail`: the line drops from the rail straight to the target.
- `to` a `rail`: feeds the rail (no arrowhead).
- `to.out` (into an output) or `from.in` are allowed but flagged in the checks.

Kinds:

| kind          | drawn as                                  | typical use |
|---------------|-------------------------------------------|-------------|
| `wire`        | thin solid line with arrow; gold from a rail, green from a store | output → input, data → plugin |
| `side-effect` | dashed grey line                          | a plugin acts on the outside world, label = the tool ("Messenger") |
| `save`        | thick green line, leaves the source on its right side and enters the target from the right | writing results back to a store; label "Save" |

Several arrows from the same source with the same kind share their first run and
fork; a repeated label on such siblings is drawn once.

Lines are routed automatically (right angles, rounded corners, around cards).
Arrows carry no coordinates.

### Straight lines

- Oval centres sit on the 10 px grid relative to the card's `x`. A card placed
  on the grid (x a multiple of 10) therefore has all its ovals on the grid, and
  an output and an input with the same x give one straight vertical line.
- An end without a contract (data, store, person, block, plugin body) slides
  along its side to meet the other end, so a box above or below an oval or
  another box gives a straight line whenever their spans overlap.
- In the tool, dragging a part pulls it up to 12 px sideways so a linked oval
  lines up (pink guide line). Hold Alt while moving to turn this off. The
  resulting `x` may then be off the grid; that is fine.

## Checks (warnings, never blocking)

- input oval with no incoming arrow
- two or more arrows into one input
- arrow ending at an output, or starting at an input
- arrow naming a contract that does not exist, or a missing node
- a plugin-loop (cycle of `wire` arrows)

## Minimal example

```json
{
  "title": "Two plugins",
  "nodes": [
    { "id": "in", "type": "data", "x": 40, "y": 40, "label": "audio" },
    { "id": "a", "type": "plugin", "x": 40, "y": 160, "label": "transcriber",
      "inputs": ["audio"], "outputs": ["text"] },
    { "id": "b", "type": "plugin", "x": 40, "y": 300, "label": "summary",
      "inputs": ["text"], "outputs": ["summary"] }
  ],
  "arrows": [
    { "from": { "node": "in" }, "to": { "node": "a", "in": "audio" } },
    { "from": { "node": "a", "out": "text" }, "to": { "node": "b", "in": "text" } }
  ]
}
```

## Notes for writing sketches by hand or by an AI

- Keep 40+ px vertical space between a plugin and the plugin it is wired into, so
  the ovals (11 px above and below the card) and the line have room.
- Plugin cards are 64 px high; with ovals they occupy `y - 11` to `y + 75`.
- Write the whole file at once (not partial writes); the tool ignores a file
  that is not valid JSON and shows the parse error until it is fixed.
- `example.js` is a copy of `examples/meeting.json` used by the "Example"
  button (a page opened from disk cannot read neighbouring files). Regenerate it
  after changing the example:
  `{ printf 'window.FLOW_SKETCH_EXAMPLE = '; cat examples/meeting.json; printf ';\n'; } > example.js`
