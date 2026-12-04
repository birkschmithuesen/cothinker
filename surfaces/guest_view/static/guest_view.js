// CoThinker — surfaces/guest_view/static/guest_view.js: carousel tap-to-open
// and auto-advance (issue #111 follow-up)
//
// Ported from the previous one-day application's static/app.js (the closing
// screen's carousel): a tap on a poster card opens that one <article>'s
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

// carousel auto-advance: one step every 4s, a touch/wheel/pointer pauses it
// for 10s, respects prefers-reduced-motion and stops while a story is open.
let carPauseUntil = 0;

["pointerdown", "wheel", "touchstart"].forEach((evName) => {
  document.addEventListener(evName, (ev) => {
    const main = document.getElementById("entries");
    if (main && main.contains(ev.target)) {
      carPauseUntil = Date.now() + 10000;
    }
  }, {passive: true});
});

function advanceCarousel() {
  const main = document.getElementById("entries");
  if (!main || main.dataset.mode !== "list") {
    return;
  }
  if (Date.now() < carPauseUntil || main.querySelector(".app-entry.app-open")) {
    return;
  }
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }
  const first = main.querySelector(".app-entry");
  if (!first) {
    return;
  }
  const gap = parseFloat(getComputedStyle(main).columnGap || getComputedStyle(main).gap || "0");
  const step = first.getBoundingClientRect().width + gap;
  const end = main.scrollWidth - main.clientWidth - 2;
  main.scrollTo({left: main.scrollLeft >= end ? 0 : main.scrollLeft + step, behavior: "smooth"});
}

setInterval(advanceCarousel, 4000);
