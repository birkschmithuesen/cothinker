"""compose.yaml, deploy/Dockerfile and .env.example keep their rules
(deploy/compose_check.py): images pinned by digest, the agent's API port
never published, and .env.example listing exactly the variables the stack
reads. Every rule also has a case that must fail."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from deploy import compose_check as cc
from shared.stack_config import BY_NAME

REPO = Path(__file__).resolve().parents[1]
COMPOSE_TEXT = (REPO / "compose.yaml").read_text(encoding="utf-8")
COMPOSE = yaml.safe_load(COMPOSE_TEXT)
DOCKERFILE = (REPO / "deploy" / "Dockerfile").read_text(encoding="utf-8")
ENV_EXAMPLE = cc.env_example_names((REPO / ".env.example").read_text(encoding="utf-8"))
HERMES_CONFIG = (REPO / "deploy" / "hermes" / "config.yaml").read_text(encoding="utf-8")
DIGEST = "sha256:" + "a" * 64

# Services that may publish a host port, and the address CoThinker's own
# services bind to. The jitsi web and media ports face participants.
MAY_PUBLISH = {"stage", "contract", "operator", "meeting", "jitsi-web", "jitsi-jvb"}
LOOPBACK_ONLY = {"stage", "contract", "operator", "meeting"}


# ------------------------------------------------------------------ pins
def test_every_pulled_image_and_base_image_is_pinned_by_digest():
    assert cc.unpinned_images(COMPOSE, [DOCKERFILE]) == []
    assert len(cc.pinned_refs(COMPOSE, [DOCKERFILE])) >= 6


def test_no_pin_is_an_all_zero_placeholder_digest():
    refs = cc.pinned_refs(COMPOSE, [DOCKERFILE])
    assert [r for r in refs if "sha256:" + "0" * 64 in r] == []
    assert "0" * 64 not in COMPOSE_TEXT


@pytest.mark.parametrize("image", [
    "nousresearch/hermes-agent:v0.23.6",
    "nousresearch/hermes-agent@sha256:" + "a" * 64,
    "nousresearch/hermes-agent:v0.23.6@sha256:" + "a" * 63,
    "nousresearch/hermes-agent:v0.23.6@sha256:" + "A" * 64,
])
def test_an_image_line_without_a_full_digest_fails(image):
    compose = {"services": {"x": {"image": image}}}
    assert cc.unpinned_images(compose, []) == [f"service x: {image}"]


def test_a_from_line_without_a_digest_fails():
    assert cc.unpinned_images({}, ["FROM python:3.11-slim\n"]) == ["FROM python:3.11-slim"]
    assert cc.unpinned_images({}, [f"FROM python:3.11-slim@{DIGEST}\n"]) == []


def test_a_built_service_carries_a_local_tag_not_a_pull():
    compose = {"services": {"x": {"image": "cothinker:local", "build": {"context": "."}}}}
    assert cc.unpinned_images(compose, []) == []


def test_a_service_reusing_a_built_image_with_pull_never_is_not_a_pull():
    compose = {"services": {"x": {"image": "cothinker:local", "pull_policy": "never"}}}
    assert cc.unpinned_images(compose, []) == []
    assert cc.pinned_refs(compose, []) == []


# ---------------------------------------------------------- one build per tag
def test_no_two_services_build_the_same_image_tag():
    assert cc.duplicate_builds(COMPOSE) == {}


def test_every_service_sharing_a_built_tag_reuses_it_without_pulling():
    built = {s["image"] for s in COMPOSE["services"].values() if "build" in s}
    for name, svc in COMPOSE["services"].items():
        if "build" not in svc and svc.get("image") in built:
            assert svc.get("pull_policy") == "never", name


def test_two_services_building_the_same_tag_are_caught():
    build = {"context": "."}
    compose = {"services": {
        "a": {"image": "app:local", "build": build},
        "b": {"image": "app:local", "build": build},
        "c": {"image": "other:local", "build": build},
        "d": {"image": "app:local", "pull_policy": "never"},
    }}
    assert cc.duplicate_builds(compose) == {"app:local": ["a", "b"]}


# ----------------------------------------------------------------- ports
def test_the_hermes_api_port_is_never_published():
    hermes = COMPOSE["services"]["hermes"]
    assert "ports" not in hermes
    assert hermes["expose"] == ["8642"]


def test_only_the_listed_services_publish_ports_and_ours_on_loopback_only():
    ports = cc.published(COMPOSE)
    assert set(ports) <= MAY_PUBLISH, ports
    for name in LOOPBACK_ONLY:
        assert ports[name] and all(p.startswith("127.0.0.1:") for p in ports[name]), name


def test_publishing_the_hermes_port_fails_the_rule():
    mutated = yaml.safe_load(COMPOSE_TEXT)
    mutated["services"]["hermes"]["ports"] = ["8642:8642"]
    assert "hermes" in set(cc.published(mutated)) - MAY_PUBLISH


# ------------------------------------------------------------ reachability
def _seconds(text: str) -> int:
    return int(text[:-1]) * {"s": 1, "m": 60}[text[-1]]


def test_stt_waits_for_a_first_start_model_download_before_counting_retries():
    health = COMPOSE["services"]["stt"]["healthcheck"]
    assert _seconds(health["start_period"]) >= 600


def test_hermes_reaches_a_model_server_on_the_docker_host():
    hermes = COMPOSE["services"]["hermes"]
    assert "host.docker.internal:host-gateway" in hermes["extra_hosts"]


def test_hermes_mounts_no_file_under_its_data_dir_read_only():
    # Hermes migrates and rewrites /opt/data/config.yaml at start.
    for volume in COMPOSE["services"]["hermes"]["volumes"]:
        assert not (volume.split(":")[1].startswith("/opt/data/") and volume.endswith(":ro")), volume
    assert "hermes-data:/opt/data" in COMPOSE["services"]["hermes"]["volumes"]


def test_a_one_shot_copies_the_config_template_and_hermes_waits_for_it():
    services = COMPOSE["services"]
    once, hermes = services["hermes-config"], services["hermes"]
    assert once["image"] == hermes["image"]
    assert once["profiles"] == ["hermes"]
    assert once["restart"] == "no"
    assert once["entrypoint"] == ["sh", "-c", "cp /opt/cothinker/config.yaml /opt/data/config.yaml"]
    assert "hermes-data:/opt/data" in once["volumes"]
    assert "./deploy/hermes/config.yaml:/opt/cothinker/config.yaml:ro" in once["volumes"]
    assert hermes["depends_on"]["hermes-config"] == {"condition": "service_completed_successfully"}


# -------------------------------------------------- .env.example completeness
def test_compose_reads_exactly_the_variables_of_env_example():
    names = set(cc.interpolations(COMPOSE_TEXT))
    assert len(names) >= 20 and {"STT_ENGINE", "LLM_BASE_URL", "API_SERVER_KEY"} <= names
    assert names == set(ENV_EXAMPLE)


def test_every_interpolation_has_the_registry_default_so_no_env_file_is_needed():
    for name, uses in cc.interpolations(COMPOSE_TEXT).items():
        for operator, default in uses:
            assert operator == ":-", f"${{{name}}} must read ${{{name}:-default}}"
            assert default == BY_NAME[name].default, name


def test_the_stack_code_reads_only_variables_compose_passes():
    reads = cc.env_reads(cc.stack_code(REPO))
    assert {"STT_ENGINE", "COTHINKER_AGENT", "STAGE_TOKEN", "OPERATOR_TOKEN"} <= reads
    assert reads <= cc.environment_keys(COMPOSE), reads - cc.environment_keys(COMPOSE)
    assert reads <= set(ENV_EXAMPLE), reads - set(ENV_EXAMPLE)


def test_the_hermes_config_template_reads_only_what_the_hermes_service_gets():
    names = set(cc.interpolations(HERMES_CONFIG))
    assert names == {"LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"}
    assert names <= set(COMPOSE["services"]["hermes"]["environment"])


def test_a_variable_missing_from_env_example_fails(tmp_path):
    names = set(cc.interpolations(COMPOSE_TEXT + "\n# ${NEW_SETTING:-x}\n"))
    assert names != set(ENV_EXAMPLE)
    assert names - set(ENV_EXAMPLE) == {"NEW_SETTING"}


def test_a_new_read_in_the_stack_code_is_found(tmp_path):
    (tmp_path / "deploy").mkdir()
    (tmp_path / "deploy" / "x.py").write_text(
        "import os\n"
        "a = os.environ.get('NEW_A')\n"
        "b = os.environ['NEW_B']\n"
        "c = os.getenv('NEW_C')\n"
        "def f(environ):\n"
        "    return helper(environ, 'NEW_D', 'x'), environ.get('NEW_E')\n")
    assert cc.env_reads(cc.stack_code(tmp_path)) == {"NEW_A", "NEW_B", "NEW_C", "NEW_D", "NEW_E"}


def test_a_variable_read_only_by_a_test_fake_or_a_ci_file_does_not_count(tmp_path):
    for rel in ("tests/fake_x.py", "deploy/ci/smoke_x.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("import os\nv = os.environ.get('FAKE_ONLY')\n")
    (tmp_path / "deploy" / "real.py").write_text("import os\nv = os.environ.get('REAL_ONE')\n")
    assert cc.env_reads(cc.stack_code(tmp_path)) == {"REAL_ONE"}
