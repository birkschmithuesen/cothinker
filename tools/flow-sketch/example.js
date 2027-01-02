/* Built-in copy of examples/meeting.json (file:// pages cannot fetch local files). */
window.FLOW_SKETCH_EXAMPLE = {
  "format": "flow-sketch",
  "version": 1,
  "title": "One meeting: inputs, plugins, results, outside world",
  "nodes": [
    { "id": "band-world-top", "type": "band", "x": 20, "y": 20, "w": 1180, "h": 100, "label": "outside world", "tint": "world" },
    { "id": "band-inputs", "type": "band", "x": 20, "y": 130, "w": 1180, "h": 190, "label": "inputs", "tint": "system" },
    { "id": "band-plugins", "type": "band", "x": 20, "y": 330, "w": 1180, "h": 570, "label": "plugins", "tint": "system" },
    { "id": "band-results", "type": "band", "x": 20, "y": 910, "w": 1180, "h": 130, "label": "results", "tint": "system" },
    { "id": "band-world-bottom", "type": "band", "x": 20, "y": 1050, "w": 1180, "h": 150, "label": "outside world", "tint": "world" },

    { "id": "kernel", "type": "group", "x": 110, "y": 345, "w": 1070, "h": 540, "label": "One meeting — kernel carries every wire" },

    { "id": "speech", "type": "block", "x": 460, "y": 40, "w": 200, "h": 60, "label": "speech layer", "icon": "mic" },
    { "id": "transcript", "type": "data", "x": 460, "y": 170, "w": 200, "h": 60, "label": "transcript", "icon": "lines" },
    { "id": "store", "type": "store", "x": 720, "y": 140, "w": 220, "label": "persistent data", "files": ["glossary file", "", ""] },

    { "id": "rail-transcript", "type": "rail", "x": 300, "y": 410, "w": 600, "label": "transcript" },

    { "id": "gloss", "type": "plugin", "x": 600, "y": 480, "w": 280, "label": "glossary", "icon": "book",
      "inputs": ["transcript", "glossary file"], "outputs": ["glossary"] },
    { "id": "sum", "type": "plugin", "x": 170, "y": 630, "w": 280, "label": "summary", "icon": "sum",
      "inputs": ["transcript", "glossary"], "outputs": ["summary"] },
    { "id": "todo", "type": "plugin", "x": 760, "y": 630, "w": 280, "label": "to-do", "icon": "todo",
      "inputs": ["glossary", "transcript"], "outputs": ["to-dos"] },
    { "id": "dist", "type": "plugin", "x": 760, "y": 780, "w": 280, "label": "task distributor", "icon": "send",
      "inputs": ["to-dos"], "outputs": [] },

    { "id": "r-sum", "type": "data", "x": 210, "y": 945, "w": 200, "h": 60, "label": "summary", "icon": "sum" },
    { "id": "r-todo", "type": "data", "x": 540, "y": 945, "w": 200, "h": 60, "label": "to-do list", "icon": "todo" },

    { "id": "p1", "type": "person", "x": 700, "y": 1110, "label": "person" },
    { "id": "p2", "type": "person", "x": 850, "y": 1110, "label": "person" },
    { "id": "p3", "type": "person", "x": 1000, "y": 1110, "label": "person" }
  ],
  "arrows": [
    { "id": "a-writes", "from": { "node": "speech" }, "to": { "node": "transcript" }, "kind": "wire", "label": "writes" },
    { "id": "a-feed", "from": { "node": "transcript" }, "to": { "node": "rail-transcript" }, "kind": "wire" },
    { "id": "a-rail-gloss", "from": { "node": "rail-transcript" }, "to": { "node": "gloss", "in": "transcript" }, "kind": "wire" },
    { "id": "a-rail-sum", "from": { "node": "rail-transcript" }, "to": { "node": "sum", "in": "transcript" }, "kind": "wire" },
    { "id": "a-rail-todo", "from": { "node": "rail-transcript" }, "to": { "node": "todo", "in": "transcript" }, "kind": "wire" },
    { "id": "a-reads", "from": { "node": "store" }, "to": { "node": "gloss", "in": "glossary file" }, "kind": "wire", "label": "reads" },
    { "id": "a-gloss-sum", "from": { "node": "gloss", "out": "glossary" }, "to": { "node": "sum", "in": "glossary" }, "kind": "wire" },
    { "id": "a-gloss-todo", "from": { "node": "gloss", "out": "glossary" }, "to": { "node": "todo", "in": "glossary" }, "kind": "wire" },
    { "id": "a-sum-result", "from": { "node": "sum", "out": "summary" }, "to": { "node": "r-sum" }, "kind": "wire" },
    { "id": "a-todo-dist", "from": { "node": "todo", "out": "to-dos" }, "to": { "node": "dist", "in": "to-dos" }, "kind": "wire" },
    { "id": "a-todo-result", "from": { "node": "todo", "out": "to-dos" }, "to": { "node": "r-todo" }, "kind": "wire" },
    { "id": "a-msg-1", "from": { "node": "dist" }, "to": { "node": "p1" }, "kind": "side-effect", "label": "Messenger" },
    { "id": "a-msg-2", "from": { "node": "dist" }, "to": { "node": "p2" }, "kind": "side-effect", "label": "Messenger" },
    { "id": "a-msg-3", "from": { "node": "dist" }, "to": { "node": "p3" }, "kind": "side-effect", "label": "Messenger" },
    { "id": "a-save", "from": { "node": "band-results" }, "to": { "node": "store" }, "kind": "save", "label": "Save" }
  ]
}
;
