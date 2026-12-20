"""The diagram sources name only paths that exist (issue #94): the PNGs are
rendered from them, and the publish check scans the source, not the pixels."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["docs/architecture/blocks-inventory.html", "docs/architecture/arch-en-v3.html"]
PATH_RE = re.compile(r"\b((?:blocks|gateway|stage|shared|surfaces|templates|stt|workshop)/[\w./-]+\.py)\b")


def tracked() -> set[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True,
                         text=True, check=True).stdout
    return set(out.splitlines())


def test_every_path_in_a_diagram_source_exists():
    files = tracked()
    missing = {(src, p) for src in SOURCES
               for p in PATH_RE.findall((ROOT / src).read_text(encoding="utf-8"))
               if p not in files}
    assert not missing, sorted(missing)
