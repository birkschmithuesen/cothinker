# One kind of wire: a typed output wired to an input

A plugin's output is wired to another plugin's input, one way, through the kernel. Plugins never call each other, and the kernel has no request and reply. Inputs and outputs are typed, and each input is mandatory or optional. The kernel records `id`, `time` and `from` for every output and tracks no lineage. A request-like flow, such as a question to a knowledge base, runs over ordinary wires: the answer carries an `in_reply_to` field with the question's `id`, and the asker holds the waiting and its own timeout. So the kernel needs no waiting state, timeouts or reply matching.

## Considered Options

- **Five fixed core APIs (speech-to-text, agent, surface, module, instance).** We did this in the old core, which also rejected one generic plugin interface. Dropped. One kind of typed wire covers all five, and the wires show which way data flows.
- **Orders and meeting chat that wait for a reply on a call lane or serial worker.** We did this, and dropped it. A chat message is now an input of the Hermes plugin, and the answer is an output whose `in_reply_to` names the message.
- **Request and reply as a kernel capability.** Rejected. Request-like flows exist, but ordinary wires and the `in_reply_to` convention cover them.
- **Every output carries its trigger and source IDs, so the kernel knows its lineage.** We planned this, and dropped it. An output that keeps changing, such as a glossary, has no fixed set of sources, so the list would be false.
