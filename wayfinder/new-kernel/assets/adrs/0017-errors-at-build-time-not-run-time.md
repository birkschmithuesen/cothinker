# Errors at build time, not run time

Whatever can be checked before a meeting fails before the meeting, not during it. All types use a strict, always-checkable subset of JSON Schema, with no loose "any JSON" type. When the setup check cannot tell whether an output fits an input, it rejects the wire; the user tightens a type or inserts a small adapter plugin. An input says how much it needs each field. A required field must be sent every time, or the wire is rejected. A filter field may be sent only sometimes: the kernel skips entries without it and shows how many. An optional field never blocks a wire, but the setup check says so when the output never sends it. Every output carries a required status with no default, so a receiver never guesses whether a result is done. We trade flexibility for safety, because non-technical users and coding agents build setups and can't debug a failure in the middle of a meeting.

## Considered Options

- **"Cannot tell": allow the wire and check at run time.** We did this in the Output envelope rule, and dropped it. The mismatch then surfaces as a drop notice during the meeting, where nobody can fix it.
- **A required field accepts an output that sends it only sometimes.** Rejected. "Required" would no longer mean anything.
- **Plugins make such a field optional and skip entries themselves, with no other way.** Rejected. The plugin definition would hide what the plugin needs, and a wire to an output that never sends the field would pass unnoticed.

## Consequences

Filter fields are built when the first real plugin needs one. Then the author chooses them per field, a wrong type or a field that is never sent is still rejected, and only finished entries count.
