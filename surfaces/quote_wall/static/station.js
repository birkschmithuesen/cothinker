// The quote station's reference page (issue #380, blocks 2-4). State comes only from
// the snapshot's `quote_wall.station` (surfaces/contract/quote_wall.py) and its push;
// taps go to POST <api>station/actions; audio goes through offline-buffer.js.
import { TEXT } from "./station-texts.js";
import { createKeyboard } from "./keyboard.js";
import { createStationAudio, resumePending } from "./offline-buffer.js";

const params = new URLSearchParams(location.search);
const api = params.get("api") || "/";
const capture = params.get("capture") || "../capture/";
const $ = (id) => document.getElementById(id);
const root = document.documentElement;

let station = null;
let mic = null;
let pcmBeforeId = [];
let audio = null;
let audioFor = null;

async function act(body) {
  try {
    await fetch(`${api}station/actions`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch (err) {
    $("net").textContent = TEXT.unreachable;
  }
}

function setNet(state) {
  root.dataset.net = state;
  $("net").textContent = TEXT.net[state] || "";
}

async function openMic(onPcm) {
  if (window.__stationOpenMic) return window.__stationOpenMic(onPcm);   // test seam
  const stream = await navigator.mediaDevices.getUserMedia({ audio: {
    channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  const ctx = new AudioContext();
  await ctx.audioWorklet.addModule(`${capture}audio-worklet.js`);
  const node = new AudioWorkletNode(ctx, "table-capture", { numberOfInputs: 1, numberOfOutputs: 0 });
  node.port.onmessage = (e) => { if (e.data && e.data.kind === "pcm") onPcm(e.data.buf); };
  ctx.createMediaStreamSource(stream).connect(node);
  await ctx.resume();
  return { stop() { stream.getTracks().forEach((t) => t.stop()); ctx.close(); } };
}

function onPcm(buf) {
  if (audio) audio.pushPcm(buf); else pcmBeforeId.push(buf);
}

async function startRecording() {
  pcmBeforeId = [];
  act({ kind: "tap", intent_id: "station:record", target: "record", payload: { op: "start" } });
  mic = await openMic(onPcm);
}

function attachAudio(cid) {
  audioFor = cid;
  audio = createStationAudio({ baseUrl: api, contributionId: cid, onState: setNet });
  for (const buf of pcmBeforeId) audio.pushPcm(buf);
  pcmBeforeId = [];
}

function endRecording() {
  if (mic) mic.stop();
  mic = null;
  if (audio) audio.stop();
  audio = null;
}

function renderQuestions(st) {
  $("questions").replaceChildren(...st.questions.map((q) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.option = q.id;
    button.textContent = q.text;
    button.addEventListener("click", () => act({ kind: "choose", intent_id: "station:question", option: q.id }));
    return button;
  }));
}

function renderPoster(st) {
  const fig = $("poster");
  fig.hidden = st.poster_state !== "ready";
  if (st.poster) {
    fig.querySelector("blockquote").textContent = st.poster.quote;
    fig.querySelector("figcaption").textContent = `${st.poster.crew} · ${st.poster.question}`;
  }
  $("poster-status").textContent = st.poster_state === "pending" ? TEXT.posterPending
    : st.poster_state === "no_quote" ? TEXT.noQuote : "";
}

function render(st) {
  if (!st) return;
  const entered = !station || station.phase !== st.phase;
  station = st;
  root.dataset.phase = st.phase;
  for (const section of document.querySelectorAll("section[data-phase]")) section.hidden = section.dataset.phase !== st.phase;
  const question = st.questions.find((q) => q.id === st.question_id);
  for (const el of document.querySelectorAll("[data-question]")) el.textContent = question ? question.text : "";
  $("paused").hidden = !st.paused;
  $("paused-text").textContent = st.paused ? TEXT.paused[st.paused_reason] : "";
  if (st.phase === "choose") renderQuestions(st);
  if (st.phase === "name") {
    $("crew").maxLength = st.crew_max_chars;
    if (entered) $("crew").value = "";
    $("crew-count").textContent = TEXT.nameHint(st.crew_max_chars);
  }
  $("record").textContent = st.recording ? TEXT.stop : TEXT.start;
  $("record").disabled = st.paused && !st.recording;
  if (st.phase === "poster") renderPoster(st);
  if (st.recording && st.contribution_id && audioFor !== st.contribution_id && mic) attachAudio(st.contribution_id);
  if (!st.recording && (mic || audio)) endRecording();
}

function onKey(key) {
  const input = $("crew");
  if (key === "Backspace") input.value = input.value.slice(0, -1);
  else if (input.value.length < input.maxLength) input.value += key;
}

async function refresh() {
  try {
    const response = await fetch(`${api}snapshot`);
    const snapshot = await response.json();
    render(snapshot.quote_wall && snapshot.quote_wall.station);
  } catch (err) {
    $("net").textContent = TEXT.unreachable;
  }
}

function tickCountdown() {
  if (!station || !station.recording || station.started_at == null) { $("countdown").textContent = ""; return; }
  const left = Math.max(0, Math.round(station.speak_s - (Date.now() / 1000 - station.started_at)));
  $("countdown").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
}

document.title = TEXT.title;
for (const el of document.querySelectorAll("[data-text]")) el.textContent = TEXT[el.dataset.text];
createKeyboard($("keyboard"), { onKey, labels: { space: TEXT.space, backspace: TEXT.backspace } });
$("crew-ok").addEventListener("click", () => act({ kind: "edit", intent_id: "station:crew", text: $("crew").value }));
$("record").addEventListener("click", () => {
  if (station && station.recording) act({ kind: "tap", intent_id: "station:record", target: "record", payload: { op: "stop" } });
  else startRecording();
});
for (const id of ["next-poster", "next-done"]) {
  $(id).addEventListener("click", () => act({ kind: "tap", intent_id: "station:next", target: "next", payload: {} }));
}
const events = new EventSource(`${api}events`);
events.addEventListener("open", refresh);
events.addEventListener("view-intent", (event) => {
  const intent = JSON.parse(event.data);
  if (intent.kind === "quote_wall") render(intent.station);
});
setInterval(tickCountdown, 250);
resumePending({ baseUrl: api, onState: setNet }).catch(() => {});
refresh();
