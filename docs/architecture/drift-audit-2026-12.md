# Drift audit 2026-12

Every checkable claim of the docs, checked against the code. Mechanical claims (path, module, command, port, env, block, symbol) are verified by `tools/drift_audit.py`; prose claims are judged by hand in the table further down. A mechanical FALSE or STALE row is a candidate: the triage after the judged table separates real drift from run-time paths, instance paths and external references. STALE on a path means it appears in the history of the clone the audit ran in; on a clone that holds only the public history the same row reads FALSE.

claims: 2542  true: 2232  false: 61  stale: 71  unverifiable: 178
judged prose rows: 151  true: 86  false: 24  stale: 35  unverifiable: 6
all: 2693  true: 2318  false: 85  stale: 106  unverifiable: 184  fixed: 0

The first line is the script's own summary. The second counts the hand-judged rows, the third adds both. `fixed` counts claims corrected by follow-up pull requests merged so far.

## Mechanical claims by kind and verdict

| kind | true | false | stale | unverifiable |
|---|---:|---:|---:|---:|
| path | 1711 | 57 | 71 | 4 |
| module | 3 | 0 | 0 | 25 |
| command | 4 | 0 | 0 | 122 |
| port | 20 | 0 | 0 | 27 |
| env | 86 | 1 | 0 | 0 |
| block | 297 | 0 | 0 | 0 |
| symbol | 111 | 3 | 0 | 0 |

## Mechanical TRUE path rows by matching rule

A TRUE path row rests on one of four rules. The last three are lenient: they accept a name without proving that the doc points at that very file.

| rule | rows |
|---|---:|
| exact or relative path | 1551 |
| basename match anywhere in the tree | 96 |
| name found as text in tracked code | 54 |
| table-row short form | 10 |

## Mechanical claims: FALSE (61)

### blocks/export/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `artefacts/export/` | blocks/export/README.md:13 | path | artefacts/export is not tracked and never existed in history |

### blocks/screens/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `screens/connected.json` | blocks/screens/README.md:38 | path | screens/connected.json is not tracked and never existed in history |
| `.blocks/screens/` | blocks/screens/README.md:38 | path | .blocks/screens is not tracked and never existed in history |

### demo/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `OUT/script.json` | demo/README.md:131 | path | OUT/script.json is not tracked and never existed in history |

### docs/adr/0020-host-names-and-paths-of-a-deployment.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `.cothinker.app/` | docs/adr/0020-host-names-and-paths-of-a-deployment.md:20 | path | no tracked file of that name and not mentioned in the code |

### docs/adr/0036-headings-use-the-display-face.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `look/tokens.yaml` | docs/adr/0036-headings-use-the-display-face.md:29 | path | look/tokens.yaml is not tracked and never existed in history |

### docs/architecture/gap-analysis.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `kg/stt_client.py` | docs/architecture/gap-analysis.md:33 | path | kg/stt_client.py is not tracked and never existed in history |
| `kg/sse.py` | docs/architecture/gap-analysis.md:33 | path | kg/sse.py is not tracked and never existed in history |
| `backends/_vendored_whisper_streaming/` | docs/architecture/gap-analysis.md:70 | path | backends/_vendored_whisper_streaming is not tracked and never existed in history |
| `backends/elevenlabs_scribe_backend.py` | docs/architecture/gap-analysis.md:71 | path | backends/elevenlabs_scribe_backend.py is not tracked and never existed in history |
| `backends/speechmatics_rt_backend.py` | docs/architecture/gap-analysis.md:76 | path | backends/speechmatics_rt_backend.py is not tracked and never existed in history |
| `backends/whisper_backend.py` | docs/architecture/gap-analysis.md:76 | path | backends/whisper_backend.py is not tracked and never existed in history |
| `workshop/static/*.html` | docs/architecture/gap-analysis.md:168 | path | glob matches no tracked file |
| `kg/server.py` | docs/architecture/gap-analysis.md:177 | path | kg/server.py is not tracked and never existed in history |
| `kg2/server.py` | docs/architecture/gap-analysis.md:178 | path | kg2/server.py is not tracked and never existed in history |
| `phasen.py` | docs/architecture/gap-analysis.md:202 | path | no tracked file of that name and not mentioned in the code |
| `phasentexte.py` | docs/architecture/gap-analysis.md:202 | path | no tracked file of that name and not mentioned in the code |
| `roadmap.py` | docs/architecture/gap-analysis.md:202 | path | no tracked file of that name and not mentioned in the code |
| `fehlstellen.py` | docs/architecture/gap-analysis.md:203 | path | no tracked file of that name and not mentioned in the code |
| `knoepfe/szenen.py` | docs/architecture/gap-analysis.md:203 | path | knoepfe/szenen.py is not tracked and never existed in history |
| `knoepfe/stationen.py` | docs/architecture/gap-analysis.md:203 | path | knoepfe/stationen.py is not tracked and never existed in history |
| `kg/pipeline.py` | docs/architecture/gap-analysis.md:204 | path | kg/pipeline.py is not tracked and never existed in history |
| `kg2/cycle.py` | docs/architecture/gap-analysis.md:204 | path | kg2/cycle.py is not tracked and never existed in history |
| `trigger.py` | docs/architecture/gap-analysis.md:205 | path | no tracked file of that name and not mentioned in the code |
| `watcher.py` | docs/architecture/gap-analysis.md:205 | path | no tracked file of that name and not mentioned in the code |
| `workshop/bullets*.py` | docs/architecture/gap-analysis.md:283 | path | glob matches no tracked file |
| `kg/extraction.py` | docs/architecture/gap-analysis.md:284 | path | kg/extraction.py is not tracked and never existed in history |
| `kg/merging.py` | docs/architecture/gap-analysis.md:285 | path | kg/merging.py is not tracked and never existed in history |
| `kg/embeddings.py` | docs/architecture/gap-analysis.md:285 | path | kg/embeddings.py is not tracked and never existed in history |
| `kg/export.py` | docs/architecture/gap-analysis.md:287 | path | kg/export.py is not tracked and never existed in history |
| `kg2/graph_client.py` | docs/architecture/gap-analysis.md:287 | path | kg2/graph_client.py is not tracked and never existed in history |
| `kg/session.py` | docs/architecture/gap-analysis.md:289 | path | kg/session.py is not tracked and never existed in history |

### docs/architecture/inscribe-recogniser-tool-map.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `erkenner.py` | docs/architecture/inscribe-recogniser-tool-map.md:4 | path | no tracked file of that name and not mentioned in the code |
| `erkenner.py` | docs/architecture/inscribe-recogniser-tool-map.md:45 | path | no tracked file of that name and not mentioned in the code |

### docs/architecture/target.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `../inscribe` | docs/architecture/target.md:214 | path | ../inscribe is not tracked and never existed in history |
| `CorrectionNote` | docs/architecture/target.md:237 | symbol | no def/class/assignment of that name in any tracked .py file |
| `workshop/wall*.py` | docs/architecture/target.md:381 | path | glob matches no tracked file |

### docs/instance-format.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `content/object_icons.json` | docs/instance-format.md:43 | path | content/object_icons.json is not tracked and never existed in history |
| `look/tokens.css` | docs/instance-format.md:57 | path | look/tokens.css is not tracked and never existed in history |
| `look/tokens.json` | docs/instance-format.md:57 | path | look/tokens.json is not tracked and never existed in history |

### docs/module-format.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `ClassName` | docs/module-format.md:58 | symbol | no def/class/assignment of that name in any tracked .py file |

### publish/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `.git/hooks/pre-push` | publish/README.md:105 | path | .git/hooks/pre-push is not tracked and never existed in history |
| `.git/hooks/pre-push` | publish/README.md:106 | path | .git/hooks/pre-push is not tracked and never existed in history |

### stage/static/workshop/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `docs/superpowers/specs/2026-10-27-s8-workshop-look-design.md` | stage/static/workshop/README.md:4 | path | docs/superpowers/specs/2026-10-27-s8-workshop-look-design.md is not tracked and never existed in history |
| `skin_file` | stage/static/workshop/README.md:7 | symbol | no def/class/assignment of that name in any tracked .py file |
| `./skin/workshop.css` | stage/static/workshop/README.md:10 | path | skin/workshop.css is not tracked and never existed in history |
| `other.css` | stage/static/workshop/README.md:12 | path | no tracked file of that name and not mentioned in the code |
| `sign.svg` | stage/static/workshop/README.md:12 | path | no tracked file of that name and not mentioned in the code |

### stt/fundusapps/stt_server/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `scripts/run_stt.ps1` | stt/fundusapps/stt_server/README.md:13 | path | scripts/run_stt.ps1 is not tracked and never existed in history |
| `scripts/run_stt.sh` | stt/fundusapps/stt_server/README.md:14 | path | scripts/run_stt.sh is not tracked and never existed in history |
| `requirements/requirements.txt` | stt/fundusapps/stt_server/README.md:20 | path | requirements/requirements.txt is not tracked and never existed in history |
| `audio/stt_rec/` | stt/fundusapps/stt_server/README.md:43 | path | audio/stt_rec is not tracked and never existed in history |
| `settings/stt_runtime.json` | stt/fundusapps/stt_server/README.md:44 | path | settings/stt_runtime.json is not tracked and never existed in history |
| `settings/stt_runtime.json` | stt/fundusapps/stt_server/README.md:67 | path | settings/stt_runtime.json is not tracked and never existed in history |
| `STT_MIC_GATE_` | stt/fundusapps/stt_server/README.md:77 | env | name appears in no tracked .py/.sh/.yml/.yaml/.service/.toml/.js/.env file |
| `content/stt_vocab.txt` | stt/fundusapps/stt_server/README.md:101 | path | content/stt_vocab.txt is not tracked and never existed in history |

### surfaces/external_display/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `room/static/fonts/` | surfaces/external_display/README.md:14 | path | room/static/fonts is not tracked and never existed in history |

### surfaces/guest_view/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `content/guest-view/strings.json` | surfaces/guest_view/README.md:7 | path | content/guest-view/strings.json is not tracked and never existed in history |
| `content/guest-view/landing.json` | surfaces/guest_view/README.md:7 | path | content/guest-view/landing.json is not tracked and never existed in history |
| `content/external-display/icons/` | surfaces/guest_view/README.md:7 | path | content/external-display/icons is not tracked and never existed in history |

### tools/pegeltest/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `vad.js/closer-warning.js` | tools/pegeltest/README.md:12 | path | vad.js/closer-warning.js is not tracked and never existed in history |


## Mechanical claims: STALE (71)

### docs/adr/0019-surface-contract-for-external-designers.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `tests/test_surface_conformance.py` | docs/adr/0019-surface-contract-for-external-designers.md:36 | path | tests/test_surface_conformance.py is not tracked; it appears in the history of the audited clone |

### docs/adr/0035-declared-states-and-variants-generated-scenarios.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `block.toml` | docs/adr/0035-declared-states-and-variants-generated-scenarios.md:29 | path | no tracked file of that name; it appears in the history of the audited clone |

### docs/architecture/blocks-inventory.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `shared/profiles/skel/main/skills/prolog/scripts/collect_answers.py` | docs/architecture/blocks-inventory.md:55 | path | shared/profiles/skel/main/skills/prolog/scripts/collect_answers.py is not tracked; it appears in the history of the audited clone |
| `stage/session_graph.py` | docs/architecture/blocks-inventory.md:71 | path | stage/session_graph.py is not tracked; it appears in the history of the audited clone |

### docs/architecture/gap-analysis.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `workshop/hub.py` | docs/architecture/gap-analysis.md:15 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:37 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:39 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/stt_speechmatics.py` | docs/architecture/gap-analysis.md:41 | path | workshop/stt_speechmatics.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:44 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:45 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/stt_fallback.py` | docs/architecture/gap-analysis.md:73 | path | workshop/stt_fallback.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:73 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `scripts/stt-vserver.sh` | docs/architecture/gap-analysis.md:82 | path | scripts/stt-vserver.sh is not tracked; it appears in the history of the audited clone |
| `docs/operations.md` | docs/architecture/gap-analysis.md:84 | path | docs/operations.md is not tracked; it appears in the history of the audited clone |
| `docs/operations.md` | docs/architecture/gap-analysis.md:85 | path | docs/operations.md is not tracked; it appears in the history of the audited clone |
| `docs/stt.md` | docs/architecture/gap-analysis.md:91 | path | docs/stt.md is not tracked; it appears in the history of the audited clone |
| `tests/test_workshop_fallback.py` | docs/architecture/gap-analysis.md:95 | path | tests/test_workshop_fallback.py is not tracked; it appears in the history of the audited clone |
| `workshop/role_enroll.py` | docs/architecture/gap-analysis.md:105 | path | workshop/role_enroll.py is not tracked; it appears in the history of the audited clone |
| `text_anchor.py` | docs/architecture/gap-analysis.md:105 | path | no tracked file of that name; it appears in the history of the audited clone |
| `question_readout.py` | docs/architecture/gap-analysis.md:105 | path | no tracked file of that name; it appears in the history of the audited clone |
| `enrollment.py` | docs/architecture/gap-analysis.md:105 | path | no tracked file of that name; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:105 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:107 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:126 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/poster.py` | docs/architecture/gap-analysis.md:126 | path | workshop/poster.py is not tracked; it appears in the history of the audited clone |
| `workshop/sort_themes.py` | docs/architecture/gap-analysis.md:127 | path | workshop/sort_themes.py is not tracked; it appears in the history of the audited clone |
| `workshop/setting_check.py` | docs/architecture/gap-analysis.md:127 | path | workshop/setting_check.py is not tracked; it appears in the history of the audited clone |
| `workshop/poster_agent.py` | docs/architecture/gap-analysis.md:128 | path | workshop/poster_agent.py is not tracked; it appears in the history of the audited clone |
| `workshop/hooks.py` | docs/architecture/gap-analysis.md:128 | path | workshop/hooks.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:167 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:169 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:171 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:198 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/mic_off.py` | docs/architecture/gap-analysis.md:201 | path | workshop/mic_off.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:215 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:218 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/terms.py` | docs/architecture/gap-analysis.md:284 | path | workshop/terms.py is not tracked; it appears in the history of the audited clone |
| `workshop/term_merge.py` | docs/architecture/gap-analysis.md:285 | path | workshop/term_merge.py is not tracked; it appears in the history of the audited clone |
| `stage/session_graph.py` | docs/architecture/gap-analysis.md:287 | path | stage/session_graph.py is not tracked; it appears in the history of the audited clone |
| `workshop/results_graph.py` | docs/architecture/gap-analysis.md:287 | path | workshop/results_graph.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:295 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/hub.py` | docs/architecture/gap-analysis.md:298 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/static/timer.js` | docs/architecture/gap-analysis.md:298 | path | workshop/static/timer.js is not tracked; it appears in the history of the audited clone |
| `workshop/speak_queue.py` | docs/architecture/gap-analysis.md:301 | path | workshop/speak_queue.py is not tracked; it appears in the history of the audited clone |
| `workshop/static/speak-queue.js` | docs/architecture/gap-analysis.md:303 | path | workshop/static/speak-queue.js is not tracked; it appears in the history of the audited clone |
| `workshop/talk_share.py` | docs/architecture/gap-analysis.md:304 | path | workshop/talk_share.py is not tracked; it appears in the history of the audited clone |
| `workshop/room_talk_time.py` | docs/architecture/gap-analysis.md:305 | path | workshop/room_talk_time.py is not tracked; it appears in the history of the audited clone |
| `docs/operations.md` | docs/architecture/gap-analysis.md:330 | path | docs/operations.md is not tracked; it appears in the history of the audited clone |
| `scripts/stt-vserver.sh` | docs/architecture/gap-analysis.md:333 | path | scripts/stt-vserver.sh is not tracked; it appears in the history of the audited clone |
| `tests/known_red.json` | docs/architecture/gap-analysis.md:348 | path | tests/known_red.json is not tracked; it appears in the history of the audited clone |
| `tests/known_red.json` | docs/architecture/gap-analysis.md:349 | path | tests/known_red.json is not tracked; it appears in the history of the audited clone |

### docs/architecture/target.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `workshop/hub.py` | docs/architecture/target.md:379 | path | workshop/hub.py is not tracked; it appears in the history of the audited clone |
| `workshop/static/` | docs/architecture/target.md:379 | path | workshop/static is not tracked; it appears in the history of the audited clone |
| `workshop/conference_app.py` | docs/architecture/target.md:382 | path | workshop/conference_app.py is not tracked; it appears in the history of the audited clone |

### instances/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `docs/superpowers/specs/2026-11-12-repo-split-design.md` | instances/README.md:6 | path | docs/superpowers/specs/2026-11-12-repo-split-design.md is not tracked; it appears in the history of the audited clone |

### instances/example/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `tests/test_instance_example.py` | instances/example/README.md:7 | path | tests/test_instance_example.py is not tracked; it appears in the history of the audited clone |

### publish/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `docs/superpowers/plans/2026-11-12-repo-split.md` | publish/README.md:27 | path | docs/superpowers/plans/2026-11-12-repo-split.md is not tracked; it appears in the history of the audited clone |
| `docs/superpowers/specs/2026-11-12-repo-split-inventory/rules.toml` | publish/README.md:47 | path | docs/superpowers/specs/2026-11-12-repo-split-inventory/rules.toml is not tracked; it appears in the history of the audited clone |

### stage/static/workshop/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `workshop/static/table.html` | stage/static/workshop/README.md:3 | path | workshop/static/table.html is not tracked; it appears in the history of the audited clone |
| `workshop/skin.py` | stage/static/workshop/README.md:7 | path | workshop/skin.py is not tracked; it appears in the history of the audited clone |
| `tests/test_workshop_skin.py` | stage/static/workshop/README.md:21 | path | tests/test_workshop_skin.py is not tracked; it appears in the history of the audited clone |
| `workshop/static/table.js` | stage/static/workshop/README.md:38 | path | workshop/static/table.js is not tracked; it appears in the history of the audited clone |
| `workshop/static/prologue-make.js` | stage/static/workshop/README.md:39 | path | workshop/static/prologue-make.js is not tracked; it appears in the history of the audited clone |
| `workshop/skin.py` | stage/static/workshop/README.md:43 | path | workshop/skin.py is not tracked; it appears in the history of the audited clone |
| `tests/test_workshop_skin.py` | stage/static/workshop/README.md:51 | path | tests/test_workshop_skin.py is not tracked; it appears in the history of the audited clone |

### surfaces/operator_console/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `pr-shots/operator_console/conformance` | surfaces/operator_console/README.md:30 | path | pr-shots/operator_console/conformance is not tracked; it appears in the history of the audited clone |

### surfaces/room_display/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `pr-shots/room_display/conformance` | surfaces/room_display/README.md:31 | path | pr-shots/room_display/conformance is not tracked; it appears in the history of the audited clone |

### tools/pegeltest/README.md

| claim | source file:line | kind | evidence |
|---|---|---|---|
| `workshop/static/table.js` | tools/pegeltest/README.md:8 | path | workshop/static/table.js is not tracked; it appears in the history of the audited clone |
| `tests/test_pegeltest.py` | tools/pegeltest/README.md:13 | path | tests/test_pegeltest.py is not tracked; it appears in the history of the audited clone |
| `upload_server.py` | tools/pegeltest/README.md:19 | path | no tracked file of that name; it appears in the history of the audited clone |
| `upload_server.py` | tools/pegeltest/README.md:28 | path | no tracked file of that name; it appears in the history of the audited clone |


## Mechanical claims: TRUE (2232)

Listed per source and kind; the full rows are in the script's JSON output.

| source | path | module | command | port | env | block | symbol | sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AGENTS.md | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 13 |
| README.md | 82 | 0 | 1 | 3 | 0 | 0 | 0 | 86 |
| blocks/call_window/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/capture_bullets/README.md | 8 | 0 | 0 | 0 | 0 | 1 | 0 | 9 |
| blocks/capture_terms/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 1 | 8 |
| blocks/characters/README.md | 10 | 0 | 0 | 0 | 0 | 1 | 0 | 11 |
| blocks/choice_list/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/condense/README.md | 8 | 0 | 0 | 0 | 0 | 2 | 1 | 11 |
| blocks/contrast_pairs/README.md | 10 | 0 | 0 | 0 | 0 | 1 | 0 | 11 |
| blocks/conversation_agent/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| blocks/decisions_tasks_questions/README.md | 12 | 0 | 0 | 0 | 0 | 1 | 0 | 13 |
| blocks/dramaturgy_checks/README.md | 8 | 0 | 0 | 0 | 0 | 1 | 4 | 13 |
| blocks/export/README.md | 12 | 0 | 0 | 0 | 0 | 3 | 0 | 15 |
| blocks/feedback_round/README.md | 5 | 0 | 0 | 0 | 0 | 1 | 0 | 6 |
| blocks/forms_styles/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/graph/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/image_generation/README.md | 4 | 0 | 0 | 0 | 0 | 1 | 0 | 5 |
| blocks/interview_questions/README.md | 8 | 0 | 0 | 0 | 0 | 1 | 0 | 9 |
| blocks/interview_round/README.md | 8 | 0 | 0 | 0 | 0 | 1 | 1 | 10 |
| blocks/intro_round/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| blocks/knowledge_link/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 1 | 8 |
| blocks/live_transcript/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/meeting_chat/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/merge_terms/README.md | 5 | 0 | 0 | 0 | 0 | 1 | 0 | 6 |
| blocks/minutes_document/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/mirroring_coach/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/piece_model/README.md | 13 | 0 | 0 | 0 | 0 | 1 | 1 | 15 |
| blocks/poster/README.md | 10 | 0 | 0 | 0 | 0 | 2 | 1 | 13 |
| blocks/quote_anchoring/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/quote_pick/README.md | 4 | 1 | 0 | 0 | 0 | 2 | 1 | 8 |
| blocks/quote_station/README.md | 5 | 0 | 0 | 0 | 0 | 3 | 1 | 9 |
| blocks/release/README.md | 6 | 0 | 0 | 0 | 0 | 2 | 0 | 8 |
| blocks/research/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| blocks/screens/README.md | 11 | 0 | 0 | 0 | 0 | 4 | 3 | 18 |
| blocks/setting_round/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 1 | 11 |
| blocks/speaker_queue/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/speaking_share/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 2 | 10 |
| blocks/status_line/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| blocks/timer/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/topics/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| blocks/translation/README.md | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| blocks/voice_attribution/README.md | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| blocks/write_text/README.md | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 8 |
| demo/README.md | 43 | 0 | 0 | 8 | 40 | 0 | 0 | 91 |
| docs/adr/0001-instance-core-module-layering.md | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| docs/adr/0002-five-core-apis.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0005-agent-api-hermes-api-server.md | 1 | 0 | 0 | 0 | 0 | 0 | 3 | 4 |
| docs/adr/0008-everything-that-works-is-a-block.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0009-methods-are-templates.md | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| docs/adr/0010-reflect-first-template.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0014-licence-agpl-cla-dco-modules-own-licence.md | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| docs/adr/0016-public-repo-issues-and-prs.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0017-network-seams-fastapi-blocks-in-process.md | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| docs/adr/0018-product-names-interaction-migration-rules.md | 4 | 0 | 0 | 0 | 1 | 0 | 0 | 5 |
| docs/adr/0019-surface-contract-for-external-designers.md | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| docs/adr/0020-host-names-and-paths-of-a-deployment.md | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| docs/adr/0022-four-test-levels-tests-live-with-the-code.md | 16 | 0 | 0 | 0 | 0 | 1 | 0 | 17 |
| docs/adr/0023-design-tokens.md | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 17 |
| docs/adr/0024-call-window.md | 7 | 1 | 0 | 0 | 2 | 2 | 8 | 20 |
| docs/adr/0027-meeting-chat.md | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 3 |
| docs/adr/0028-open-stt-engine-seam.md | 4 | 0 | 0 | 0 | 1 | 0 | 0 | 5 |
| docs/adr/0035-declared-states-and-variants-generated-scenarios.md | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| docs/adr/0036-headings-use-the-display-face.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/architecture.md | 5 | 0 | 0 | 0 | 1 | 0 | 3 | 9 |
| docs/architecture/blocks-inventory.md | 583 | 0 | 1 | 0 | 0 | 223 | 1 | 808 |
| docs/architecture/gap-analysis.md | 93 | 1 | 0 | 3 | 5 | 0 | 36 | 138 |
| docs/architecture/inscribe-recogniser-tool-map.md | 6 | 0 | 0 | 0 | 1 | 3 | 0 | 10 |
| docs/architecture/target.md | 49 | 0 | 0 | 0 | 4 | 0 | 9 | 62 |
| docs/instance-format.md | 38 | 0 | 0 | 0 | 6 | 0 | 6 | 50 |
| docs/module-format.md | 29 | 0 | 0 | 0 | 2 | 1 | 17 | 49 |
| docs/parity/README.md | 17 | 0 | 0 | 0 | 3 | 0 | 0 | 20 |
| gateway/README.md | 13 | 0 | 0 | 0 | 1 | 0 | 1 | 15 |
| graph/README.md | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| instances/README.md | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 11 |
| instances/example/README.md | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| modules/example_echo/README.md | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| publish/README.md | 12 | 0 | 1 | 0 | 3 | 0 | 0 | 16 |
| scripts/README.md | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| shared/README.md | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 17 |
| stage/README.md | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 6 |
| stage/static/workshop/README.md | 8 | 0 | 1 | 0 | 1 | 0 | 3 | 13 |
| stt/README.md | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 11 |
| stt/fundusapps/stt_server/README.md | 2 | 0 | 0 | 2 | 9 | 0 | 0 | 13 |
| surfaces/contract/README.md | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 17 |
| surfaces/design/README.md | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| surfaces/external_display/README.md | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 22 |
| surfaces/feedback_recorder/README.md | 9 | 0 | 0 | 1 | 2 | 0 | 0 | 12 |
| surfaces/guest_view/README.md | 12 | 0 | 0 | 1 | 0 | 0 | 0 | 13 |
| surfaces/inscribe_production/README.md | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| surfaces/inscribe_workshop/README.md | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| surfaces/meet_dev/README.md | 20 | 0 | 0 | 1 | 1 | 0 | 0 | 22 |
| surfaces/meeting_chat/README.md | 15 | 0 | 0 | 1 | 0 | 0 | 0 | 16 |
| surfaces/operator/README.md | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| surfaces/operator_console/README.md | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 12 |
| surfaces/quote_wall/README.md | 15 | 0 | 0 | 0 | 0 | 0 | 5 | 20 |
| surfaces/room_display/README.md | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| surfaces/screens/README.md | 16 | 0 | 0 | 0 | 1 | 2 | 0 | 19 |
| templates/README.md | 2 | 0 | 0 | 0 | 1 | 6 | 0 | 9 |
| templates/inscribe/README.md | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| templates/meet-dev/README.md | 6 | 0 | 0 | 0 | 1 | 4 | 0 | 11 |
| templates/quote-wall/README.md | 7 | 0 | 0 | 0 | 0 | 2 | 0 | 9 |
| templates/reflect/README.md | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| tools/README.md | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| tools/pegeltest/README.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |

## Mechanical claims: UNVERIFIABLE (178)

Listed per source and kind; the full rows are in the script's JSON output.

| source | path | module | command | port | env | block | symbol | sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AGENTS.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| README.md | 0 | 0 | 16 | 0 | 0 | 0 | 0 | 16 |
| blocks/call_window/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/capture_bullets/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/capture_terms/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/characters/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/choice_list/README.md | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 2 |
| blocks/condense/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/contrast_pairs/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/conversation_agent/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/decisions_tasks_questions/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/dramaturgy_checks/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/export/README.md | 0 | 2 | 1 | 0 | 0 | 0 | 0 | 3 |
| blocks/feedback_round/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/forms_styles/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/graph/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/image_generation/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/interview_questions/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/interview_round/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/intro_round/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/knowledge_link/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/live_transcript/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/meeting_chat/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/merge_terms/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/minutes_document/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/mirroring_coach/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/piece_model/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/poster/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/quote_anchoring/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/quote_pick/README.md | 0 | 3 | 1 | 0 | 0 | 0 | 0 | 4 |
| blocks/quote_station/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/release/README.md | 0 | 2 | 1 | 0 | 0 | 0 | 0 | 3 |
| blocks/research/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/screens/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/setting_round/README.md | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 2 |
| blocks/speaker_queue/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/speaking_share/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/status_line/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/timer/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/topics/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/translation/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/voice_attribution/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| blocks/write_text/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| demo/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0020-host-names-and-paths-of-a-deployment.md | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/adr/0023-design-tokens.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| docs/architecture/blocks-inventory.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| docs/architecture/gap-analysis.md | 1 | 0 | 3 | 25 | 0 | 0 | 0 | 29 |
| docs/architecture/target.md | 1 | 3 | 0 | 0 | 0 | 0 | 0 | 4 |
| docs/instance-format.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| docs/module-format.md | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 9 |
| docs/parity/README.md | 0 | 1 | 4 | 0 | 0 | 0 | 0 | 5 |
| gateway/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| graph/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| instances/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| instances/example/README.md | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| modules/example_echo/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| scripts/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| shared/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| stage/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| stt/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| stt/fundusapps/stt_server/README.md | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 2 |
| surfaces/contract/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/design/README.md | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 2 |
| surfaces/external_display/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/feedback_recorder/README.md | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 4 |
| surfaces/guest_view/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/inscribe_production/README.md | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 2 |
| surfaces/inscribe_workshop/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/meet_dev/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/meeting_chat/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| surfaces/operator/README.md | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 2 |
| surfaces/operator_console/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| surfaces/quote_wall/README.md | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 3 |
| surfaces/room_display/README.md | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 2 |
| surfaces/screens/README.md | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 3 |
| templates/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| templates/inscribe/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| templates/meet-dev/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| templates/quote-wall/README.md | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 2 |
| templates/reflect/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| tools/README.md | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| tools/pegeltest/README.md | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 2 |

## Judged prose claims

One row per prose claim, judged by hand against the code at the audit commit.
Verdicts: TRUE (the code does what the text says), FALSE (the text is wrong
or the code breaks a rule the text states), STALE (it was true once and the
code moved on), UNVERIFIABLE (nothing in the tree can confirm or refute it).
Every row names the code that decided it.

### Method: how the mechanical rows were produced and tested

Reproduce the counts line with
`python3 tools/drift_audit.py extract | python3 tools/drift_audit.py verify - > /dev/null`
and the report with `python3 tools/drift_audit.py extract > claims.jsonl`,
`python3 tools/drift_audit.py verify claims.jsonl > verdicts.jsonl` and
`python3 tools/drift_audit.py report verdicts.jsonl docs/architecture/drift-audit-2026-12.judged.md`.
`extract --sources <doc>...` limits the run to the named documents; `verify` on
an empty claim list exits with an error instead of printing a summary.

**Lenient TRUE rules.** 160 of the 1711 TRUE path rows do not prove that the
doc points at one particular file. They rest on three name-match rules, counted
by the table "Mechanical TRUE path rows by matching rule" above, which the tool
prints: 96 rows accept any tracked file with the same base name, 54 accept a
bare name that occurs as text anywhere in tracked code, 10 accept a table-row
short form with exactly one tracked match. The rules are kept, not tightened:
they are what lets a `README.md` that says `app.py` pass. Read those 160 as
"the name exists", not as "the link is right". The remaining 1551 rows are an
exact or a source-relative path.

**Mutation check.** The tool was mutated by hand in ten places, one line each,
and `tests/test_drift_audit.py` was run against each mutant, then the line was
reverted. Mutants: the path-root check inverted, the glob branch inverted, the
history (STALE) check inverted, the module-file check inverted, the symbol
lookup inverted, the env lookup inverted, the port lookup inverted, the block
directory lookup inverted, a missing script command turned TRUE, and the
accepted-ADR status filter changed to `proposed`. Result: 10 of 10 killed, none
survived. Before the tests for the glob, module, port, env and block verifiers
were added, 5 of the 10 survived.

### `docs/architecture/target.md` §1 to §9 (statements about today's code)

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| Status line: the individual decisions are ADRs "with status `proposed` until each one is accepted" | `docs/architecture/target.md:3-5` | 27 ADRs carry an `accepted` status line (for example `docs/adr/0001-instance-core-module-layering.md:3`, `0017`, `0028`), 7 are still `proposed` (for example `docs/adr/0029-block-instances-one-package-several-entries.md:3`) and one is superseded (`0003`). The section 10 table still calls only ADR 0007 "(accepted)". | STALE |
| The core contains the five APIs, the phase engine, the block host and the session runtime (session folder, event bus, traces, sync safety) | `docs/architecture/target.md:38-41` | Phase engine `shared/phases.py:40`, block host `shared/blocks.py:82`, session runtime `shared/session_runtime.py`, traces `shared/events.py`, sync safety `gateway/sync_safe.py`. The session runtime does carry an in-process event bus in the plain sense of the word: `SessionRuntime.dispatch` hands a `CoreEvent` to the block host (`shared/session_runtime.py:189-195`), `_observe` fans every `block_output` event out to the listeners registered with `on_output` (`:168-174`, `:186-187`), and `_emit` queues every `ViewIntent` and passes it to the sink (`:119-122`). There is no class named `EventBus` in `shared/` or `gateway/`; the only ones belong to the STT server (`stt/fundusapps/stt_server/events.py`). The statement holds; an earlier version of this row judged it FALSE and contradicted its own evidence. | TRUE |
| Today `stage/stage.py` uses `http.server` | `docs/architecture/target.md:51` | `stage/stage.py:74` `from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer`; server started at `stage/stage.py:3482`. | TRUE |
| Today the STT server uses Flask | `docs/architecture/target.md:51` | `stt/fundusapps/stt_server/app.py:5` `from flask import Flask, ...`. | TRUE |
| Today the workshop hub uses websockets directly | `docs/architecture/target.md:51-52` | `workshop/` is not in the tree (`git ls-files workshop` prints nothing). The InScribe Workshop surface is `surfaces/inscribe_workshop/app.py`, a FastAPI app (`surfaces/inscribe_workshop/app.py` imports `fastapi`). | STALE |
| Each process boundary moves to FastAPI "the next time it changes" | `docs/architecture/target.md:49-54` | At least seven surface servers already run on FastAPI (`surfaces/contract/app.py`, `surfaces/operator/app.py`, `surfaces/external_display/app.py`, `surfaces/guest_view/app.py`, `surfaces/inscribe_production/app.py`, `surfaces/inscribe_workshop/app.py`, `surfaces/feedback_recorder/app.py`, ...), plus `shared/tool_api.py`. `stage/stage.py` and the STT server are still on `http.server` and Flask. | TRUE |
| The SSE wire type is `stt/fundusapps/stt_server/events.py`, additive only; the event type is `TranscriptEvent` | `docs/architecture/target.md:72-74` | The server-side wire class is `TranscriptionEvent` (`stt/fundusapps/stt_server/events.py:9`), with a separate `MicGateEvent`; `TranscriptEvent` is the consumer-side type in `shared/stt.py:38`. Both keep extra wire keys additively (`events.py` `to_dict`, `shared/stt.py:62-85`). | STALE |
| `TranscriptEvent` fields (type, recognizer_id, timestamp, text, turn_id, t_start, t_end, audio_epoch, speaker, channel, backend) | `docs/architecture/target.md:77-88` | `shared/stt.py:50-60` has every field; `channel` is `str | None` there, not `int | None`, and `type` is `str | None`. | TRUE |
| `SttSource`, `SttAudioSession`, `open_stt(cfg)` with `transport` `sse` or `inprocess` | `docs/architecture/target.md:90-99` | `shared/stt.py:90` (`SttSource`), `:106` (`SttAudioSession`), `:252` `open_stt`, `:258-268` the two transports. | TRUE |
| The operator picks one engine by configuration (`STT_ENGINE`): replay (default), Speechmatics EU or local Whisper; an unknown or incomplete choice stops; no automatic fallback | `docs/architecture/target.md:102-106` | `shared/stack_config.py:73` `Var("STT_ENGINE", "stt", "replay", ...)` with text "A wrong or incomplete choice stops the stt service; no other engine is ever tried"; required keys per engine `shared/stack_config.py:45`; incomplete choice reported at `:147-154`. | TRUE |
| `shared/agent.py` `AgentPort` is the Agent API (`open_session`, `send_turn`, `stop`, `close`); event kinds text_delta ... failed | `docs/architecture/target.md:110-122` | `shared/agent.py:95-103` `AgentPort`; `Event.kind` validated against `EVENT_KINDS` (`shared/agent.py:80-83`); `FakeAgentPort` `:106`; Hermes adapter `HermesApiAgentPort` `:248`. | TRUE |
| "The meeting's in-process worker moves onto it" (the meeting's main turn does not yet use `AgentPort`) | `docs/architecture/target.md:110-111` | The serial agent turn still runs through `gateway/worker.py` (`gateway/worker.py:79` imports `FAILURE_MARKERS`; turn started from `gateway/consumer.py:4140` `queue.enqueue(b)`), not through `AgentPort.send_turn`. | TRUE |
| The agent returns content and a block writes it; the meeting's main turn edits a session file itself today | `docs/architecture/target.md:126-127` | Agent proposals reach the stage only through `vorschlag-<date>.jsonl` read by `gateway/proposals.py:7`; the agent process itself (Hermes) is outside this repository, so what it writes cannot be read here. | UNVERIFIABLE |
| The core adapter checks returned text for failure markers `API call failed` and `HTTP 4` | `docs/architecture/target.md:128-130` | `shared/agent.py:63` `FAILURE_MARKERS`, applied at `shared/agent.py:142` (fake adapter), `:352` (Hermes adapter) and `gateway/worker.py:347`. | TRUE |
| Module tools reach the agent as an MCP stdio server per session, generated from the block tool specs | `docs/architecture/target.md:131-132` | `shared/mcp_stdio.py` (stdio JSON-RPC relay, `python3 -m shared.mcp_stdio --url ... --scope ...`) relaying to `shared/tool_api.py`, which serves `BlockHost.tools()` (`shared/blocks.py:117`). | TRUE |
| `INTENT_KINDS` is the eight kinds prompt, choice_list, timer, status, artefact, queue, share, graph | `docs/architecture/target.md:141-142` | `shared/surface.py:21-40` has 16 kinds; it adds voice, knowledge, listen, transcript, transcript_partial, tasks, chat, screen. | STALE |
| `ViewIntent` and `UserAction` shapes; `UserAction.kind` is one of choose, accept, reject, edit, tap, voice, message | `docs/architecture/target.md:144-159` | `shared/surface.py:49-71` and `ACTION_KINDS` at `:42-44` match; `UserAction.person` is `str`, not `str | None`; `ViewIntent.audience` is validated against `room`, `operator`, `person:<id>` (`:46`). | TRUE |
| An intent kind a surface cannot render is dropped for that surface and logged; it never fails the block | `docs/architecture/target.md:168-169` | `shared/surface.py:100` `_logged_unrenderable_ids` in `IntentBoard`, which hands each surface only the kinds it declares. | TRUE |
| A voice command is a `UserAction` with `kind="voice"` | `docs/architecture/target.md:170-171` | `shared/surface.py:43` lists `voice` in `ACTION_KINDS`. | TRUE |
| The session host is the only writer of `buehne.json`; the stage surface renders from it | `docs/architecture/target.md:172-173` | One production disk writer: `StageWriter.write` (`gateway/consumer.py:2247` "The only writer of `buehne.json`"), through `atomic_write_text` (`gateway/sync_safe.py:58`); `stage/stage.py:87` (`BUEHNE_JSON`) only reads. Two dev scripts write sample files (`scripts/demo-stage.py:195`, `surfaces/meet_dev/screenshots.py:34`). The in-memory `StageState` has more than one mutator (`gateway/call_lane.py`, `gateway/stage_surface.py`). | TRUE |
| A template may ship a surface extension that renders exactly one intent kind; first cases workbench and term board | `docs/architecture/target.md:174-178` | `templates/inscribe/extensions/workbench/extension.toml` and `templates/inscribe/extensions/term-board/extension.toml`. | TRUE |
| `shared/modules.py` with `CORE_API_VERSION = 1` is the seed of the Module API | `docs/architecture/target.md:182` | `shared/modules.py:30`. | TRUE |
| A module is loaded only through an `api_version` match; a mismatch is an error at start | `docs/architecture/target.md:198-199` | `shared/modules.py:142-144` raises `ModuleError` on `api_version != CORE_API_VERSION` inside `load_module`, called when modules are loaded at start. | TRUE |
| The `Module` protocol has `blocks()`, `templates()`, `surfaces()`, `profile_dir()` | `docs/architecture/target.md:189-196` | `shared/modules.py:108-118` still has `tools()`, `phases()`, `profile_dir()`, `on_event()`. Blocks and templates are found by `shared/block_registry.py` and `shared/templates.py`, not through the `Module` protocol. The section is headed "Target", so this is a gap, not a misstatement. | UNVERIFIABLE |
| `instance.toml` carries `[template]`, `[stt]` (engine, transport, stages), `[surfaces]`, `[blocks.<id>]`, `[modules] search = [...]` | `docs/architecture/target.md:206-215` | `shared/instance.py:49-58` reads only `[template]` (`name`, `format`), `[blocks.<id>]` and `[modules.<name>]`; `shared/instance.py:99` reads `[modules] enabled`, not `search`. No `[stt]` or `[surfaces]` table is read; `instances/example/instance.toml:1-18` has `[instance]`, `[secrets]`, `[hosts]`, `[modules] enabled`. | FALSE |
| `InstanceConfig.block_config(id)` and `module_config(name)` read the tables | `docs/architecture/target.md:217-218` | `shared/instance.py:54-58`. | TRUE |
| The correction stage returns `CorrectionNote`, not `TranscriptEvent`; the type system enforces display-only | `docs/architecture/target.md:236-247` | No `CorrectionNote` exists anywhere in the tree (`grep -rn CorrectionNote` finds only `target.md`). Correction returns `CorrectionResult` (`gateway/correction.py:321`). The boundary is real, but it is enforced by structure and a guard, not by a type: `gateway/correction.py:19-25` "NOTHING FROM HERE RE-ENTERS THE PIPELINE", `guard()` at `:241`. | FALSE |
| Correction output goes to a display sink and never back into the event stream blocks and the agent read | `docs/architecture/target.md:233-236` | `gateway/correction.py:19-25`: the corrected text "goes into its own file ... never reaches the block builder, the worker prompt, the proposals or the stage". | TRUE |
| Pipeline stages (thought end, speaker labels, correction) are pluggable and switched per instance (`[stt] stages`) | `docs/architecture/target.md:230-232` | In the meeting path they are consumer flags (`gateway/consumer.py:3076` `--correct`, `:3117` `--speaker-labels`, `:3140` `--thought-end`), wired by hand. `TranscriptStage` and `run_stages` exist (`shared/stt.py:98,123`) and `[stt] stages` is honoured only by the in-process transport (`shared/stt_inprocess.py:529`); `shared/instance.py` reads no `[stt]` table. | STALE |
| Every utterance reaches the raw transcript before any stage runs | `docs/architecture/target.md:249-250` | Each final is appended to the minutes through `MinutesFile.append_raw` (`gateway/consumer.py:1285`, `gateway/raw_transcript.py`); correction runs afterwards on its own worker thread and writes a separate file (`gateway/correction.py:19-25`). | TRUE |
| The SSE server runs the pipeline before publishing; the in-process transport runs the same stage objects | `docs/architecture/target.md:251-253` | The SSE server only has the optional thought-end tap (`stt/fundusapps/stt_server/__main__.py:100`, `--thought-end`). Speaker labels and correction run in the consumer after the wire (`gateway/consumer.py:3076,3117`). Only the in-process transport runs stage objects (`shared/stt_inprocess.py:529`). | FALSE |
| Every phase transition is recorded in `phase-history.jsonl` and reversible with `back()` | `docs/architecture/target.md:278-280` | `shared/phases.py:63-68` `_record` appends from/to/cause/at; `back()` `:78`; the file is `shared/session_runtime.py:111` `phase-history.jsonl`. `back` takes an optional cause and returns a bool, not `None`. | TRUE |
| Phase changes are core events every block receives | `docs/architecture/target.md:283` | `shared/session_runtime.py:229` `self.dispatch("phase", {...})`; `phase` is in `EVENT_KINDS` (`shared/blocks.py:28`). | TRUE |
| `BlockContext` has instance, session_dir, state, agent, llm, language, clock, emit, artefact | `docs/architecture/target.md:293-302` | `shared/blocks.py:53-64` has all nine, plus two additive fields `trace` and `artefact_bytes`. | TRUE |
| `CoreEvent.kind` is one of utterance, segment, phase, action, tick, block_output | `docs/architecture/target.md:306` | `shared/blocks.py:28-30` `EVENT_KINDS` also has `agent_reply`, `block`, `cue`, `partial`. | STALE |
| Blocks talk to each other only through `CoreEvent`s the host routes, never by import | `docs/architecture/target.md:317-318` | Two blocks import another block's package: `blocks/dramaturgy_checks/prologue.py:18` and `blocks/piece_model/tools_final.py:15` both import from `blocks.write_text`. All other cross-block flow is through `block_output`. | FALSE |
| A block writes only through `ctx.artefact` and `ctx.state`; the host owns the session folder | `docs/architecture/target.md:319-320` | Three blocks write session files directly: `blocks/decisions_tasks_questions/decider.py:366`, `blocks/screens/__init__.py:184,224`, `blocks/write_text/prologue/table_files.py:83,134`, `blocks/write_text/prologue/textfiles.py:112` and `blocks/write_text/prologue/scene.py:119,617,654`. | FALSE |
| The block host collects tools once after `start()` and rejects bad or duplicate tool names there | `docs/architecture/target.md:323-326` | `shared/blocks.py:99-115` (`TOOL_NAME_RE` `:31`, duplicate check `:112`). | TRUE |
| The host checks a call's arguments against the tool's JSON schema | `docs/architecture/target.md:326-327` | `shared/blocks.py:38-49` `_check_args` checks only that every `required` key is present and that no key is outside `properties`; it checks no types. | TRUE |
| The host keeps a short log of calls, with the result for read-only tools | `docs/architecture/target.md:327-329` | `shared/blocks.py:159-166` `_record_tool_call` and `tool_calls_since`; the result is stored only when `read_only`. | TRUE |
| A successful call on a non-read-only tool dispatches a `block_output` event | `docs/architecture/target.md:329-331` | `shared/blocks.py:152-156`. | TRUE |
| A tool that raises never propagates; the host returns `{"ok": false, "error": "tool_failed: <Type>"}` | `docs/architecture/target.md:331-333` | `shared/blocks.py:145-150`. | TRUE |
| The template example lists `capture-bullets`, `timer` and one phase with 12 blocks | `docs/architecture/target.md:343-364` | `templates/reflect/template.toml:16-58` declares 16 blocks and the phase `session` (`:60-67`) lists all 16 (adds voice-attribution, call-window, live-transcript, meeting-chat). The header keys (`name`, `api_version`, `surfaces`, `optional_surfaces`, `rules`) match `:9-14`. | STALE |
| Every template carries the rules `grounding` and `add-dont-restructure` | `docs/architecture/target.md:366-372` | `templates/reflect/template.toml:14` `rules = ["grounding", "add-dont-restructure"]`. | TRUE |
| Surface table, "Today" column: stage is `stage/stage.py` + `gateway/stage_state.py` | `docs/architecture/target.md:378` | Both files exist (`stage/stage.py`, `gateway/stage_state.py`). | TRUE |
| InScribe Workshop today is `workshop/hub.py` + `workshop/static/` | `docs/architecture/target.md:379` | Neither path exists. The surface is `surfaces/inscribe_workshop/` (`app.py`, `room.py`, `seats.py`). | STALE |
| External Display today is `workshop/wall*.py` and floor pages | `docs/architecture/target.md:381` | `workshop/` is gone; the surface is `surfaces/external_display/` (`app.py`, `display.py`, `render.py`). | STALE |
| The guest view is `workshop/conference_app.py` | `docs/architecture/target.md:382` | `surfaces/guest_view/app.py` (FastAPI). `workshop/conference_app.py` is gone. | STALE |
| A meeting instance runs Reflect with 12 blocks, one phase | `docs/architecture/target.md:390` | 16 blocks (`templates/reflect/template.toml:16-58`); one phase (`:60`). | STALE |
| A production runs 6 to 7 phases over several days | `docs/architecture/target.md:392` | `templates/inscribe/template.toml` declares seven long-format phases (`terms`, `questions`, `interviews`, `frame`, `selection`, `cards`, `script`, lines 292-347). | TRUE |
| The Kollektivgedächtnis instance lives in its own repository | `docs/architecture/target.md:393` | No code of it in this tree (`git ls-files kg kg2` prints nothing); the repository itself is outside this tree. | UNVERIFIABLE |
| The STT wire is additive only | `docs/architecture/target.md:397` | `stt/fundusapps/stt_server/events.py` comments "the wire contract is additive only"; `shared/stt.py:62-85` keeps unknown keys in `extra`. | TRUE |
| No conversation text in the event trace (`shared/events.py` filter) | `docs/architecture/target.md:400` | `shared/events.py:7-34` allow-lists numeric fields and 1-32 character tokens and drops anything else. | TRUE |
| The raw transcript section of a minutes document is written only by the session host | `docs/architecture/target.md:401-402` | `gateway/raw_transcript.py:1` "the single writer of the minutes file"; `MinutesFile.append_raw`. Before the file exists `main()` writes the header (`gateway/consumer.py:3235`). | TRUE |
| No automatic fallback to a US service for speech recognition | `docs/architecture/target.md:403-404` | `shared/stack_config.py:73-80` "no other engine is ever tried". The registry still knows a US engine name (`stt/fundusapps/stt_server/backends/__init__.py:52`), but nothing selects it by itself. | TRUE |

### `docs/architecture/target.md` section 10 and companion references

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| Companion diagrams `arch-en-v3.png`, `stt-module-en.png`, `blocks-inventory.png` exist | `docs/architecture/target.md:16-18` | All three are tracked in `docs/architecture/`. `blocks-inventory.png` still shows the pre-port `workshop/` paths (it is rendered from `blocks-inventory.html`, whose rows match `blocks-inventory.md`). | STALE |

### `README.md`

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| Listen (`stt/`) turns speech into text, sentence by sentence | `README.md:57` | `stt/fundusapps/stt_server/app.py` serves `/events` with one `final` per utterance; `gateway/segmenter.py:12` "usually one sentence". | TRUE |
| Understand and decide (`gateway/`) writes every line into the minutes immediately | `README.md:58` | `MinutesFile.append_raw` is called for each non-empty final in the read loop (`gateway/consumer.py:4315-4325`, `:1285`). | TRUE |
| ... cuts speech into blocks (here "block" means a transcript segment) | `README.md:58` | `gateway/segmenter.py` `BlockBuilder`; `block_done` at `gateway/consumer.py:4060`. The word "block" also names the building blocks of `blocks/`; the two meanings coexist. | TRUE |
| ... and hands each block to the agent | `README.md:58` | `queue.enqueue(b)` at `gateway/consumer.py:4140`; on by default, off under `--lanes` or `--no-agent` (`:3061,3160`); under a backlog waiting segments merge into one turn. | TRUE |
| The agent proposes; fixed code checks every proposal against rules before it can reach the page | `README.md:58-59` | `gateway/proposals.py:7` "the agent's only way onto the stage"; every field passes `stage_state._text()` and the action rules in `gateway/stage_state.py`; a broken line is discarded (`gateway/proposals.py:19-22`). | TRUE |
| The minutes file holds what lasts; a separate state file holds only what the surface shows now and has exactly one writer | `README.md:59-60` | `protokoll.md` via `MinutesFile`, `buehne.json` via `StageWriter` (`gateway/consumer.py:2247`); one disk writer, see the target.md row above. | TRUE |
| Show (`stage/`) is a small web server that only reads | `README.md:60` | `stage/stage.py:3053` `do_POST` handles participant actions (queue taps, name, join; `_action_limited` `:3060`, `COOKIE_NAME` `:106`). The page also POSTs to `/api/actions` (`stage/stage.py:2100`). | FALSE |
| The browser polls every few seconds and swaps only what changed | `README.md:60` | `stage/stage.py:2869` `setInterval(tick,3000)` polls `/parts`; the swap is gated by a fingerprint (`:2790-2806`). | TRUE |
| The agent is a separate process; if it crashes the minutes keep running | `README.md:62-63` | The agent is reached over HTTP (`shared/agent.py:154` `Api`, `:248` `HermesApiAgentPort`); `gateway/worker.py` turns failures into a `failed` result (`:347`) and the read loop in `gateway/consumer.py` keeps appending to the minutes. | TRUE |
| The headless core is `shared/`, `gateway/`, `stt/`; blocks are `blocks/`; templates are `templates/`; surfaces are `surfaces/` and `stage/` | `README.md:26-34` | All directories exist; the five APIs are `shared/stt.py`, `shared/agent.py`, `shared/surface.py`, `shared/modules.py`, `shared/instance.py`. | TRUE |
| Solid boxes are built on `main`; hatched boxes marked TARGET are not built | `README.md:34-35` | The statement is about the picture `docs/architecture/arch-en-v3.png`, which cannot be read from text; its HTML source is `docs/architecture/arch-en-v3.html`. | UNVERIFIABLE |
| `docker compose up` replays an invented meeting through the real pipeline with recorded agent answers; stage on port 8020, contract API on 8092 | `README.md:87-96` | `compose.yaml:75` publishes `127.0.0.1:${STAGE_PORT:-8020}:8020`, `:83` `127.0.0.1:${CONTRACT_PORT:-8092}:8092`; default engine `replay` (`shared/stack_config.py:73`). | TRUE |
| "Everything listens on `127.0.0.1` only" | `README.md:96-97` | The sentence closes the paragraph on `docker compose up` (`README.md:86-97`), that is the default profile. Every service of that profile publishes on loopback: `compose.yaml:75` (stage), `:83` (contract), `:117` (operator); `stt`, `consumer` and `hermes` publish nothing (`:120` "never add `ports:`"). The all-interface publishes are the optional `jitsi` services, each behind `profiles: ["jitsi"]` (`compose.yaml:174,190,216,229,244,259`): `${JITSI_HTTP_PORT}:8000`, `${JITSI_HTTPS_PORT}:8443` (`:177-178`) and `10000:10000/udp` (`:232`). Judged TRUE for the command the README names, with that scope; read as a claim about every profile it would be FALSE. An earlier version judged it TRUE while citing the jitsi lines as exceptions without saying why they do not count. | TRUE |
| `docker compose down -v` stops it and removes the demo data | `README.md:97-98` | `compose.yaml:278-285` declares the data as named volumes (`cothinker-data` and others), which `-v` removes. | TRUE |
| Repo map: `deploy/` holds the Docker Compose stack's entry points (`compose.yaml`, `.env.example`) | `README.md:186` | `compose.yaml` and `.env.example` sit at the repository root. `deploy/` holds `Dockerfile`, `launch.py`, `compose_check.py`, `replay_stt.py`, `stt_engine.py`, requirements files and `hermes/`, `demo/`, `ci/`. | FALSE |
| Repo map: `graph/` builds a note graph from a project's markdown notes | `README.md:177` | `graph/graph_build.py`, `vault_notes.py`, `neighbours.py`. | TRUE |
| Repo map: `scripts/` holds ADR/DCO checks, acceptance runners and probes | `README.md:183` | `scripts/check_adr_immutable.py`, `scripts/check_dco.py`, `scripts/acceptance-run.py`, `scripts/stt-vserver-probe.py`, `scripts/speaker-split-probe.py`. | TRUE |
| A test fails when a top-level folder is missing from the repo map or a module README misses a heading | `README.md:193-195` | `tests/test_repo_map.py` and `tests/test_module_readmes.py` exist. | TRUE |
| The pre-commit guard blocks internal addresses, keys, audio recordings and protocol files | `README.md:210-214` | `scripts/pre-commit-leak-guard.sh:16-27` matches private keys and key/secret assignments, audio extensions (`wav`, `mp3`, ...), `protokoll-*.md` and `.env`. | TRUE |
| The surface APIs are generated from code and committed: `surfaces/contract/openapi.json`, `asyncapi.yaml`, and the same under `surfaces/operator/` | `README.md:149-152` | `surfaces/contract/openapi.json`, `surfaces/contract/asyncapi.yaml` are tracked; `.github/workflows/api-docs-pages.yml` builds the pages. | TRUE |
| `python -m surfaces.contract --fixtures meeting` serves on `http://127.0.0.1:8000/docs` | `README.md:162-165` | `surfaces/contract/__main__.py:3,53,64` (`--fixtures`, default `--port 8000`). | TRUE |

### `AGENTS.md` (rules that name files or commands)

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| `scripts/check_adr_immutable.py` enforces ADR immutability, in CI workflow `adr-immutable` | `AGENTS.md:17` | `scripts/check_adr_immutable.py`; `.github/workflows/adr-immutable.yml:17,19` runs `tests/test_adr_immutable.py` and the script. | TRUE |
| `tools/publish_check.py` enforces the commit identity rules on every pull request | `AGENTS.md:27-32` | `tools/publish_check.py:160` scans author, committer and message of every commit on every ref; the generic denylist flags any non-example email address and the internal-id shape (`publish/denylist-public.txt`); `.github/workflows/publish-check.yml:6,33` runs it on pull requests. The `Signed-off-by` rule itself is checked by `scripts/check_dco.py` and `.github/workflows/dco.yml`, not by `publish_check.py`. | TRUE |
| `tools/publish_check.py` scans the full history and the tracked tree for the patterns in `publish/denylist-public.txt` | `AGENTS.md:33-36` | `tools/publish_check.py:11-13,39,160` (`git log --all -p`, `PUBLIC_DENYLIST`). | TRUE |
| `surfaces/design/tokens.yaml` is the single source for colour, type and spacing; a surface never writes its own colour literal | `AGENTS.md:54-58` | `surfaces/design/tokens.yaml` exists; `surfaces/design/tests/test_no_hardcoded_colors.py` and the per-surface `test_*_tokens.py` files pin it. | TRUE |
| `stt/` has its own `stt/pytest.ini` and is not part of the root `testpaths`; the root run never collects it | `AGENTS.md:60-63` | `stt/pytest.ini` exists; `pyproject.toml:4` `testpaths = ["tests", "blocks", "modules", "templates", "surfaces"]`. | TRUE |
| `cd stt && python -m pytest -q` is the exact command CI runs as its own step | `AGENTS.md:63-65` | `.github/workflows/tests.yml:58-60` step "pytest (stt)" runs `cd stt && python -m pytest -q -rf --junitxml=junit-stt.xml` (the same command plus report flags). | TRUE |
| Tests that need an optional backend skip via `pytest.importorskip(...)` | `AGENTS.md:65-68` | `stt/fundusapps/stt_server/tests/test_whisper_backend.py`, `test_backend_registry.py`, `test_elevenlabs_scribe_backend.py` and three more use `importorskip`. | TRUE |
| The project board is at `https://github.com/users/birkschmithuesen/projects/4`; the columns are New, Needs human decision, Agent working, In review, Done | `AGENTS.md:49-53` | Lives on GitHub, not in the tree. | UNVERIFIABLE |

### Accepted ADRs, Decision sections (recorded here only; ADRs are never edited)

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| ADR 0001: three layers, a core with five APIs, phase engine, block host and session runtime, and no method logic | `docs/adr/0001-instance-core-module-layering.md:14` | `shared/` holds the APIs (`stt.py`, `agent.py`, `surface.py`, `modules.py`, `instance.py`), `phases.py`, `blocks.py`, `session_runtime.py`; the methods are in `templates/` and `blocks/`. `gateway/consumer.py` (4759 lines) still carries meeting-specific wiring that the core layering does not yet own. | TRUE |
| ADR 0001 consequence: `instance.toml` grows tables for the template, block overrides, STT and surfaces | `docs/adr/0001-instance-core-module-layering.md:20` | `shared/instance.py:49-58` reads `template` and `blocks`; no `[stt]` or `[surfaces]` table is read anywhere in `shared/instance.py`. | FALSE |
| ADR 0001 consequence: an invented example instance runs the test suite | `docs/adr/0001-instance-core-module-layering.md:18` | `instances/example/instance.toml`; `tests/test_shared_instance.py`, `tests/contract/instance/test_instance_contract.py`. | TRUE |
| ADR 0002: the core exposes exactly five APIs; every block, template and surface reaches the core only through these five | `docs/adr/0002-five-core-apis.md:14` | Five modules in `shared/` (see above). No file under `blocks/` imports `gateway`, `stage`, `surfaces` or `stt` (`grep` of `blocks/**/*.py` outside tests finds none). | TRUE |
| ADR 0002 consequence: each API has a versioned interface in `shared/` and a test that pins it | `docs/adr/0002-five-core-apis.md:18` | Contract tests for all five exist: `tests/contract/{agent,instance,module,stt,surface}/`; versions `CORE_API_VERSION` (`shared/modules.py:30`) and `BLOCK_API_VERSION` (`shared/blocks.py:25`). | TRUE |
| ADR 0002 consequence: the meeting's in-process worker and both private view protocols have to move behind the APIs | `docs/adr/0002-five-core-apis.md:19` | The meeting worker is still `gateway/worker.py`, started from `gateway/consumer.py:4140`; the workshop hub is gone (replaced by `surfaces/inscribe_workshop/`). | STALE |
| ADR 0007: blocks reach surfaces only through the Surface API; no block imports surface code | `docs/adr/0007-coupling-rule-blocks-surfaces.md:14,19` | No block imports `surfaces`, `stage` or `gateway` (`grep` of `blocks/**/*.py` outside tests finds none); blocks emit `ViewIntent`s (`shared/blocks.py:61`). The screens block also writes the screens' HTML files (`blocks/screens/__init__.py:224`) under its own ADR 0032, a file hand-off the maintainer may want to reconcile with this rule. | TRUE |
| ADR 0007: a template may ship a surface extension for exactly one intent kind | `docs/adr/0007-coupling-rule-blocks-surfaces.md:14` | `templates/inscribe/extensions/workbench/extension.toml`, `.../term-board/extension.toml`. | TRUE |
| ADR 0008: a block has `start`, `on_event`, `stop` and a context with state, agent, language, clock, intent emitter and artefact writer | `docs/adr/0008-everything-that-works-is-a-block.md:14` | `shared/blocks.py:53-75`. | TRUE |
| ADR 0008: blocks communicate only through core events the host routes; they never import each other | `docs/adr/0008-everything-that-works-is-a-block.md:18` | `blocks/dramaturgy_checks/prologue.py:18` and `blocks/piece_model/tools_final.py:15` import `blocks.write_text`. | FALSE |
| ADR 0008: a block writes only through its context; the host owns the session folder | `docs/adr/0008-everything-that-works-is-a-block.md:19` | Direct file writes in `blocks/decisions_tasks_questions/decider.py:366`, `blocks/screens/__init__.py:184`, `blocks/write_text/prologue/{table_files,textfiles,scene}.py`. | FALSE |
| ADR 0008: timer, speaking share and speaker queue are ordinary blocks | `docs/adr/0008-everything-that-works-is-a-block.md:21` | `blocks/timer/`, `blocks/speaking_share/`, `blocks/speaker_queue/`, each listed in `templates/reflect/template.toml`. | TRUE |
| ADR 0017: where a core API calls for HTTP the core uses FastAPI as the one server framework | `docs/adr/0017-network-seams-fastapi-blocks-in-process.md:16-17` | Surfaces and the tool API use FastAPI, but two HTTP seams do not: the stage (`stage/stage.py:74,3482`, `http.server`) and the STT server (`stt/fundusapps/stt_server/app.py:5`, Flask). | FALSE |
| ADR 0017: a block's `start`/`on_event`/`stop` and the phase engine stay plain in-process calls through the block host | `docs/adr/0017-network-seams-fastapi-blocks-in-process.md:17-19` | `shared/blocks.py:171-202` `BlockHost.dispatch`; `shared/session_runtime.py:229`. | TRUE |
| ADR 0018: the two InScribe surfaces are named InScribe Workshop and InScribe Production | `docs/adr/0018-product-names-interaction-migration-rules.md:14` | `surfaces/inscribe_workshop/`, `surfaces/inscribe_production/`. | TRUE |
| ADR 0018: joining the speaker queue is tap only | `docs/adr/0018-product-names-interaction-migration-rules.md:16` | `blocks/speaker_queue/__init__.py:12-15` the request is a `tap` with `{"op": "request"}`; only the round-advance op accepts any kind (`:24`). | TRUE |
| ADR 0018: one shared link, a name entered once, a session-scoped participant id, no accounts | `docs/adr/0018-product-names-interaction-migration-rules.md:17` | `stage/stage.py:106` `COOKIE_NAME = "cothinker_pid"`; `:3116` reads it. | TRUE |
| ADR 0018: no dual structure; no fallback paths and no switch-over gates | `docs/adr/0018-product-names-interaction-migration-rules.md:18` | The STT registry still carries engines the audit's own gap analysis lists as to drop (`stt/fundusapps/stt_server/backends/__init__.py:42-58`), and it imports a backend module that is not in the tree (`elevenlabs_scribe_backend.py`, `:25-30`). Whether that counts as a dual structure is a maintainer call. | UNVERIFIABLE |
| ADR 0018: the intent kinds gain `queue`, `share` and `graph` | `docs/adr/0018-product-names-interaction-migration-rules.md:19` | `shared/surface.py:28,30,31`. | TRUE |
| ADR 0018: block tools reach the agent as an MCP stdio server started per session | `docs/adr/0018-product-names-interaction-migration-rules.md:19-20` | `shared/mcp_stdio.py`, `shared/tool_api.py`. | TRUE |
| ADR 0022: every directory under `blocks/`, `modules/`, `templates/` and every surface has a `tests/` directory with at least one test | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:28-29` | `tests/test_components_have_tests.py:28-` keeps an allow-list of 13 components without one: 4 templates (`reflect`, `inscribe`, `meet-dev`, `quote-wall`), `surfaces/contract`, `surfaces/operator` and 7 blocks (`write_text`, `interview_questions`, `feedback_round`, `capture_terms`, `export`, `quote_anchoring`, `research`). | FALSE |
| ADR 0022: a module declares `tests = "tests"` in `module.toml`; `load_module` refuses a missing test directory | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:29-30` | `shared/modules.py:139-141`; `modules/example_echo/module.toml:7`. | TRUE |
| ADR 0022: level 2 contract tests live in `tests/contract/<api>/` for the five APIs | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:22,44` | `tests/contract/{agent,instance,module,stt,surface}/`. | TRUE |
| ADR 0022: level 3 template tests live in `templates/<name>/tests/` | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:23,46` | `find templates -name tests` prints nothing; template tests sit in `tests/` (for example `tests/test_meet_dev_template.py`, per the allow-list comment). | FALSE |
| ADR 0022: level 4 lives in `demo/acceptance/` and `docs/acceptance.md` | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:24,47` | `demo/acceptance/` (runner, scenarios, `report.py`) and `docs/acceptance.md` exist. | TRUE |
| ADR 0022: the block tests move from `tests/test_block_*.py` into `blocks/<name>/tests/` | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:42-43` | 34 of 41 block folders have `tests/`; 5 `tests/test_block_*.py` files remain (the central ones). | STALE |
| ADR 0029 (status `proposed`, so not a source of the mechanical audit): a `[[blocks]]` entry may carry `block = "<package id>"`; the runtime gives the instance the entry's `id`; `llm_for` gets the package id | `docs/adr/0029-block-instances-one-package-several-entries.md:17-19` | `shared/session_runtime.py:93` `_package_of`, `:99` `block.id = ref.id`, `:153-163` `llm_for(self._package_of...)`; `templates/inscribe/template.toml:271` `condense-phase-summary`. | TRUE |
| ADR 0019: a surface is done when `tests/test_surface_conformance.py` passes | `docs/adr/0019-surface-contract-for-external-designers.md:36` | The test moved to `tests/contract/surface/test_surface_conformance.py`. | STALE |
| ADR 0035: every block and surface declares its states in a manifest (`block.toml`, `module.toml` or the surface's manifest) | `docs/adr/0035-declared-states-and-variants-generated-scenarios.md:29` | `git ls-files "*block.toml"` prints nothing; `module.toml` exists only for `modules/example_echo`; surfaces have `surface.toml`. | FALSE |

### `docs/architecture.md`

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| The agent seam is `open_session`, `send_turn`, `stop`, `close`, returning normalised events | `docs/architecture.md:22-40` | `shared/agent.py:95-103`; event kinds validated at `shared/agent.py:80-83`. | TRUE |
| A fake adapter implements the same seam for tests and simulators | `docs/architecture.md:51-54` | `shared/agent.py:106` `FakeAgentPort`; `tests/test_agent_port.py`. | TRUE |
| Only one adapter (Hermes API server) exists today | `docs/architecture.md:22-23` | `shared/agent.py:248` `HermesApiAgentPort` is the only real adapter. | TRUE |

### `docs/architecture/blocks-inventory.md`

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| Expected output shows `89 source files, 89 mapped` | `docs/architecture/blocks-inventory.md:30` | `python3 docs/architecture/inventory_check.py` prints `399 source files, 399 mapped, 0 unmapped, 0 stale, 0 unknown targets` and `OK`. | STALE |
| The expected output is "exactly these two lines" | `docs/architecture/blocks-inventory.md:26-33` | The fenced example holds three lines (a placeholder line with `<N>`, the `89` line and `OK`); the real command prints two. | FALSE |
| `blocks/`, `templates/` and `surfaces/` "do not exist yet" and contribute 0 files | `docs/architecture/blocks-inventory.md:36-38` | `blocks/` has 41 block folders; `templates/` has 4 templates; `surfaces/` has the whole surface tree. | STALE |
| `Reflect` is "one of the 12 blocks confirmed"; "only 8 of those 12 have code ... the other 3" | `docs/architecture/blocks-inventory.md:8-13` | `templates/reflect/template.toml:16-58` declares 16 blocks, all with code under `blocks/`; the arithmetic "8 + 3" also does not make 12. The "Reflect check" paragraph further down (`:83-105`) already says 16. | STALE |
| `templates` = "reserved for per-instance template files; none exist in this repository yet" | `docs/architecture/blocks-inventory.md:13-14` | `templates/reflect`, `templates/inscribe`, `templates/meet-dev`, `templates/quote-wall` each with a `template.toml`. | FALSE |
| The Blocks table has one row per block | `docs/architecture/blocks-inventory.md:54-71` | Four names appear twice: `minutes document` (`:54`, `:56`), `write text` (`:55`, `:57`), `status line` (`:60`, `:69`), `graph (session / results / terms)` (`:61`, `:71`). The second `write text` row names a script path (`:55`) that moved to `blocks/write_text/tools.py:70`. | FALSE |
| `graph` source is `stage/session_graph.py` | `docs/architecture/blocks-inventory.md:71` | The file moved to `blocks/graph/session_graph.py` (the first `graph` row, `:61`, already says so). | STALE |
| The block tables are generated from the fenced `inventory` block | `docs/architecture/blocks-inventory.md:4-6` | `docs/architecture/inventory_check.py --table` prints per-target lists, but nothing regenerates the human "Blocks" table; it was edited by hand (the duplicates above prove it). | FALSE |
| Every Python source module maps to exactly one target (machine-checked) | `docs/architecture/blocks-inventory.md:1-6` | `python3 docs/architecture/inventory_check.py` → `399 mapped, 0 unmapped, 0 stale`; enforced by `tests/test_architecture_inventory.py`. | TRUE |
| The STT file table lists `common/__init__.py`, `stt_server/...`, `backends/...` | `docs/architecture/blocks-inventory.md:108-122` | All resolve under `stt/fundusapps/` (short forms of `stt/fundusapps/...`). | TRUE |
| The `retire` row lists the dropped STT engines (`vosk_backend.py`, `whisper_streaming_backend.py`, `_vendored_whisper_streaming/`, `infomaniak_whisper_backend.py`, `test_vosk.py`) | `docs/architecture/blocks-inventory.md:122` | The files are still tracked under `stt/fundusapps/stt_server/` and still reachable from the registry (`stt/fundusapps/stt_server/backends/__init__.py:42-58`), so "dropped" is a plan, not the state of the tree. | STALE |

### `docs/architecture/gap-analysis.md`

The document compares the code at `fe3351d4` with the target, before the port. Every row of its summary table describes a state that has since changed.

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| STT API: two paths, the SSE server and direct Speechmatics in `workshop/hub.py` | `docs/architecture/gap-analysis.md:15` | `workshop/` is gone. One STT API with two transports exists: `shared/stt.py:90-112,252` (`open_stt`, `SseSource`) and `shared/stt_inprocess.py`. | STALE |
| STT engines: 7 engines in the registry | `docs/architecture/gap-analysis.md:16` | `stt/fundusapps/stt_server/backends/__init__.py:42-58` names six (`vosk`, `whisper`, `whisper-streaming`, `elevenlabs-scribe`, `infomaniak-whisper`, `speechmatics-rt`), and the `elevenlabs-scribe` module is not in the tree. | STALE |
| Transcript pipeline: only on the meeting path, wired by hand in `gateway/consumer.py` | `docs/architecture/gap-analysis.md:17` | Still hand-wired in the consumer (`gateway/consumer.py:3076,3117,3140`), but stages are also a library now (`shared/stt.py:98-146`) used by the in-process transport (`shared/stt_inprocess.py:529`). | STALE |
| Agent API: the meeting's main turn runs an in-process worker | `docs/architecture/gap-analysis.md:18` | Still `gateway/worker.py` (`gateway/consumer.py:4140`). | TRUE |
| Surface API: none | `docs/architecture/gap-analysis.md:19` | `shared/surface.py` (`ViewIntent`, `UserAction`, `Surface`, `IntentBoard`). | FALSE |
| Block contract: none; the module seam is loaded only in tests | `docs/architecture/gap-analysis.md:20` | `shared/blocks.py` (`BlockHost`), `shared/block_registry.py`, 41 block folders, `shared/session_runtime.py`. | FALSE |
| Phase engine: three private ones | `docs/architecture/gap-analysis.md:21` | One core engine, `shared/phases.py:40` (`PhaseEngine`, history in `phase-history.jsonl`). | STALE |
| Templates: none; the meeting method is `consumer.py` `main()` (1559 lines) | `docs/architecture/gap-analysis.md:22` | Four `templates/*/template.toml`. `gateway/consumer.py` has 4759 lines. | FALSE |
| Instance API: `shared/instance.py` (142 lines), modules list only | `docs/architecture/gap-analysis.md:23` | `shared/instance.py` has 142 lines and now also resolves `[template]` and `[blocks.<id>]` (`:49-58`), not only the module list. | STALE |
| Section 5: `stage/stage.py` has "no write endpoint" (`grep do_POST` finds nothing) | `docs/architecture/gap-analysis.md:163-166` | `stage/stage.py:3053` `do_POST`. | FALSE |
| Sections 7 and 9 to 11: the contents of `workshop/hub.py` and the `kg/`, `kg2/`, `knoepfe/` trees | `docs/architecture/gap-analysis.md:215-325` | None of these trees exists in this repository (`git ls-files workshop kg kg2 knoepfe` prints nothing); the 49 path claims of the mechanical pass that do not resolve are the same material. | STALE |
| Section 2: the engines to drop are the defaults of the live paths (`scripts/stt-vserver.sh:237`, `docs/operations.md:101`, `:36`) | `docs/architecture/gap-analysis.md:77-88` | `scripts/stt-vserver.sh`, `docs/operations.md` and `docs/stt.md` are not tracked. | STALE |
| Section 8: `gateway/consumer.py` has 4817 lines | `docs/architecture/gap-analysis.md:261` | `wc -l gateway/consumer.py` → 4759. | STALE |

### Module READMEs that describe code that moved

| claim | source file:line | code evidence | verdict |
|---|---|---|---|
| `stage/` "only reads the session state" | `stage/README.md:5` | `stage/stage.py:3053` `do_POST`, `:2100` page POST to `/api/actions`. | FALSE |
| The table-phone skin is served by the table hub, through `workshop/skin.py` `skin_file()` | `stage/static/workshop/README.md:7` | `workshop/skin.py` and the hub are gone; the skin is served by `surfaces/inscribe_workshop/app.py:46,74` (`SKIN_PREFIX = "skin/"`). | STALE |
| The skin rules are checked by `tests/test_workshop_skin.py` | `stage/static/workshop/README.md:21,51` | The test is not tracked (it only appears in the history of the audited clone). | STALE |
| The pegeltest page copies `workshop/static/table.js` capture constraints and is pinned by `tests/test_pegeltest.py` | `tools/pegeltest/README.md:8,13` | Neither `workshop/static/table.js` nor `tests/test_pegeltest.py` is tracked. | STALE |
| `tools/pegeltest/` ships `upload_server.py` and `pegeltest-upload.service` | `tools/pegeltest/README.md:19,28` | The directory holds only `README.md`, `closer-warning.js`, `room.html`, `room-test-cross.html`, `warn-worklet.js`, `worklet.js`. | STALE |
| The STT server README points at `scripts/run_stt.sh`, `scripts/run_stt.ps1` and `requirements/requirements.txt` | `stt/fundusapps/stt_server/README.md:13-20` | `stt/` has no `scripts/` or `requirements/` folder; the requirements file is `stt/requirements-vserver.txt`. | FALSE |
| `instances/README.md` points at the repo-split design in `docs/superpowers/specs/` | `instances/README.md:6` | The file is not tracked (it only appears in the history of the audited clone). | STALE |
| `instances/example/README.md` names `tests/test_instance_example.py` | `instances/example/README.md:7` | Not tracked; the instance is covered by `tests/test_shared_instance.py`. | STALE |
| `publish/README.md` names the repo-split plan and the inventory rules under `docs/superpowers/` | `publish/README.md:27,47` | Neither file is tracked (they only appear in the history of the audited clone). | STALE |
| `publish/README.md`: `cp publish/hooks/pre-push .git/hooks/pre-push` | `publish/README.md:105` | `publish/hooks/pre-push` exists. | TRUE |

### Triage of the mechanical FALSE and STALE paths that are not drift

The mechanical pass flags every path it cannot resolve. These are not
documentation drift, and no cluster follows from them:

- Paths created at run time or by a build step inside a deployment, not tracked on purpose: `artefacts/export/` (`gateway/block_host_wiring.py:135` builds `session/artefacts/<block>/<name>`), `screens/connected.json` and `.blocks/screens/` (`blocks/screens/__init__.py:172-184`), `OUT/script.json` (`demo/README.md:131`, an output argument), `look/tokens.css` and `look/tokens.json` (written by `surfaces/design/build.py`), `settings/stt_runtime.json`, `audio/stt_rec/` (`stt/fundusapps/stt_server/__main__.py:90`), `pr-shots/*/conformance` (output directories of the check commands in `surfaces/operator_console/README.md:30` and `surfaces/room_display/README.md:31`), `.git/hooks/pre-push` (the copy target).
- Paths inside a private instance repository: `content/guest-view/*.json`, `content/external-display/icons/`, `content/object_icons.json`, `content/stt_vocab.txt`, `look/tokens.yaml` (`docs/adr/0036-headings-use-the-display-face.md:29`), `../inscribe` (an example value in `docs/architecture/target.md:214`).
- URL routes and patterns that look like paths: `room/static/fonts/` (`surfaces/external_display/README.md:14`), `STT_MIC_GATE_` (a prefix), `ClassName` and `skin_file`-style placeholders in format documents, `.cothinker.app/` (a host suffix, `docs/adr/0020-host-names-and-paths-of-a-deployment.md:20`).
- A source outside this repository, named on purpose: `erkenner.py` in `docs/architecture/inscribe-recogniser-tool-map.md:4,45` ("this worktree has no access to that source").

## Clusters

Each cluster becomes one follow-up issue. "Doc fix" means a small pull
request on the text; "code-side" stays an issue. Issue numbers are filled in
when the issues are filed.

- **Cluster 1: `docs/architecture/gap-analysis.md` describes the pre-port tree.** Doc fix. Issue #444. The summary table and sections 1 to 13 still describe `workshop/`, `kg/`, `kg2/`, the old registry and the pre-port scripts; 9 of 9 summary rows are wrong or outdated. Source lines 15-23, 164-165, 215-325.
- **Cluster 2: `docs/architecture/blocks-inventory.md` contradicts the tree and itself.** Doc fix. Issue #445. `89` vs 399 files, "12 blocks / 8 have code", "templates and surfaces do not exist", "exactly two lines" with three shown, four duplicated Blocks rows, `stage/session_graph.py`, retired engines still tracked. Source lines 8-12, 27-38, 54-71.
- **Cluster 3: `docs/architecture/target.md` states outdated "today" facts.** Doc fix. Issue #446. Status line (`proposed`), `INTENT_KINDS` (8 vs 16), `CorrectionNote`, `[modules] search` and the `[stt]`/`[surfaces]` tables, the SSE-server-runs-the-pipeline claim, the surface table's `workshop/` paths, the "12 blocks" Reflect count. Source lines 3-5, 51-52, 141, 206-215, 236-253, 343-364, 379-382, 390.
- **Cluster 4: READMEs that call the stage read-only, and a wrong repo-map row.** Doc fix. Issue #447. `README.md:60`, `stage/README.md:5` (the stage takes POSTs), `README.md:186` (`deploy/` does not hold `compose.yaml` and `.env.example`).
- **Cluster 5: module READMEs that still describe the pre-port `workshop/` tree.** Doc fix. Issue #448. `stage/static/workshop/README.md` (skin served by a removed hub, removed tests) and `tools/pegeltest/README.md` (removed table.js, test and upload server).
- **Cluster 6: `stt/fundusapps/stt_server/README.md` names scripts and a requirements path that are not in this repository.** Doc fix. Issue #449. Lines 13, 14, 20.
- **Cluster 7: READMEs that link files which are not in the tree.** Doc fix. Issue #450. `instances/README.md:6`, `instances/example/README.md:7`, `publish/README.md:27,47`, `stage/static/workshop/README.md:4`.
- **Cluster 8: blocks break the block rules (import each other, write session files directly).** Code-side. Issue #451. Two cross-block imports (`blocks/dramaturgy_checks/prologue.py:18`, `blocks/piece_model/tools_final.py:15`) and direct writes in three blocks (`blocks/decisions_tasks_questions/decider.py:366`, `blocks/screens/__init__.py:184,224`, `blocks/write_text/prologue/*`). The rules sit in accepted ADR 0008 and `docs/architecture/target.md:317-320`; whether to change the code or amend the ADR is the maintainer's call.
- **Cluster 9: ADR 0022 test layout is only partly met.** Code-side. Issue #452. 13 components on the allow-list (4 templates, 2 surfaces, 7 blocks), no `templates/<name>/tests/`, 5 central `tests/test_block_*.py` files remain. Related: the allow-list already points at the tracking issue #153.
- **Cluster 10: the STT server registry names an engine module that is not in the tree, and the FastAPI seam is unfinished for stage and STT.** Code-side. Issue #453. `stt/fundusapps/stt_server/backends/__init__.py:25-30,52` imports `elevenlabs_scribe_backend`, which is not tracked (two test files for it only skip); `stage/stage.py:74` and `stt/fundusapps/stt_server/app.py:5` are not on FastAPI (ADR 0017).
- **Cluster 11: accepted ADRs name paths or files that moved or do not exist.** Record only, no ADR edit. Issue #454. `docs/adr/0019-surface-contract-for-external-designers.md:36` (`tests/test_surface_conformance.py` moved to `tests/contract/surface/`), `docs/adr/0035-declared-states-and-variants-generated-scenarios.md:29` (`block.toml` does not exist), `docs/adr/0001-instance-core-module-layering.md:20` (`[stt]` and `[surfaces]` tables are not read), `docs/adr/0002-five-core-apis.md:19` (the meeting worker did not move). An ADR is only ever superseded; the maintainer decides which of these deserve a new ADR.
