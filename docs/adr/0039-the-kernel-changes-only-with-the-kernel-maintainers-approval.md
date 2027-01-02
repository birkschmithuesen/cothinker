# ADR 0039: The kernel lives in this repository and changes only with the kernel maintainer's approval

- **Status:** proposed
- **Date:** 2027-01-02

## Context

Source: decision by Birk, 2027-01-02.

A contributor built a new kernel for CoThinker in a separate working repository: a small Rust program that runs
each plugin as its own process behind a language-neutral JSON-lines protocol, checks typed wires before a meeting,
keeps an append-only meeting log and restarts failed plugins. His complete state is imported into this repository
as the branch `kernel-fork`, one snapshot commit without history. It moves to `main` step by step, in its own pull
requests, until every CoThinker plugin runs on that kernel.

Two forces meet here:

- **One repository.** Every part of CoThinker, the kernel included, lives in this repository. A second source of
  truth for the kernel would split the code from the decisions, the issues and the tests that depend on it.
- **One owner of the kernel.** Every plugin, every meeting and every permission runs through the kernel, so it is
  the security-relevant part of the system. Its author keeps it small on purpose and wants to understand every line
  of it. Changes made by others, agents included, would erode that.

## Decision

The kernel lives in this repository and nowhere else, and it changes only with the kernel maintainer's approval.

1. **Where.** The kernel is the directory `kernel/` and the plugin protocol it defines (`protocol/`, the shared
   sample messages). Plugins, UIs, the speech layer, the model gateway, adapters and tests are not the kernel.
2. **Who decides.** The kernel maintainer is the person named as owner of `kernel/` and `protocol/` in
   `.github/CODEOWNERS`. The maintainer of this repository appoints and replaces the kernel maintainer.
3. **Rule.** A pull request that changes a file under `kernel/` or `protocol/` is merged only after the kernel
   maintainer approved it in the pull request. This holds for humans and agents alike, including the repository
   maintainer's own agent and including changes that merely move the imported snapshot to `main`.
4. **Agents.** An agent never changes the kernel on its own initiative. When a plugin needs something the kernel
   does not offer, the agent opens an issue that names the plugin and the missing capability and assigns it to the
   kernel maintainer. It may attach a proposed change as a draft pull request, which stays unmerged until he
   approves it.
5. **Updates from the working repository.** While the kernel maintainer still works in his own repository, a newer
   state reaches this repository as a new snapshot commit on `kernel-fork`, then through the same approved pull
   requests to `main`.

## Consequences

- `.github/CODEOWNERS` names the kernel maintainer for `kernel/` and `protocol/`, and a CI check fails a pull
  request that touches those paths without his approving review. Until that check exists, the merge rule in
  `AGENTS.md` (rule 4) applies it by hand: no merge of such a pull request without his approval.
- The repository maintainer's standing merge go does not cover pull requests under `kernel/` or `protocol/`.
- Plugins grow by contract, not by kernel change: a plugin that needs a new capability waits for the kernel
  maintainer, or gets it outside the kernel (in the model gateway, an adapter or another plugin).
- Accepted ADRs that describe today's in-process block host (0008, 0017, 0038) keep describing the old path
  until a separate ADR records the move to the process-plugin kernel; this ADR decides only ownership and location.

## Rejected options

- **Keep the kernel in the contributor's repository and pin it:** two repositories to keep in step, and the
  decisions and tests that depend on the kernel would live apart from it.
- **Treat the kernel like any other code under the standing merge go:** fast, but the one part every meeting and
  every permission depends on would change without its author understanding each change.
- **A hard fork that this repository evolves on its own:** the kernel would drift from its author's design, and he
  would lose the ownership he asked for.
