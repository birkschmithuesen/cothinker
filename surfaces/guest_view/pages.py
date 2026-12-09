# CoThinker — surfaces/guest_view/pages.py: the public results pages (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Port of the previous results server's page renderers: the overview (poster
carousel), the prologue page, the prologue as text and the thought map page.
Markup, class names and links are kept as they were; every word comes from the
strings dict `s`, every image from the entry's served poster name."""
from __future__ import annotations

import html


def _img(entry: dict, prefix: str) -> str | None:
    p = entry.get("poster")
    return f'{prefix}plakat/{p["served"]}' if p else None


def results_title(entry: dict, s: dict) -> str:
    p = entry.get("poster")
    if p and p.get("title"):
        return p["title"]
    return s["table"].format(nn=entry["table"])


def results_head(title: str, language: str, prefix: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="{html.escape(language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{prefix}tokens.css">
<link rel="stylesheet" href="{prefix}guest_view.css">
</head>'''


def render_results_slide(entry: dict, s: dict, index: int) -> str:
    nn = entry["table"]
    poster = entry.get("poster")
    table_label = html.escape(s["table"].format(nn=nn))
    title = html.escape(results_title(entry, s))
    parts = [f'<li class="rg-slide" id="t-{nn}" data-table="{nn}">',
             f'  <a class="rg-link" href="tisch/{nn}/" aria-label="'
             + (f'{title} – {table_label}' if title != table_label else table_label) + '">']
    if poster:
        w = poster.get("width") or 768
        h = poster.get("height") or 1088
        src = html.escape(_img(entry, ""))
        lazy = "eager" if index < 3 else "lazy"
        parts.append(f'    <img class="rg-img" src="{src}" alt="{title}" width="{w}" height="{h}" '
                     f'loading="{lazy}" decoding="async">')
    else:
        parts.append('    <span class="rg-placeholder" role="img" aria-label="' + title + '">'
                     f'<span class="rg-ph-table">{table_label}</span>'
                     f'<span class="rg-ph-title">{html.escape(s["story_heading"])}</span></span>')
    cap = [f'<span class="rg-cap-table">{table_label}</span>']
    if poster and poster.get("title") and not poster.get("titled"):
        cap.append(f'<span class="rg-cap-title">{title}</span>')
    cap.append(f'<span class="rg-cap-cta">{html.escape(s["results_open"])}</span>')
    parts.append(f'    <span class="rg-cap">{"".join(cap)}</span>')
    parts.append("  </a>")
    parts.append("</li>")
    return "\n".join(parts)


def render_results_page(entries: list[dict], s: dict, language: str) -> str:
    slides = [render_results_slide(e, s, i) for i, e in enumerate(entries)]
    dots = "".join(
        f'<a class="rg-dot" href="#t-{e["table"]}" data-i="{i}" '
        f'aria-label="{html.escape(s["table"].format(nn=e["table"]))}"></a>'
        for i, e in enumerate(entries))
    empty_hidden = " hidden" if entries else ""
    nav = ""
    if len(entries) > 1:
        nav = (f'<div class="rg-nav">'
               f'<button type="button" class="rg-arrow rg-prev" aria-label="{html.escape(s["results_prev"])}">'
               f'<span aria-hidden="true">←</span></button>'
               f'<nav class="rg-dots">{dots}</nav>'
               f'<button type="button" class="rg-arrow rg-next" aria-label="{html.escape(s["results_next"])}">'
               f'<span aria-hidden="true">→</span></button></div>')
    return f'''{results_head(s["results_title"], language, "")}
<body class="rg-gallery">
<header class="rg-header">
<p class="rg-kicker">{html.escape(s["results_kicker"])}</p>
<h1 class="rg-title">{html.escape(s["results_title"])}</h1>
<p class="rg-intro">{html.escape(s["results_intro"])}</p>
</header>
<main class="rg-main">
<ul class="rg-track" id="rg-track" tabindex="0" aria-label="{html.escape(s["results_title"])}">
{"".join(x + chr(10) for x in slides)}</ul>
{nav}
<p class="rg-empty"{empty_hidden}>{html.escape(s["results_empty"])}</p>
</main>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
<script src="results.js"></script>
</body>
</html>
'''
