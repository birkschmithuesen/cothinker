"""buehne.json has one production disk writer: StageWriter.write() in
gateway/consumer.py. A new direct writer fails here."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISK_WRITE = re.compile(r"\bwrite_stage\(|buehne\.json\"\)?\s*\)?\.write_text\(")
ALLOWED = {
    "gateway/consumer.py",              # StageWriter.write() -> write_stage (the one writer)
    "scripts/demo-stage.py",            # dev sample, not a live session
    "surfaces/meet_dev/screenshots.py", # dev sample, not a live session
}


def test_only_the_stage_writer_writes_the_stage_file():
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.py"], capture_output=True,
                           text=True, check=True).stdout.splitlines()
    writers = {f for f in files
               if "/tests/" not in f and not f.startswith("tests/")
               and any(DISK_WRITE.search(l) for l in (ROOT / f).read_text(encoding="utf-8").splitlines()
                       if not l.lstrip().startswith(("#", "def ")))}
    assert writers == ALLOWED
