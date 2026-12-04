// CoThinker — the live transcript strip: word-by-word buildup, a shared component.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// Source: the `words`/`words_confirmed` events, fed in by the caller --
// this file owns no socket. Never touches the `document` global (only the element it is given),
// so node tests it with a hand-built mock. Used by the God Mode desk.

const MAX_LINES = 20;        // the strip clips old lines off the top (CSS: overflow hidden);
                              // this just bounds how many ever exist in the DOM

export function createStrip(el) {
  const doc = el.ownerDocument;
  let current = null;        // the one open line: { uttId, p, confirmedEl, tentativeEl }

  function span(cls) {
    const s = doc.createElement("span");
    s.className = cls;
    s.textContent = "";
    return s;
  }

  // scope addition: no scrolling, auto or manual --
  // the strip is overflow:hidden (CSS) and shows the newest lines bottom-aligned; this
  // function never sets scrollTop and never adds a scroll listener.
  function lineFor(uttId) {
    if (current && current.uttId === uttId) return current;
    const p = doc.createElement("p");
    p.className = "transcript-line";
    const confirmedEl = span("transcript-confirmed");
    const tentativeEl = span("transcript-tentative");
    p.appendChild(confirmedEl);
    p.appendChild(tentativeEl);
    el.appendChild(p);
    while (el.children.length > MAX_LINES) el.removeChild(el.children[0]);
    current = { uttId, p, confirmedEl, tentativeEl };
    return current;
  }

  // The confirmed part only ever grows (space-joined, same rule the hub's own merge uses) or
  // gets its final spacing/punctuation fixed by a `final` event -- never truncated or
  // rewritten away. The tentative tail is replaced wholesale on every partial and cleared on
  // a confirmed fragment (Speechmatics partials always start after the last confirmed word)
  // or a final.
  //
  // a final the server marked `hidden` (fully filtered -- a neighbour-table/
  // foreign voice) drops the line it was building instead of rendering it: nothing of that
  // utterance is left behind, not even an empty line (mutation check: skip the removal and a
  // hidden final would leave a blank transcript-line sitting in the strip).
  function onWords(ev) {
    if (!ev || typeof ev.text !== "string") return;
    if (ev.final && ev.hidden) {
      if (current && current.uttId === ev.utt_id) {
        el.removeChild(current.p);
        current = null;
      }
      return;
    }
    const rec = lineFor(ev.utt_id);
    if (ev.final) {
      rec.confirmedEl.textContent = ev.text;
      rec.tentativeEl.textContent = "";
    } else {
      rec.tentativeEl.textContent = ev.text;
    }
  }

  function onWordsConfirmed(ev) {
    if (!ev || typeof ev.text !== "string") return;
    const rec = lineFor(ev.utt_id);
    rec.confirmedEl.textContent = rec.confirmedEl.textContent
      ? `${rec.confirmedEl.textContent} ${ev.text}` : ev.text;
    rec.tentativeEl.textContent = "";
  }

  function setVisible(visible) { el.hidden = !visible; }

  // the desk saw old lines after a reset / cue change -- wipe them.
  function clear() {
    el.replaceChildren();
    current = null;
  }

  return { onWords, onWordsConfirmed, setVisible, clear };
}
