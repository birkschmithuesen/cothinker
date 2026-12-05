// Meet-dev wiring (issue #312): ?api= base, GET snapshot once, one SSE
// stream feeding both panes, POST actions for the chat (in the shared
// chat.js). Every other intent kind is logged as "dropped <kind>" (ADR 0006).
import { mountChat } from "./chat.js";
import { mountTranscript } from "./transcript.js";
import { TEXT } from "./texts.js";

const api = new URLSearchParams(location.search).get("api") || "/";

document.querySelector(".brand").textContent = TEXT.brand;
document.querySelector("h1").textContent = TEXT.title;
document.getElementById("transcript-title").textContent = TEXT.transcriptTitle;
document.getElementById("chat-title").textContent = TEXT.chatTitle;

const transcript = mountTranscript(document.getElementById("transcript-pane"), { TEXT });
const chat = mountChat(document.getElementById("chat"), { api, TEXT });

fetch(api + "snapshot")
  .then((response) => (response.ok ? response.json() : {}))
  .then((snapshot) => {
    transcript.applySnapshot(snapshot);
    chat.applySnapshot(snapshot);
  })
  .catch(() => {});

const events = new EventSource(api + "events");
events.addEventListener("view-intent", (event) => {
  const intent = JSON.parse(event.data);
  if (!transcript.handleIntent(intent) && !chat.handleIntent(intent)) {
    console.log("dropped " + intent.kind);
  }
});
