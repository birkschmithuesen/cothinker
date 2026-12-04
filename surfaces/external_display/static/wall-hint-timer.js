// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

export function wallCenterU(walls, referenceW, name) {
  let x = 0;
  for (const w of walls) {
    if (w.name === name) return (x + w.width / 2) / referenceW;
    x += w.width;
  }
  return null;
}

export function roleFindingActive(startedAtMs, nowMs, durationMs) {
  if (typeof startedAtMs !== "number") return false;
  const elapsed = nowMs - startedAtMs;
  return elapsed >= 0 && elapsed < durationMs;
}

// mm:ss countdown, clamped at 0 -- a shared "time left" display never counts
// into the negative once roleFindingActive() above has already turned false.
export function formatCountdown(remainingMs) {
  const s = Math.max(0, Math.ceil(remainingMs / 1000));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}

export function beforeFirstGo(roomStartedAtMs) {
  return typeof roomStartedAtMs !== "number";
}

// `milestones` is state.cue_milestones (name -> index in the phase bar): the layout's
// "login" milestone is the cue where people log in; every cue before it is the arrival.
export function milestoneReached(milestones, name, cueIndex) {
  const at = milestones && milestones[name];
  return typeof at === "number" && typeof cueIndex === "number" && cueIndex >= at;
}

export function inQ0Window(cueIndex, roomStartedAtMs, milestones) {
  if (typeof cueIndex !== "number") return beforeFirstGo(roomStartedAtMs);
  const login = milestones && milestones.login;
  return typeof login === "number" && cueIndex <= login;
}

export function q0WallHint(cueIndex, anyLoggedIn, milestones) {
  const login = milestones && milestones.login;
  if (typeof cueIndex === "number" && typeof login === "number") {
    return cueIndex < login ? "arrive" : cueIndex === login ? "login" : null;
  }
  if (typeof cueIndex === "number") return null;
  return anyLoggedIn ? "login" : "arrive";
}

export function effectiveWallHint(key, feedbackRoundActive) {
  return key === "feedback" && !feedbackRoundActive ? "prologue" : key;
}

export function effectiveWorkshopStep(workshopStep, roomCueIndex) {
  return typeof roomCueIndex === "number" ? null : workshopStep;
}

const LATER = new Set(["roleFinding", "introduce", "interview", "sort", "prologue", "feedback"]);
export function wifiQrVisible(wallHint) {
  return wallHint !== "arrive" && !LATER.has(wallHint);
}
