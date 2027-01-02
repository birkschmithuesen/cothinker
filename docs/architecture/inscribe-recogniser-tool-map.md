# InScribe: recogniser types -> agent tools

The former long-format application recognised a typed utterance as one of 38 `ARTEN` (archived,
read-only `erkenner.py`, lines 67-212; this worktree has no access to that source). This port
replaces the recogniser with the agent calling piece-model, quote-anchoring and phase tools
directly; `plugins/conversation_agent` is the slimmed survivor of that recogniser. This note maps
every `ARTEN` this task could verify to a real tool name in the merged branch (checked against
`plugins/piece_model/tools_*.py`, `plugins/quote_anchoring/__init__.py` and
`shared/session_runtime.py`'s phase tools), and says plainly which could not be verified.

Legend: **verified** = the tool exists under this exact name on this branch. **not found** = no
tool of that name (or, where noted, that exact field value) exists here; the mapping in an
earlier planning note was either aspirational (a later issue's tool) or simply wrong.

| `ARTEN` | Planned tool | Status |
|---|---|---|
| `interview_starten` | `start_interview` | not found |
| `interview_beenden` | `end_interview` | not found |
| `interview_benennen` | `name_interview` | not found |
| `begriffe_setzen` | `set_terms` | not found |
| `fragen_setzen` | `set_questions` | not found (closest real tool is `ask_question`, which queues one open question rather than setting a fixed set) |
| `rahmen_setzen`, `geschichte_setzen`, `format_setzen`, `hauptkonflikt_setzen`, `kernthema_setzen`, `szenenanzahl_setzen` | `set_frame` | **verified** -- one generic tool, six different `field` values (`setting`, `story`, `format`, `main_conflict`, `core_theme`, `scene_count`) |
| `figur_setzen` | `add_figure` / `revise_scene` | **verified** |
| `figur_quelle_setzen` | `set_figure_source` | not found |
| `szene_planen` | `add_scene` | **verified** |
| `szene_schreiben` | `write_scene_text` | not found (closest real tool is `revise_scene`'s `what_happens`/`points_add`, not a dedicated scene-text writer) |
| `szene_kuerzen` | `shorten_scene` | not found (closest real tool is `revise_scene`'s `points_remove`) |
| `phase_setzen` | `set_phase` | **verified** (`shared/session_runtime.py`'s phase tool, not a piece-model tool) |
| `szene_usa` | `set_frame("model_consent")` | partially verified -- `set_frame` exists, but `model_consent` is not one of `structure.FRAME_FIELDS` (`title`, `setting`, `format`, `form_slug`, `story`, `core_theme`, `main_conflict`, `scene_count`, `performers_as_themselves`, `figures_fixed`); an earlier planning note's field name was wrong here, and this task does not guess which real field `szene_usa` meant |
| `transkript_korrigieren` | `correct_material` | **verified** |
| `wortlaut_an` / `wortlaut_aus` | `set_verbatim` | **verified** |
| `verworfen`, `entschieden`, `festlegung_setzen` | `propose_decision` / `state_decision` / `confirm_decision` (or `stage_outcomes` / `land_outcomes`) | **verified** as tool names; which `ARTEN` maps to which of the two tool families is not independently checkable without the archive |
| `entfernen` | `remove_item` | **verified** |
| `an_den_bot` | plain chat, no tool | **verified** (conversation-agent's default path when nothing else fires) |
| `uebersicht_aendern` | `revise_scene` / `reorder_scenes` | **verified** |
| `text_ueberarbeiten` | `revise_text` | not found (closest real tool is `revise_scene` again) |
| `fassung_abnehmen` | `accept_version` | not found |
| `formen_setzen` | `set_scene_form` | not found (closest real tool is `revise_scene`'s/`add_scene`'s `form` field) |
| `sprechweise_setzen` | `set_speaking_style` | not found (closest real tool is `revise_scene`'s `style` field) |
| `schaerfung_entscheidung` | `adopt_passage` / `reject_passages` | **verified** |
| `recherche_starten` | `run_research` | not found |
| `stagescript_notiz` | `add_script_note` | not found |

That accounts for 26 of the 38 `ARTEN`. The remaining roughly dozen were never named in any
planning note available to this task, and the archive source (`erkenner.py`) is out of reach from
this worktree. This task does not invent names for them -- a human with access to that archive
(or to the original long-format transcripts) needs to name the rest before the mapping can be
called complete.
