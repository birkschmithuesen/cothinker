# CoThinker — shared/bearer.py: parse an `Authorization: Bearer` header (RFC 6750)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The auth scheme name is case-insensitive (RFC 7235 §2.1); the token that
follows is opaque and stays exact. Comparing it is the caller's job
(`surfaces.operator.auth.check_token`, constant time)."""
from __future__ import annotations

from typing import Optional


def bearer_token(header: Optional[str]) -> Optional[str]:
    """The token of a `Bearer <token>` header, or None for any other header."""
    if not header:
        return None
    scheme, sep, token = header.partition(" ")
    if not sep or scheme.lower() != "bearer":
        return None
    return token
