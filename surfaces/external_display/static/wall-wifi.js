// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.

// The WIFI: URI grammar's own field separators -- any of these inside an
// SSID or password would otherwise be read as syntax, not data. Backslash
// is matched first in the replace below (via one combined regex, left to
// right in character-class order does not matter here since the callback
// escapes exactly the matched character, never looks at neighbours), so an
// already-escaped character is never double-escaped.
const ESCAPE_RE = /[\\;,:"]/g;

export function escapeWifiField(value) {
  return String(value).replace(ESCAPE_RE, (c) => "\\" + c);
}

export function wifiUri(ssid, password) {
  return `WIFI:T:WPA;S:${escapeWifiField(ssid)};P:${escapeWifiField(password)};;`;
}
