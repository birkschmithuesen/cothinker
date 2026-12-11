// tools/parity/fakes/mic_shim.js
// Parity harness mic shim (issue #384, design section 6.1). Added as an init script to every
// phone page of both builds, so the browser-level mic behaviour is identical by construction.
(() => {
  const md = navigator.mediaDevices;
  if (!md || window.__parityMic) return;
  const realGUM = md.getUserMedia.bind(md);
  const tracks = new Set();
  const contexts = new Set();
  let mode = "allowed";
  let lastError = null;
  for (const name of ["AudioContext", "webkitAudioContext"]) {
    const Real = window[name];
    if (!Real) continue;
    window[name] = class extends Real {
      constructor(...args) { super(...args); contexts.add(this); }
    };
  }
  md.getUserMedia = async (constraints) => {
    if (mode === "blocked") { lastError = "blocked"; throw new DOMException("parity: blocked", "NotAllowedError"); }
    if (mode === "busy") { lastError = "busy"; throw new DOMException("parity: busy", "NotReadableError"); }
    if (mode === "hang") { lastError = "hang"; return new Promise(() => {}); }
    const stream = await realGUM(constraints);
    stream.getAudioTracks().forEach((t) => tracks.add(t));
    lastError = null;
    return stream;
  };
  if (navigator.permissions && navigator.permissions.query) {
    const realQuery = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = async (desc) => {
      if (desc && desc.name === "microphone") {
        const state = mode === "blocked" ? "denied" : mode === "allowed" ? "granted" : "prompt";
        return { state, name: "microphone", onchange: null, addEventListener() {}, removeEventListener() {} };
      }
      return realQuery(desc);
    };
  }
  window.__parityMic = (m) => {
    if (m === "suspended") {
      tracks.forEach((t) => { t.stop(); t.dispatchEvent(new Event("ended")); });
      tracks.clear();
      contexts.forEach((c) => { if (c.state === "running") c.suspend(); });
    } else if (m === "resume") {
      mode = "allowed";
      contexts.forEach((c) => { if (c.state === "suspended") c.resume(); });
    } else {
      mode = m;
    }
    return mode;
  };
  window.__parityMicState = () => ({
    mode,
    lastError,
    liveTracks: [...tracks].filter((t) => t.readyState === "live").length,
    contexts: [...contexts].map((c) => c.state),
  });
})();
