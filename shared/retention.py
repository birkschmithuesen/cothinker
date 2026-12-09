# CoThinker — shared/retention.py: delete all instance data on its delete_after date (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The retention job (design spec Q23). `today` is the instance-local date the
host passes in; the job checks at once and then every `interval_s`, and on or
after `delete_after` deletes every entry inside the data dir, once."""
from __future__ import annotations

import asyncio
import shutil
from datetime import date
from pathlib import Path
from typing import Awaitable, Callable, Optional


def is_due(delete_after: Optional[date], today: date) -> bool:
    return delete_after is not None and today >= delete_after


def purge(data_dir: Path) -> int:
    count = 0
    for entry in Path(data_dir).iterdir():
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
        count += 1
    return count


async def retention_loop(data_dir: Path, delete_after: Optional[date], *,
                         today: Callable[[], date], on_purged: Callable[[], None],
                         before_purge: Optional[Callable[[], None]] = None,
                         interval_s: float = 600.0,
                         sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
    if delete_after is None:
        return
    while not is_due(delete_after, today()):
        await sleep(interval_s)
    if before_purge is not None:
        before_purge()
    purge(Path(data_dir))
    on_purged()
