import os
import sys
from typing import Never


def report(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def end(reason: str) -> Never:
    report(reason)
    os._exit(1)
