# CoThinker — surfaces/feedback_recorder/tokens.py (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Who may open the feedback page: the room token, or a table's own phone token."""
from __future__ import annotations

import hashlib
import hmac
import re

_TABLE = re.compile(r"[0-9]{2}")


def table_token(secret: str, nn: str) -> str:
    # Duplicates surfaces/inscribe_workshop/links.table_token on purpose (a surface does
    # not import another surface); a test pins the two to equal output. The message
    # literal is a derivation constant: changing it would invalidate every printed card.
    return hmac.new(secret.encode("utf-8"), f"tisch-{nn}".encode("ascii"), hashlib.sha256).hexdigest()[:16]


def token_ok(t: str, table: str, room_token: str, secret: str) -> bool:
    if not t:
        return False
    if room_token and hmac.compare_digest(t.encode("utf-8"), room_token.encode("utf-8")):
        return True
    # Validate the table (ASCII digits only) before any HMAC, so odd input is a plain refusal.
    return bool(secret) and bool(_TABLE.fullmatch(table or "")) and hmac.compare_digest(t.encode("utf-8"), table_token(secret, table).encode("utf-8"))
