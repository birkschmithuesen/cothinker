/* Flow sketch: one JSON document, rendered as an editable SVG. See SCHEMA.md. */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var GRID = 10, CARD_H = 64, OVAL_H = 22, STUB = 16, PAD = 8, GAP = 12;
  var FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
  var LS_KEY = "flow-sketch:doc";
  var TYPES = ["plugin", "data", "store", "person", "block", "band", "group", "rail", "note"];
  var KINDS = ["wire", "side-effect", "save"];
  var KIND_NAME = { wire: "wire", "side-effect": "side effect", save: "save" };
  var TYPE_NAME = { plugin: "Plugin", data: "Data", store: "Store", person: "Person", block: "Block",
    band: "Layer", group: "Box", rail: "Rail", note: "Note" };
  var ICON = {
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
    lines: '<path d="M5 6h14M5 10h14M5 14h10M5 18h7"/>',
    book: '<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5zM20 5.5A1.5 1.5 0 0 0 18.5 4H13v16h5.5a1.5 1.5 0 0 0 1.5-1.5z"/>',
    sum: '<path d="M5 5h14M5 9.5h14M5 14h14M5 18.5h8"/>',
    todo: '<path d="M4 6.5l1.6 1.6L8.5 5M4 12.5l1.6 1.6 2.9-3.1M4 18.5l1.6 1.6 2.9-3.1M11.5 7h8.5M11.5 13h8.5M11.5 19h6"/>',
    send: '<path d="M20.5 3.5L10 14M20.5 3.5L14 20.5l-4-6.5-6.5-4z"/>',
    chat: '<path d="M4.5 6.5A2.5 2.5 0 0 1 7 4h10a2.5 2.5 0 0 1 2.5 2.5v7A2.5 2.5 0 0 1 17 16h-6.5L6 20v-4A1.5 1.5 0 0 1 4.5 14.5z"/>',
    person: '<circle cx="12" cy="8" r="3.6"/><path d="M5 20a7 7 0 0 1 14 0"/>',
    db: '<ellipse cx="12" cy="6" rx="7" ry="2.6"/><path d="M5 6v12c0 1.4 3.1 2.6 7 2.6s7-1.2 7-2.6V6M5 12c0 1.4 3.1 2.6 7 2.6s7-1.2 7-2.6"/>',
    gear: '<circle cx="12" cy="12" r="3.2"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>'
  };

  // ---------- dom refs ----------
  var svg = document.getElementById("g");
  var wrap = document.getElementById("wrap");
  var bgRect = document.getElementById("bg");
  var L = {};
  ["bands", "groups", "rails", "arrows", "nodes", "labels", "over"].forEach(function (k) { L[k] = document.getElementById("L-" + k); });
  var $ = function (id) { return document.getElementById(id); };

  // ---------- state ----------
  var doc = null;
  var sel = null;          // {kind:"node",id} | {kind:"arrow",id} | {kind:"port",id,side,name}
  var drag = null;
  var zoom = 1;
  var hist = [], hix = -1;
  var linkKind = "wire";
  var G = {};              // geometry by node id
  var byId = {};
  var vb = { x: 0, y: 0, w: 1000, h: 700 };
  var lastTap = { key: null, t: 0 };
  var editor = null;

  // ---------- helpers ----------
  function el(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    if (attrs) for (var k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function txt(parent, cls, x, y, s, attrs) {
    var t = el("text", Object.assign({ "class": cls, x: x, y: y }, attrs || {}), parent);
    t.textContent = s;
    return t;
  }
  function icon(parent, name, x, y, size) {
    if (!ICON[name]) return null;
    var g = el("g", { "class": "ico", transform: "translate(" + x + "," + y + ") scale(" + (size / 24) + ")" }, parent);
    g.innerHTML = ICON[name];
    return g;
  }
  var mctx = document.createElement("canvas").getContext("2d");
  function tw(s, size, weight) { mctx.font = (weight || 400) + " " + size + "px " + FONT; return mctx.measureText(s || "").width; }
  function snap(v) { return Math.round(v / GRID) * GRID; }
  function f(p) { return (+p[0]).toFixed(1) + " " + (+p[1]).toFixed(1); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function uid(prefix) {
    var i = 1, ids = {};
    doc.nodes.forEach(function (n) { ids[n.id] = 1; });
    doc.arrows.forEach(function (e) { ids[e.id] = 1; });
    while (ids[prefix + "-" + i]) i++;
    return prefix + "-" + i;
  }
  function uniqueName(list, base) {
    if (list.indexOf(base) < 0) return base;
    var i = 2;
    while (list.indexOf(base + " " + i) >= 0) i++;
    return base + " " + i;
  }
  function portSide(ref) { return ref.in != null ? "in" : ref.out != null ? "out" : null; }
  function portName(ref) { return ref.in != null ? ref.in : ref.out; }

  // ---------- document normalisation ----------
  function normalize(d) {
    if (!d || typeof d !== "object" || !Array.isArray(d.nodes)) throw new Error("not a flow sketch (missing \"nodes\" list)");
    var out = { format: "flow-sketch", version: 1, title: String(d.title || "Untitled sketch"), nodes: [], arrows: [] };
    var seen = {};
    function freshId(base) { var i = 1, id = base; while (seen[id]) id = base + "-" + (++i); seen[id] = 1; return id; }
    d.nodes.forEach(function (n, i) {
      if (!n || TYPES.indexOf(n.type) < 0) return;
      var m = clone(n);
      m.id = freshId(String(n.id || n.type + "-" + (i + 1)));
      m.x = +n.x || 0; m.y = +n.y || 0;
      if (n.w != null) m.w = +n.w; if (n.h != null) m.h = +n.h;
      m.label = n.label == null ? "" : String(n.label);
      if (m.type === "plugin") {
        m.inputs = (n.inputs || []).map(function (p) { return String(p && typeof p === "object" ? p.name : p); });
        m.outputs = (n.outputs || []).map(function (p) { return String(p && typeof p === "object" ? p.name : p); });
      }
      if (m.type === "store") m.files = (n.files || []).map(function (p) { return p == null ? "" : String(p && typeof p === "object" ? p.name || "" : p); });
      if (m.type === "band") m.tint = n.tint === "world" ? "world" : "system";
      out.nodes.push(m);
    });
    // "edges" and kind "hook" are old spellings of "arrows" and "wire"; saving writes the new ones
    (d.arrows || d.edges || []).forEach(function (e, i) {
      if (!e || !e.from || !e.to) return;
      var m = { id: freshId(String(e.id || "a-" + (i + 1))), from: { node: String(e.from.node) }, to: { node: String(e.to.node) },
        kind: KINDS.indexOf(e.kind) >= 0 ? e.kind : "wire" };
      if (e.from.out != null) m.from.out = String(e.from.out); else if (e.from.in != null) m.from.in = String(e.from.in);
      if (e.to.in != null) m.to.in = String(e.to.in); else if (e.to.out != null) m.to.out = String(e.to.out);
      if (e.label) m.label = String(e.label);
      out.arrows.push(m);
    });
    return out;
  }
  function emptyDoc() { return { format: "flow-sketch", version: 1, title: "Untitled sketch", nodes: [], arrows: [] }; }

  // ---------- geometry ----------
  function geom(n) {
    var g = { x: n.x, y: n.y, w: n.w || 0, h: n.h || 0, type: n.type };
    var labW = tw(n.label, 14, 600);
    if (n.type === "plugin") {
      var mk = function (name) { return { name: name, w: Math.max(40, Math.ceil(tw(name || " ", 11, 600)) + 22) }; };
      g.ins = n.inputs.map(mk); g.outs = n.outputs.map(mk);
      var sum = function (l) { return l.reduce(function (s, p) { return s + p.w; }, 0) + 12 * Math.max(0, l.length - 1); };
      var minW = Math.max(sum(g.ins) + 28, sum(g.outs) + 28, labW + (n.icon ? 54 : 24) + 26, 120);
      g.w = Math.max(n.w || 0, minW); g.h = CARD_H;
      [g.ins, g.outs].forEach(function (l) {
        var x = (g.w - sum(l)) / 2;
        // oval centres sit on the 10 px grid (relative to the card), so ports of grid-placed cards can line up exactly
        l.forEach(function (p) { p.cx = Math.round((x + p.w / 2) / GRID) * GRID; p.x = p.cx - p.w / 2; x += p.w + 12; });
      });
      g.bb = { x: g.x, y: g.y - (g.ins.length ? OVAL_H / 2 : 0), w: g.w, h: g.h + (g.ins.length ? OVAL_H / 2 : 0) + (g.outs.length ? OVAL_H / 2 : 0) };
    } else if (n.type === "data" || n.type === "block") {
      g.w = Math.max(n.w || 180, labW + (n.icon ? 54 : 24) + 22); g.h = Math.max(n.h || 60, 40);
    } else if (n.type === "person") {
      g.w = Math.ceil(labW) + 58; g.h = 44;
    } else if (n.type === "store") {
      var fw = 0; (n.files || []).forEach(function (s) { fw = Math.max(fw, tw(s, 11.5, 400)); });
      g.w = Math.max(n.w || 200, labW + 70, fw + 80); g.h = 58 + n.files.length * 32 + 6;
    } else if (n.type === "band" || n.type === "group") {
      g.w = Math.max(n.w || 400, 120); g.h = Math.max(n.h || 120, 50);
    } else if (n.type === "rail") {
      g.w = Math.max(n.w || 200, 40); g.h = 0;
      g.bb = { x: g.x, y: g.y - 9, w: g.w, h: 18 };
    } else if (n.type === "note") {
      var lines = (n.label || " ").split("\n"); var mw = 0;
      lines.forEach(function (s) { mw = Math.max(mw, tw(s, 13, 400)); });
      g.lines = lines; g.w = Math.ceil(mw) + 8; g.h = lines.length * 18 + 6;
    }
    if (!g.bb) g.bb = { x: g.x, y: g.y, w: g.w, h: g.h };
    return g;
  }
  function computeGeom() {
    G = {}; byId = {};
    doc.nodes.forEach(function (n) { byId[n.id] = n; G[n.id] = geom(n); });
  }
  function center(g) { return [g.x + g.w / 2, g.y + g.h / 2]; }

  // ---------- anchors ----------
  function portAnchor(n, g, ref, role) {
    var side = portSide(ref), name = portName(ref);
    if (n.type !== "plugin" || !side) return null;
    var list = side === "in" ? g.ins : g.outs, p = null;
    for (var i = 0; i < list.length; i++) if (list[i].name === name) p = list[i];
    if (!p) return null;
    if (side === "in") return { p: [g.x + p.cx, g.y - OVAL_H / 2], d: role === "dst" ? [0, 1] : [0, -1], fixed: true };
    return { p: [g.x + p.cx, g.y + g.h + OVAL_H / 2], d: role === "src" ? [0, 1] : [0, -1], fixed: true };
  }
  function sideAnchor(g, side, role) {
    var b = g.bb, cx = b.x + b.w / 2, cy = b.y + b.h / 2, s = role === "src" ? 1 : -1;
    if (g.type === "plugin" && (side === "top" || side === "bottom")) b = { x: g.x, y: g.y, w: g.w, h: g.h };
    if (side === "right") return { p: [b.x + b.w, cy], d: [s, 0] };
    if (side === "left") return { p: [b.x, cy], d: [-s, 0] };
    var x = cx;
    if (g.type === "plugin") {
      var list = side === "top" ? g.ins : g.outs;
      if (list.length) {
        var last = list[list.length - 1];
        x = g.x + Math.min(g.w - 14, last.x + last.w + 18);
      }
    }
    if (side === "top") return { p: [x, b.y], d: [0, -s] };
    return { p: [x, b.y + b.h], d: [0, s] };
  }
  function autoAnchor(g, other, role) {
    var b = g.bb, side;
    if (other[1] > b.y + b.h) side = "bottom";
    else if (other[1] < b.y) side = "top";
    else side = other[0] > b.x + b.w / 2 ? "right" : "left";
    return sideAnchor(g, side, role);
  }
  function railAnchor(g, other, role) {
    var y = g.y, below = other[1] > y;
    if (role === "src") return { p: [other[0], y], d: below ? [0, 1] : [0, -1], rail: true };
    return { p: [other[0], y], d: below ? [0, -1] : [0, 1], rail: true };
  }
  function ends(e) {
    var fn = byId[e.from.node], tn = byId[e.to.node];
    if (!fn || !tn || fn === tn) return null;
    var fg = G[fn.id], tg = G[tn.id], a = null, b = null;
    if (portSide(e.from)) a = portAnchor(fn, fg, e.from, "src");
    if (portSide(e.to)) b = portAnchor(tn, tg, e.to, "dst");
    if (e.kind === "save") {
      if (!a && fn.type !== "rail") a = sideAnchor(fg, "right", "src");
      if (!b && tn.type !== "rail") b = sideAnchor(tg, "right", "dst");
    }
    if (fn.type === "rail" && tn.type === "rail") {
      if (!a) a = { p: [fg.x + fg.w / 2, fg.y], d: tg.y > fg.y ? [0, 1] : [0, -1] };
    }
    var freeA = !a && fn.type !== "rail", freeB = !b && tn.type !== "rail";
    if (freeA) a = autoAnchor(fg, b ? b.p : center(tg), "src");
    if (freeB) b = autoAnchor(tg, a ? a.p : center(fg), "dst");
    // free attachment points slide along their side to meet the other end: straight line when the shapes overlap
    if (freeA && freeB) {
      var ra = slideRange(fg, a), rb = slideRange(tg, b);
      if (ra && rb && a.d[0] === b.d[0] && a.d[1] === b.d[1]) {
        var lo = Math.max(ra[0], rb[0]), hi = Math.min(ra[1], rb[1]);
        if (lo <= hi) {
          var axis = a.d[0] === 0 ? 0 : 1, v = Math.min(hi, Math.max(lo, (a.p[axis] + b.p[axis]) / 2));
          a.p[axis] = v; b.p[axis] = v;
        }
      }
    } else if (freeA && b) slideTo(fg, a, b);
    else if (freeB && a) slideTo(tg, b, a);
    if (!a) a = railAnchor(fg, b.p, "src");
    if (!b) b = railAnchor(tg, a.p, "dst");
    return { a: a, b: b, fn: fn, tn: tn };
  }
  function slideRange(g, anc) {
    var b = g.bb, vert = anc.d[0] === 0;
    if (g.type === "plugin" && vert) {
      var list = anc.p[1] <= g.y + 1 ? g.ins : g.outs;
      if (list.length) return null;           // ovals live on that edge
      b = { x: g.x, y: g.y, w: g.w, h: g.h };
    }
    var m = g.type === "person" ? 18 : 12;
    return vert ? [b.x + m, b.x + b.w - m] : [b.y + Math.min(m, b.h / 2), b.y + b.h - Math.min(m, b.h / 2)];
  }
  function slideTo(g, anc, other) {
    if (anc.d[0] !== other.d[0] || anc.d[1] !== other.d[1]) return;
    var r = slideRange(g, anc); if (!r) return;
    var axis = anc.d[0] === 0 ? 0 : 1, v = other.p[axis];
    if (v >= r[0] && v <= r[1]) anc.p[axis] = v;
  }

  // ---------- orthogonal routing ----------
  var OBST = ["plugin", "data", "store", "person", "block", "note"];
  function obstacles() {
    var list = [];
    doc.nodes.forEach(function (n) {
      if (OBST.indexOf(n.type) < 0) return;
      var b = G[n.id].bb;
      list.push({ l: b.x - PAD, r: b.x + b.w + PAD, t: b.y - PAD, b: b.y + b.h + PAD });
    });
    return list;
  }
  function segHits(a, b, obs) {
    var l = Math.min(a[0], b[0]), r = Math.max(a[0], b[0]), t = Math.min(a[1], b[1]), bt = Math.max(a[1], b[1]), n = 0;
    for (var j = 0; j < obs.length; j++) {
      var o = obs[j];
      if (l < o.r && r > o.l && t < o.b && bt > o.t) n++;
    }
    return n;
  }
  function overlapPenalty(a, b, used, src) {
    var pen = 0, vert = Math.abs(a[0] - b[0]) < 0.1;
    for (var i = 0; i < used.length; i++) {
      var u = used[i];
      if (u.src === src || u.vert !== vert) continue;
      if (vert ? Math.abs(u.c - a[0]) > 3 : Math.abs(u.c - a[1]) > 3) continue;
      var lo = vert ? Math.min(a[1], b[1]) : Math.min(a[0], b[0]), hi = vert ? Math.max(a[1], b[1]) : Math.max(a[0], b[0]);
      var ov = Math.min(hi, u.hi) - Math.max(lo, u.lo);
      if (ov > 4) pen += 150 + ov * 2;
    }
    return pen;
  }
  function addUsed(q, used, src) {
    for (var i = 1; i < q.length; i++) {
      var a = q[i - 1], b = q[i], vert = Math.abs(a[0] - b[0]) < 0.1;
      used.push({ src: src, vert: vert, c: vert ? a[0] : a[1], lo: vert ? Math.min(a[1], b[1]) : Math.min(a[0], b[0]), hi: vert ? Math.max(a[1], b[1]) : Math.max(a[0], b[0]) });
    }
  }
  function cost(pts, obs, used, src) {
    // pts[0]->pts[1] and the last segment are the stubs on the shapes themselves: not checked
    var len = 0, hits = 0, bends = 0, back = 0;
    for (var i = 1; i < pts.length; i++) {
      var a = pts[i - 1], b = pts[i];
      len += Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
      if (i > 1 && i < pts.length - 1) { hits += segHits(a, b, obs); if (used) len += overlapPenalty(a, b, used, src); }
    }
    var q = simplify(pts);
    bends = q.length - 2;
    // turning back against the stub direction
    for (var k = 2; k < pts.length; k++) {
      var d1 = [Math.sign(pts[k - 1][0] - pts[k - 2][0]), Math.sign(pts[k - 1][1] - pts[k - 2][1])];
      var d2 = [Math.sign(pts[k][0] - pts[k - 1][0]), Math.sign(pts[k][1] - pts[k - 1][1])];
      if ((d1[0] || d1[1]) && (d2[0] || d2[1]) && d1[0] === -d2[0] && d1[1] === -d2[1]) back++;
    }
    return { c: len + bends * 28 + hits * 3000 + back * 400, hits: hits, pts: q };
  }
  function simplify(pts) {
    var q = [];
    pts.forEach(function (p) {
      var last = q[q.length - 1];
      if (last && Math.abs(last[0] - p[0]) < 0.1 && Math.abs(last[1] - p[1]) < 0.1) return;
      if (q.length >= 2) {
        var a = q[q.length - 2];
        if ((Math.abs(a[0] - last[0]) < 0.1 && Math.abs(last[0] - p[0]) < 0.1) || (Math.abs(a[1] - last[1]) < 0.1 && Math.abs(last[1] - p[1]) < 0.1)) {
          // collinear: only merge when it does not fold back
          var fold = (p[0] - last[0]) * (last[0] - a[0]) < 0 || (p[1] - last[1]) * (last[1] - a[1]) < 0;
          if (!fold) { q[q.length - 1] = p; return; }
        }
      }
      q.push(p);
    });
    return q;
  }
  function uniq(list) {
    var out = [];
    list.forEach(function (v) { v = Math.round(v); if (out.indexOf(v) < 0) out.push(v); });
    return out;
  }
  function route(a, b, obs, used, src) {
    var s1 = [a.p[0] + a.d[0] * STUB, a.p[1] + a.d[1] * STUB];
    var s2 = [b.p[0] - b.d[0] * STUB, b.p[1] - b.d[1] * STUB];
    var best = null;
    function tryPts(pts) { var c = cost(pts, obs, used, src); if (!best || c.c < best.c) best = c; }
    // straight
    if (a.d[0] === b.d[0] && a.d[1] === b.d[1]) {
      if (a.d[0] === 0 && Math.abs(a.p[0] - b.p[0]) < 0.5 && (b.p[1] - a.p[1]) * a.d[1] > 0) tryPts([a.p, s1, s2, b.p]);
      if (a.d[1] === 0 && Math.abs(a.p[1] - b.p[1]) < 0.5 && (b.p[0] - a.p[0]) * a.d[0] > 0) tryPts([a.p, s1, s2, b.p]);
      if (best && best.hits === 0) return best.pts;
    }
    var lo = [Math.min(s1[0], s2[0]) - 400, Math.min(s1[1], s2[1]) - 400], hi = [Math.max(s1[0], s2[0]) + 400, Math.max(s1[1], s2[1]) + 400];
    var near = obs.filter(function (o) { return o.r > lo[0] && o.l < hi[0] && o.b > lo[1] && o.t < hi[1]; });
    var ys = uniq([(s1[1] + s2[1]) / 2, s1[1], s2[1]].concat([].concat.apply([], near.map(function (o) { return [o.t - GAP, o.b + GAP]; }))));
    var xs = uniq([(s1[0] + s2[0]) / 2, s1[0], s2[0]].concat([].concat.apply([], near.map(function (o) { return [o.l - GAP, o.r + GAP]; }))));
    ys.forEach(function (y) { tryPts([a.p, s1, [s1[0], y], [s2[0], y], s2, b.p]); });
    xs.forEach(function (x) { tryPts([a.p, s1, [x, s1[1]], [x, s2[1]], s2, b.p]); });
    if (best.hits > 0) {
      var midx = (s1[0] + s2[0]) / 2;
      var y1s = ys.slice().sort(function (p, q) { return Math.abs(p - s1[1]) - Math.abs(q - s1[1]); }).slice(0, 7);
      var y2s = ys.slice().sort(function (p, q) { return Math.abs(p - s2[1]) - Math.abs(q - s2[1]); }).slice(0, 7);
      var xx = xs.slice().sort(function (p, q) { return Math.abs(p - midx) - Math.abs(q - midx); }).slice(0, 10);
      xx.forEach(function (x) { y1s.forEach(function (y1) { y2s.forEach(function (y2) {
        tryPts([a.p, s1, [s1[0], y1], [x, y1], [x, y2], [s2[0], y2], s2, b.p]);
      }); }); });
      var midy = (s1[1] + s2[1]) / 2;
      var x1s = xs.slice().sort(function (p, q) { return Math.abs(p - s1[0]) - Math.abs(q - s1[0]); }).slice(0, 7);
      var x2s = xs.slice().sort(function (p, q) { return Math.abs(p - s2[0]) - Math.abs(q - s2[0]); }).slice(0, 7);
      var yy = ys.slice().sort(function (p, q) { return Math.abs(p - midy) - Math.abs(q - midy); }).slice(0, 10);
      yy.forEach(function (y) { x1s.forEach(function (x1) { x2s.forEach(function (x2) {
        tryPts([a.p, s1, [x1, s1[1]], [x1, y], [x2, y], [x2, s2[1]], s2, b.p]);
      }); }); });
    }
    return best.pts;
  }
  function rpath(q) {
    var d = "M" + f(q[0]);
    for (var i = 1; i < q.length - 1; i++) {
      var a = q[i - 1], b = q[i], c = q[i + 1];
      var dab = Math.hypot(b[0] - a[0], b[1] - a[1]), dbc = Math.hypot(c[0] - b[0], c[1] - b[1]);
      var r = Math.min(7, dab / 2, dbc / 2);
      d += "L" + f([b[0] + (a[0] - b[0]) / dab * r, b[1] + (a[1] - b[1]) / dab * r]) +
           "Q" + f(b) + " " + f([b[0] + (c[0] - b[0]) / dbc * r, b[1] + (c[1] - b[1]) / dbc * r]);
    }
    return d + "L" + f(q[q.length - 1]);
  }
  function onPath(pt, pts) {
    for (var i = 1; i < pts.length; i++) {
      var a = pts[i - 1], b = pts[i];
      if (Math.abs(a[0] - b[0]) < 0.1 && Math.abs(pt[0] - a[0]) < 0.1 && pt[1] >= Math.min(a[1], b[1]) - 0.1 && pt[1] <= Math.max(a[1], b[1]) + 0.1) return true;
      if (Math.abs(a[1] - b[1]) < 0.1 && Math.abs(pt[1] - a[1]) < 0.1 && pt[0] >= Math.min(a[0], b[0]) - 0.1 && pt[0] <= Math.max(a[0], b[0]) + 0.1) return true;
    }
    return false;
  }
  function arrowStyle(e, fn, tn) {
    if (e.kind === "save") return "save";
    if (e.kind === "side-effect") return "side";
    if (tn.type === "rail") return "railfeed";
    if (fn.type === "rail") return "rail";
    if (fn.type === "store") return "read";
    return "wire";
  }

  // ---------- rendering ----------
  function clearL() { for (var k in L) while (L[k].firstChild) L[k].removeChild(L[k].firstChild); }
  function isSel(kind, id) { return sel && sel.kind === kind && sel.id === id; }
  function render() {
    computeGeom();
    clearL();
    var bounds = { l: 0, t: 0, r: 900, b: 600 };
    function grow(x0, y0, x1, y1) { bounds.l = Math.min(bounds.l, x0); bounds.t = Math.min(bounds.t, y0); bounds.r = Math.max(bounds.r, x1); bounds.b = Math.max(bounds.b, y1); }

    // bands, groups
    doc.nodes.forEach(function (n) {
      var g = G[n.id];
      grow(g.bb.x, g.bb.y, g.bb.x + g.bb.w, g.bb.y + g.bb.h);
      if (n.type === "band") {
        var gg = el("g", { "data-node": n.id }, L.bands);
        el("rect", { "class": "tint " + n.tint, x: g.x, y: g.y, width: g.w, height: g.h, rx: 16 }, gg);
        el("rect", { "class": "band", x: g.x, y: g.y, width: g.w, height: g.h, rx: 16 }, gg);
        el("rect", { "class": "hitline", x: g.x, y: g.y, width: g.w, height: g.h, rx: 16 }, gg);
        txt(gg, "layer", g.x + 16, g.y + 26, n.label || " ", { "data-ek": n.id + "|label" });
      } else if (n.type === "group") {
        var gr = el("g", { "data-node": n.id }, L.groups);
        el("rect", { "class": "boxrect", x: g.x, y: g.y, width: g.w, height: g.h, rx: 22 }, gr);
        el("rect", { "class": "hitline", x: g.x, y: g.y, width: g.w, height: g.h, rx: 22 }, gr);
        var parts = (n.label || " ").split(" — ");
        var tg = el("g", { "data-node": n.id }, L.labels);
        var t = txt(tg, "boxtitle", g.x + 28, g.y + 32, parts[0], { "data-ek": n.id + "|label" });
        if (parts.length > 1) { var ts = el("tspan", { "class": "kernel", dx: 10 }, t); ts.textContent = "— " + parts.slice(1).join(" — "); }
      }
    });

    // arrows
    var obs = obstacles();
    var railX = {};
    var routed = [], used = [];
    doc.arrows.forEach(function (e) {
      var en = ends(e);
      if (!en) return;
      var src = e.from.node + ">" + (portName(e.from) || "");
      var pts = route(en.a, en.b, obs, used, src);
      addUsed(pts, used, src);
      var st = arrowStyle(e, en.fn, en.tn);
      routed.push({ e: e, pts: pts, st: st, en: en });
      if (en.a.rail) (railX[en.fn.id] = railX[en.fn.id] || []).push(en.a.p[0]);
      if (en.b.rail) (railX[en.tn.id] = railX[en.tn.id] || []).push(en.b.p[0]);
      pts.forEach(function (p) { grow(p[0], p[1], p[0], p[1]); });
    });

    // rails
    doc.nodes.forEach(function (n) {
      if (n.type !== "rail") return;
      var g = G[n.id], xs = (railX[n.id] || []).concat([g.x, g.x + g.w]);
      var x0 = Math.min.apply(null, xs) - (railX[n.id] ? 6 : 0), x1 = Math.max.apply(null, xs) + (railX[n.id] ? 6 : 0);
      g.ext = [x0, x1];
      var rg = el("g", { "data-node": n.id }, L.rails);
      el("path", { "class": "railline", d: "M" + x0 + " " + g.y + "H" + x1 }, rg);
      el("path", { "class": "hitline", d: "M" + x0 + " " + g.y + "H" + x1 }, rg);
      txt(rg, "raillab", x0 + 2, g.y - 8, n.label || " ", { "data-ek": n.id + "|label" });
    });

    // draw arrows
    var labelSeen = {};
    var bySrc = {};
    routed.forEach(function (r) {
      var e = r.e, d = rpath(r.pts);
      var gE = el("g", { "data-arrow": e.id }, L.arrows);
      if (isSel("arrow", e.id)) el("path", { "class": "arrowsel", d: d }, gE);
      el("path", { "class": "halo", d: d }, gE);
      var p = el("path", { "class": "arrow " + r.st, d: d }, gE);
      if (r.st !== "railfeed") p.setAttribute("marker-end", "url(#arr-" + (r.st === "railfeed" ? "rail" : r.st) + ")");
      el("path", { "class": "arrowhit", d: d }, gE);
      if (r.en.a.rail) el("circle", { "class": "dot rail", cx: r.pts[0][0], cy: r.pts[0][1], r: 3.6 }, L.labels);
      if (r.en.b.rail) el("circle", { "class": "dot rail", cx: r.pts[r.pts.length - 1][0], cy: r.pts[r.pts.length - 1][1], r: 3.6 }, L.labels);
      var sk = e.from.node + ">" + (portName(e.from) || "") + ">" + e.kind;
      (bySrc[sk] = bySrc[sk] || []).push(r);
      var label = e.label || "";
      var lk = sk + ">" + label;
      if (label && labelSeen[lk]) return;
      labelSeen[lk] = 1;
      r.labelPos = labelPos(r.pts, label, e.kind);
      if (label) {
        var lp = r.labelPos;
        var t = txt(L.labels, "arrowlab" + (e.kind === "save" ? " save" : ""), lp[0], lp[1], label, { "data-arrow": e.id, "data-ek": "arrow|" + e.id, "text-anchor": lp[2] });
        grow(lp[0], lp[1] - 12, lp[0] + tw(label, 13, 600) + 4, lp[1]);
        if (!t) return;
      }
    });
    // junction dots where one source splits
    Object.keys(bySrc).forEach(function (k) {
      var list = bySrc[k];
      if (list.length < 2) return;
      list.forEach(function (r, i) {
        if (r.pts.length < 3) return;
        for (var m = 0; m < list.length; m++) {
          if (m !== i && onPath(r.pts[1], list[m].pts) && !(list[m].pts.length > 1 && Math.abs(list[m].pts[1][0] - r.pts[1][0]) < 0.1 && Math.abs(list[m].pts[1][1] - r.pts[1][1]) < 0.1 && m < i)) {
            el("circle", { "class": "dot " + (r.st === "railfeed" ? "rail" : r.st), cx: r.pts[1][0], cy: r.pts[1][1], r: 3.4 }, L.labels);
            return;
          }
        }
      });
    });

    // nodes
    doc.nodes.forEach(function (n) {
      if (n.type === "band" || n.type === "group" || n.type === "rail") return;
      drawNode(n, G[n.id]);
    });

    // selection overlay
    drawOverlay();

    // viewbox
    vb = { x: Math.min(0, bounds.l - 40), y: Math.min(0, bounds.t - 40) };
    vb.w = Math.max(bounds.r + 160, 900) - vb.x;
    vb.h = Math.max(bounds.b + 160, 600) - vb.y;
    svg.setAttribute("viewBox", vb.x + " " + vb.y + " " + vb.w + " " + vb.h);
    svg.setAttribute("width", Math.round(vb.w * zoom));
    svg.setAttribute("height", Math.round(vb.h * zoom));
    bgRect.setAttribute("x", vb.x); bgRect.setAttribute("y", vb.y);
    bgRect.setAttribute("width", vb.w); bgRect.setAttribute("height", vb.h);
    $("zoomval").textContent = Math.round(zoom * 100) + "%";
    renderChecks();
  }
  function labelPos(q, label, kind) {
    // beside the longest vertical run (to its right), else above the longest horizontal run
    var bestV = null, bestH = null;
    for (var i = 1; i < q.length; i++) {
      var a = q[i - 1], b = q[i], len = Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
      if (Math.abs(a[0] - b[0]) < 0.1) { if (!bestV || len > bestV.len) bestV = { a: a, b: b, len: len }; }
      else if (!bestH || len > bestH.len) bestH = { a: a, b: b, len: len };
    }
    if (bestV && (bestV.len >= 34 || !bestH || bestH.len < tw(label, 11, 400) + 16)) {
      return [bestV.a[0] + (kind === "save" ? 10 : 8), (bestV.a[1] + bestV.b[1]) / 2 + 4, "start"];
    }
    if (bestH) return [(bestH.a[0] + bestH.b[0]) / 2, bestH.a[1] - 7, "middle"];
    return [q[0][0] + 8, q[0][1], "start"];
  }

  function docPath(w, h) { var k = 14; return "M0 0H" + (w - k) + "L" + w + " " + k + "V" + h + "H0Z"; }
  function drawNode(n, g) {
    var gN = el("g", { "class": "node " + n.type, "data-node": n.id, transform: "translate(" + g.x + "," + g.y + ")" }, L.nodes);
    if (drag && drag.mode === "move" && drag.moved && drag.items.some(function (it) { return it.id === n.id; })) gN.classList.add("held");
    var w = g.w, h = g.h, lx;
    if (n.type === "plugin") {
      el("rect", { "class": "shape", x: 0, y: 0, width: w, height: h, rx: 10 }, gN);
      if (n.icon && ICON[n.icon]) {
        el("rect", { "class": "nbadge", x: 12, y: h / 2 - 15, width: 30, height: 30, rx: 8 }, gN);
        icon(gN, n.icon, 17, h / 2 - 10, 20);
        txt(gN, "lab", 54, h / 2 + 5, n.label, { "data-ek": n.id + "|label" });
      } else {
        txt(gN, "lab", w / 2, h / 2 + 5, n.label, { "data-ek": n.id + "|label", "text-anchor": "middle" });
      }
      [["in", g.ins, 0], ["out", g.outs, h]].forEach(function (s) {
        s[1].forEach(function (p, i) {
          var cls = "port " + s[0];
          if (sel && sel.kind === "port" && sel.id === n.id && sel.side === s[0] && sel.name === p.name) cls += " sel";
          if (drag && drag.mode === "link" && drag.hover && drag.hover.node === n.id && drag.hover.side === s[0] && drag.hover.name === p.name) cls += " hot";
          var pg = el("g", { "class": cls, "data-port": "1", "data-node": n.id, "data-side": s[0], "data-idx": i, transform: "translate(" + p.x + "," + (s[2] - OVAL_H / 2) + ")" }, gN);
          el("rect", { x: 0, y: 0, width: p.w, height: OVAL_H, rx: OVAL_H / 2 }, pg);
          txt(pg, "", p.w / 2, OVAL_H / 2 + 4, p.name, { "text-anchor": "middle", "data-ek": n.id + "|" + s[0] + ":" + i });
        });
      });
    } else if (n.type === "data") {
      el("path", { "class": "shape", d: docPath(w, h) }, gN);
      el("path", { "class": "fold", d: "M" + (w - 14) + " 0V14H" + w }, gN);
      lx = 16;
      if (n.icon && icon(gN, n.icon, 13, h / 2 - 10, 20)) lx = 44;
      txt(gN, "lab", lx, h / 2 + 5, n.label, { "data-ek": n.id + "|label" });
    } else if (n.type === "block") {
      el("rect", { "class": "shape", x: 0, y: 0, width: w, height: h, rx: 10 }, gN);
      lx = 16;
      if (n.icon && ICON[n.icon]) {
        el("rect", { "class": "nbadge", x: 12, y: h / 2 - 15, width: 30, height: 30, rx: 8 }, gN);
        icon(gN, n.icon, 17, h / 2 - 10, 20); lx = 54;
      }
      txt(gN, "lab", lx, h / 2 + 5, n.label, { "data-ek": n.id + "|label" });
    } else if (n.type === "person") {
      el("rect", { "class": "shape", x: 0, y: 0, width: w, height: h, rx: h / 2 }, gN);
      icon(gN, "person", 15, h / 2 - 10, 20);
      txt(gN, "lab", 42, h / 2 + 5, n.label, { "data-ek": n.id + "|label" });
    } else if (n.type === "store") {
      var ry = 12;
      el("path", { "class": "shape", d: "M0 " + ry + "A" + (w / 2) + " " + ry + " 0 0 1 " + w + " " + ry + "V" + (h - ry) + "A" + (w / 2) + " " + ry + " 0 0 1 0 " + (h - ry) + "Z" }, gN);
      el("ellipse", { "class": "rim", cx: w / 2, cy: ry, rx: w / 2, ry: ry }, gN);
      icon(gN, "db", 16, 30, 20);
      txt(gN, "lab", 44, 45, n.label, { "data-ek": n.id + "|label" });
      var cw = w - 40;
      n.files.forEach(function (name, i) {
        var cg = el("g", { transform: "translate(20," + (58 + i * 32) + ")", "data-file": i }, gN);
        el("path", { "class": "chip" + (name ? "" : " empty"), d: "M0 0H" + (cw - 9) + "L" + cw + " 9V26H0Z" }, cg);
        el("path", { "class": "fold", d: "M" + (cw - 9) + " 0V9H" + cw }, cg);
        txt(cg, "chiptext", 10, 17.5, name || " ", { "data-ek": n.id + "|file:" + i });
      });
    } else if (n.type === "note") {
      el("rect", { "class": "notehit", x: -4, y: -2, width: w + 8, height: h + 4, rx: 4 }, gN);
      var t = txt(gN, "notetext", 4, 0, "", { "data-ek": n.id + "|label" });
      g.lines.forEach(function (s, i) { var ts = el("tspan", { x: 4, y: 16 + i * 18 }, t); ts.textContent = s || " "; });
    }
    if (drag && drag.mode === "link" && drag.hover && drag.hover.node === n.id && !drag.hover.side) {
      el("rect", { "class": "hotbox", x: g.bb.x - g.x - 5, y: g.bb.y - g.y - 5, width: g.bb.w + 10, height: g.bb.h + 10, rx: 10 }, gN);
    }
  }
  function resizable(n) { return ["plugin", "data", "block", "store", "band", "group", "rail"].indexOf(n.type) >= 0; }
  function drawOverlay() {
    if (drag && drag.mode === "move" && drag.moved && drag.guides) drag.guides.forEach(function (gd) {
      var d = gd.axis === 0 ? "M" + gd.v + " " + (gd.from - 30) + "V" + (gd.to + 30) : "M" + (gd.from - 30) + " " + gd.v + "H" + (gd.to + 30);
      el("path", { "class": "guide", d: d }, L.over);
    });
    if (drag && drag.mode === "link") {
      el("path", { "class": "templine", d: "M" + f(drag.start) + "L" + f(drag.cur) }, L.over);
      if (drag.hover && byId[drag.hover.node] && (byId[drag.hover.node].type === "band" || byId[drag.hover.node].type === "group" || byId[drag.hover.node].type === "rail")) {
        var hb = G[drag.hover.node].bb;
        el("rect", { "class": "hotbox", x: hb.x - 4, y: hb.y - 4, width: hb.w + 8, height: hb.h + 8, rx: 16 }, L.over);
      }
    }
    if (!sel || sel.kind !== "node" || !byId[sel.id]) return;
    var n = byId[sel.id], g = G[n.id], b = g.bb;
    if (n.type === "rail" && g.ext) b = { x: g.ext[0], y: g.y - 9, w: g.ext[1] - g.ext[0], h: 18 };
    el("rect", { "class": "selbox", x: b.x - 6, y: b.y - 6, width: b.w + 12, height: b.h + 12, rx: 8 }, L.over);
    if (resizable(n)) {
      var rx = n.type === "rail" ? g.x + g.w : b.x + b.w + 6, ry = n.type === "rail" ? g.y : b.y + b.h + 6;
      el("rect", { "class": "handle resize", "data-handle": "resize", x: rx - 5, y: ry - 5, width: 10, height: 10, rx: 2 }, L.over);
    }
    var lx = b.x + b.w + 22, ly = b.y + b.h / 2;
    if (n.type === "band" || n.type === "group") { lx = b.x + b.w - 30; ly = b.y + 22; }
    if (n.type === "rail") { lx = b.x + b.w + 22; ly = g.y; }
    el("circle", { "class": "handle linkh", "data-handle": "link", cx: lx, cy: ly, r: 6 }, L.over).appendChild(titleEl("Drag to draw an arrow"));
    if (n.type === "plugin") {
      [["in", g.y, "+ input"], ["out", g.y + g.h, "+ output"]].forEach(function (s) {
        var w = tw(s[2], 10.5, 600) + 14;
        var ag = el("g", { "class": "addport", "data-handle": "add-" + s[0], transform: "translate(" + (g.x + g.w + 8) + "," + (s[1] - 9) + ")" }, L.over);
        el("rect", { x: 0, y: 0, width: w, height: 18, rx: 9 }, ag);
        txt(ag, "", w / 2, 12.5, s[2], { "text-anchor": "middle" });
      });
    }
  }
  function titleEl(s) { var t = document.createElementNS(NS, "title"); t.textContent = s; return t; }

  // ---------- checks ----------
  function computeChecks() {
    var out = [];
    var wireAdj = {};
    doc.arrows.forEach(function (e) {
      var fn = byId[e.from.node], tn = byId[e.to.node];
      if (!fn || !tn) { out.push({ msg: "Arrow “" + e.id + "” points to a missing part", sel: { kind: "arrow", id: e.id } }); return; }
      if (e.to.out != null) out.push({ msg: "Arrow ends at an output: " + tn.label + " → " + e.to.out, sel: { kind: "arrow", id: e.id } });
      if (e.from.in != null) out.push({ msg: "Arrow starts at an input: " + fn.label + " → " + e.from.in, sel: { kind: "arrow", id: e.id } });
      [["from", fn], ["to", tn]].forEach(function (s) {
        var ref = e[s[0]], side = portSide(ref);
        if (!side) return;
        var list = s[1].type === "plugin" ? (side === "in" ? s[1].inputs : s[1].outputs) : [];
        if (list.indexOf(portName(ref)) < 0) out.push({ msg: "Arrow uses a contract that does not exist: " + s[1].label + " “" + portName(ref) + "”", sel: { kind: "arrow", id: e.id } });
      });
      if (e.kind === "wire" && fn.type === "plugin" && tn.type === "plugin") (wireAdj[fn.id] = wireAdj[fn.id] || []).push(tn.id);
    });
    doc.nodes.forEach(function (n) {
      if (n.type !== "plugin") return;
      n.inputs.forEach(function (name) {
        var inc = doc.arrows.filter(function (e) { return e.to.node === n.id && e.to.in === name; });
        if (!inc.length) out.push({ msg: n.label + ": input “" + name + "” has no wire", sel: { kind: "port", id: n.id, side: "in", name: name } });
        if (inc.length > 1) out.push({ msg: n.label + ": " + inc.length + " wires into input “" + name + "”", sel: { kind: "port", id: n.id, side: "in", name: name } });
      });
    });
    // plugin-loops: cycles of wire arrows between plugins (a person or UI in between breaks it)
    var state = {}, stack = [], seenCycles = {};
    function dfs(v) {
      state[v] = 1; stack.push(v);
      (wireAdj[v] || []).forEach(function (w) {
        if (state[w] === 1) {
          var cyc = stack.slice(stack.indexOf(w));
          var key = cyc.slice().sort().join(",");
          if (!seenCycles[key]) {
            seenCycles[key] = 1;
            out.push({ msg: "Plugin-loop: " + cyc.concat([w]).map(function (id) { return byId[id].label || id; }).join(" → "), sel: { kind: "node", id: w } });
          }
        } else if (!state[w]) dfs(w);
      });
      stack.pop(); state[v] = 2;
    }
    Object.keys(wireAdj).forEach(function (v) { if (!state[v]) dfs(v); });
    return out;
  }
  function renderChecks() {
    var list = computeChecks(), ul = $("checks");
    ul.innerHTML = "";
    $("checkcount").textContent = list.length ? String(list.length) : "";
    $("checkcount").className = "badge badge-sm" + (list.length ? " badge-warning" : "");
    if (!list.length) { var li = document.createElement("li"); li.className = "ok"; li.textContent = "No warnings."; ul.appendChild(li); return; }
    list.forEach(function (c) {
      var li = document.createElement("li");
      li.textContent = c.msg;
      li.addEventListener("click", function () { sel = c.sel; render(); renderPanel(); scrollToSel(); });
      ul.appendChild(li);
    });
  }
  function scrollToSel() {
    var b = null;
    if (sel && (sel.kind === "node" || sel.kind === "port") && G[sel.id]) b = G[sel.id].bb;
    if (!b) return;
    wrap.scrollLeft = 150 + (b.x - vb.x) * zoom - wrap.clientWidth / 2 + b.w * zoom / 2;
    wrap.scrollTop = (b.y - vb.y) * zoom - wrap.clientHeight / 2 + b.h * zoom / 2;
  }

  // ---------- history ----------
  function commit(opts) {
    opts = opts || {};
    var s = JSON.stringify(doc);
    if (s === hist[hix]) { render(); renderPanel(); return; }
    hist = hist.slice(0, hix + 1);
    hist.push(s);
    if (hist.length > 300) hist.shift();
    hix = hist.length - 1;
    afterChange(opts);
  }
  function afterChange(opts) {
    if (sel && !selValid()) sel = null;
    try { localStorage.setItem(LS_KEY, JSON.stringify(doc)); } catch (err) { /* storage full or blocked */ }
    $("title").value = doc.title;
    render(); renderPanel(); updateButtons();
    if (!opts.fromFile) markDirty();
  }
  function selValid() {
    if (sel.kind === "arrow") return doc.arrows.some(function (e) { return e.id === sel.id; });
    var n = doc.nodes.filter(function (x) { return x.id === sel.id; })[0];
    if (!n) return false;
    if (sel.kind === "port") return (sel.side === "in" ? n.inputs : n.outputs).indexOf(sel.name) >= 0;
    return true;
  }
  function undo() { if (hix > 0) { hix--; doc = JSON.parse(hist[hix]); afterChange({}); } }
  function redo() { if (hix < hist.length - 1) { hix++; doc = JSON.parse(hist[hix]); afterChange({}); } }
  function updateButtons() { $("btn-undo").disabled = hix <= 0; $("btn-redo").disabled = hix >= hist.length - 1; }
  function loadDoc(d, opts) { doc = normalize(d); sel = null; commit(opts); }

  // ---------- mutations ----------
  function nodeById(id) { return doc.nodes.filter(function (n) { return n.id === id; })[0]; }
  function arrowById(id) { return doc.arrows.filter(function (e) { return e.id === id; })[0]; }
  function removeNode(id) {
    doc.nodes = doc.nodes.filter(function (n) { return n.id !== id; });
    doc.arrows = doc.arrows.filter(function (e) { return e.from.node !== id && e.to.node !== id; });
  }
  function refIs(ref, id, side, name) { return ref.node === id && portSide(ref) === side && portName(ref) === name; }
  function removePort(id, side, name) {
    var n = nodeById(id); if (!n) return;
    var list = side === "in" ? n.inputs : n.outputs;
    list.splice(list.indexOf(name), 1);
    doc.arrows = doc.arrows.filter(function (e) { return !refIs(e.from, id, side, name) && !refIs(e.to, id, side, name); });
  }
  function renamePort(id, side, oldName, newName) {
    var n = nodeById(id); if (!n) return null;
    var list = side === "in" ? n.inputs : n.outputs, i = list.indexOf(oldName);
    newName = newName.trim();
    if (i < 0 || !newName || newName === oldName) return oldName;
    newName = uniqueName(list.filter(function (x, j) { return j !== i; }), newName);
    list[i] = newName;
    doc.arrows.forEach(function (e) {
      [e.from, e.to].forEach(function (ref) { if (refIs(ref, id, side, oldName)) ref[side] = newName; });
    });
    return newName;
  }
  function addPort(id, side) {
    var n = nodeById(id); if (!n) return;
    var list = side === "in" ? n.inputs : n.outputs;
    var name = uniqueName(list, side === "in" ? "input" : "output");
    list.push(name);
    sel = { kind: "node", id: id };
    commit();
    startEdit(id + "|" + side + ":" + (list.length - 1));
  }
  function deleteSel() {
    if (!sel) return;
    if (sel.kind === "node") removeNode(sel.id);
    else if (sel.kind === "arrow") doc.arrows = doc.arrows.filter(function (e) { return e.id !== sel.id; });
    else if (sel.kind === "port") removePort(sel.id, sel.side, sel.name);
    sel = null;
    commit();
  }
  var DEFAULTS = {
    plugin: { w: 240, label: "plugin", inputs: ["input"], outputs: ["output"] },
    data: { w: 180, h: 60, label: "data" },
    store: { w: 220, label: "persistent data", files: ["file"] },
    person: { label: "person" },
    block: { w: 200, h: 60, label: "block" },
    band: { w: 1000, h: 160, label: "layer", tint: "system" },
    group: { w: 600, h: 300, label: "box" },
    rail: { w: 400, label: "rail" },
    note: { label: "note" }
  };
  function addNode(type) {
    var n = Object.assign({ id: uid(type), type: type, x: 0, y: 0 }, clone(DEFAULTS[type]));
    var g = geom(n);
    var cx = (wrap.scrollLeft - 150 + wrap.clientWidth / 2) / zoom + vb.x, cy = (wrap.scrollTop + wrap.clientHeight / 2) / zoom + vb.y;
    n.x = snap(cx - g.w / 2); n.y = snap(cy - g.h / 2);
    while (doc.nodes.some(function (o) { return o.type === type && o.x === n.x && o.y === n.y; })) { n.x += 20; n.y += 20; }
    if (type === "band") doc.nodes.unshift(n); else doc.nodes.push(n);
    sel = { kind: "node", id: n.id };
    commit();
    startEdit(n.id + "|label");
  }
  function contained(container) {
    var c = G[container.id], ids = [];
    doc.nodes.forEach(function (n) {
      if (n.id === container.id || n.type === "band") return;
      if (container.type === "group" && n.type === "group") return;
      var b = G[n.id].bb;
      if (b.x >= c.x && b.y >= c.y && b.x + b.w <= c.x + c.w && b.y + b.h <= c.y + c.h) ids.push(n.id);
    });
    if (container.type === "band") {
      // contents of boxes inside the band move with it too (already covered: boxes and their parts lie inside the band)
    }
    return ids;
  }

  // ---------- inline editing ----------
  function startEdit(ek, clientPt) {
    closeEditor(true);
    var parts = ek.split("|"), isArrow = parts[0] === "arrow";
    var value, multiline = false;
    if (isArrow) { var e = arrowById(parts[1]); if (!e) return; value = e.label || ""; }
    else {
      var n = nodeById(parts[0]); if (!n) return;
      var field = parts[1];
      if (field === "label") { value = n.label; multiline = n.type === "note"; }
      else if (/^(in|out):/.test(field)) { var s = field.split(":"); value = (s[0] === "in" ? n.inputs : n.outputs)[+s[1]]; }
      else if (/^file:/.test(field)) value = n.files[+field.split(":")[1]];
      if (value == null) return;
    }
    var target = svg.querySelector('[data-ek="' + CSS.escape(ek) + '"]');
    var r = target ? target.getBoundingClientRect() : null;
    if (r && r.width <= 2 && target.parentNode && target.parentNode.getBoundingClientRect) {
      var pr = target.parentNode.getBoundingClientRect();
      r = { left: pr.left + 8, top: pr.top, width: Math.max(60, pr.width - 30), height: pr.height };
    }
    var inp = document.createElement(multiline ? "textarea" : "input");
    inp.className = "inline-edit";
    inp.value = value;
    var fs = Math.max(11, 13 * zoom);
    inp.style.fontSize = fs + "px";
    var x, y, w;
    if (r && r.width > 2) { x = r.left - 6; y = r.top + r.height / 2 - (fs + 8) / 2; w = Math.max(r.width + 40, 120); }
    else if (clientPt) { x = clientPt[0]; y = clientPt[1] - 12; w = 140; }
    else { var wr = wrap.getBoundingClientRect(); x = wr.left + 40; y = wr.top + 40; w = 160; }
    if (multiline) { inp.rows = Math.max(2, value.split("\n").length + 1); y = r ? r.top - 4 : y; w = Math.max(w, 220); }
    inp.style.left = x + "px"; inp.style.top = y + "px"; inp.style.width = w + "px";
    document.body.appendChild(inp);
    inp.focus(); inp.select();
    editor = { el: inp, ek: ek };
    inp.addEventListener("keydown", function (evt) {
      evt.stopPropagation();
      if (evt.key === "Escape") { evt.preventDefault(); closeEditor(false); }
      else if (evt.key === "Enter" && !(multiline && evt.shiftKey)) { evt.preventDefault(); closeEditor(true); }
    });
    inp.addEventListener("blur", function () { closeEditor(true); });
  }
  function closeEditor(save) {
    if (!editor) return;
    var ed = editor; editor = null;
    var v = ed.el.value;
    ed.el.remove();
    if (!save) return;
    var parts = ed.ek.split("|");
    if (parts[0] === "arrow") {
      var e = arrowById(parts[1]); if (!e) return;
      if (v.trim()) e.label = v.trim(); else delete e.label;
    } else {
      var n = nodeById(parts[0]); if (!n) return;
      var field = parts[1];
      if (field === "label") n.label = n.type === "note" ? v : v.trim();
      else if (/^(in|out):/.test(field)) {
        var s = field.split(":"), side = s[0], list = side === "in" ? n.inputs : n.outputs, old = list[+s[1]];
        if (old == null) return;
        var nn = renamePort(n.id, side, old, v);
        if (sel && sel.kind === "port" && sel.id === n.id && sel.name === old) sel.name = nn;
      } else if (/^file:/.test(field)) n.files[+field.split(":")[1]] = v.trim();
    }
    commit();
  }

  // ---------- pointer interaction ----------
  function svgPt(evt) {
    var pt = svg.createSVGPoint();
    pt.x = evt.clientX; pt.y = evt.clientY;
    var p = pt.matrixTransform(svg.getScreenCTM().inverse());
    return [p.x, p.y];
  }
  function isDouble(key) {
    var now = Date.now(), dbl = lastTap.key === key && now - lastTap.t < 420;
    lastTap = dbl ? { key: null, t: 0 } : { key: key, t: now };
    return dbl;
  }
  function hitAt(evt) {
    var t = document.elementFromPoint(evt.clientX, evt.clientY);
    if (!t || !svg.contains(t)) return null;
    var port = t.closest("[data-port]");
    if (port) {
      var n = byId[port.getAttribute("data-node")], side = port.getAttribute("data-side");
      return { node: n.id, side: side, name: (side === "in" ? n.inputs : n.outputs)[+port.getAttribute("data-idx")] };
    }
    var nd = t.closest("[data-node]");
    if (nd) return { node: nd.getAttribute("data-node") };
    return null;
  }
  svg.addEventListener("pointerdown", function (evt) {
    if (evt.button !== 0) return;
    if (editor) closeEditor(true);
    var t = evt.target, p = svgPt(evt);
    var h = t.closest("[data-handle]");
    if (h && sel && sel.kind === "node") {
      evt.preventDefault();
      var hk = h.getAttribute("data-handle"), n = byId[sel.id];
      if (hk === "resize") { drag = { mode: "resize", id: n.id, start: p, w0: G[n.id].w, h0: G[n.id].h }; return; }
      if (hk === "link") { drag = { mode: "link", from: { node: n.id }, start: center(G[n.id]), cur: p }; return; }
      if (hk === "add-in") { addPort(n.id, "in"); return; }
      if (hk === "add-out") { addPort(n.id, "out"); return; }
    }
    var port = t.closest("[data-port]");
    if (port) {
      evt.preventDefault();
      var pn = byId[port.getAttribute("data-node")], side = port.getAttribute("data-side"), idx = +port.getAttribute("data-idx");
      var name = (side === "in" ? pn.inputs : pn.outputs)[idx];
      sel = { kind: "port", id: pn.id, side: side, name: name };
      if (isDouble("port|" + pn.id + side + idx)) { render(); renderPanel(); startEdit(pn.id + "|" + side + ":" + idx); return; }
      if (side === "out" || evt.altKey) {
        var gp = G[pn.id], pp = (side === "in" ? gp.ins : gp.outs)[idx];
        var ref = { node: pn.id }; ref[side] = name;
        drag = { mode: "link", from: ref, start: [gp.x + pp.cx, gp.y + (side === "out" ? gp.h + OVAL_H / 2 : -OVAL_H / 2)], cur: p, startClient: [evt.clientX, evt.clientY] };
      } else startMove(pn, p);
      render(); renderPanel();
      return;
    }
    var eg = t.closest("[data-arrow]");
    if (eg) {
      evt.preventDefault();
      var eid = eg.getAttribute("data-arrow");
      sel = { kind: "arrow", id: eid };
      render(); renderPanel();
      if (isDouble("arrow|" + eid)) startEdit("arrow|" + eid, [evt.clientX, evt.clientY]);
      return;
    }
    var nd = t.closest("[data-node]");
    if (nd) {
      evt.preventDefault();
      var node = byId[nd.getAttribute("data-node")];
      var ekEl = t.closest("[data-ek]");
      var fileEl = t.closest("[data-file]");
      var ek = ekEl ? ekEl.getAttribute("data-ek") : fileEl ? node.id + "|file:" + fileEl.getAttribute("data-file") : node.id + "|label";
      sel = { kind: "node", id: node.id };
      if (isDouble("node|" + ek)) { render(); renderPanel(); startEdit(ek); return; }
      if (evt.altKey) drag = { mode: "link", from: { node: node.id }, start: center(G[node.id]), cur: p };
      else startMove(node, p);
      render(); renderPanel();
      return;
    }
    sel = null; lastTap = { key: null, t: 0 };
    render(); renderPanel();
  });
  function startMove(n, p) {
    var ids = [n.id];
    if (n.type === "band" || n.type === "group") ids = ids.concat(contained(n));
    drag = { mode: "move", start: p, moved: false, items: ids.map(function (id) { var m = byId[id]; return { id: id, x0: m.x, y0: m.y }; }) };
  }
  window.addEventListener("pointermove", function (evt) {
    if (!drag) return;
    var p = svgPt(evt);
    if (drag.mode === "move") {
      var dx = p[0] - drag.start[0], dy = p[1] - drag.start[1];
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      drag.moved = true;
      var sdx = snap(dx), sdy = snap(dy);
      drag.items.forEach(function (it) { var n = nodeById(it.id); n.x = it.x0 + sdx; n.y = it.y0 + sdy; });
      drag.guides = evt.altKey ? [] : magnet(drag.items);
      render();
    } else if (drag.mode === "resize") {
      var n = nodeById(drag.id);
      n.w = Math.max(40, snap(drag.w0 + p[0] - drag.start[0]));
      if (n.type === "data" || n.type === "block" || n.type === "band" || n.type === "group") n.h = Math.max(40, snap(drag.h0 + p[1] - drag.start[1]));
      render();
    } else if (drag.mode === "link") {
      drag.cur = p; drag.moved = drag.moved || Math.hypot(p[0] - drag.start[0], p[1] - drag.start[1]) > 6;
      var hv = hitAt(evt);
      if (hv && hv.node === drag.from.node) hv = null;
      drag.hover = hv;
      render();
    }
  });
  // magnetic alignment: pull the dragged part so one of its links becomes a straight line
  var MAGNET = 12;
  function magnet(items) {
    computeGeom();
    var ids = {}; items.forEach(function (it) { ids[it.id] = 1; });
    var best = [null, null];   // per axis: {d, pt0, pt1}
    doc.arrows.forEach(function (e) {
      var inA = !!ids[e.from.node], inB = !!ids[e.to.node];
      if (inA === inB) return;
      var en = ends(e); if (!en || en.a.rail || en.b.rail) return;
      var mine = inA ? en.a : en.b, other = inA ? en.b : en.a;
      if (!mine.fixed && !other.fixed) return;   // two free ends already slide into line
      if (mine.d[0] !== other.d[0] || mine.d[1] !== other.d[1]) return;
      var axis = mine.d[0] === 0 ? 0 : 1, delta = other.p[axis] - mine.p[axis];
      if (Math.abs(delta) > MAGNET) return;
      if (!(mine.fixed && other.fixed) && Math.abs(delta) < 0.5) return;   // a free end already slid into line
      if (!best[axis] || Math.abs(delta) < Math.abs(best[axis].d)) best[axis] = { d: delta, a: other.p, b: mine.p };
    });
    var guides = [];
    [0, 1].forEach(function (axis) {
      var bst = best[axis]; if (!bst) return;
      if (bst.d) items.forEach(function (it) { var n = nodeById(it.id); if (axis === 0) n.x = +(n.x + bst.d).toFixed(2); else n.y = +(n.y + bst.d).toFixed(2); });
      guides.push({ axis: axis, v: bst.a[axis], from: Math.min(bst.a[1 - axis], bst.b[1 - axis]), to: Math.max(bst.a[1 - axis], bst.b[1 - axis]) });
    });
    return guides;
  }
  function finishDrag(evt, cancel) {
    if (!drag) return;
    var d = drag; drag = null;
    if (d.mode === "move") { if (d.moved && !cancel) commit(); else render(); return; }
    if (d.mode === "resize") { if (!cancel) commit(); return; }
    if (d.mode === "link") {
      var hv = cancel ? null : d.hover;
      if (!hv || !d.moved) { render(); return; }
      createLink(d.from, hv);
    }
  }
  window.addEventListener("pointerup", function (evt) { finishDrag(evt, false); });
  window.addEventListener("pointercancel", function (evt) { finishDrag(evt, true); });
  function createLink(from, hv) {
    var tn = nodeById(hv.node);
    if (!tn) return render();
    var to = { node: tn.id };
    if (hv.side) to[hv.side] = hv.name;
    else if (tn.type === "plugin" && portSide(from) === "out" && linkKind === "wire") {
      var nm = uniqueName(tn.inputs, from.out);
      tn.inputs.push(nm); to.in = nm;
    }
    var dup = doc.arrows.some(function (e) { return JSON.stringify(e.from) === JSON.stringify(from) && JSON.stringify(e.to) === JSON.stringify(to); });
    if (dup) return render();
    var e = { id: uid("a"), from: clone(from), to: to, kind: linkKind };
    if (linkKind === "save") e.label = "Save";
    doc.arrows.push(e);
    sel = { kind: "arrow", id: e.id };
    commit();
  }

  // ---------- inspector (daisyUI components) ----------
  function h(tag, attrs, kids) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === "on") for (var ev in attrs.on) e.addEventListener(ev, attrs.on[ev]);
      else if (k === "text") e.textContent = attrs[k];
      else if (k === "html") e.innerHTML = attrs[k];
      else if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  var UI_ICON = {
    trash: '<path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5"/>',
    x: '<path d="M5 5l6 6M11 5l-6 6"/>',
    plus: '<path d="M8 3.5v9M3.5 8h9"/>',
    none: '<path d="M4 12L12 4"/><circle cx="8" cy="8" r="5.5"/>'
  };
  function uiIcon(name) { return h("span", { html: '<svg class="i" viewBox="0 0 16 16">' + UI_ICON[name] + "</svg>", style: "display:inline-flex" }); }
  var secOpen = {};
  function section(title, kids, extra) {
    var d = h("details", { "class": "collapse collapse-arrow sec" });
    if (secOpen[title] !== false) d.open = true;
    d.addEventListener("toggle", function () { secOpen[title] = d.open; });
    d.appendChild(h("summary", { "class": "collapse-title" }, [title].concat(extra || [])));
    d.appendChild(h("div", { "class": "collapse-content" }, kids));
    return d;
  }
  function field(label, ctrl) { return h("label", { "class": "field" }, [h("span", { "class": "lbl", text: label }), ctrl]); }
  function textInput(value, onSet, multi, placeholder) {
    var i = h(multi ? "textarea" : "input", multi ? { rows: 3, "class": "textarea textarea-sm" } : { type: "text", "class": "input input-sm" });
    i.value = value == null ? "" : value;
    if (placeholder) i.placeholder = placeholder;
    i.addEventListener("change", function () { onSet(i.value); });
    i.addEventListener("keydown", function (evt) { if (evt.key === "Enter" && !multi) i.blur(); if (evt.key === "Escape") { i.value = value || ""; i.blur(); } });
    return i;
  }
  function segmented(options, value, onSet) {
    // options: [value, label or svg-html, tooltip]
    var box = h("div", { "class": "join seg", role: "radiogroup" });
    options.forEach(function (o) {
      var b = h("button", { type: "button", "class": "btn btn-sm join-item" + (o[0] === value ? " btn-active" : ""), role: "radio", "aria-checked": String(o[0] === value), title: o[2] || null, html: o[1] });
      b.addEventListener("click", function () { onSet(o[0]); });
      box.appendChild(b);
    });
    return box;
  }
  function listEditor(items, dot, onRename, onRemove, onAdd, addLabel, placeholder) {
    var box = h("div", { "class": "plist" });
    items.forEach(function (it, i) {
      var inp = textInput(it, function (v) { onRename(i, v); }, false, placeholder);
      box.appendChild(h("div", { "class": "li" }, [dot ? h("span", { "class": "oval-dot " + dot }) : null, inp,
        h("button", { type: "button", "class": "btn btn-ghost btn-sm btn-square", "aria-label": "Remove", title: "Remove", on: { click: function () { onRemove(i); } } }, [uiIcon("x")])]));
    });
    box.appendChild(h("button", { type: "button", "class": "btn btn-ghost btn-sm add", on: { click: onAdd } }, [uiIcon("plus"), addLabel]));
    return box;
  }
  function iconPicker(value, onSet) {
    var box = h("div", { "class": "icons", role: "radiogroup", "aria-label": "Icon" });
    [""].concat(Object.keys(ICON)).forEach(function (k) {
      var svgHtml = k ? '<svg viewBox="0 0 24 24">' + ICON[k] + "</svg>" : '<svg viewBox="0 0 16 16" style="width:16px;height:16px">' + UI_ICON.none + "</svg>";
      var b = h("button", { type: "button", "class": "btn btn-ghost btn-sm" + ((value || "") === k ? " btn-active" : ""), role: "radio", "aria-checked": String((value || "") === k), "aria-label": k || "no icon", title: k || "no icon", html: svgHtml });
      b.addEventListener("click", function () { onSet(k); });
      box.appendChild(b);
    });
    return box;
  }
  function header(svgSource, title, sub) {
    var pv = null;
    if (typeof svgSource === "string") pv = h("span", { html: svgSource, style: "display:flex" });
    else if (svgSource) pv = svgSource.cloneNode(true);
    return h("div", { "class": "ins-head" }, [pv, h("div", { style: "min-width:0" }, [h("div", { "class": "ttl", text: title }), sub ? h("div", { "class": "sub", text: sub }) : null])]);
  }
  function tileSvg(sel_) { var t = document.querySelector(sel_ + " svg"); return t || null; }
  function deleteFoot(label) {
    return h("div", { "class": "ins-foot" }, [h("button", { type: "button", "class": "btn btn-sm btn-ghost text-err", on: { click: deleteSel } }, [uiIcon("trash"), label])]);
  }
  function kindOptions() {
    return KINDS.map(function (k) { var t = tileSvg('#linkkind [data-kind="' + k + '"]'); return [k, t ? t.outerHTML : KIND_NAME[k], KIND_NAME[k]]; });
  }
  function renderPanel() {
    var p = $("panel");
    p.innerHTML = "";
    if (!sel) {
      p.appendChild(h("div", { "class": "ins-empty", html:
        "Select a part or an arrow to edit it.<br><br>Add parts from the left bar or with <kbd class=\"kbd kbd-xs\">1</kbd>–<kbd class=\"kbd kbd-xs\">9</kbd>. " +
        "Drag a blue oval onto a white oval to wire them. Double-click any text to edit it. " +
        "<kbd class=\"kbd kbd-xs\">?</kbd> lists all shortcuts." }));
      return;
    }
    if (sel.kind === "arrow") {
      var e = arrowById(sel.id); if (!e) return;
      var fn = nodeById(e.from.node), tn = nodeById(e.to.node);
      var desc = (fn ? fn.label : "?") + (portName(e.from) ? " · " + portName(e.from) : "") + " → " + (tn ? tn.label : "?") + (portName(e.to) ? " · " + portName(e.to) : "");
      p.appendChild(header(tileSvg('#linkkind [data-kind="' + e.kind + '"]'), "Arrow", desc));
      p.appendChild(section("Arrow", [
        field("Kind", (function () { var sg = segmented(kindOptions(), e.kind, function (v) { e.kind = v; if (v === "save" && !e.label) e.label = "Save"; commit(); }); sg.classList.add("join-vertical", "kseg"); return sg; })()),
        field("Label", textInput(e.label || "", function (v) { if (v.trim()) e.label = v.trim(); else delete e.label; commit(); }, false, "e.g. writes, Messenger"))
      ]));
      p.appendChild(deleteFoot("Delete link"));
      return;
    }
    var n = nodeById(sel.id); if (!n) return;
    if (sel.kind === "port") {
      var side = sel.side;
      var ov = '<svg viewBox="0 0 44 32"><rect x="6" y="10" width="32" height="12" rx="6" fill="' + (side === "in" ? "#fff" : "#4c5fb8") + '" stroke="' + (side === "in" ? "#3a3f4b" : "#4c5fb8") + '"/></svg>';
      p.appendChild(header(ov, side === "in" ? "Input contract" : "Output contract", "of " + n.label));
      p.appendChild(section("Contract", [field("Name", textInput(sel.name, function (v) { sel.name = renamePort(n.id, side, sel.name, v); commit(); }))]));
      p.appendChild(deleteFoot("Remove contract"));
      return;
    }
    p.appendChild(header(tileSvg('[data-add="' + n.type + '"]'), TYPE_NAME[n.type], n.id));
    p.appendChild(section(n.type === "note" ? "Text" : "Label", [textInput(n.label, function (v) { n.label = n.type === "note" ? v : v.trim(); commit(); }, n.type === "note")]));
    if (n.type === "plugin") {
      p.appendChild(section("Contracts", ["in", "out"].map(function (side) {
        var list = side === "in" ? n.inputs : n.outputs;
        return field(side === "in" ? "Inputs (top)" : "Outputs (bottom)", listEditor(list, side,
          function (i, v) { renamePort(n.id, side, list[i], v); commit(); },
          function (i) { removePort(n.id, side, list[i]); commit(); },
          function () { addPort(n.id, side); },
          side === "in" ? "Add input" : "Add output"));
      }), [h("span", { "class": "badge badge-sm badge-ghost", text: n.inputs.length + " in · " + n.outputs.length + " out" })]));
    }
    if (n.type === "store") {
      p.appendChild(section("Files", [listEditor(n.files, null,
        function (i, v) { n.files[i] = v.trim(); commit(); },
        function (i) { n.files.splice(i, 1); commit(); },
        function () { n.files.push(""); commit(); },
        "Add file", "empty file")], [h("span", { "class": "badge badge-sm badge-ghost", text: String(n.files.length) })]));
    }
    if (n.type === "band") {
      p.appendChild(section("Look", [field("Tint", segmented([
        ["system", '<span class="swatch" style="background:#fbfaf7"></span>system', "system"],
        ["world", '<span class="swatch" style="background:#ebeff5"></span>outside world', "outside world"]], n.tint, function (v) { n.tint = v; commit(); }))]));
    }
    if (n.type === "plugin" || n.type === "data" || n.type === "block") {
      p.appendChild(section("Icon", [iconPicker(n.icon, function (v) { if (v) n.icon = v; else delete n.icon; commit(); })]));
    }
    p.appendChild(deleteFoot("Delete " + TYPE_NAME[n.type].toLowerCase()));
  }

  // ---------- keyboard ----------
  var ADD_KEYS = ["plugin", "data", "store", "person", "block", "rail", "band", "group", "note"];
  document.addEventListener("keydown", function (evt) {
    var tag = (evt.target.tagName || "").toLowerCase();
    var typing = tag === "input" || tag === "textarea" || tag === "select";
    var mod = evt.metaKey || evt.ctrlKey, key = evt.key.toLowerCase();
    if (mod && key === "s") { evt.preventDefault(); saveFile(evt.shiftKey); return; }
    if (mod && key === "o") { evt.preventDefault(); $("btn-open").click(); return; }
    if (evt.key === "Escape") { closeMenu(); }
    if (typing) return;
    if (mod && key === "z") { evt.preventDefault(); if (evt.shiftKey) redo(); else undo(); return; }
    if (mod && key === "y") { evt.preventDefault(); redo(); return; }
    if (mod && (key === "=" || key === "+")) { evt.preventDefault(); setZoom(zoom * 1.2); return; }
    if (mod && key === "-") { evt.preventDefault(); setZoom(zoom / 1.2); return; }
    if (mod && key === "0") { evt.preventDefault(); setZoom(1); return; }
    if (mod || evt.altKey) return;
    if (evt.key === "?") { evt.preventDefault(); $("help").showModal(); return; }
    if (evt.key === "!" || (evt.shiftKey && evt.code === "Digit1")) { evt.preventDefault(); fit(); return; }
    if (/^[1-9]$/.test(evt.key)) { evt.preventDefault(); addNode(ADD_KEYS[+evt.key - 1]); return; }
    if (evt.key === "Delete" || evt.key === "Backspace") { if (sel) { evt.preventDefault(); deleteSel(); } return; }
    if (evt.key === "Escape") { sel = null; drag = null; render(); renderPanel(); return; }
    if (evt.key === "Enter" && sel) {
      evt.preventDefault();
      if (sel.kind === "arrow") startEdit("arrow|" + sel.id);
      else if (sel.kind === "port") { var n = nodeById(sel.id); startEdit(sel.id + "|" + sel.side + ":" + (sel.side === "in" ? n.inputs : n.outputs).indexOf(sel.name)); }
      else startEdit(sel.id + "|label");
      return;
    }
    var arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[evt.key];
    if (arrows && sel && sel.kind === "node") {
      evt.preventDefault();
      var m = nodeById(sel.id), ids = [m.id];
      if (m.type === "band" || m.type === "group") { computeGeom(); ids = ids.concat(contained(m)); }
      ids.forEach(function (id) { var o = nodeById(id); o.x += arrows[0] * GRID; o.y += arrows[1] * GRID; });
      commit();
    }
  });

  // ---------- file menu ----------
  var fileMenu = $("filemenu");
  function closeMenu() { if (fileMenu.open) fileMenu.open = false; }
  document.addEventListener("pointerdown", function (evt) { if (fileMenu.open && !fileMenu.contains(evt.target)) closeMenu(); });
  Array.prototype.forEach.call(document.querySelectorAll("#menu button"), function (b) { b.addEventListener("click", closeMenu); });
  $("btn-help").addEventListener("click", function () { $("help").showModal(); });

  // ---------- zoom ----------
  function setZoom(z) {
    var cx = (wrap.scrollLeft + wrap.clientWidth / 2) / zoom, cy = (wrap.scrollTop + wrap.clientHeight / 2) / zoom;
    zoom = Math.max(0.25, Math.min(2.5, z));
    render();
    wrap.scrollLeft = cx * zoom - wrap.clientWidth / 2; wrap.scrollTop = cy * zoom - wrap.clientHeight / 2;
  }
  function fit() { zoom = Math.max(0.25, Math.min(1.5, Math.min((wrap.clientWidth - 170) / vb.w, (wrap.clientHeight - 20) / vb.h))); render(); }
  wrap.addEventListener("wheel", function (evt) {
    if (!(evt.ctrlKey || evt.metaKey)) return;
    evt.preventDefault();
    setZoom(zoom * (evt.deltaY < 0 ? 1.1 : 1 / 1.1));
  }, { passive: false });

  // ---------- files ----------
  var file = { handle: null, name: null, lastModified: 0, lastText: null, dirty: false, busy: false, writeTimer: null };
  var hasFS = typeof window.showOpenFilePicker === "function";
  function status(msg, warn) {
    $("status").textContent = msg;
    var s = $("sync");
    s.classList.toggle("warn", !!warn);
    s.classList.toggle("on", !!file.handle && !warn && !file.dirty);
    s.classList.toggle("dirty", !!file.handle && !warn && file.dirty);
    $("tt-reload-quick").hidden = !file.handle;
    s.title = msg;
  }
  function fileStatus(extra) {
    if (!file.handle) { status(extra || (hasFS ? "No file connected · autosaved in this browser" : "This browser cannot keep a file open: use Download and Upload")); return; }
    status(file.name + " · " + (extra || (file.dirty ? "unsaved changes" : "saved")));
  }
  function markDirty() {
    file.dirty = true;
    if (file.handle && $("chk-auto").checked) {
      clearTimeout(file.writeTimer);
      file.writeTimer = setTimeout(function () { saveFile(false, true); }, 500);
    }
    fileStatus();
  }
  function docText() { return JSON.stringify(doc, null, 2) + "\n"; }
  function idbOpen() {
    return new Promise(function (res, rej) {
      var r = indexedDB.open("flow-sketch", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("kv"); };
      r.onsuccess = function () { res(r.result); };
      r.onerror = function () { rej(r.error); };
    });
  }
  function idbSet(k, v) { return idbOpen().then(function (db) { return new Promise(function (res) { var tx = db.transaction("kv", "readwrite"); tx.objectStore("kv").put(v, k); tx.oncomplete = function () { res(); }; tx.onerror = function () { res(); }; }); }).catch(function () {}); }
  function idbGet(k) { return idbOpen().then(function (db) { return new Promise(function (res) { var tx = db.transaction("kv", "readonly"); var r = tx.objectStore("kv").get(k); r.onsuccess = function () { res(r.result); }; r.onerror = function () { res(null); }; }); }).catch(function () { return null; }); }
  async function connect(handle, loadIt) {
    file.handle = handle; file.name = handle.name;
    $("li-reconnect").hidden = true;
    idbSet("handle", handle);
    if (loadIt) await readFromFile(true, "opened");
  }
  async function readFromFile(force, how) {
    if (!file.handle || file.busy) return;
    file.busy = true;
    try {
      var f = await file.handle.getFile();
      if (!force && f.lastModified === file.lastModified) return;
      var t = await f.text();
      file.lastModified = f.lastModified;
      if (!force && t === file.lastText) return;
      var d;
      try { d = JSON.parse(t); } catch (err) { status(file.name + " · not valid JSON: " + err.message, true); file.lastText = t; return; }
      try { d = normalize(d); } catch (err2) { status(file.name + " · " + err2.message, true); file.lastText = t; return; }
      file.lastText = t;
      doc = d;
      if (sel && !selValid()) sel = null;
      commit({ fromFile: true });
      file.dirty = false;
      fileStatus((how || "reloaded") + " " + new Date().toLocaleTimeString());
    } catch (err) {
      status("Cannot read " + file.name + ": " + err.message, true);
    } finally { file.busy = false; }
  }
  async function saveFile(saveAs, auto) {
    if (!hasFS) { download(); return; }
    try {
      if (saveAs || !file.handle) {
        var hnd = await window.showSaveFilePicker({ suggestedName: (file.name || slug(doc.title) + ".json"), types: [{ description: "Flow sketch", accept: { "application/json": [".json"] } }] });
        await connect(hnd, false);
        file.lastModified = -1;
      }
      if (file.busy) { if (auto) { clearTimeout(file.writeTimer); file.writeTimer = setTimeout(function () { saveFile(false, true); }, 400); } return; }
      file.busy = true;
      try {
        var cur = await file.handle.getFile();
        if (auto && file.lastModified > 0 && cur.lastModified !== file.lastModified) {
          // changed on disk since we last read it: take the disk version (your change stays in undo)
          file.busy = false;
          await readFromFile(true, "changed on disk, reloaded");
          return;
        }
        var t = docText();
        var w = await file.handle.createWritable();
        await w.write(t); await w.close();
        var after = await file.handle.getFile();
        file.lastModified = after.lastModified; file.lastText = t; file.dirty = false;
        fileStatus("saved " + new Date().toLocaleTimeString());
      } finally { file.busy = false; }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      status("Save failed: " + err.message, true);
    }
  }
  function slug(s) { return (s || "sketch").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "sketch"; }
  function download() {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([docText()], { type: "application/json" }));
    a.download = (file.name || slug(doc.title) + ".json");
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  $("btn-open").addEventListener("click", async function () {
    if (!hasFS) { $("file-upload").click(); return; }
    try {
      var hs = await window.showOpenFilePicker({ types: [{ description: "Flow sketch", accept: { "application/json": [".json"] } }] });
      var hnd = hs[0];
      if (hnd.requestPermission) await hnd.requestPermission({ mode: "readwrite" }).catch(function () {});
      file.lastText = null;
      await connect(hnd, true);
    } catch (err) { if (err.name !== "AbortError") status("Open failed: " + err.message, true); }
  });
  $("btn-save").addEventListener("click", function () { saveFile(false); });
  $("btn-saveas").addEventListener("click", function () { saveFile(true); });
  $("btn-reload").addEventListener("click", function () { if (file.handle) readFromFile(true, "reloaded"); else status("No file connected: use Open first", true); });
  $("btn-download").addEventListener("click", download);
  $("btn-upload").addEventListener("click", function () { $("file-upload").click(); });
  $("file-upload").addEventListener("change", function () {
    var fl = this.files[0]; if (!fl) return;
    fl.text().then(function (t) {
      try { loadDoc(JSON.parse(t)); status("Loaded " + fl.name + " (not connected)"); }
      catch (err) { status("Cannot load " + fl.name + ": " + err.message, true); }
    });
    this.value = "";
  });
  $("btn-reconnect").addEventListener("click", async function () {
    var hnd = await idbGet("handle");
    if (!hnd) return;
    try {
      var ok = await hnd.requestPermission({ mode: "readwrite" });
      if (ok === "granted") { file.lastText = null; await connect(hnd, true); }
    } catch (err) { status("Reconnect failed: " + err.message, true); }
  });
  $("btn-example").addEventListener("click", function () {
    if (window.FLOW_SKETCH_EXAMPLE) { loadDoc(clone(window.FLOW_SKETCH_EXAMPLE)); fit(); }
  });
  $("btn-new").addEventListener("click", function () { loadDoc(emptyDoc()); });
  $("btn-undo").addEventListener("click", undo);
  $("btn-redo").addEventListener("click", redo);
  $("btn-zoomin").addEventListener("click", function () { setZoom(zoom * 1.2); });
  $("btn-zoomout").addEventListener("click", function () { setZoom(zoom / 1.2); });
  $("btn-fit").addEventListener("click", fit);
  $("zoomval").addEventListener("click", function () { setZoom(1); });
  $("btn-reload-quick").addEventListener("click", function () { $("btn-reload").click(); });
  $("title").addEventListener("change", function () { doc.title = this.value.trim() || "Untitled sketch"; commit(); });
  $("title").addEventListener("keydown", function (evt) { if (evt.key === "Enter") this.blur(); });
  Array.prototype.forEach.call(document.querySelectorAll("[data-add]"), function (b) {
    b.addEventListener("click", function () { addNode(b.getAttribute("data-add")); });
  });
  Array.prototype.forEach.call(document.querySelectorAll("#linkkind button"), function (b) {
    b.addEventListener("click", function () {
      linkKind = b.getAttribute("data-kind");
      Array.prototype.forEach.call(document.querySelectorAll("#linkkind button"), function (o) { o.classList.toggle("btn-active", o === b); o.setAttribute("aria-checked", String(o === b)); });
    });
  });
  // watch the connected file every 2 s
  setInterval(function () {
    if (!file.handle || file.busy) return;
    if (file.handle.queryPermission) {
      file.handle.queryPermission({ mode: "read" }).then(function (st) { if (st === "granted") readFromFile(false); });
    } else readFromFile(false);
  }, 2000);

  // ---------- start ----------
  var start = null;
  try { start = JSON.parse(localStorage.getItem(LS_KEY) || "null"); } catch (err) { start = null; }
  try { doc = normalize(start || window.FLOW_SKETCH_EXAMPLE || emptyDoc()); }
  catch (err) { doc = normalize(window.FLOW_SKETCH_EXAMPLE || emptyDoc()); }
  hist = [JSON.stringify(doc)]; hix = 0;
  $("title").value = doc.title;
  render(); renderPanel(); updateButtons();
  file.dirty = false;
  fileStatus();
  if (!start) fit();
  if (hasFS) idbGet("handle").then(function (hnd) {
    if (!hnd) return;
    $("btn-reconnect").textContent = "Reconnect " + hnd.name;
    $("li-reconnect").hidden = false;
    status("Last file: " + hnd.name + " · open the File menu to reconnect");
  });
  // test hook: read-only access for automated checks
  window.flowSketch = { get doc() { return clone(doc); }, load: function (d) { loadDoc(d); }, checks: function () { return computeChecks().map(function (c) { return c.msg; }); },
    connectHandle: function (hnd) { file.lastText = null; return connect(hnd, true); } };
})();
