import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
KERNEL = ROOT / "target" / "debug" / "cothinker"


def cothinker(*arguments: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [KERNEL, *arguments], capture_output=True, text=True, timeout=30, check=False
    )
