# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root.
- **`wayfinder/new-kernel/assets/adrs/`**: read ADRs that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

Where a skill says `docs/adr/`, use `wayfinder/new-kernel/assets/adrs/` in this repo.

## File structure

Single-context repo:

```
/
├── GLOSSARY.md
└── wayfinder/new-kernel/assets/adrs/
    ├── 0001-build-a-small-kernel-of-our-own.md
    └── 0002-the-meeting-log-is-append-only.md
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts the ADR "A plugin's output is the only way to its result", but worth reopening because…_
