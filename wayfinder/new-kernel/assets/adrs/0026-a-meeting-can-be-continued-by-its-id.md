# A meeting can be continued by its ID

One run of the system serves one meeting, and every meeting has an ID under which its log, state and files are saved. With that ID a person can return to any meeting, crashed or ended. The kernel starts the setup as it last was, with the same plugin versions, and each plugin goes on from its bookmarks. If one of its plugins is no longer installed, the return is refused and the plugin is named; the person repairs it or starts a new meeting. After a crash the system listens again at once, because every extra step loses speech. A meeting that a person had ended opens without listening or recording, and one click turns listening back on.

## Considered Options

- **An ended meeting is closed for good.** Rejected. A crash and a normal end would need two different ways back.
- **Always ask before listening again.** Rejected. It costs a click after every crash.
- **Always listen at once.** Rejected. Opening an old meeting only to read it would turn the microphone on and could record the room, and it would fail when the speech service is down.
- **Return without the missing plugin and show it as failed.** Dropped. The case is very rare, and refusing it needs nothing extra. A plugin that fails during a meeting is still shown as failed while the rest goes on.

## Consequences

The kernel must know whether a meeting was ended or broke off. An ended meeting can be read even when the speech layer can't start. The screen shows whether the system listens. A meeting that was paused stays paused. Speech from the time the system was down is missing, and the log shows the gap. "Ended" is not a final state, so a plugin must cope with a meeting that goes on.
