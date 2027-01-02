# The new system is built here and moves to the main repository

The new system is built in this repository, at its root, next to the tickets, the glossary and these decisions. It plugs into the old system through the Old UI adapter. When the migration is finished, everything moves to the main repository, which holds the old system until then. The maintainer can look up the code and the reasons behind it in one place. This repository may be public.

## Considered Options

- **A second, new repository for the code.** Rejected. It splits the code from its decisions and adds one more place to move from.
- **A subfolder for a throwaway first build.** Rejected. The first build is the foundation that everything else is built on.
- **A fresh export without history before going public.** We did this in the old repository, and dropped it here. This repository never held instance data by rule. A check of files, history and tickets for private data comes before it goes public.
