// CoThinker — setting round: pure panel data from a C2 `setting` event.
// Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only, see LICENSE.
// No DOM here (node tests it); table.js builds and updates the elements.

export function questionRows(ev) {
  return Array.isArray(ev && ev.questions) ? ev.questions : [];
}

export function currentRow(ev) {
  const rows = questionRows(ev);
  return rows.find((q) => q.id === (ev && ev.current)) || null;
}

// A leading separator on every item: two answer spans (or a question span and
// an answer span) sit DOM-adjacent with no text node between them, so without
// this the question and the answer run together with no gap (vision review
// sheet-020/016: `Where does it play?"In the…`).
const SEPARATOR = " — ";

// The group's own words in quotes, oldest first, newest last -- a revised
// answer keeps the struck-through old one, never removes it (presentation
// rule: "add, don't restructure"). `empty: true` marks the
// "not answered yet" placeholder so the caller can style it, instead of
// showing the raw strings.open token as plain unstyled text.
export function answerTexts(strings, q) {
  const olds = (q && q.previous ? q.previous : [])
    .map((a) => ({ text: SEPARATOR + strings.quote.replace("{a}", a), empty: false }));
  if (q && typeof q.answer === "string" && q.answer) {
    return [...olds, { text: SEPARATOR + strings.quote.replace("{a}", q.answer), empty: false }];
  }
  return olds.length ? olds : [{ text: SEPARATOR + strings.open, empty: true }];
}

export function ofNText(template, n, total) {
  return template.replace("{n}", String(n)).replace("{total}", String(total));
}

// The Next button's caption, one phase ahead of the group (the
// "caption above it"): what pressing Next means right now.
export function nextCaption(strings, phase) {
  if (phase === "query") return strings.nextQuery;
  if (phase === "discuss") return strings.nextDiscuss;
  return "";
}

// The Next button's own label, one short imperative per
// phase -- "done" has no button (the round's own Next hides then),
// so this is read only for discuss/query.
export function nextButtonLabel(strings, phase) {
  return phase === "query" ? strings.nextButtonQuery : strings.nextButtonDiscuss;
}
