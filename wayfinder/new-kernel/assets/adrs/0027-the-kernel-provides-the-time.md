# The kernel provides the time

Plugins take the time from the kernel and never from the computer's clock for meeting logic. Every input carries its time. A plugin that must act while nobody speaks declares that in its plugin definition and gets the time once a second. In a replay the kernel sends the meeting's time, so timers fire at the same points even when an hour is played in five minutes. The clock keeps running during a pause and while the system is off, so times shown to people stay right after a return.

## Considered Options

- **Each plugin uses its own clock.** Rejected. A replay would have to run at real speed, and timers would still drift.
- **The clock stands still while the system is off.** Rejected. Every later time would be too early, and the length of the gap would be lost.

## Consequences

The kernel can't fully enforce the rule. Replays still differ where AI answers vary or plugins run in parallel; only time is removed as a cause. After a return, a playback treats the gap like a pause.
