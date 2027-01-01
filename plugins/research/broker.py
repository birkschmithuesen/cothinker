# CoThinker — plugins/research/broker.py: search and fetch brokers (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Two instance-configured, loopback HTTP services: a search broker (one query
in, a list of hits out) and a fetch broker (one URL in, page text out). The
block never names a provider; an instance picks both through `search_url` and
`fetch_url`.

    POST <search_url> {"query": str, "limit": int} -> {"hits": [{"url", "title", "snippet"}, ...]}
    POST <fetch_url>  {"url": str}                 -> {"text": str}
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

MAX_SEITEN = 5
DEFAULT_TIMEOUT_S = 10.0


class BrokerError(Exception):
    """The search or fetch broker was not reachable, or did not answer usably.

    `token` is a short, ASCII-only reason (`http_502`, `timeout`,
    `bad_json`, ...), never text the broker sent back."""

    def __init__(self, message: str, token: str) -> None:
        super().__init__(message)
        self.token = token[:32]


def _post(url: str, body: dict, *, timeout_s: float, opener) -> object:
    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"content-type": "application/json"})
    try:
        with opener(req, timeout=timeout_s) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise BrokerError(f"HTTP {e.code} from {url}", f"http_{e.code}") from None
    except (urllib.error.URLError, OSError) as e:
        token = "timeout" if "timed out" in str(e).lower() else type(e).__name__
        raise BrokerError(f"no answer from {url} ({token})", token) from None
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise BrokerError(f"answer from {url} is not JSON", "bad_json") from None


def search(url: str, query: str, *, limit: int = MAX_SEITEN, timeout_s: float = DEFAULT_TIMEOUT_S,
          opener=urllib.request.urlopen) -> list[dict]:
    """Hits of the configured search broker: `[{"url", "title", "snippet"}, ...]`,
    at most `limit`. A hit without a usable `url` is dropped; anything the
    broker sends beyond `url`/`title`/`snippet` is dropped too."""
    obj = _post(url, {"query": query, "limit": limit}, timeout_s=timeout_s, opener=opener)
    hits = obj.get("hits") if isinstance(obj, dict) else None
    out = []
    for h in hits if isinstance(hits, list) else ():
        if isinstance(h, dict) and isinstance(h.get("url"), str) and h["url"]:
            out.append({"url": h["url"], "title": str(h.get("title") or ""),
                       "snippet": str(h.get("snippet") or "")})
    return out[:limit]


def fetch(url: str, target: str, *, timeout_s: float = DEFAULT_TIMEOUT_S,
         opener=urllib.request.urlopen) -> str:
    """The fetched page's text, through the configured fetch broker; an
    answer without usable text is the empty string."""
    obj = _post(url, {"url": target}, timeout_s=timeout_s, opener=opener)
    text = obj.get("text") if isinstance(obj, dict) else None
    return text if isinstance(text, str) else ""
