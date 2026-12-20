"""The READMEs must not claim the stage server is read-only or misplace compose files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_stage_is_not_described_as_read_only():
    for rel in ("README.md", "stage/README.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "only reads" not in text, rel


def test_deploy_row_matches_directory_layout():
    row = next(
        line for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("deploy/ ")
    )
    assert "entry points" not in row
    assert (ROOT / "compose.yaml").is_file() and (ROOT / ".env.example").is_file()
    assert not (ROOT / "deploy" / "compose.yaml").exists()
    assert "Dockerfile" in row and "repo root" in row
