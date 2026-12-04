// The live transcript pane (issue #312): finished lines from the contract's
// `transcript_recent` (snapshot) / `transcript:recent` (view intent), the
// utterance in progress from `transcript_partial`. Text is only ever set
// through textContent. The pane follows the newest line unless the reader
// has scrolled up to look at something older.
const STICK_PX = 24;

export function mountTranscript(root, { TEXT }) {
  const list = root.querySelector("#transcript");
  const empty = root.querySelector("#transcript-empty");
  let lines = [];
  let partial = null;

  function row(line, isPartial) {
    const li = document.createElement("li");
    if (isPartial) li.dataset.partial = "true";
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = line.speaker || TEXT.unknownSpeaker;
    if (!line.speaker) who.dataset.unknown = "true";
    const text = document.createElement("span");
    text.className = "text";
    text.textContent = line.text;
    li.append(who, text);
    return li;
  }

  function render() {
    const stuck = list.scrollHeight - list.scrollTop - list.clientHeight <= STICK_PX;
    const rows = lines.map((l) => row(l, false));
    if (partial && partial.text) rows.push(row(partial, true));
    list.replaceChildren(...rows);
    empty.hidden = rows.length > 0;
    if (stuck) list.scrollTop = list.scrollHeight;
  }

  empty.textContent = TEXT.transcriptEmpty;
  render();

  return {
    applySnapshot(snapshot) {
      lines = snapshot.transcript_recent || [];
      partial = snapshot.transcript_partial || null;
      render();
    },
    // true when the intent was a transcript one.
    handleIntent(intent) {
      if (intent.kind === "transcript:recent") {
        lines = intent.lines || [];
        render();
        return true;
      }
      if (intent.kind === "transcript_partial") {
        partial = intent.text ? intent : null;
        render();
        return true;
      }
      return false;
    },
  };
}
