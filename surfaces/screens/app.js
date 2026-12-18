// Screens page wiring (issue #314): ?api= base, GET snapshot once, SSE
// events for this screen's `screen:<name>` intent, POST actions to report
// name / viewport size / orientation (and a heartbeat). Every other intent
// kind is ignored (ADR 0006). The agent's HTML is only ever loaded as the
// iframe's `src` -- never written into this page, never given a different
// sandbox than the one index.html declares.
import { TEXT } from "./texts.js";

const params = new URLSearchParams(location.search);
const api = params.get("api") || "/";
const HEARTBEAT_MS = 15000;
const RESIZE_DEBOUNCE_MS = 700;
const RETRY_MS = 1200;
const NAME_RE = /^[a-z0-9][a-z0-9-]{0,31}$/;

// Navigation is a way out of the sandbox: agent HTML could send itself (and
// data in the query string) to a foreign URL with location.href or a meta
// refresh. A CSP on this page limits what the content frame may ever load
// to the API origin -- the content route is the only URL it needs. A
// <meta> policy applies to the loads that start after it is inserted, so it
// goes in before the first `frame.src`.
const apiOrigin = new URL(api, location.href).origin;
const guard = document.createElement("meta");
guard.httpEquiv = "Content-Security-Policy";
guard.content = `frame-src ${apiOrigin}`;
document.head.append(guard);

const frame = document.getElementById("content");
const waiting = document.getElementById("waiting");
const fullscreenButton = document.getElementById("fullscreen-button");
let shownRevision = 0;
let shownSession = null;

// /screens/<name>/ in a deployment; `?name=` for a plain static server.
function screenName() {
  const fromQuery = params.get("name");
  if (fromQuery) return fromQuery;
  const m = location.pathname.match(/\/screens\/([^/]+)\/?/);
  return m ? m[1] : "";
}

const name = screenName();

function viewport() {
  const width = Math.round(window.innerWidth);
  const height = Math.round(window.innerHeight);
  return { width, height, orientation: width >= height ? "landscape" : "portrait" };
}

function applyLabels() {
  const v = viewport();
  document.getElementById("screen-name").textContent = name || "?";
  document.getElementById("screen-size").textContent = `${v.width}×${v.height} ${v.orientation}`;
  document.getElementById("screen-hint").textContent = TEXT.hint;
  fullscreenButton.textContent = TEXT.fullscreen;
  fullscreenButton.hidden = !document.fullscreenEnabled || Boolean(document.fullscreenElement);
}

async function post(action) {
  try {
    const response = await fetch(api + "actions", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(action),
    });
    return response.status;
  } catch (err) {
    return 0;
  }
}

async function register() {
  applyLabels();
  if (!NAME_RE.test(name)) return;
  const status = await post({
    kind: "tap", intent_id: "screens:register", target: name,
    payload: { op: "register", name, ...viewport() },
  });
  // Rate limited (a second screen of the same browser profile), or the API is
  // down or unreachable (a restart, a network gap): try again soon, not only
  // at the next heartbeat. Not pinned by a browser test: the stream's "open"
  // handler re-registers as well, and that is the only path guaranteed to
  // run once the API is back; this retry just shortens the gap.
  if (status === 429 || status === 0 || status >= 500) scheduleRetry();
}

let retryTimer = 0;
function scheduleRetry() {
  if (retryTimer) return;
  retryTimer = setTimeout(() => { retryTimer = 0; register(); }, RETRY_MS);
}

function show(entry) {
  if (!entry || entry.name !== name) return;
  // Revisions count per session: only within one session is a lower revision
  // stale. A different session (the consumer moved on) replaces what is shown
  // whatever its number. The session is part of the content URL: with equal
  // revisions in both sessions the URL would otherwise be byte-identical and
  // the frame would not navigate at all (an empty wall).
  const session = entry.session || "";
  const sameSession = session === shownSession;
  if (sameSession && entry.revision <= shownRevision) return;
  shownSession = session;
  shownRevision = entry.revision;
  const start = Math.round(Number(entry.start_at) * 1000);
  frame.src = `${api}screens/${encodeURIComponent(name)}/content?rev=${entry.revision}&s=${encodeURIComponent(session)}#start=${start}`;
  frame.title = entry.label || name;
  frame.hidden = false;
  waiting.hidden = true;
}

async function loadSnapshot() {
  try {
    const response = await fetch(api + "snapshot", { credentials: "same-origin" });
    if (!response.ok) return;
    const snapshot = await response.json();
    for (const entry of (snapshot.screens && snapshot.screens.screens) || []) show(entry);
  } catch (err) {
    // the event stream below still delivers
  }
}

function listen() {
  const source = new EventSource(api + "events");
  // The snapshot again once the stream is open (and after every reconnect):
  // an order played while this screen was still connecting is in the
  // snapshot, not on the stream; anything later arrives on the stream.
  // The stream opening again also means the API was away: the screen may be
  // forgotten there (ADR 0037), so it registers again at once, no reload.
  source.addEventListener("open", () => { register(); loadSnapshot(); });
  source.addEventListener("view-intent", (event) => {
    let intent;
    try {
      intent = JSON.parse(event.data);
    } catch (err) {
      return;
    }
    if (intent.kind === "screen") show(intent);
  });
}

let resizeTimer = 0;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(register, RESIZE_DEBOUNCE_MS);
});
document.addEventListener("fullscreenchange", applyLabels);
fullscreenButton.addEventListener("click", () => document.documentElement.requestFullscreen());

applyLabels();
register();
setInterval(register, HEARTBEAT_MS);
loadSnapshot();
listen();
