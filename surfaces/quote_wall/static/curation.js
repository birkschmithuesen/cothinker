// The curation page (issue #380): list every published quote, newest first, and
// deactivate or re-activate one at a time. API: /curation/api/* with a Bearer password.
import { TEXT } from "./curation-texts.js";

const KEY = "cothinker-curation-password";  // pragma: allowlist secret
const REFRESH_MS = 10000;
const $ = (id) => document.getElementById(id);

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

async function call(path, options = {}) {
  const headers = { ...(options.headers || {}), Authorization: `Bearer ${sessionStorage.getItem(KEY) || ""}` };
  return fetch(`/curation/api/${path}`, { ...options, headers });
}

function showLogin(message) {
  $("login").hidden = false;
  $("list").hidden = true;
  $("login-error").textContent = message || "";
  $("login-error").hidden = !message;
}

function row(item) {
  const li = el("li", undefined, { "data-item": item.id, "data-active": String(item.active) });
  li.append(el("blockquote", item.quote));
  li.append(el("p", `${item.crew} · ${item.question} · ${new Date(item.published_at).toLocaleString()}`,
    { class: "meta" }));
  if (!item.active) li.append(el("span", TEXT.inactive, { class: "badge" }));
  const button = el("button", item.active ? TEXT.deactivate : TEXT.activate, { type: "button" });
  button.addEventListener("click", () => toggle(item, li));
  li.append(button);
  return li;
}

async function toggle(item, li) {
  const response = await call(`items/${encodeURIComponent(item.id)}/active`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active: !item.active }),
  });
  if (response.status === 401) return showLogin(TEXT.wrongPassword);
  if (!response.ok) { $("status").textContent = TEXT.failed; return; }
  li.replaceWith(row(await response.json()));
}

async function load() {
  let response;
  try { response = await call("items"); } catch { $("status").textContent = TEXT.failed; return; }
  if (response.status === 401) return showLogin(TEXT.wrongPassword);
  if (response.status === 503) return showLogin(TEXT.unavailable);
  if (!response.ok) { $("status").textContent = TEXT.failed; return; }
  const { items } = await response.json();
  $("login").hidden = true;
  $("list").hidden = false;
  $("list").replaceChildren(...items.map(row));
  $("status").textContent = items.length ? "" : TEXT.empty;
}

$("title").textContent = TEXT.title;
$("password-label").textContent = TEXT.passwordLabel;
$("login-button").textContent = TEXT.login;
$("login").addEventListener("submit", (event) => {
  event.preventDefault();
  sessionStorage.setItem(KEY, $("password").value);
  load();
});
if (sessionStorage.getItem(KEY)) load();
setInterval(() => { if (!$("list").hidden) load(); }, REFRESH_MS);
