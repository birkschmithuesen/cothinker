# InScribe production monitor and ticker (issue #359): comparison with the original build

Original views (desktop 1280x800, phone 390x844): the original build's
reference renders were not available for this comparison. The original-side
column comes from the measurements file
`2026-12-07-inscribe-production-monitor-gaps-measurements.md`; the new-side
column from this branch's own renders.
New states: `python3 -m surfaces.inscribe_production.design_gate --all ... --viewport laptop|mobile`
on 96c2891c. The original rig had one group; the new states have two (group-b one phase ahead).

## Per state

| original view | new state | verdict |
|---|---|---|
| `1__dashboard` desktop | `dashboard-terms` laptop | same: two full-width cards side by side, "As of" with date and time, Terms and Questions blocks |
| `1__dashboard` phone | `dashboard-terms` mobile | same: cards stacked at full width |
| `2__dashboard` desktop | `dashboard-questions` laptop | same |
| `2__dashboard` phone | `dashboard-questions` mobile | same |
| `3__dashboard` desktop | `dashboard-interviews` laptop | same: "Interview N" with short forms, terms, questions; group-b carries the "Interview mode" badge |
| `3__dashboard` phone | `dashboard-interviews` mobile | same: lines wrap inside the card, no overflow |
| `4__dashboard` desktop | `dashboard-frame` laptop | same, minus the story, core theme and main conflict lines (Q3) |
| `4__dashboard` phone | `dashboard-frame` mobile | same, minus the story, core theme and main conflict lines (Q3) |
| `5__dashboard` desktop | `dashboard-selection` laptop | same, minus the theme-as-title (Q3) |
| `5__dashboard` phone | `dashboard-selection` mobile | same, minus the theme-as-title (Q3) |
| `6__dashboard` desktop | `dashboard-cards` laptop | same |
| `6__dashboard` phone | `dashboard-cards` mobile | same |
| `7__dashboard` desktop | `dashboard-script` laptop | same: "Act 7/7", all seven segments filled |
| `7__dashboard` phone | `dashboard-script` mobile | same |
| `4__dashboard_ticker` desktop | `dashboard-ticker` laptop | same: "Last update" and "Next ~HH:MM" line, tech light, newest entry open, older ones collapsed with time, age and group; both groups interleaved newest first |
| `4__dashboard_ticker` phone | `dashboard-ticker` mobile | same |

Not compared: the original's `pre` and `post` states and its projector size
(1920x1080) — `states.toml` declares neither.

## Per element

Every row reads "same" or names its question from the plan addendum.

| element | original | new | verdict |
|---|---|---|---|
| card layout | cards span the full width | `auto-fit`, cards span the width | same |
| act text and bar | "Act n/7 · name", 7 segments | same | same |
| interviews | "Interview N" + short forms | same | same |
| terms, questions | from their phases | same | same |
| setting, characters | from phase 4/5 | same | same |
| story, core theme, main conflict, theme as title | from phase 4/5 | left out (no field holds them) | Q3 |
| own/AI marks, "previous list" | shown on lists | left out (no data source) | Q4 |
| scene list | none on the monitor | none | same |
| Log | one closed per card | one closed per card | same |
| Log content | recordings, condensations, scene count, last activity, incidents, calls table | same layout; recordings derived, Median "—", extra lists dropped | Q6 |
| Bot assignment | one closed per page, with its columns | same; chat_id column shows "—" | Q7 |
| "As of" | date and time | date and time | same |
| page titles | the original build's titles name its product | "CoThinker — Dashboard" / "CoThinker — Ticker" | deliberate difference: the title names this product (Q1) |
| title link to the group page | link with the group's token | `group_base` option, default `/g/<token>` | Q2 |
| "Interview mode" badge | while recording | while recording | same |
| attention hint | several triggers | only the failed-calls trigger | Q5 |
| reopening a collapsed element | by its summary text | by its summary text | Q11 |
| ticker "Last update", "Next ~HH:MM" | newest + 10-minute interval | same, fixed 10 minutes | Q8 |
| ticker stuck warning | after 15 minutes | same, fixed 15 minutes | Q8 |
| ticker entry head and group tag | time + age, group tags | same | same |
| ticker entries | one entry per ticker line, never merged by time | one entry per note (notes are per group, so entries are smaller and more numerous) | same (Q9) |
| newest open, older collapsed | yes | yes | same |
| ticker tech light | traffic light, closed; label in the entry text size | same, label has the same font size as the entry text | same |
| ticker refresh | full reload of the page every 60 s | full reload of the page every 60 s | same (Q10) |
| translation of card text | read from a translation cache | the page request reads the operator-text cache only (no model call per request); a background filler started with the dashboard app fills the cache; text not yet cached stays in its original language | same in result, deliberate difference in mechanism (Q12) |
| original-side renders | private | not reachable from the public repository | Q13 |
| note writer | an external periodic tool | the fixture only; no production writer on main | same (outside this surface) |
