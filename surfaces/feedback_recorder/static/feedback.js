(() => {
  const $ = (id) => document.getElementById(id);
  const W = document.body.dataset;
  const params = new URLSearchParams(location.search);
  const TOKEN = params.get("t") || "";
  const TABLE = params.get("table") || "";
  const SEAT = params.get("seat") || "";
  $("info").textContent = W.info;

  // Screen stays on while this page is open.
  let videoWake = false;
  function keepAwake() {
    if ("wakeLock" in navigator) {
      navigator.wakeLock.request("screen").catch(() => keepAwakeVideo());
      return;
    }
    keepAwakeVideo();
  }
  function keepAwakeVideo() {
    if (videoWake) return;
    videoWake = true;
    const c = document.createElement("canvas");
    c.width = c.height = 2;
    const g = c.getContext("2d");
    let n = 0;
    setInterval(() => { g.fillStyle = (n++ % 2) ? "rgb(0 0 0)" : "rgb(1 1 1)"; g.fillRect(0, 0, 2, 2); }, 1000);
    const v = $("wake-video");
    v.muted = true;
    v.srcObject = c.captureStream(1);
    v.play().catch(() => { videoWake = false; });
  }

  let savedCount = 0;
  function setSaved(n) { savedCount = n; $("saved").textContent = W.saved.replace("{n}", savedCount); }
  function setStatus(s) { $("status").textContent = s; }

  let stream = null, recorder = null, chunks = [];
  let pendingBlob = null;

  function pickMimeType() {
    if (!window.MediaRecorder || !MediaRecorder.isTypeSupported) return "";
    for (const t of ["audio/webm;codecs=opus", "audio/mp4"]) {
      if (MediaRecorder.isTypeSupported(t)) return t;
    }
    return "";
  }

  async function upload(blob) {
    setStatus(W.uploading);
    $("retry").hidden = true;
    try {
      const res = await fetch(
        `/feedback/upload?t=${encodeURIComponent(TOKEN)}&table=${encodeURIComponent(TABLE)}&seat=${encodeURIComponent(SEAT)}`,
        { method: "POST", headers: { "Content-Type": blob.type || "application/octet-stream" }, body: blob });
      if (!res.ok) throw new Error(`upload failed: ${res.status}`);
      pendingBlob = null;
      setSaved(savedCount + 1);
      setStatus(W.savedOk);
    } catch (e) {
      pendingBlob = blob;
      setStatus(W.uploadFailed);
      $("retry").hidden = false;
    }
  }

  async function startRecording() {
    keepAwake();
    setStatus("");
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      setStatus(W.micDenied);
      return;
    }
    const mimeType = pickMimeType();
    recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
    chunks = [];
    recorder.ondataavailable = (e) => { if (e.data && e.data.size > 0) chunks.push(e.data); };
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
      chunks = [];
      upload(blob);
    };
    recorder.start();
    $("speak").hidden = true;
    $("done").hidden = false;
    setStatus(W.recording);
  }

  function stopRecording() {
    if (recorder && recorder.state !== "inactive") recorder.stop();
    $("done").hidden = true;
    $("speak").hidden = false;
  }

  if (!window.MediaRecorder || !navigator.mediaDevices) {
    $("speak").disabled = true;
    setStatus(W.unsupported);
  } else {
    $("speak").addEventListener("click", startRecording);
    $("done").addEventListener("click", stopRecording);
    $("retry").addEventListener("click", () => { if (pendingBlob) upload(pendingBlob); });
  }
})();
