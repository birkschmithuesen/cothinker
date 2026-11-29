# CoThinker — surfaces/inscribe_workshop: table tokens, short links, seat URLs
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Per-table tokens and the links printed on the seat cards.

A table's token is derived from one shared secret (environment variable
`SECRET_ENV`), so cards can be printed before the room runs. The short link
`/s/<NN><seat>/<TOKEN8>` is what a seat's QR code carries; it redirects to the
full seat URL. Pure: no I/O."""
from __future__ import annotations

import hashlib
import hmac

from surfaces.inscribe_workshop.strings import SUPPORTED

SECRET_ENV = "COTHINKER_WORKSHOP_SECRET"  # pragma: allowlist secret


def table_token(secret: str, nn: str) -> str:
    # The HMAC message literal is a derivation constant, not text: changing it
    # would invalidate every printed seat card.
    return hmac.new(secret.encode("utf-8"), f"tisch-{nn}".encode("ascii"),
                    hashlib.sha256).hexdigest()[:16]


def short_link_token(table_tok: str, nn: str) -> str:
    """TOKEN8 of the short link: derived from the table's own token (no second
    secret), scoped to the table so two tables sharing one literal token do not
    share a TOKEN8. Uppercase hex is a subset of the QR alphanumeric charset."""
    return hmac.new(table_tok.encode("utf-8"), nn.encode("ascii"),
                    hashlib.sha256).hexdigest()[:8].upper()


def seat_url(base: str, nn: str, tok: str, seat: int) -> str:
    return f"{base.rstrip('/')}/table/{nn}/?t={tok}&seat={seat}"


def parse_tables(spec: str) -> tuple[str, ...]:
    """'01-03,07' -> ('01', '02', '03', '07'); `ValueError` on anything else."""
    out: list[str] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if int(a) > int(b):
                raise ValueError(f"bad tables: reversed range {part!r}")
            out += [f"{i:02d}" for i in range(int(a), int(b) + 1)]
        else:
            out.append(f"{int(part):02d}")
    if not out or any(not 1 <= int(x) <= 99 for x in out):
        raise ValueError(f"bad tables: {spec!r}")
    return tuple(dict.fromkeys(out))


def parse_table_languages(spec: str, tables) -> dict[str, str]:
    """'03=de,04=en' -> {'03': 'de', '04': 'en'}. `ValueError` on an unknown
    code, a table not in `tables`, a malformed pair or a table named twice."""
    out: dict[str, str] = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"bad pair {part!r} (want NN=code)")
        nn, code = (s.strip() for s in part.split("=", 1))
        if nn not in tables:
            raise ValueError(f"table {nn!r} is not among the configured tables")
        if code not in SUPPORTED:
            raise ValueError(f"unknown language {code!r} (supported: {', '.join(SUPPORTED)})")
        if nn in out:
            raise ValueError(f"table {nn!r} named twice")
        out[nn] = code
    return out
