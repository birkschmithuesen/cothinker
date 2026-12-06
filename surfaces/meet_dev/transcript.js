// The live transcript pane (issue #312): finished lines from the contract's
// `transcript_recent` (snapshot) / `transcript:recent` (view intent), the
// utterance in progress from `transcript_partial`. Text is only ever set
// through textContent. The pane follows the newest line unless the reader
// has scrolled up to look at something older.
const STICK_PX = 24;
// A line whose speaker-attribution confidence is below this is marked. It is
// the embedding threshold of SpeakerEnrollment.resolve (DEFAULT_THRESHOLD),
// the one ADR 0030 names; the contract does not expose it, so it lives here.
export const LOW_CONFIDENCE_BELOW = 0.35;

// An utterance in progress, or null: an empty text means its final landed.
function livePartial(candidate) {
  return candidate && candidate.text ? candidate : null;
}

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
    const conf = line.speaker_confidence;
    if (typeof conf === "number") {
      li.title = TEXT.speakerConfidence.replace("{value}", conf.toFixed(2));
      if (conf < LOW_CONFIDENCE_BELOW) {
        li.dataset.lowConfidence = "true";
      }
    } else {
      li.title = TEXT.speakerNotMeasured;
    }
    return li;
  }

  function render() {
    const stuck = list.scrollHeight - list.scrollTop - list.clientHeight <= STICK_PX;
    const rows = lines.map((l) => row(l, false));
    if (partial) rows.push(row(partial, true));
    list.replaceChildren(...rows);
    empty.hidden = rows.length > 0;
    if (stuck) list.scrollTop = list.scrollHeight;
  }

  empty.textContent = TEXT.transcriptEmpty;
  render();

  return {
    applySnapshot(snapshot) {
      lines = snapshot.transcript_recent || [];
      partial = livePartial(snapshot.transcript_partial);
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
        partial = livePartial(intent);
        render();
        return true;
      }
      return false;
    },
  };
}
