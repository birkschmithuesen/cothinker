// CoThinker — surfaces/guest_view/static/guest_view.js: poster grid tap-to-open
// (issue #111 follow-up)
//
// Ported from the previous one-day application's static/app.js (the closing
// screen's poster grid): a tap on a poster card opens that one <article>'s
// hidden .app-story as a full-screen overlay (.app-open, toggled here), Back
// closes it again. No library (the previous application needed none
// either). Fetching/polling which tables are published is this surface's
// caller's concern, out of scope here -- this file only wires up the DOM
// the already-rendered page carries.

document.addEventListener("click", (ev) => {
  const main = document.getElementById("entries");
  if (!main || main.dataset.mode !== "list") {
    return;
  }
  const back = ev.target.closest(".app-back");
  if (back) {
    const open = back.closest(".app-entry.app-open");
    if (open) {
      open.classList.remove("app-open");
    }
    return;
  }
  const entry = ev.target.closest(".app-entry");
  if (entry && !entry.classList.contains("app-open")) {
    entry.classList.add("app-open");
    entry.scrollTop = 0;
  }
});
