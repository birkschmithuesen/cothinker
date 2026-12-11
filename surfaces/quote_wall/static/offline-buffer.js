// Offline buffer for browser mic capture (issue #380, block 4; design spec Q18-Q21).
// Self-contained ES module, no dependency: an external station page includes it as is.
//
// Live: every 1 s chunk goes over the WebSocket as <4-byte big-endian seq><PCM>
// and stays in memory until the server acknowledges it. On a drop (socket
// close/error or the window "offline" event) the module closes the socket,
// moves every unacknowledged chunk and every further chunk of this
// contribution into IndexedDB, and never returns to the live socket for it.
// After reconnect it PUTs the stored chunks (idempotent), deleting each one
// after its 200, and on stop() POSTs complete; after 202 nothing is left.
export const CHUNK_BYTES = 32000;
export const DB_NAME = "cothinker-offline-audio";
const DB_VERSION = 1;
const PROBE_MS = 3000;
const ACK_WAIT_MS = 10000;

class HttpError extends Error {}

function request(req) {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function finished(tx) {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

function openDb(idb) {
  const req = idb.open(DB_NAME, DB_VERSION);
  req.onupgradeneeded = () => {
    const db = req.result;
    if (!db.objectStoreNames.contains("chunks")) db.createObjectStore("chunks", { keyPath: ["contribution_id", "seq"] });
    if (!db.objectStoreNames.contains("contributions")) db.createObjectStore("contributions", { keyPath: "contribution_id" });
  };
  return request(req);
}

const range = (cid) => IDBKeyRange.bound([cid, 0], [cid, Number.MAX_SAFE_INTEGER]);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function storedChunks(db, cid) {
  return request(db.transaction("chunks").objectStore("chunks").getAll(range(cid)));
}

export async function countRecords(indexedDBImpl = indexedDB) {
  const db = await openDb(indexedDBImpl);
  const tx = db.transaction(["chunks", "contributions"]);
  const counts = await Promise.all([request(tx.objectStore("chunks").count()),
    request(tx.objectStore("contributions").count())]);
  db.close();
  return counts[0] + counts[1];
}

function frame(seq, pcm) {
  const out = new Uint8Array(4 + pcm.byteLength);
  new DataView(out.buffer).setUint32(0, seq, false);
  out.set(new Uint8Array(pcm), 4);
  return out.buffer;
}

function socketUrl(baseUrl, cid) {
  const url = new URL(`${baseUrl}station/audio`, location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.searchParams.set("contribution", cid);
  return url.href;
}

export function createStationAudio({ baseUrl, contributionId, onState = () => {}, live = true, count = null,
  WebSocketImpl = WebSocket, fetchImpl = (...args) => fetch(...args), indexedDBImpl = indexedDB,
  windowImpl = window }) {
  const cid = contributionId;
  const path = `${baseUrl}station/contributions/${encodeURIComponent(cid)}`;
  let state = live ? "live" : "offline";
  let nextSeq = 0;
  let pending = new Uint8Array(0);
  const unacked = new Map();
  let stopped = !live;
  let finalCount = live ? null : count;
  let liveFinished = false;
  let draining = null;
  let probe = null;
  let writes = Promise.resolve();
  const dbReady = openDb(indexedDBImpl);
  let resolveDone;
  let rejectDone;
  const done = new Promise((resolve, reject) => { resolveDone = resolve; rejectDone = reject; });
  done.catch(() => {});

  const setState = (next) => { if (state !== next) { state = next; onState(next); } };
  const byseq = () => [...unacked.entries()].sort((a, b) => a[0] - b[0]);

  let socket = null;
  if (live) {
    socket = new WebSocketImpl(socketUrl(baseUrl, cid));
    socket.binaryType = "arraybuffer";
    socket.onopen = () => { for (const [seq, pcm] of byseq()) socket.send(frame(seq, pcm)); };
    socket.onmessage = (m) => {
      if (typeof m.data !== "string") return;
      const msg = JSON.parse(m.data);
      if (msg.type === "ack") unacked.delete(msg.seq);
    };
    socket.onclose = () => { if (!liveFinished) goOffline(); };
    socket.onerror = () => { if (!liveFinished) goOffline(); };
  }
  const onOffline = () => (state === "live" ? goOffline() : unreachable());
  const onOnline = () => kick();
  windowImpl.addEventListener("offline", onOffline);
  windowImpl.addEventListener("online", onOnline);

  function persist(fn) {
    writes = writes.then(async () => {
      const db = await dbReady;
      const tx = db.transaction(["chunks", "contributions"], "readwrite");
      fn(tx);
      tx.objectStore("contributions").put({ contribution_id: cid, count: finalCount });
      await finished(tx);
    });
    return writes;
  }

  const store = (seq, pcm) => persist((tx) => tx.objectStore("chunks").put({ contribution_id: cid, seq, pcm }));

  function goOffline() {
    if (state !== "live") return;
    setState("offline");
    try { socket.close(); } catch (err) { /* already closed */ }
    for (const [seq, pcm] of byseq()) store(seq, pcm);
    unacked.clear();
    startProbe();
  }

  function unreachable() {
    if (state === "sent" || state === "failed") return;
    setState("offline");
    startProbe();
  }

  function startProbe() {
    if (probe) return;
    probe = setInterval(async () => {
      try {
        const r = await fetchImpl(`${baseUrl}station/health`, { cache: "no-store" });
        if (r.status === 204) kick();
      } catch (err) { /* still offline */ }
    }, PROBE_MS);
  }

  function stopProbe() { clearInterval(probe); probe = null; }

  function send(seq, pcm) {
    if (state === "live") {
      unacked.set(seq, pcm);
      if (socket.readyState === 1) socket.send(frame(seq, pcm));
    } else {
      store(seq, pcm);
      kick();
    }
  }

  function cut(final) {
    while (pending.byteLength >= CHUNK_BYTES || (final && pending.byteLength >= 2)) {
      const n = Math.min(CHUNK_BYTES, pending.byteLength - (pending.byteLength % 2));
      const pcm = pending.slice(0, n).buffer;
      pending = pending.slice(n);
      send(nextSeq++, pcm);
    }
  }

  function pushPcm(buffer) {
    if (stopped) return;
    const add = new Uint8Array(buffer);
    const merged = new Uint8Array(pending.byteLength + add.byteLength);
    merged.set(pending);
    merged.set(add, pending.byteLength);
    pending = merged;
    cut(false);
  }

  function kick() {
    if (state === "live" || state === "sent" || state === "failed" || draining) return;
    draining = drain().finally(() => { draining = null; });
  }

  async function drain() {
    setState("uploading");
    try {
      await writes;
      const db = await dbReady;
      let batch = await storedChunks(db, cid);
      while (batch.length) {
        for (const rec of batch) {
          const r = await fetchImpl(`${path}/chunks/${rec.seq}`, {
            method: "PUT", headers: { "Content-Type": "application/octet-stream" }, body: rec.pcm });
          if (r.status === 404) { await forget(); throw new HttpError(`chunk ${rec.seq}: unknown contribution`); }
          if (r.status === 409) { await forget(); settleSent(); return; }
          if (!r.ok) throw new HttpError(`chunk ${rec.seq}: ${r.status}`);
          const tx = db.transaction("chunks", "readwrite");
          tx.objectStore("chunks").delete([cid, rec.seq]);
          await finished(tx);
        }
        await writes;
        batch = await storedChunks(db, cid);
      }
      stopProbe();
      if (stopped) await complete();
    } catch (err) {
      if (err instanceof HttpError) fail(err); else unreachable();
    }
  }

  async function complete() {
    const r = await fetchImpl(`${path}/complete`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ count: finalCount }) });
    if (r.status === 404) { await forget(); throw new HttpError("complete: unknown contribution"); }
    if (r.status === 409 && await alreadyComplete(r)) { await forget(); settleSent(); return; }
    if (r.status !== 202) throw new HttpError(`complete: ${r.status}`);
    await forget();
    settleSent();
  }

  async function alreadyComplete(r) {
    try { return (await r.json()).detail === "contribution already complete"; } catch (err) { return false; }
  }

  // Delete every stored record of this contribution (the server will never need them).
  async function forget() {
    await writes.catch(() => {});
    const db = await dbReady;
    const tx = db.transaction(["chunks", "contributions"], "readwrite");
    tx.objectStore("chunks").delete(range(cid));
    tx.objectStore("contributions").delete(cid);
    await finished(tx);
  }

  function settleSent() {
    cleanup();
    setState("sent");
    resolveDone();
  }

  function cleanup() {
    stopProbe();
    windowImpl.removeEventListener("offline", onOffline);
    windowImpl.removeEventListener("online", onOnline);
  }

  function fail(err) {
    cleanup();
    setState("failed");
    rejectDone(err);
  }

  async function stop() {
    if (stopped && live) return done;
    stopped = true;
    cut(true);
    finalCount = nextSeq;
    if (state === "live") {
      const start = Date.now();
      while (unacked.size && state === "live" && Date.now() - start < ACK_WAIT_MS) await sleep(50);
      if (state === "live" && unacked.size) goOffline();
    }
    if (state === "live") {
      liveFinished = true;
      socket.close();
      setState("uploading");
      try { await complete(); } catch (err) { if (err instanceof HttpError) fail(err); else unreachable(); }
    } else {
      await persist(() => {});
      kick();
    }
    return done;
  }

  if (!live) kick();
  return { pushPcm, stop, done, state: () => state, pendingAcks: () => unacked.size };
}

export async function resumePending({ baseUrl, onState = () => {}, fetchImpl, indexedDBImpl = indexedDB } = {}) {
  const db = await openDb(indexedDBImpl);
  const records = await request(db.transaction("contributions").objectStore("contributions").getAll());
  for (const rec of records) {
    const chunks = await storedChunks(db, rec.contribution_id);
    const count = rec.count ?? (chunks.length ? chunks[chunks.length - 1].seq + 1 : 0);
    const audio = createStationAudio({ baseUrl, contributionId: rec.contribution_id, onState, live: false, count,
      ...(fetchImpl ? { fetchImpl } : {}), indexedDBImpl });
    await audio.done.catch(() => {});
  }
  db.close();
}
