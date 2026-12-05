// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// A meeting's projection: the session timer or the session graph, from /wall/projection.json.
// ?view=timer shows the current agenda item and its time left, ?view=graph the nodes and
// edges the meeting's graph intent carries ({"nodes": [{id, label}], "edges": [{from, to}]}).
const params = new URLSearchParams(location.search);
const token = params.get("t") || "";
const view = params.get("view") === "graph" ? "graph" : "timer";
const POLL_MS = 1000;
const SVG_NS = "http://www.w3.org/2000/svg";

const timerEl = document.getElementById("timer");
const graphEl = document.getElementById("graph");
let latest = null;
let fetchedAt = 0;

export function clock(seconds) {
  const s = Math.max(0, Math.round(Math.abs(seconds)));
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
}

export function secondsLeft(timer, nowS) {
  if (!timer || typeof timer.item_budget_s !== "number" || typeof timer.item_started_at !== "number") {
    return null;
  }
  return timer.item_budget_s - (nowS - timer.item_started_at);
}

function drawTimer() {
  const timer = latest && latest.timer;
  timerEl.style.display = timer ? "block" : "none";
  if (!timer) return;
  const nowS = latest.now_ms / 1000 + (Date.now() - fetchedAt) / 1000;
  timerEl.querySelector(".item").textContent = timer.current_text || "";
  const left = secondsLeft(timer, nowS);
  const leftEl = timerEl.querySelector(".left");
  leftEl.textContent = left === null ? "" : (left < 0 ? "-" : "") + clock(left);
  leftEl.classList.toggle("over", left !== null && left < 0);
  timerEl.querySelector(".next").textContent = timer.next_text ? "Next: " + timer.next_text : "";
}

function node(tag, attrs, text) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  if (text !== undefined) el.textContent = text;
  return el;
}

const NODE_R = 14, LABEL_FONT = 20.8, LABEL_GAP = 10, CENTRE_Y = 300;

/** Node positions on an ellipse in the 1000x600 viewBox, each with its label baseline: the label
 *  sits outside the node circle (above a node in the upper half, below one in the lower half). */
export function graphLayout(count) {
  const out = [];
  for (let i = 0; i < count; i++) {
    const angle = (2 * Math.PI * i) / Math.max(1, count) - Math.PI / 2;
    const x = 500 + 360 * Math.cos(angle), y = CENTRE_Y + 230 * Math.sin(angle);
    const above = y < CENTRE_Y;
    out.push({ x, y, r: NODE_R, fontSize: LABEL_FONT,
               labelY: above ? y - NODE_R - LABEL_GAP : y + NODE_R + LABEL_GAP + LABEL_FONT });
  }
  return out;
}

function drawGraph() {
  const graph = latest && latest.graph;
  graphEl.style.display = graph ? "block" : "none";
  graphEl.replaceChildren();
  if (!graph || !Array.isArray(graph.nodes)) return;
  const spots = graphLayout(graph.nodes.length);
  const at = new Map();
  graph.nodes.forEach((nd, i) => at.set(nd.id, { ...spots[i], label: nd.label }));
  for (const e of Array.isArray(graph.edges) ? graph.edges : []) {
    const a = at.get(e.from), b = at.get(e.to);
    if (a && b) graphEl.appendChild(node("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y }));
  }
  for (const p of at.values()) {
    graphEl.appendChild(node("circle", { cx: p.x, cy: p.y, r: p.r }));
    graphEl.appendChild(node("text", { x: p.x, y: p.labelY }, p.label || ""));
  }
}

async function poll() {
  try {
    const r = await fetch("/wall/projection.json?t=" + encodeURIComponent(token), { cache: "no-store" });
    if (r.ok) {
      latest = await r.json();
      fetchedAt = Date.now();
      if (view === "graph") drawGraph();
    }
  } catch (e) {
    // keep the last picture
  }
  setTimeout(poll, POLL_MS);
}

if (typeof document !== "undefined" && timerEl && graphEl) {
  if (view === "timer") setInterval(drawTimer, 250);
  poll();
}
