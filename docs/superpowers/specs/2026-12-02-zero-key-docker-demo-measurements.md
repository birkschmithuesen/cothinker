# Zero-key Docker demo (public issue #267) — planner measurements, 2026-12-02

Measured by the planner before the plan run. Numbers and file:line only. Everything here is "as of
2026-12-02"; the plan run re-checks what it relies on.

## M1 Base

- Public repo `origin/main` = `2cebae01` (2026-12-02). Read-only copy for the run: `.cc-context/public`.
- Newest ADR on public main: `docs/adr/0027-meeting-chat.md`. Open public PRs (#266 merged since, #261, #252,
  #209, #165) add no ADR file (`gh pr list --json files`, filter `adr`), so the next free numbers are 0028, 0029.
- ADR format: `docs/adr/0000-template.md` (Status / Date / Context / Decision / Consequences / Rejected options);
  festival-desk uses the same shape (`docs/adr/0001-team-chat-mattermost.md`). Accepted ADRs are immutable except
  the status line (`docs/adr/README.md`, CI `scripts/check_adr_immutable.py`).
- ADR 0003 (accepted): STT = Speechmatics EU + optional local Whisper only, no automatic fallback.
- ADR 0005 (accepted): every agent call through `AgentPort`; first adapter = Hermes API server; "other agent
  runtimes become possible as further adapters"; "the choice of model provider stays an explicit instance
  configuration".
- Public CI: `.github/workflows/{tests,publish-check,dco,adr-immutable}.yml`. `tests.yml` runs on Python 3.11,
  `python -m pytest -q` and `cd stt && python -m pytest -q`. No Docker/compose file exists on public main
  (`git ls-tree -r` grep `docker|compose|Dockerfile|.env`: none).
- Reuse candidates named by the issue all exist on `2cebae01`: `surfaces/contract/__main__.py` (`--fixtures
  meeting`, line 3/53/69), `tests/fake_worker.py`, `tests/fake_speechmatics.py`, `demo/acceptance/replay.py`,
  `instances/example/` (`instance.toml`, `profiles/`, `content/`), `shared/agent.py` (`AgentPort` :95,
  `FakeAgentPort` :106, `HermesApiAgentPort` :248).
- Agent wiring env read today: `COTHINKER_AGENT`, `COTHINKER_AGENT_CALL`, `COTHINKER_AGENT_URL`,
  `COTHINKER_AGENT_KEY_ENV` (`gateway/consumer.py:2187-2229`), key in `API_SERVER_KEY` (tests/test_lane_wiring.py:27-28).

## M2 Hermes agent as a compose service (issue scope 3: "decide with evidence")

Source: hermes-agent upstream `origin/main` `fdab1dee96` (2026-12-01), MIT, active (pushed 2026-12-02).

- Official image `nousresearch/hermes-agent` on Docker Hub. Tag `v0.23.6` = `stable` = `latest`, index digest
  `sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b` (pushed 2026-12-02T05:36Z),
  amd64 1 155 948 496 bytes, arm64 1 115 574 031 bytes (Docker Hub tags API via the fetch broker).
  Upstream docs: "Use a digest for an exact deployment pin" (`website/docs/user-guide/docker.md:22`).
- State lives in `/opt/data` (config.yaml, .env, sessions); image is stateless (`docker.md:14`).
- API server: gated on `API_SERVER_ENABLED=true`; beyond 127.0.0.1 inside the container needs
  `API_SERVER_HOST=0.0.0.0` + `API_SERVER_KEY` (>= 8 chars); port 8642; command `gateway run`
  (`docker.md:100-111`, `:453`).
- Custom OpenAI-compatible endpoint = `config.yaml` `model: {provider: custom, base_url: ..., api_key: ...,
  default: <model>}` (`website/docs/integrations/providers.md:715-725`; Ollama example `:792-793`).
- `config.yaml` string values expand `${VAR}` / `${env:VAR}` from the environment (`hermes_cli/config.py:1441`
  `_expand_env_vars`, applied on load `:2073`, `:2171`).
- `LLM_MODEL` in Hermes' OWN `.env` is a removed legacy key that `hermes setup`/config migration clears
  (`providers.md:727`). Our variable of the same name lives in CoThinker's `.env` and reaches the container as an
  environment variable, not in `/opt/data/.env`.
- Conclusion the planner proposes (to be verified by the plan, not yet run): a mounted `config.yaml` template
  with `${LLM_BASE_URL}`, `${LLM_API_KEY}`, `${LLM_MODEL}` configures the stock image; CoThinker keeps talking to
  it through the existing `HermesApiAgentPort`. No new `AgentPort` adapter, ADR 0005 unchanged.
  ANNAHME: not run in the planning environment (no Docker socket, registries not reachable) — first proof is the
  CI fake-LLM job.

## M3 Jitsi

- `jitsi/docker-jitsi-meet`, Apache-2.0, not archived, pushed 2026-11-24. Latest release `stable-11509-1`
  (2026-11-20).
- Its `docker-compose.yml` at that tag pulls `${JITSI_IMAGE_REPO:-ghcr.io/jitsi}/{web,prosody,jicofo,jvb}:
  ${JITSI_IMAGE_VERSION:-stable-11509-1}` (lines 4, 214, 377, 482); `env.example`: `HTTP_PORT=8000`,
  `HTTPS_PORT=8443`, `PUBLIC_URL`, `JVB_ADVERTISE_IPS`.
- Docker Hub `jitsi/*` has NO `stable-11509-*` tag; its `stable` tag is from 2026-06-08. So the pinned images are
  the ghcr.io ones. Their digests could not be read in the planning environment (ghcr token endpoint not reachable; `gh api`
  packages needs `read:packages`). ANNAHME: resolve with `docker buildx imagetools inspect
  ghcr.io/jitsi/<img>:stable-11509-1` in CI or on any machine with Docker.

## M4 Other pins

- `python:3.11-slim` index digest `sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34`
  (Docker Hub, 2026-11-28).

## M5 Where it can be proven

- In the planning environment the `docker` socket is `root:docker 0660` and the planning user is not in group
  `docker`; rootless podman has no `compose`; registry hosts are not reachable. Nothing compose-related can be run
  there.
- Therefore the compose acceptance runs in GitHub Actions (the issue asks for a CI workflow anyway). The
  implementer pushes the branch, watches the run, and fixes what turns red.
