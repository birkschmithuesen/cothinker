// CoThinker — prologue word-by-word reveal (renderMake/
// buildReady ported with no blur and no spinner). Copyright (C) 2026 Birk Schmithuesen.
//
// This program is free software: you can redistribute it and/or modify it under the terms
// of the GNU Affero General Public License, version 3. It is provided WITHOUT ANY WARRANTY.
// See LICENSE.
//
// A pure split (`prologueWordSpans`/`prologueWordTokens`) plus a thin DOM writer
// (`revealWords`), same split as ring.js/status-row.js: the writer never touches
// `style.filter` or `style.transition` -- every word gets a plain `data-in` attribute, so
// the stylesheet owns the whole look, including
// `@media (prefers-reduced-motion: reduce)`. `reducedMotion` is read once by the caller
// (`matchMedia('(prefers-reduced-motion: reduce)').matches`) and gates the stagger itself
// here, not only the CSS transition: under reduced motion no timer is ever scheduled, so a
// late-arriving fade can never still be pending once the preference is read.
//
// `verbatimRanges` is `line.verbatim` as sent by prologue_check.render(): a list of
// [start, end) character offsets into `text` for each verified »...« span -- never a
// boolean. The quote marks themselves already sit inside `text` (render() keeps them for a
// verified span); this only adds a `data-verbatim` hook to the words a range overlaps, for
// the skin to style beyond the bare punctuation. Omitted (today's wire payload never sends
// it for the narration, and may not yet for a line either) marks nothing -- never a crash.
const WORD_STAGGER_MS = 60;

export function prologueWordSpans(text) {
  const out = [];
  for (const m of String(text || "").matchAll(/\S+/g)) {
    out.push({ word: m[0], start: m.index, end: m.index + m[0].length });
  }
  return out;
}

export function prologueWordTokens(text) {
  return prologueWordSpans(text).map((s) => s.word);
}

function overlapsAny(start, end, ranges) {
  return ranges.some(([rs, re]) => start < re && end > rs);
}

export function revealWords(el, text, reducedMotion, schedule = setTimeout, verbatimRanges = []) {
  el.replaceChildren();
  const spans = prologueWordSpans(text).map(({ word, start, end }) => {
    const span = el.ownerDocument.createElement("span");
    span.className = "prologue-word";
    span.textContent = `${word} `;
    if (overlapsAny(start, end, verbatimRanges)) span.dataset.verbatim = "1";
    el.appendChild(span);
    return span;
  });
  spans.forEach((span, i) => {
    if (reducedMotion) span.dataset.in = "1";
    else schedule(() => { span.dataset.in = "1"; }, i * WORD_STAGGER_MS);
  });
  return spans;
}

// table.js's renderPrologue used to
// call revealWords() on every scene_state event and every reconnect, so a version already
// shown kept re-animating. `seenVersion` is whatever the page's sessionStorage already holds
// for this table (a string, or null/undefined before anything was ever shown) -- comparing
// it here, not only at the call site, keeps the guard testable with no DOM storage at all.
export function revealPrologueOnce(el, text, version, seenVersion, reducedMotion, schedule = setTimeout,
                                    verbatimRanges = []) {
  const already = seenVersion != null && String(seenVersion) === String(version);
  return revealWords(el, text, reducedMotion || already, schedule, verbatimRanges);
}
