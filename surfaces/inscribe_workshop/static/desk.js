// CoThinker — desk test page: wires the five same-origin
// iframes, the toolbar and a read-only live step/seq line. Never imports or edits
// table.js/table-state.js; the one thing it reuses from the phone page's own code is
// views.js's pure stepOf(), the same rule the phones use to label their current step.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
import { stepOf } from "./views.js";
import { STRINGS } from "./strings.js";

const DESK_TEST = STRINGS.deskTest;

const VIEWS = ["mic", "questions", "timer", "now", "all"];
const SIZES = { phone: { w: 390, h: 844 }, big: { w: 412, h: 915 } };
const GAP_PX = 8;

const params = new URLSearchParams(location.search);
const TOKEN = params.get("t") || "";
const TABLE = (location.pathname.match(/\/table\/(\d{2})\/desk/) || [])[1] || "00";
// `wt`: the wall's OWN token -- a single
// token for the whole wall server, unrelated to this table's own `t` above, so
// it needs its own query param. the desk page never knows
// WALL_TOKEN itself (no server-side templating here, see table.html/strings.js
// for the same non-templated pattern), so the operator appends `&wt=<token>` by hand
// when he opens this page; without it there is nothing useful to link to.
// override point 3: the link below
// points at /room, not /wall -- /room REPLACES the separate projector
// outputs completely; the param name stays `wt`/WALL_TOKEN, the same wall
// process token now also serves /room.
const WALL_TOKEN = params.get("wt") || "";

// Variant C is the default: column i is the phone at seat i+1, the hub decides
// what each one shows (the desk has to test the QR-code flow, and an old
// bookmarked desk link must land there too). `?seats=0` brings back the five fixed views
// of the travelling-phone mode.
const SEATS = params.get("seats") !== "0";

function frameUrl(view) {
  const p = new URLSearchParams(params);
  p.delete("seats");
  if (SEATS) p.set("seat", String(VIEWS.indexOf(view) + 1)); else p.set("view", view);
  return `/table/${TABLE}/?${p.toString()}`;
}

// Small tables: every seat column can be logged in/out on its own,
// so a 2-4 person table can be tested from the desk. `?on=1,2,3` picks the seats that start
// logged in (default: all five). Logged out = blank iframe = no socket, the hub sees an
// empty seat exactly as with a phone that never scanned its QR code.
const ON_PARAM = params.get("on");
const loggedIn = new Set(ON_PARAM === null ? [1, 2, 3, 4, 5]
  : ON_PARAM.split(",").map((x) => parseInt(x, 10)).filter((n) => n >= 1 && n <= 5));

function seatOf(view) { return VIEWS.indexOf(view) + 1; }

function setSeat(view, on) {
  const seat = seatOf(view);
  const frame = document.querySelector(`iframe[name="frame-${view}"]`);
  const btn = document.querySelector(`.phone[data-view="${view}"] .phone-login`);
  if (on) loggedIn.add(seat); else loggedIn.delete(seat);
  frame.src = on ? frameUrl(view) : "about:blank";
  if (btn) btn.textContent = on ? DESK_TEST.logOut : DESK_TEST.logIn;
  document.querySelector(`.phone[data-view="${view}"]`).classList.toggle("logged-out", !on);
}

function setFrameSrcs() {
  for (const view of VIEWS) {
    const frame = document.querySelector(`iframe[name="frame-${view}"]`);
    if (SEATS) {
      frame.setAttribute("allow", "microphone; autoplay");   // any seat records on its own turn
      document.querySelector(`.phone[data-view="${view}"] .phone-label`).textContent = DESK_TEST.seatLabel.replace("{n}", seatOf(view));
      const head = document.querySelector(`.phone[data-view="${view}"] .phone-head`);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "phone-login";
      btn.addEventListener("click", () => setSeat(view, !loggedIn.has(seatOf(view))));
      head.appendChild(btn);
      setSeat(view, loggedIn.has(seatOf(view)));
    } else {
      frame.src = frameUrl(view);
    }
  }
}

let sizeKey = "phone";

function applyLayout() {
  const size = SIZES[sizeKey];
  const avail = Math.max(100, (window.innerWidth - GAP_PX * (VIEWS.length - 1) - 16) / VIEWS.length);
  const scale = Math.min(1, avail / size.w);
  for (const view of VIEWS) {
    const wrap = document.querySelector(`.phone[data-view="${view}"] .frame-wrap`);
    const frame = wrap.querySelector(".phone-frame");
    wrap.style.width = `${Math.round(size.w * scale)}px`;
    wrap.style.height = `${Math.round(size.h * scale)}px`;
    frame.style.width = `${size.w}px`;
    frame.style.height = `${size.h}px`;
    frame.style.transform = `scale(${scale})`;
  }
}

function reload(view) {
  if (SEATS && !loggedIn.has(seatOf(view))) return;   // a logged-out seat stays logged out
  const frame = document.querySelector(`iframe[name="frame-${view}"]`);
  try {
    frame.contentWindow.location.reload();
  } catch (e) {
    frame.src = frameUrl(view);               // cross-origin or not-yet-loaded: re-point it
  }
}

function sizeLabel() {
  return sizeKey === "phone" ? "412x915" : "390x844";
}

function wireToolbar() {
  document.getElementById("table-label").textContent = DESK_TEST.tableLabel.replace("{nn}", TABLE);
  if (WALL_TOKEN) {
    const link = document.getElementById("wall-link");
    link.href = `/room?t=${encodeURIComponent(WALL_TOKEN)}`;
    link.style.display = "";
  }
  document.getElementById("reload-all").textContent = DESK_TEST.reloadAll;
  document.getElementById("reload-all").addEventListener("click", () => { for (const v of VIEWS) reload(v); });
  document.getElementById("next-step").textContent = DESK_TEST.nextStepFallback;
  for (const opt of document.querySelectorAll("#jump-target option")) {
    opt.textContent = DESK_TEST.jumpTarget[opt.value] || opt.value;
  }
  document.getElementById("jump-go").textContent = DESK_TEST.jump;
  document.getElementById("reset-table").textContent = DESK_TEST.resetTable;
  document.getElementById("demo-banner").textContent = DESK_TEST.demoMaterial;
  document.getElementById("assign-role").textContent = DESK_TEST.assignRole;
  document.getElementById("skip-roles").textContent = DESK_TEST.skipRoles;
  document.getElementById("solo-hint").textContent = DESK_TEST.soloHint;
  document.getElementById("next-question").textContent = DESK_TEST.nextQuestion;
  const sizeBtn = document.getElementById("size-toggle");
  sizeBtn.textContent = sizeLabel();
  sizeBtn.addEventListener("click", () => {
    sizeKey = sizeKey === "phone" ? "big" : "phone";
    sizeBtn.textContent = sizeLabel();
    applyLayout();
  });
  for (const btn of document.querySelectorAll(".phone-reload")) {
    btn.addEventListener("click", () => reload(btn.dataset.view));
  }
  window.addEventListener("resize", applyLayout);
}

// Live line + state header: a sixth socket on the same
// /table/NN/ws the phones use (view "all", hello client "desk"). Started as read-only;
// now also the one socket the jump/reset/role controls below send "desk_control" on --
// the hub accepts that message kind ONLY from a socket whose hello said client "desk",
// so a phone can never trigger it. Every jump
// still goes through the hub's own Table.enter_step()/flow -- the five phone iframes
// pick up the result through their OWN socket, exactly as a real "Next" would; this
// page never reaches into phone.js/table-state.js to push a view itself. The one
// other thing this socket sends is #fallback-toggle below: the STT operator override has no phone-job equivalent to take over, so it also
// goes out here as force_fallback/force_live.
let liveWs = null;
let lastStep = null, lastQuestions = null, lastSeq = null, lastTurn = null, lastStatus = null;
let lastStt = null;
// The hub's desk_state (manual phases, pending phase, phase timer base).
let deskState = null;

function fmtClock(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function renderPhaseBar() {
  const bar = document.getElementById("phase-bar");
  if (!deskState) { bar.hidden = true; return; }
  bar.hidden = false;
  const step = deskState.step;
  document.getElementById("phase-name").textContent =
    (DESK_TEST.phaseLabel[step] || step || DESK_TEST.phaseLabel.null)
    + (deskState.manual ? DESK_TEST.manualSuffix : DESK_TEST.autoSuffix);
  const t0 = step === null ? (deskState.interview_t0 || deskState.phase_t0) : deskState.phase_t0;
  const limit_s = step === null ? deskState.interview_max_s : (step === "sort" ? deskState.block_s : null);
  const el = document.getElementById("phase-timer");
  const now = performance.timeOrigin + performance.now();
  const elapsed = t0 ? now - t0 : 0;
  el.textContent = limit_s ? `${fmtClock(elapsed)} / ${fmtClock(limit_s * 1000)}` : fmtClock(elapsed);
  el.classList.toggle("over", !!limit_s && elapsed > limit_s * 1000);
  const pend = document.getElementById("phase-pending");
  pend.hidden = !deskState.pending;
  pend.textContent = deskState.pending
    ? DESK_TEST.readyPrefix.replace("{phase}", DESK_TEST.phaseLabel[deskState.pending] || deskState.pending) : "";
  const nextBtn = document.getElementById("phase-next");
  nextBtn.textContent = deskState.pending
    ? (DESK_TEST.nextLabel[deskState.pending] || DESK_TEST.nextPhaseFallback) : DESK_TEST.nextStepFallback;
  nextBtn.classList.toggle("due", !!deskState.pending);
}
setInterval(renderPhaseBar, 1000);
let soloOn = false;
// the table's fixed ring-start role, from the `turn` event's
// additive `start_role` field -- absent on an old hub, so this degrades to nothing.
let lastStartRole = null;

function renderLive() {
  const step = stepOf({ step: lastStep, questions: lastQuestions });
  const seq = lastSeq === null ? "" : ` · seq ${lastSeq}`;
  const start = lastStartRole === null ? "" : ` · start ${lastStartRole}`;
  document.getElementById("live-line").textContent = `step ${step}${seq}${start}`;
  renderStateHeader(step);
}

// (c): one always-visible line, pulled from the hub's own "turn"/"questions"/"status"
// events this socket already receives -- no parallel tracking of its own.
function renderStateHeader(step) {
  const lap = lastTurn && typeof lastTurn.lap === "number" ? lastTurn.lap : "-";
  const turnState = lastTurn && lastTurn.state ? lastTurn.state : "-";
  const expected = lastTurn && lastTurn.expected_label ? lastTurn.expected_label : "-";
  const asker = (lastQuestions && lastQuestions.asker) || "-";
  const interviewee = (lastQuestions && lastQuestions.interviewee) || "-";
  const stt = (lastStatus && lastStatus.stt) || "-";
  const solo = soloOn ? " · SOLO" : "";
  document.getElementById("state-header").textContent =
    `step ${step} · lap ${lap} · turn ${turnState} · expected ${expected} · ${asker} -> ${interviewee} · stt ${stt}${solo}`;
}

function sendControl(msg) {
  if (!liveWs || liveWs.readyState !== WebSocket.OPEN) return;
  liveWs.send(JSON.stringify({ type: "desk_control", table: TABLE, ...msg }));
}

function showDemoBanner(on) {
  document.getElementById("demo-banner").hidden = !on;
}

function onDeskControlResult(ev) {
  if (ev.ok === false) {
    window.alert(DESK_TEST.controlFailed.replace("{error}", ev.error || DESK_TEST.unknownError));
    return;
  }
  if (ev.action === "jump" || ev.action === "next_step") {
    showDemoBanner(ev.demo_material === true);
  } else if (ev.action === "solo_test") {
    soloOn = ev.on === true;
    document.getElementById("solo-toggle").checked = soloOn;
    document.getElementById("next-question").hidden = !soloOn;
  }
}

function wireControls() {
  document.getElementById("next-step").addEventListener("click", () => sendControl({ action: "next_step" }));
  document.getElementById("phase-next").addEventListener("click", () => sendControl({ action: "next_step" }));
  document.getElementById("jump-go").addEventListener("click", () => {
    const target = document.getElementById("jump-target").value;
    const turn = parseInt(document.getElementById("jump-turn").value, 10);
    const msg = { action: "jump", target };
    if (target === "interview_turn" && Number.isInteger(turn) && turn > 0) msg.turn = turn;
    sendControl(msg);
  });
  document.getElementById("reset-table").addEventListener("click", () => {
    if (!window.confirm(DESK_TEST.confirmReset)) return;
    sendControl({ action: "reset" });
  });
  document.getElementById("assign-role").addEventListener("click", () => sendControl({ action: "assign_role" }));
  document.getElementById("skip-roles").addEventListener("click", () => sendControl({ action: "skip_roles" }));
  document.getElementById("solo-toggle").addEventListener("change", (e) => {
    sendControl({ action: "solo_test", on: e.target.checked });
  });
  // (d): "Next question" sends the same next_step action a real swipe would -- the
  // asker's half of the pair a lone voice can't play, never a parallel code path.
  document.getElementById("next-question").addEventListener("click", () => sendControl({ action: "next_step" }));
}

function renderFallbackToggle() {
  const btn = document.getElementById("fallback-toggle");
  btn.disabled = liveWs === null || liveWs.readyState !== WebSocket.OPEN;
  btn.dataset.stt = lastStt || "";
  btn.textContent = lastStt === "fallback" ? DESK_TEST.forceLive : DESK_TEST.forceFallback;
}

function wireFallbackToggle() {
  document.getElementById("fallback-toggle").addEventListener("click", () => {
    if (liveWs === null || liveWs.readyState !== WebSocket.OPEN) return;
    liveWs.send(JSON.stringify({ type: lastStt === "fallback" ? "force_live" : "force_fallback" }));
  });
}

function connectLive() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  let ws;
  try {
    ws = new WebSocket(`${proto}://${location.host}/table/${TABLE}/ws?t=${encodeURIComponent(TOKEN)}`);
  } catch (e) {
    setTimeout(connectLive, 1000);
    return;
  }
  liveWs = ws;
  ws.onopen = () => {
    ws.send(JSON.stringify({
      type: "hello", table: TABLE, client: "desk",
      clock: performance.timeOrigin + performance.now(), view: "all",
    }));
    renderFallbackToggle();
  };
  ws.onmessage = (m) => {
    if (typeof m.data !== "string") return;
    let ev;
    try { ev = JSON.parse(m.data); } catch (e) { return; }
    if (!ev || typeof ev !== "object") return;
    if (typeof ev.seq === "number") lastSeq = ev.seq;
    if (ev.type === "step") lastStep = typeof ev.step === "string" ? ev.step : null;   // null: the interview
    if (ev.type === "questions") lastQuestions = ev;
    if (ev.type === "turn") {
      lastTurn = ev;
      if (typeof ev.start_role === "string") lastStartRole = ev.start_role;
    }
    if (ev.type === "status") {
      lastStatus = ev;
      if (typeof ev.stt === "string") { lastStt = ev.stt; renderFallbackToggle(); }
    }
    if (ev.type === "desk_control_result") onDeskControlResult(ev);
    if (ev.type === "desk_state") { deskState = ev; renderPhaseBar(); }
    renderLive();
  };
  ws.onclose = () => { liveWs = null; renderFallbackToggle(); setTimeout(connectLive, 1000); };
  ws.onerror = () => {};
}

setFrameSrcs();
wireToolbar();
wireControls();
wireFallbackToggle();
renderFallbackToggle();
applyLayout();
connectLive();
