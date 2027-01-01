# Glossary

This file fixes the project's vocabulary: one word per concept, the words to
stop using, and the code that implements each concept. Use the canonical term
in code, docs, issues and the UI.

It is **not** the meeting glossary. The meeting glossary is a runtime feature
that collects terms from the content of a meeting.

The terms are today's terms. Where a rename has been proposed, the
"Proposed canonical" column names the new term; the rename itself is a
separate change. The plugin table at the end is generated from the
`block.toml` manifests (`python3 tools/glossary.py generate`); never edit it
by hand. `python3 tools/glossary.py check` verifies the table and every code
reference.

## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| stage | The meeting web view that shows what the room should read now. | Bühne, buehne | `stage/stage.py::stage_parts` | Stage |
| operator console | The web page where the operator runs and watches a session. | operator view, operator desk | `surfaces/operator_console/index.html` | Operator console |
| template | A named recipe that lists the blocks and settings of a kind of meeting. | method | `shared/templates.py::Template` | Template |
| block | A working unit that a template lists, for example the one that condenses a topic. | — | `shared/blocks.py::Block` | Block |
| module | A packaging unit that adds tools and phases to an instance. | — | `shared/modules.py::Module` | Module |
| contract | The agreed interface between a surface and the core, for external designers; say "surface contract". | — | `surfaces/contract/models.py` | Contract |
| control panel | The operator console panel for starting, stopping and switching a project. | — | `surfaces/operator_console/texts.js` | Control, Project, Title |
| services | The background services of a session and whether each one is running. | — | `surfaces/operator_console/texts.js` | Services |
| participants | The people currently in the meeting. | — | `surfaces/operator_console/texts.js` | Participants |
| speech recognition | The component that turns the room's speech into text. | STT | `surfaces/operator_console/texts.js` | Speech recognition |
| session | One run of a meeting, from start to stop, with its agenda and its saved results. | — | `surfaces/operator_console/texts.js` | Session |
| last Robo call | The most recent time the room called the agent, and whether it answered. | — | `surfaces/operator_console/texts.js` | Last Robo call |
| Robo | The name of the agent that answers the room. | — | `surfaces/operator_console/texts.js` | Robo |
| errors | Problems a session reports, shown with a level of info, warning or error. | — | `surfaces/operator_console/texts.js` | Errors |
| disk | The free disk space and how long recording will last on it. | — | `surfaces/operator_console/texts.js` | Disk |
| updates | The state of the installed software and available updates. | — | `surfaces/operator_console/texts.js` | Updates |
| configuration | The settings an instance runs with, and whether each is complete. | — | `surfaces/operator_console/texts.js` | Configuration |
| meeting chat | The chat thread in which participants type tasks for the agent. | — | `surfaces/operator_console/texts.js` | Meeting chat, Chat |
| CoThinker | The name of the product. | — | `surfaces/operator_console/texts.js` | CoThinker, Operator |
| speaker queue | The list of people who asked for the floor. | — | `stage/stage.py::PARTICIPATE_HTML` | Wortmeldung, Fertig |
| agenda step | Moving the stage to the previous or next agenda item. | — | `stage/stage.py::PARTICIPATE_HTML` | Vorheriger Punkt, Nächster Punkt, ◀ Punkt, Punkt ▶ |
| share link | A link that lets someone else open the stage. | — | `stage/stage.py::PARTICIPATE_HTML` | Link teilen, Schließen |
| join | Entering your name to take part in the meeting from your own device. | — | `stage/stage.py::PARTICIPATE_HTML` | Wie heißt du?, Los, Später |
| session graph | The picture of how the topics of a session connect, shown as a graph or as a Kanban board. | — | `stage/stage.py::graph_page` | Graph, Kanban |
| listen toggle | The button that turns the stage's listening on and off. | — | `stage/stage.py::PARTICIPATE_HTML` | ⚪ |
| consumer | Developer term; you will not see it. The process that runs a session. | — | `gateway/consumer.py` | — |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| block (working unit) | A working unit with a manifest, in `blocks/`. | — | `shared/blocks.py::Block` | plugin |
| block (segment) | A piece of transcript that the segmenter cuts speech into. | — | `gateway/segmenter.py::Block` | segment |
| block host | Routes events to blocks. | event bus | `shared/blocks.py::BlockHost` | kernel |
| event bus | Routing of events on the meeting path (outside `stt/`). | — | `shared/blocks.py::BlockHost` | kernel |
| consumer | The process that runs a session. | — | `gateway/consumer.py` | session host |
| session host | The process that runs a session; unchanged name. | — | `shared/session_runtime.py` | — |
| module | A packaging unit (ADR 0001); unchanged name. | — | `shared/modules.py::Module` | — |
| stage (web view) | The meeting web view. | Bühne, buehne | `stage/stage.py::stage_parts` | stage |
| pipeline stage | One step that processes a transcript event in the speech pipeline. | stage | `shared/stt.py::TranscriptStage` | pipeline stage (always qualified) |
| surface | Any UI output channel (ADR 0006); unchanged name. | — | `shared/surface.py::Surface` | — |
| screens | The screens surface and block (ADR 0032); unchanged name. | — | `surfaces/screens` | — |
| operator view | The page the operator uses to run a session. | operator desk | `surfaces/operator_console/views.js` | operator console |
| contract | An agreed interface; bare "contract" is ambiguous. | — | `surfaces/contract/models.py` | surface contract, plugin contract |
| lane | A stream of agent turns, such as coach or call. | — | `shared/lane_port.py::LanePort` | — |
| hook | Wiring of one output to one input in the kernel; the word also means git hooks and callbacks. | — | `shared/blocks.py` | connection |
| glossary (correction) | The correction stage's list of names. | — | `gateway/correction.py::build_glossary` | name list |
| plugin (parity) | A directory the parity runner finds original targets in. | — | `tools/parity/targets_dir.py::targets_dir` | target directory |
| meeting glossary | A future plugin that collects meeting terms; today's code is the capture-terms table. | terms, capture terms, merge terms | `blocks/capture_terms/table.py` | glossary, glossary entry |

## Plugins (generated)
<!-- BEGIN GENERATED: plugins (tools/glossary.py generate; do not edit) -->
| Plugin | Description | Folder | Audience |
|---|---|---|---|
| Call window | Turns a tap on the stage into a call to the segmenter and shows the state of the call window that the wake word opens. | `blocks/call_window/` | developer |
| Capture bullets | Parses the agent's raw reply into bullets for course, decisions, tasks and open questions. | `blocks/capture_bullets/` | developer |
| Capture terms | Captures words from a table's speech and discussion, keeps their history and confirmations, and announces every change. | `blocks/capture_terms/` | developer |
| Characters | Keeps a character sheet with language profile and speaking style for each figure of a piece, and detects speakers in scene texts. | `blocks/characters/` | developer |
| Choice list | Lets people accept, reject or edit each item of an offered list and reports the result when the list is done. | `blocks/choice_list/` | developer |
| Condense | Turns the segments of one topic into a short text with verbatim quotes. | `blocks/condense/` | developer |
| Contrast pairs | Builds the contrast dossier and the wall themes from a table's finished bullets and ranked shared terms. | `blocks/contrast_pairs/` | developer |
| Conversation agent | Runs a group's conversation with the agent, one agent session per group, briefed with the prompt of the current phase. | `blocks/conversation_agent/` | developer |
| Decisions, tasks, questions | Decides whether the agent's proposals become decisions, tasks or open questions. | `blocks/decisions_tasks_questions/` | developer |
| Dramaturgy checks | Runs deterministic checks on a piece's scene texts and cards and only reports findings, without calling a model. | `blocks/dramaturgy_checks/` | developer |
| Export | Lets a group take its results out of the tool as stage script, needs list and interview transcripts, offered as download links. | `blocks/export/` | developer |
| Feedback round | Records what each seat says while feedback mode is open as one feedback entry per final utterance. | `blocks/feedback_round/` | developer |
| Forms and styles | Offers the catalogue of theatre forms, scene forms and writing styles to the agent and records a scene's form and style choice. | `blocks/forms_styles/` | developer |
| Graph | Builds the session graph that the stage draws and sends it to the stage only when it has changed. | `blocks/graph/` | developer |
| Image generation | Turns an image request from another block into an image artefact through the image provider the instance configures. | `blocks/image_generation/` | developer |
| Interview questions | Offers each seat its own phrased interview question, refreshed as the turn's transcript grows. | `blocks/interview_questions/` | developer |
| Interview round | Runs the interview cue at one table: who asks and who answers, turn start and end, passing, rewinding and the question deck. | `blocks/interview_round/` | developer |
| Intro round | Runs the first cues of the one-day format: role finding by seat, the introduction round in seat order and a mic check per seat. | `blocks/intro_round/` | developer |
| Knowledge link | Finds which project notes a topic belongs to and answers topic changes with the matching notes. | `blocks/knowledge_link/` | developer |
| Live transcript | Shows the last finished lines and the utterance in progress in the stage's live transcript panel. | `blocks/live_transcript/` | user |
| Meeting chat | Lets participants type a task for the agent in a chat thread and brings the agent's answer back into the same thread. | `blocks/meeting_chat/` | user |
| Merge terms | Merges near-identical terms by embedding similarity and announces the merged list. | `blocks/merge_terms/` | developer |
| Minutes document | Renders the sections of the minutes document and hands them to the host as an artefact. | `blocks/minutes_document/` | developer |
| Mirroring coach | Listens to the room and, at most once per topic, offers a mirror, a structure or a question, or stays silent. | `blocks/mirroring_coach/` | developer |
| Piece model | Keeps the long format's piece of each group as one versioned JSON document with history and undo. | `blocks/piece_model/` | developer |
| Poster | Builds a table's poster from a title and motif the agent proposes, the generated image and a strip of quotes. | `blocks/poster/` | developer |
| Quote anchoring | Indexes a group's recorded interviews and anchors quotes to scenes only when they are verbatim. | `blocks/quote_anchoring/` | developer |
| Quote pick | Proposes one verbatim quote per spoken contribution for a poster and keeps only whole units that appear word for word. | `blocks/quote_pick/` | developer |
| Quote station | Guides one group at a time through choosing a question, typing a crew name, speaking and seeing the poster. | `blocks/quote_station/` | user |
| Release | Publishes results, either one table at a time by the operator or item by item with staff able to deactivate each one. | `blocks/release/` | developer |
| Research | Proposes research questions for a piece, searches the web for each and keeps only claims whose evidence is verified on the fetched page. | `blocks/research/` | developer |
| Screens | Gives the agent one to four room screens, each a fullscreen browser, that it fills with any HTML on request. | `blocks/screens/` | user |
| Setting round | Runs the setting round of the one-day format, a free discussion of where, when and who followed by one timed slot per open question. | `blocks/setting_round/` | developer |
| Speaker queue | Lets participants tap to request the floor, keeps the order and tells the stage who speaks and who waits. | `blocks/speaker_queue/` | user |
| Speaking share | Tracks each speaker's share of the talking time and how long each person held the floor. | `blocks/speaking_share/` | developer |
| Status line | Picks the winning operating state from the component states and shows it only when the state or its detail changes. | `blocks/status_line/` | developer |
| Timer | Tracks the planned agenda items with minutes, the current item, the drift against the plan and the projected end. | `blocks/timer/` | user |
| Topics | Detects topic changes in the conversation, confirms them so the topic does not flap, and titles each topic. | `blocks/topics/` | developer |
| Translation | Lets the agent produce another language's version of a scene and always stores it as a new version. | `blocks/translation/` | developer |
| Voice attribution | Tells the stage who is talking right now, from the speaker label of each utterance. | `blocks/voice_attribution/` | user |
| Write text | Has the writer agent write one short scene from a table's setting, terms and bullets, then runs the editor round. | `blocks/write_text/` | developer |
<!-- END GENERATED: plugins -->
