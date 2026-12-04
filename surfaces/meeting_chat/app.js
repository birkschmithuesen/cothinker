// Meeting chat wiring (issue #208, ADR 0027): ?api= base, GET snapshot once,
// SSE events for the `chat:room` intent, POST actions for a message and for
// the display name (all in the shared chat.js). Every other intent kind is
// logged as "dropped <kind>" (ADR 0006).
import { mountChat } from "./chat.js";
import { TEXT } from "./texts.js";

const api = new URLSearchParams(location.search).get("api") || "/";

document.querySelector(".brand").textContent = TEXT.brand;
document.querySelector("h1").textContent = TEXT.title;
const chat = mountChat(document.body, { api, TEXT });

fetch(api + "snapshot")
  .then((response) => (response.ok ? response.json() : {}))
  .then((snapshot) => chat.applySnapshot(snapshot))
  .catch(() => {});

const events = new EventSource(api + "events");
events.addEventListener("view-intent", (event) => {
  const intent = JSON.parse(event.data);
  if (!chat.handleIntent(intent)) console.log("dropped " + intent.kind);
});
