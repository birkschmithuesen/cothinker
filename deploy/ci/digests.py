"""CI job `digests`: every pinned image is what its tag resolves to.

    python3 deploy/ci/digests.py

For every `<repo>:<tag>@sha256:<digest>` in compose.yaml and
deploy/Dockerfile (deploy/compose_check.py `pinned_refs`), asks the
registry what `<repo>:<tag>` resolves to (`docker buildx imagetools
inspect`) and fails when the pinned digest differs or the tag cannot be
inspected -- printing the digest the tag resolves to, so a wrong or
placeholder pin is replaced from the CI log, never pulled silently.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from deploy.compose_check import PINNED, load, pinned_refs  # noqa: E402


def inspect(ref: str) -> str:
    out = subprocess.run(
        ["docker", "buildx", "imagetools", "inspect", ref, "--format", "{{json .Manifest}}"],
        capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["digest"]


def check(refs: list[str], resolve: Callable[[str], str]) -> list[str]:
    problems = []
    for ref in refs:
        m = PINNED.match(ref)
        if m is None:
            problems.append(f"{ref}: not <repo>:<tag>@sha256:<digest>")
            continue
        tagged = f"{m['repo']}:{m['tag']}"
        try:
            actual = resolve(tagged)
        except (subprocess.CalledProcessError, KeyError, ValueError) as e:
            problems.append(f"{tagged}: cannot be inspected ({type(e).__name__})")
            continue
        if actual != f"sha256:{m['digest']}":
            problems.append(f"{tagged}: pinned sha256:{m['digest']}, the tag resolves to {actual}")
    return problems


def main(resolve: Callable[[str], str] = inspect) -> int:
    refs = pinned_refs(load(REPO / "compose.yaml"),
                       [(REPO / "deploy" / "Dockerfile").read_text(encoding="utf-8")])
    problems = check(refs, resolve)
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print(f"PASS {len(refs)} pinned images match their tags")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
