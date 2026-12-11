# CoThinker — surfaces/guest_view/landing.py: the landing page before the results (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The landing page `/` shows until the feedback phase (port of the previous static
landing page). Every word and the photo are instance content
(`content/guest-view/landing.json` + the photo file next to it); this module only
carries the page's structure."""
from __future__ import annotations

import html
import json
from pathlib import Path

REL = Path("content") / "guest-view"


def load_landing(instance_root: Path | None) -> dict | None:
    if instance_root is None:
        return None
    try:
        data = json.loads((Path(instance_root) / REL / "landing.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def landing_photo(instance_root: Path | None, name: str) -> Path | None:
    data = load_landing(instance_root)
    photo = data.get("photo") if data else None
    if not isinstance(photo, dict) or photo.get("file") != name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = Path(instance_root) / REL / name
    return path if path.is_file() else None


def _sub_line(item) -> str:
    if isinstance(item, str):
        return html.escape(item)
    return f'<span class="nw">{html.escape(str(item[0]))}</span>'


def render_landing(data: dict) -> str:
    e = html.escape
    sub = "<br>".join(_sub_line(x) for x in data.get("sub") or [])
    paras = "\n".join(f"<p>{e(p)}</p>" for p in data.get("paragraphs") or [])
    photo = data.get("photo")
    fig = ""
    if isinstance(photo, dict) and photo.get("file"):
        fig = (f'<figure><img src="{e(photo["file"])}" width="{int(photo.get("width") or 0)}" '
               f'height="{int(photo.get("height") or 0)}" alt="{e(photo.get("alt") or "")}"></figure>')
    foot = "".join(f"<span>{e(x)}</span>" for x in data.get("footer") or [])
    return f'''<!DOCTYPE html>
<html lang="{e(data.get("lang") or "en")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<title>{e(data.get("title_tag") or "")}</title>
<link rel="stylesheet" href="/results/tokens.css">
<link rel="stylesheet" href="/results/guest_view.css">
</head>
<body class="lp">
<header>
<p class="kicker">{e(data.get("kicker") or "")}</p>
<h1>{e(data.get("title") or "")}</h1>
<p class="sub">{sub}</p>
</header>
<main class="text">
{paras}
</main>
{fig}
<footer>{foot}</footer>
</body>
</html>
'''
