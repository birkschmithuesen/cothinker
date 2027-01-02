# CoThinker

CoThinker runs meetings in which plugins listen, think and show results to the people in the room.

For now an invented meeting plays back from saved text. Two fake plugins without AI process it, and the old pages show the result.

## Watch a meeting

You need git, [rustup](https://rustup.rs), [uv](https://docs.astral.sh/uv/), [Node](https://nodejs.org) 22.18 or newer and [pnpm](https://pnpm.io).

**1. Get the code and build it.** The submodule is the old repository, which holds the old pages.

```sh
git clone https://github.com/rynzaro/cothinker-migration.git
cd cothinker-migration
git submodule update --init
uv sync --all-packages
pnpm install
cargo build
```

**2. Start the meeting.** It takes 90 seconds.

```sh
target/debug/cothinker start setups/example.json
```

**3. Start the Old UI adapter** in a second terminal, in the same folder. It shows the meeting in the old pages. If you start it late, no line is missing.

```sh
uv run python -m old_ui_adapter adapter/settings.json
```

**4. Open the pages** in a browser on the same computer.

| Page | Address | What to see |
|---|---|---|
| Meet Dev | <http://127.0.0.1:4701/meet-dev/> | the transcript beside the chat |
| Meeting chat | <http://127.0.0.1:4701/chat/> | the chat alone |
| Room display | <http://127.0.0.1:4701/room/> | the transcript, and the answers to the two questions spoken after about 19 and 59 seconds |

Type a question in Meet Dev or the meeting chat. It is pending first, and two to three seconds later `Fixed answer to: <your question>` appears. You can ask after the 90 seconds too: the meeting stays open.

**5. Switch it off** with Ctrl-C in both terminals. For another run, repeat steps 2 to 4. To go on with the same meeting instead, for example after a crash, run `target/debug/cothinker return <meeting ID>` in step 2; `start` printed the ID.
