"""docs/self-hosting.md and the README Quickstart stay in step with the
stack: the zero-key demo comes first, every profile is documented, and
every STT engine has its own section with a data-protection note (ADR 0028)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from deploy.stt_engine import ENGINES

REPO = Path(__file__).resolve().parents[1]
DOC = (REPO / "docs" / "self-hosting.md").read_text(encoding="utf-8")
README = (REPO / "README.md").read_text(encoding="utf-8")


def _sections(text: str, level: str) -> dict[str, str]:
    parts = re.split(rf"^{level} (.+)$", text, flags=re.M)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def test_the_quickstart_leads_with_docker_compose_up():
    quickstart = _sections(README, "##")["Quickstart"]
    first_block = re.search(r"```bash\n(.*?)```", quickstart, re.S).group(1)
    assert first_block.strip().splitlines()[-1] == "docker compose up"
    assert "docs/self-hosting.md" in quickstart


def undocumented_engines(doc: str, names) -> list[str]:
    sections = _sections(doc, "###")
    return [n for n in names
            if not re.search(r"^Data protection: \S", sections.get(f"STT engine: {n}", ""), re.M)]


def test_every_stt_engine_has_a_section_with_a_data_protection_note():
    assert len(ENGINES) == 3
    assert undocumented_engines(DOC, ENGINES) == []


def test_an_engine_without_a_section_or_without_its_note_fails():
    assert undocumented_engines(DOC, [*ENGINES, "example-engine"]) == ["example-engine"]
    stripped = DOC.replace("Data protection: the audio stays on this machine", "The audio stays")
    assert undocumented_engines(stripped, ENGINES) == ["whisper-local"]


def test_every_profile_of_compose_is_documented():
    compose = yaml.safe_load((REPO / "compose.yaml").read_text(encoding="utf-8"))
    profiles = {p for svc in compose["services"].values() for p in svc.get("profiles", [])}
    assert profiles == {"hermes", "whisper", "jitsi"}
    for profile in profiles:
        assert f"--profile {profile} up" in DOC, profile


def test_the_doc_names_what_is_not_automated_and_what_is_out_of_scope():
    for needle in ("DNS", "TLS", "UDP port 10000", "no key entry in the operator"):
        assert needle in DOC, needle
