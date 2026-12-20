"""Guard: compiled bytecode and cache directories must never be tracked."""

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _tracked_files():
    if shutil.which("git") is None:
        pytest.skip("git is not available")
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=True,
        ).stdout
    except (subprocess.CalledProcessError, OSError):
        pytest.skip("not a git checkout")
    return [p for p in out.decode("utf-8", "surrogateescape").split("\0") if p]


def test_no_tracked_cache_artifacts():
    offenders = [
        p
        for p in _tracked_files()
        if "__pycache__" in Path(p).parts or p.endswith((".pyc", ".pyo"))
    ]
    assert not offenders, (
        f"{len(offenders)} tracked cache artifact(s); first offenders: "
        + ", ".join(offenders[:10])
    )
