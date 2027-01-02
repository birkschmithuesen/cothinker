# CoThinker

CoThinker runs meetings in which plugins listen, think and show results to the people in the room.

These terms are in use in code and documents. A new or changed term needs human approval.

## Language

### The system

**Kernel**:
The small program that runs a **setup**'s graph, checks its **wires**, keeps the **meeting log** and grants **plugins** their **permissions**. It holds no **feature** or model logic.
_Avoid_: Core, runtime, host

**Plugin**:
A program that runs outside the **kernel**, takes **inputs** and produces **outputs**. It is a technical unit, and its **ports**, **functions** and **permissions** are fixed while it runs.
_Avoid_: Block, module, agent

**Plugin definition**:
The static JSON file a **plugin** ships that declares its ID, versions, display text, **ports**, **functions**, the type of its **state**, any **private views**, **configuration** and **permissions**. It is readable without starting the plugin.
_Avoid_: Manifest, plugin spec

**Plugin node**:
One copy of a **plugin** in a **setup**: a node in the setup's graph, with its own ID, display name, state, **configuration** and grants. Always written with the prefix.
_Avoid_: Plugin instance, instance, node (alone), copy

**Function**:
A named action with a typed argument that a **plugin** offers to **UIs**. It is not a **port**, can't be wired, and returns nothing: the caller gets a **receipt**, and the effect shows in state.
_Avoid_: Command, tool, endpoint

**State**:
A **plugin node**'s own data, typed in the **plugin definition**, sent whole on every change and shown by **UIs**. Everyone sees the same state. It is never wired, and other plugins never read it.

**Private view**:
A part of a **plugin**'s data that one open **UI** asked for, such as one page of search results. Only that UI receives it, so nobody else's screen changes. A plugin offers private views only if it declares them.
_Avoid_: Personal state, session

**Receipt**:
The **kernel**'s answer to a **function** call: delivered, or refused with a reason. It never carries a result.
_Avoid_: Reply, response

**Configuration**:
Typed settings declared in the **plugin definition** with defaults, set per **plugin node** in the **setup**, and fixed during a **meeting**.
_Avoid_: Options, params

**Plugin tool**:
A granted, named way for a **plugin** to act on the world outside the system, such as sending an email. Every one is shown to the user on the grant screen.
_Avoid_: Side effect, outside tool, agent tool

**Agent**:
A large language model with tool access. A **plugin** may run none, one or several agents through the **model gateway**. An agent is not a plugin.

**Feature**:
Something users see and use. One feature can span several **plugins**.
_Avoid_: Plugin (when you mean what users see)

**Hermes**:
The **plugin** for conversation with an AI. It is one plugin among others, not the centre of the system.
_Avoid_: The agent

**Model gateway**:
The single way from a **plugin** to an AI model outside it. It sits beside the **kernel**, not inside it.
_Avoid_: Agent API

**Model slot**:
One job of a **plugin** that calls an AI model through the **model gateway**, such as noticing that it is spoken to, or answering. A plugin has none, one or several. One slot can have many calls running at once.
_Avoid_: Model role (which is what a slot uses)

**Model role**:
A name such as small, large or private, with the real AI model a person chose behind it. People add their own. Many **model slots** can use one role, and two roles can have the same model behind them.
_Avoid_: Alias, model list

**UI**:
A screen that shows one **plugin node**'s **state** and calls the **functions** its **plugin** declares. It does not show **outputs**; those are for other plugins. A combined screen is several UIs side by side. A UI is not a plugin.
_Avoid_: Surface, frontend block

**UI definition**:
The static file a **UI** ships that names the **plugin** and major version it fits and the **state**, **functions** and **private views** it uses.
_Avoid_: UI manifest

**Kernel command**:
An order a person gives the **kernel** itself, such as ending the **meeting**, pausing the transcript or restarting a failed **plugin**. A **UI** can't give one; it belongs to the page around the UIs.
_Avoid_: Function (which belongs to a plugin)

**Speech layer**:
The program beside the **kernel** that turns sound into **utterances** before any **plugin** sees them. It alone touches sound, and only the kernel can pause it.
_Avoid_: STT module

**Meeting audio**:
The sound of one whole **meeting**, saved by the **speech layer** when the person starting CoThinker asks for it. It is never text; the **meeting log** holds that.
_Avoid_: Recording, audio recording

**Utterance**:
One stretch of speech by one voice, as text; usually a sentence. A later utterance can continue an earlier one that stopped mid-sentence.
_Avoid_: Line, segment, turn, block

### Wiring

**Setup**:
A graph of **plugin nodes** whose **outputs** are wired to **inputs**, chosen and wired by the user for a kind of **meeting**.
_Avoid_: Template, method, pipeline

**Wire**:
A one-way link from one **plugin node**'s **output** to a plugin node's **input**. It is the only way plugin nodes connect.
_Avoid_: Call, request, channel

**Port**:
A named, typed entry or exit of a **plugin**: an **input** or an **output**. Ports are the only way plugins connect.

**Input**:
A typed **port** of a **plugin node**, declared in its **plugin definition**, that receives **outputs** over **wires**. It is mandatory or optional and may be fed by several wires.

**Output**:
A typed **port** of a **plugin node**, declared in its **plugin definition**, that emits the node's results. Every output is a stream and carries a required **item** and **status**.

**Item**:
Groups the versions of one **output**. A newer version replaces an older one.

**Status**:
Says how far an **output** is: `open` is still changing, `final` is done and complete and never changes again, `cut` stopped incomplete and may be reopened by its sender after a restart. It is required on every output and has no default.

**Drop notice**:
The **kernel** tells the sender, and only the sender, that an **output** did not match its **port**'s type and was rejected.

**Permission**:
Something a **plugin** asks the user to grant when adding a **plugin node**. Each permission names a resource: a network host, a file path, a secret, a **model slot** or a **plugin tool**. It may carry an optional one-line reason shown on the grant screen.
_Avoid_: Need, capability

### Meetings

**Meeting**:
The **kernel**'s unit of work. One run of the system serves one meeting. A person starts and ends it, and can return to it later by its **meeting ID**. A meeting with one person is still a meeting.
_Avoid_: Session

**Meeting ID**:
Names one **meeting** for good. Its **meeting log**, **state** and files are saved under it, and a person uses it to return to the meeting after a crash or an end.
_Avoid_: Session ID

**Meeting end**:
The moment a person says the conversation is over. Listening stops and every **plugin** is told, but the system keeps running until it is switched off.
_Avoid_: Shutdown, stop

**Finished**:
What a **plugin** may report after the **meeting end**: it has no work left. The **plugin definition** says whether it reports this, so people know whether to wait for it.
_Avoid_: Done (which is about one entry)

**Meeting time**:
The time the **kernel** gives to **plugins**. In a replay it is the time of the recorded **meeting**, not of the computer.
_Avoid_: Clock, system time

**Meeting log**:
The record of every **output** and event in one **meeting**, including each **function** call with its **receipt** unless the **setup** turns that off for a **plugin node**. Entries are only ever added. **State** is not in it; only the newest state is saved, beside it.
_Avoid_: History, event store

**Bookmark**:
How far one **input** of a **plugin node** has read in the **meeting log**. It moves only when the plugin reports it is done with an entry. The meeting log is the only queue; the **kernel** holds no other.
_Avoid_: Cursor, offset, queue

**Read mode**:
Per **input**: `every item` reads entries in order and may fall behind; `latest only` jumps to the newest entry. The **plugin definition** names the allowed modes, the user picks one per input in the **configuration**.

**Retry limit**:
After a **plugin** crashes on the same entry this many times, the **kernel** marks that entry failed for it, moves its **bookmark** past it, tells the plugin and logs it.
_Avoid_: Dead letter

**Log store**:
Writes the **meeting log** beside the **kernel**, behind a small interface. It is not a **plugin**.

**Asset store**:
Holds images and other large content beside the **kernel**. **State** names an asset, and **UIs** load it through the kernel.

**Lineage**:
The chain of **outputs** that led to an output. The **kernel** does not track it; it records only `time` and `from` beside the `id` the **plugin** gave the output. A **plugin** that needs lineage writes it into its content, for example as `in_reply_to` holding the `id` of the output it answers.
_Avoid_: Provenance, trace

**Wake-up**:
The moment a **plugin** decides that speech addresses it.
_Avoid_: Wake word (when you mean the plugin's decision)

### Porting

**Bridge UI**:
An old **UI** kept running unchanged, fed by the Old UI adapter, until new UIs replace it view by view.
_Avoid_: Legacy surface, old frontend (when you mean the kept-running role)

**Win**:
A **feature** wins when its new **plugin** passes the replay comparison, or the human declares it done because it changed on purpose or replay can't compare it, with a reason. Only then may the old feature switch off.
_Avoid_: Pass, cut-over (for the verdict itself)

**Placeholder tokens**:
A neutral design-token set with the planned token names, used by new **UIs** until the designed set exists.
_Avoid_: Default theme, old tokens
