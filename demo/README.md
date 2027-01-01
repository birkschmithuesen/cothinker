# Demo stack: one link, Jitsi and CoThinker side by side

One HTTPS link opens a self-hosted Jitsi meeting on the left and the
CoThinker stage on the right. A listen-only bot ("Robo") joins the same
room, feeds each participant's audio track into the STT server, and the
session host writes the protocol with the Jitsi display names as speakers.

```
browser --> nginx --> /meeting/          demo/page/index.html (static, call only)
                      /meeting-split/    demo/page/split.html (static, call + stage)
                      /demo/api/        demo/session_server.py   (127.0.0.1:8091)
                      /demo/stage/      stage                    (127.0.0.1:8020)
                      /demo/contract/   surfaces.contract --live (127.0.0.1:8092)
                      /                 Jitsi web                (127.0.0.1:8000)
Robo: Chrome (CDP 9223) -> tap -> STT (5051, PCM 5053) -> consumer -> project dir
Design partner: surfaces.contract --fixtures meeting (127.0.0.1:8093, always on, outside demo.sh)
Operator: surfaces.operator --demo-kit demo.sh (127.0.0.1:@OPERATOR_PORT@, always on, outside demo.sh)
```

Two static pages, one session endpoint (ADR 0021). `demo/page/index.html`
is call-only, full screen; it is the link handed to participants.
`demo/page/split.html` is the call and the stage side by side, for
single-screen setups. Both ask for a display name once (cookie
`ct_demo_name`, `path=/` so it covers either page) and call the one
session endpoint (`api/session?t=<demo token>&name=<name>`), which
returns `{domain, room, jwt, stage_path}`. The JWT is minted server side;
nothing is minted in the browser. A wrong token gets an empty 404.
`split.html` is served from a different nginx location than the session
endpoint it calls, so it addresses it by absolute path rather than a
relative one, and resolves `stage_path` against that same prefix.

## Commands

```
demo/demo.sh start  [--all]     # --all also (re)starts the Jitsi containers
demo/demo.sh status
demo/demo.sh stop   [--all]     # --all also takes the Jitsi containers down
```

`start` writes `$XDG_RUNTIME_DIR/cothinker-demo/run.env` (the directory is
named after `DEMO_UNIT_PREFIX`; one run timestamp shared by STT and tap,
because the per-track sidecar path embeds it),
`contract.env` (`DEMO_SESSION_POINTER`, the path of the pointer file the
session host writes its current session directory into once it opens it; the
contract unit reads that file, re-reading on change, so it follows the
session host's actual session instead of guessing a folder -- issue #161) and
mints Robo's join URL into `robo.env` (mode 0600) at
that moment. Units are started in the order session, stage, stt, chrome,
tap, session host, contract. The tap only reports `listening` after someone
unmutes, so the start check waits for the process and the CDP port, not for
that line. `stop` exits non-zero if a demo Chrome, a unit or a socket on the
demo ports is left over.

`cothinker-demo-contract-fixtures` (127.0.0.1:8093) is not in `DEMO_UNITS`:
it serves the fixture scenario for the design partner to poke at, runs
always (`Restart=always`), and `start`/`stop` never touch it.

`cothinker-demo-operator` is likewise not in `DEMO_UNITS` and runs always:
it is the operator console (issue #159), driving `demo.sh start|stop|status`
itself as subprocess calls, and it must survive `demo.sh stop` so whoever
runs the deployment can see the stopped state and start it again.

## Install

`demo/systemd/*.service` are templates. Replace `@DEMO_HOME@` (state dir
with `repo/`, `project/`, `audio/`, `logs/`), `@REPO@` (CoThinker checkout)
`@KIT@` (directory that contains this `demo/` folder; set `DEMO_KIT` in
`demo.env` if it is not the checkout), `@HERMES_PY@` (Python that can import
the hermes worker) and `@OPERATOR_PORT@` (the operator console's port --
an ops decision, not fixed by this repository), copy them to
`~/.config/systemd/user/`, run `systemctl --user daemon-reload`. Serve
`demo/page/index.html` under `/meeting/` and `demo/page/split.html` under
`/meeting-split/` (one nginx location each) and proxy the paths above. Run
`git init` once in `@DEMO_HOME@/project`.

### Meet Dev profile

`demo/profiles/meet-dev/cothinker-demo-consumer.service` is a second start
profile: install it instead of `demo/systemd/cothinker-demo-consumer.service`
(same unit name; `DEMO_UNITS` and `demo.sh` do not change). It runs the
`meet-dev` template (`COTHINKER_TEMPLATE=meet-dev`, flag `--template`), the
continuous call lane (`COTHINKER_CALL_LANE_CONTINUOUS=1`), and neither
`--policy` nor a decider: the transcript runs and the agent acts only on a chat
message or the wake word (ADR 0031).

## Environment files (names only, values never committed)

`~/.config/cothinker-demo/secrets.env` (mode 0600, read by the units):
`JITSI_JWT_SECRET`, `DEMO_TOKEN`, `STAGE_TOKEN`, `SPEECHMATICS_API_KEY`,
`OPENROUTER_API_KEY`.

`~/.config/cothinker-demo/operator.token` (mode 0600): the operator
console's own token, read by `cothinker-demo-operator.service`'s
`--token-file` -- never the participant/room token, never logged.
`~/.config/cothinker-demo/operator-projects.json` (not secret): the
allowed working folders, a JSON list of `{"id": ..., "label": ...}`
objects, read by the same unit's `--projects-file`.

`~/.config/cothinker-demo/demo.env` (not secret, `KEY=value` lines only;
read by `demo.sh` and the units): `DEMO_HOME`, `JITSI_DIR`, `DEMO_DOMAIN`,
`DEMO_ROOM`, `DEMO_PUBLIC_URL` (https origin of the link), `HERMES_PYTHONPATH`;
optional: `DEMO_REPO`, `DEMO_UNITS`, `DEMO_UNIT_PREFIX` (default
`cothinker-demo`: `demo.sh` drives the units `<prefix>-<name>.service` and
keeps its run files in `$XDG_RUNTIME_DIR/<prefix>`), `DEMO_PORTS` (default
`5051 5053 8020 8091 8092 9223`: the ports `status` lists and `stop` checks
for leftovers; never 8093, contract-fixtures runs always), `DEMO_STT_PORT`
(default `5051`) and `DEMO_CDP_PORT` (default `9223`) for `start`'s checks --
a second instance on the same host sets these four instead of patching
`demo.sh` --, `JWT_ISS`, `ROBO_TTL_H`,
`CHROME_EXTRA_ARGS` (e.g. `--ignore-certificate-errors` while the
certificate is self-signed), `HERMES_PROFILE_DIR`, `LANE_MODEL`,
`LANE_PROVIDER`.

`demo.sh start` also copies every enabled plugin's `profile/skills/*` (for
example the `screens` skill) into the call lane's profile
(`demo/install_block_skills.py`): the template comes from `COTHINKER_TEMPLATE`
(empty = reflect), the profile from `HERMES_PROFILE_DIR_CALL` (no default:
it must be set, and the session host unit refuses to start without it), both read from `demo.env` like the
session host unit reads them. `demo.sh status` ends with a `screens:` line listing
the connected screen pages (`demo/screens_status.py`).

Jitsi needs `config.disableInitialGUM=false` (the image default is true, so
nobody would get a microphone track); both pages set it in `configOverwrite`.

## Acceptance helpers (`demo/acceptance/`)

```
python3 make_tts.py --out-dir OUT           # alex.wav, sam.wav, script.json
python3 participant.py --url-file URLFILE --name Alex --wav OUT/alex.wav --seconds 300 --cdp-port 9301
python3 participant.py --url-file URLFILE --name Sam  --wav OUT/sam.wav  --seconds 300 --cdp-port 9302
python3 score.py --transcript <project>/sessions/<date>-<project>/protokoll.md --script OUT/script.json
```

`score.py` reads the lines `- **HH:MM** *Speaker:* text` of the
`## Rohtranskript` section and exits 0 when at least 90 % of the lines that
contain a script keyword carry the right speaker. Start both participants
at the same moment, each with its own `--cdp-port`; the WAVs begin with a silent lead-in for join jitter.

These helpers are orchestrated by one standard acceptance run,
`python -m demo.acceptance.e2e` — see [`docs/acceptance.md`](../docs/acceptance.md)
for what it proves and how to run it from outside the server; a deployment is
considered ready once that report has no FAIL.

## Rollback

```
demo/demo.sh stop --all
sudo docker compose -f <jitsi dir>/docker-compose.yml down
sudo rm /etc/nginx/sites-enabled/<demo vhost>      # the symlink only
sudo nginx -t
sudo systemctl reload nginx
sudo sed -i '/# cothinker-demo$/d' /etc/hosts      # remove the hosts override line
```
