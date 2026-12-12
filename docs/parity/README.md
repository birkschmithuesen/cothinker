# Parity matrix

The parity harness (issue #384) compares the original build and the port in one vocabulary:

- **rows** (`M-<surface>-<slug>`): a visible state of one surface. `when` gives the facts that
  identify it; `trigger` and `evidence` (`original:<path>:<line>`) give the code branch;
  `pinned_by` names the original tests that pin it.
- **facts** (`<surface>.<name>`): what an extractor reads from a page. Types: `enum`, `bool`,
  `count`, `text` (text is reduced to `present`/`absent` or `sha8:<hex>`, never copied).
- **events** (`ev.<topic>.<what>`, direction `s2c`/`c2s`/`poll`): what goes between server and
  surface. A frame that maps to no event is reported as `ev.unmapped`.

Files: `state-matrix.toml` (head: schema, origins, events), the surface manifests `surfaces/<surface>/surface.toml` (`[views.<view>]`: facts and states per view),
`state-matrix.md` (generated, `python3 -m tools.parity matrix-md`), `original-test-modules.txt`.

Citing a row from a port chain: write the id in backticks, for example `M-phone-mic-resume-suspended`.
Ids are never renumbered; a wrong row gets `retired = "<reason>"`.

States and variants are declared in the surface manifests; level-3 scenarios are generated from
them, run against the port and compared with the committed baselines in `baselines/`. The
test-port list `test-port.toml` gives every test module of the older build one verdict. The
commands are described in `docs/testing.md`.

Checks: `python3 -m tools.parity matrix-check` and `python3 -m pytest -q tests/test_parity_matrix*.py`.
On a host with the original trees, set `PARITY_ORIGINAL_WORKSHOP_TREE` and
`PARITY_ORIGINAL_INTERVIEW_TREE` and the evidence test checks every cited line.
