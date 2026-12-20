"""The removed acceptance runner script (it needed an untracked package) must leave no reference."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "acceptance" + "-run"  # split so this file does not match itself


def test_script_is_gone():
    assert not (ROOT / "scripts" / f"{NAME}.py").exists()


def test_no_tracked_reference():
    out = subprocess.run(["git", "grep", "-n", NAME], cwd=ROOT, capture_output=True, text=True)
    assert out.stdout == "", out.stdout
