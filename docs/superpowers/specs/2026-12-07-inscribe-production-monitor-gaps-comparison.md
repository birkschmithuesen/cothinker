# InScribe production monitor and ticker (issue #359): comparison with the original build

Original views (desktop 1280x800, phone 390x844): the original build's
reference renders were not available for this comparison. The original-side
column comes from the measurements file
`2026-12-07-inscribe-production-monitor-gaps-measurements.md`; the new-side
column from this branch's own renders.
New states: `python3 -m surfaces.inscribe_production.design_gate --all ... --viewport laptop|mobile`
on bac8a712. The original rig had one group; the new states have two (group-b one phase ahead).

## Per state

| original view | new state | verdict |
|---|---|---|
| `1__dashboard` desktop | `dashboard-terms` laptop | same: two full-width cards side by side, "As of" with date and time, Terms and Questions blocks |
| `1__dashboard` phone | `dashboard-terms` mobile | same: cards stacked at full width |
| `2__dashboard` desktop | `dashboard-questions` laptop | same |
| `2__dashboard` phone | `dashboard-questions` mobile | same |
| `3__dashboard` desktop | `dashboard-interviews` laptop | same: "Interview N" with short forms, terms, questions |
| `3__dashboard` phone | `dashboard-interviews` mobile | same: lines wrap inside the card, no overflow |
| `4__dashboard` desktop | `dashboard-frame` laptop | same, minus the setting/story block (not ported) |
| `4__dashboard` phone | `dashboard-frame` mobile | same, minus the setting/story block (not ported) |
| `5__dashboard` desktop | `dashboard-selection` laptop | same, minus the theme-as-title (not ported) |
| `5__dashboard` phone | `dashboard-selection` mobile | same, minus the theme-as-title (not ported) |
| `6__dashboard` desktop | `dashboard-cards` laptop | same |
| `6__dashboard` phone | `dashboard-cards` mobile | same |
| `7__dashboard` desktop | `dashboard-script` laptop | same: "Act 7/7", all seven segments filled |
| `7__dashboard` phone | `dashboard-script` mobile | same |
| `4__dashboard_ticker` desktop | `dashboard-ticker` laptop | same: "Last update" line, newest entry open, older ones collapsed with time, age and group; both groups interleaved newest first |
| `4__dashboard_ticker` phone | `dashboard-ticker` mobile | same |

Not compared: the original's `pre` and `post` states and its projector size
(1920x1080) — `states.toml` declares neither.

## Per element

| element | original | new | verdict |
|---|---|---|---|
| card layout | cards span the full width | `auto-fit`, cards span the width | same |
| act text and bar | "Act n/7 · name", 7 segments | same | same |
| interviews | "Interview N" + short forms | same, pinned by R7 | same |
| terms, questions | from their phases | same | same |
| setting, story, characters, core theme, main conflict, theme as title | from phase 4/5 | — | not ported, waits on #352 |
| scene list | none on the monitor | none | same / refuted premise |
| Log | one closed per card | one closed per card | same / refuted premise ("repeated") |
| Log content | recordings, condensations, scene count, last activity, incidents, calls | counts, phase changes, tool calls | differs: different sources by design |
| Bot assignment | one closed per page | one closed per page | same |
| "As of" | date and time | date and time | same |
| title link to the group page | link with the group's token | — | not ported: a link token on a projected page; no group-page base URL in the monitor app |
| "Interview mode" badge | while recording; in no reference render | — | not ported: absent from every reference render; follow-up (source: `progress.is_recording`) |
| attention hint | when stuck; in no reference render | — | not ported: absent from every reference render; follow-up |
| ticker "Last update" | time and age of the newest entry | same | same |
| ticker "Next ~HH:MM", stale warning | newest + 10-minute writer interval | — | not ported: no periodic writer exists |
| ticker entry head | time + age | time + age + group | same (group added, see next row) |
| ticker group tag | heading inside an entry that spans several groups | in the head of each one-group entry | differs: one entry is one group's note here |
| newest open, older collapsed | yes | yes | same |
| ticker tech line | "Tech: all clear" | — | not ported: no technical feed |
| note writer | an external periodic tool | the fixture only; no production writer on main | note |
