// The room display's quote-wall layout (issue #380, block 5): a live ticker of the
// current contribution and a carousel of the active posters, newest first.
// Renders only the snapshot's `quote_wall` field (surfaces/contract/quote_wall.py).
// A new poster jumps to the front; a deactivated one leaves at the next render.
import { TEXT } from "./texts.js";

export function createQuoteWall({ root = document.getElementById("quote-wall"), rotateS = 10, now = () => Date.now() } = {}) {
  const posterEl = root.querySelector("#qw-poster");
  const emptyEl = root.querySelector('[data-empty="quote-wall"]');
  const tickerEl = root.querySelector("#qw-ticker");
  const stationEl = root.querySelector("#qw-station");
  let posters = [];
  let currentId = null;
  let newestSeen = null;
  let shownAt = now();

  function show(poster) {
    currentId = poster ? poster.id : null;
    shownAt = now();
    posterEl.hidden = !poster;
    emptyEl.hidden = !!poster;
    posterEl.dataset.current = currentId || "";
    if (!poster) return;
    posterEl.querySelector("blockquote").textContent = poster.quote;
    posterEl.querySelector(".qw-crew").textContent = poster.crew;
    posterEl.querySelector(".qw-question").textContent = poster.question;
  }

  function stationKey(station) {
    if (!station) return "none";
    if (station.paused) return station.paused_reason === "closed" ? "closed" : "paused";
    return station.recording ? "recording" : "open";
  }

  function render(quoteWall) {
    const state = quoteWall || { station: null, ticker: [], posters: [] };
    posters = state.posters || [];
    root.dataset.posters = posters.map((p) => p.id).join(" ");
    const newest = posters.length ? posters[0].id : null;
    if (newest !== newestSeen) {
      newestSeen = newest;
      show(posters[0] || null);
    } else if (!posters.some((p) => p.id === currentId)) {
      show(posters[0] || null);
    }
    tickerEl.replaceChildren(...(state.ticker || []).map((line) => {
      const li = document.createElement("li");
      li.textContent = line.text;
      return li;
    }));
    root.dataset.station = stationKey(state.station);
    stationEl.textContent = TEXT.quoteWall.station[root.dataset.station];
  }

  function rotate() {
    if (posters.length < 2 || now() - shownAt < rotateS * 1000) return;
    const index = posters.findIndex((p) => p.id === currentId);
    show(posters[(index + 1) % posters.length]);
  }

  emptyEl.textContent = TEXT.quoteWall.empty;
  show(null);
  return { render, rotate };
}
