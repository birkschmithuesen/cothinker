import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("scripts", "tools", "tests"):
    # "tests" keeps `from consumer_harness import ...` working when a single
    # test file runs under --import-mode=importlib (tests/ is not on sys.path).
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def pytest_addoption(parser):
    parser.addoption("--update-golden", action="store_true", default=False,
                     help="rewrite tests/golden/stage_state/*.json from the current code")
