# CoThinker — surfaces/quote_wall/late.py: transcribe buffered audio after reconnect (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Late transcription through the same STT seam (design spec Q20, ADR 0028:
one configured engine, never another one). A fresh session gets the chunks
in the order given (the caller passes them in seq order), paced at
`pace` x realtime because the in-process seam is realtime-only (M:P6), then
`flush`. Finals that arrive while sending come from `events()` on a reader
thread; finals produced by the flush come from `flush()` (as
`shared/stt_inprocess.py` splits them)."""
from __future__ import annotations

import threading
import time
from typing import Callable, Sequence

from shared.stt import SttAudioSession
from surfaces.quote_wall.chunks import seconds_of

READER_JOIN_S = 5.0


def transcribe_late(chunks: Sequence[bytes], open_session: Callable[[], SttAudioSession], *,
                    pace: float = 1.0, sleep: Callable[[float], None] = time.sleep,
                    flush_timeout_s: float = 10.0) -> list[str]:
    if not chunks:
        return []
    session = open_session()
    streamed: list = []
    reader = threading.Thread(target=lambda: streamed.extend(session.events()),
                              name="stt-late-reader", daemon=True)
    reader.start()
    flushed: list = []
    try:
        for i, pcm in enumerate(chunks):
            session.send_pcm(pcm)
            if pace > 0 and i < len(chunks) - 1:
                sleep(seconds_of(pcm) * pace)
        flushed = session.flush(flush_timeout_s)
    finally:
        session.close()
        reader.join(READER_JOIN_S)
    return [ev.text.strip() for ev in [*streamed, *flushed]
            if ev.type == "final" and (ev.text or "").strip()]
