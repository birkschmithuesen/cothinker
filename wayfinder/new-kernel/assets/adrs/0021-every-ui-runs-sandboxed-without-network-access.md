# Every UI runs sandboxed without network access

Every UI runs in an isolated frame that can't reach the network, trusted or not. The page around it holds the connection to the kernel and passes data in and function calls out. Anyone, including an agent during a meeting, can write a UI, and this stops one from sending meeting data elsewhere. One rule for all UIs means nobody has to judge which ones to trust.

## Considered Options

- **Sandbox only UIs from outside.** Rejected. It needs a trust decision per UI, and a mistake leaks a meeting.

## Consequences

A UI can't load outside maps, fonts or embeds; a UI that needs one needs a new decision. The sandbox does not stop a UI from calling its plugin's functions, so a UI an agent wrote appears only after a person clicks to allow it. A UI can't give the kernel commands such as pausing the transcript; only the page around it can.
