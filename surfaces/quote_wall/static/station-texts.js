// Every string of the station reference page (issue #380). A deployment that wants
// other words replaces this file or builds its own page against the same contract.
export const TEXT = {
  title: "Quote station",
  choose: "Choose a question",
  name: "Your crew name",
  nameHint: (max) => `1 to ${max} characters`,
  ok: "OK",
  space: "Space",
  backspace: "Delete",
  speak: "Speak about your question",
  start: "Start",
  stop: "Stop",
  posterPending: "Picking your quote …",
  noQuote: "No sentence fit on a poster this time. Thank you for speaking!",
  next: "Next",
  thanks: "Thank you! Your quote goes on the wall.",
  paused: { quota: "The station is paused.", closed: "The station is closed." },
  net: {
    online: "", sent: "", offline: "Offline: your recording is kept and sent later.",
    uploading: "Sending your recording …", failed: "Your recording could not be sent.",
  },
  unreachable: "The station cannot reach the server.",
};
