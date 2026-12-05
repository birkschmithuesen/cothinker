// The meeting chat's logic (issue #208, ADR 0027), shared by every page that
// shows the chat: `surfaces/meeting_chat/` itself and `surfaces/meet_dev/`
// (issue #312). `surfaces/meet_dev/chat.js` is a byte copy of THIS file
// (a test pins it); edit here, then `cp` it over. Strings come in as `TEXT`
// (each surface's own `texts.js`), the page's own ids are looked up inside
// `root`. Text is only ever set through textContent.
const NAME_KEY = "cothinker.chat.name";

export function mountChat(root, { api, TEXT }) {
  const $ = (id) => root.querySelector("#" + id);
  const thread = $("thread");
  const notice = $("notice");
  const message = $("message");
  const nameInput = $("name");

  function label(selector, text) {
    root.querySelector(selector).textContent = text;
  }

  function applyLabels() {
    label('label[for="name"]', TEXT.nameLabel);
    label("#name-button", TEXT.nameButton);
    label('label[for="message"]', TEXT.messageLabel);
    label("#send-button", TEXT.sendButton);
    label("#empty", TEXT.empty);
    message.placeholder = TEXT.messagePlaceholder;
  }

  function item(m) {
    const li = document.createElement("li");
    li.dataset.role = m.role;
    li.dataset.id = m.id;
    const who = document.createElement("div");
    who.className = "who";
    who.textContent = m.role === "agent" ? TEXT.agent : m.name || TEXT.guest;
    const text = document.createElement("div");
    text.className = "text";
    text.textContent = m.text;
    li.append(who, text);
    if (m.role === "participant" && TEXT.status[m.status]) {
      const status = document.createElement("div");
      status.className = "status";
      status.dataset.status = m.status;
      status.textContent = TEXT.status[m.status];
      li.append(status);
    }
    return li;
  }

  function render(messages) {
    thread.replaceChildren(...messages.map(item));
    $("empty").hidden = messages.length > 0;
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

  async function sendName(name, silent) {
    const status = await post({ kind: "edit", intent_id: "participant:name", text: name });
    if (silent) return;
    notice.textContent = status === 202 ? TEXT.nameSaved : status === 429 ? TEXT.tooFast : TEXT.sendFailed;
  }

  async function sendMessage() {
    const text = message.value.trim();
    if (!text) return;
    const status = await post({ kind: "message", intent_id: "chat:room", text });
    if (status === 202) {
      message.value = "";
      notice.textContent = "";
    } else {
      notice.textContent = status === 429 ? TEXT.tooFast : TEXT.sendFailed;
    }
  }

  $("name-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) return;
    localStorage.setItem(NAME_KEY, name);
    sendName(name);
  });

  $("send-form").addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage();
  });

  message.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
  });

  applyLabels();
  render([]);
  const stored = localStorage.getItem(NAME_KEY);
  if (stored) {
    nameInput.value = stored;
    sendName(stored, true);
  }

  return {
    // The chat of a `/snapshot` body (absent chat = empty thread).
    applySnapshot(snapshot) {
      render((snapshot.chat && snapshot.chat.messages) || []);
    },
    // A view intent of the `chat` kind; false for every other kind.
    handleIntent(intent) {
      if (intent.kind !== "chat") return false;
      render(intent.messages);
      return true;
    },
  };
}
