import time
from collections.abc import Callable

PATIENCE = 30


def look_until[Seen](look: Callable[[], Seen], good: Callable[[Seen], bool]) -> Seen:
    deadline = time.monotonic() + PATIENCE
    while not good(seen := look()):
        assert time.monotonic() < deadline, f"waited in vain, got {seen}"
        time.sleep(0.01)
    return seen
